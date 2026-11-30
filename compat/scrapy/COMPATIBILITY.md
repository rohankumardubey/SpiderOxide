# Compatibility surface

## Version and deprecation policy

| SpiderOxide / shim release | Scrapy API version | Compatibility mode | Status |
| --- | --- | --- | --- |
| 0.1.0 / 0.1.0 | 2.19.0 | Default, only mode | Targeted and tested |
| 0.1.0 / 0.1.0 | Other 2.19 patch releases or other versions | None | Not claimed |

`scrapy.__version__` and `scrapy.version_info` report the targeted **Scrapy API version**, not the
SpiderOxide distribution version. Install matching `spideroxide` and `spideroxide-scrapy-compat`
versions; the shim dependency enforces this. The target is pinned in the conformance manifest,
the upstream test dependency, and the warning regression tests. There is no cross-version feature
flag while only one Scrapy API version is supported; opt-in Twisted features and the repository's
test-only coexistence override are not alternative version modes. A new compatibility target must
declare an explicit mode, test it in CI alongside any still-supported mode, and document API
differences before claiming support.

Existing Scrapy 2.19 deprecated imports and aliases remain available with their documented
warning category and message. Where compatible with the asyncio runtime, warning call sites
match upstream 2.19.0. No deprecated alias is removed in a patch release. Before a breaking
change or alias removal, first release a deprecation warning with a migration replacement, retain
the old behavior for at least one subsequent released minor version, and document the removal
and migration steps in the release notes and this matrix. Until that cycle is complete, projects
can continue using the 2.19 mode. SpiderOxide 0.x releases may make breaking changes only at a
minor version boundary; after 1.0, breaking changes require a major version.
Retiring the 2.19 target requires an end-of-support notice in a released minor version, with its
replacement target and migration steps. CI must continue exercising 2.19 through that notice
period; removal takes effect only at a later minor (or post-1.0 major) release. No retirement date
is currently set, and this policy does not extend upstream Scrapy's own maintenance window.

CI compares warning classes, exact messages, and caller line numbers against Scrapy 2.19.0 and
runs an upstream-generated Scrapy 2.19 project with both SpiderOxide backends. The separately
configured published-release and previous-release upgrade jobs require release artifacts; there
is no earlier SpiderOxide release yet, so a real installed-distribution version upgrade has not
been certified. Existing project configuration migrations do not require a published artifact.
For an existing project using the Python backend, disable `ROBOTSTXT_OBEY` or switch to the Rust
backend; Scrapy-generated projects enable it by default and SpiderOxide's robots policy requires
Rust.

The compatibility target is Scrapy 2.19. The `spideroxide-scrapy-compat` distribution maps
documented imports to SpiderOxide implementations without installing or importing upstream Scrapy.
The version-pinned [`conformance` suite](../../conformance/README.md) compares supported public
behavior with Scrapy 2.19.0 on both SpiderOxide crawl engines and publishes JSON and Markdown
reports in CI.
The [third-party certification matrix](../../certification/README.md) exercises pinned
integration components and records the exact boundaries of each result on both engines.

## Supported

- Top-level `Spider`, `Request`, `FormRequest`, `Item`, `Field`, and `Selector` imports
- Request, response, header, item, selector, loader, link, crawl-rule, settings, signal, and
  statistics modules
- Scrapy settings priorities, module and environment loading, mutation and freezing, deep copies,
  component ordering, disabling, replacement, and `from_crawler` construction
- Scrapy add-on ordering, pre-crawler and crawler settings hooks, opt-outs, and runtime lookup
- The `scrapy` executable; project and spider generation; crawl, runspider, fetch, view, parse,
  shell, list, edit, settings, version, check, and benchmark command surfaces
- Spider contract discovery, built-in and custom contracts, synchronous and asynchronous callback
  validation, and compatible `scrapy check` reporting and exit codes
- `SitemapSpider`, `XMLFeedSpider`, `CSVFeedSpider`, and sitemap and feed iterator utilities
- Asyncio-native crawler runners, standalone crawler processes, spider loading, graceful
  shutdown, task tracking, and runtime component lookup
- Built-in downloader and spider middleware modules and their Scrapy 2.19 class paths
- File and image pipelines; Python, pretty-print, JSON, JSON Lines, CSV, XML, Marshal, and Pickle
  item exporters; filesystem, stdout, FTP, FTPS, S3, and GCS feed storage; post-processing; cache
  policies; and operational extensions implemented by SpiderOxide, including AutoThrottle,
  PeriodicLog, and StatsMailer
- `scrapy.extensions.remote_control.RemoteControl`: asyncio-native, authenticated HTTP `/status`
  and explicitly opt-in `/execute` (see security notes below)
- `scrapy.extensions.telnet.TelnetConsole`: opt-in, authenticated Twisted Conch manhole
  bound exclusively to a numeric loopback address (see security notes below)
- HTTP, file, data URI, FTP, and S3 download-handler class paths
- Scheduler queue names, duplicate filters, request fingerprints, request serialization helpers,
  response dictionary round-tripping, spider discovery and selection, project settings loading,
  object loading, raw HTTP request formatting, response status messages, base URL and meta-refresh
  parsing, browser-file generation, and common encoding and URL helpers
- Scrapy's public exception inheritance and attributes; deprecated exception aliases and warnings
- Sender-aware, weak-receiver, and asynchronous signal dispatch; asyncio signal waiting and bulk
  disconnect; asyncio-native task scheduling, generator, looping, sleep, and thread helpers
- LogFormatter customization and log-record helpers; SMTP mail with deprecation warnings;
  cURL conversion, JSON serialization, job-directory, URL, and live-reference debugging helpers;
  documented Python, misc, deprecation, and project utility functions
- One-time import of standard Scrapy 2.19 `JOBDIR` layouts into SpiderOxide's native persistence
  format, including queued requests, duplicate fingerprints, callbacks, priorities, and spider state
- Opt-in Twisted asyncio-reactor bridge for Deferred-returning crawler extension points, including
  downloader and spider middleware, pipelines, handlers, callbacks, and asynchronous signals

## Persistence and project formats

SpiderOxide reads and writes its versioned SQLite `JOBDIR` format. Native schemas 1 and 2 migrate to
schema 3. When a job directory contains only Scrapy 2.19 state, SpiderOxide can atomically import the
standard `ScrapyPriorityQueue` layout using Pickle or Marshal FIFO/LIFO disk queues, the default
20-byte request fingerprints, protocol-4 spider state, and built-in request classes. The original
Scrapy files remain byte-for-byte unchanged and become a downgrade snapshot; SpiderOxide does not
export subsequent native progress back into them.

Custom priority queues, custom request classes, nonstandard fingerprints, corrupt files, and
directories containing both unmarked native and Scrapy state are rejected without replacing or
deleting source data. Pickle-based job directories are trusted-code inputs and must not be imported
from untrusted sources.

Scrapy project settings modules, generated project and spider layouts, feed configuration, command
discovery, and `scrapy.cfg` project-root discovery are supported directly. They do not require a
format migration.

## Public roadmap gaps

The shim intentionally omits public APIs that SpiderOxide has not implemented yet:

- Non-asyncio reactors and full Twisted protocol internals
- Third-party components beyond the tested certification boundaries

APIs not exported by the shim fail to import instead of returning placeholders. The native
asyncio replacements for some Twisted-dependent methods are described below; they are not
drop-in equivalents for Deferred-based components.

## Additive behavior

### Opt-in Twisted bridge

Install `spideroxide[twisted]` and configure
`TWISTED_REACTOR="twisted.internet.asyncioreactor.AsyncioSelectorReactor"` to accept Twisted
`Deferred` results from asynchronous extension points on either crawl engine. Both
`scrapy.utils.defer` conversion helpers and `scrapy.utils.reactor` installation and verification
helpers expose the supported asyncio-reactor subset. `Crawler(..., init_reactor=True)` also opts
in. Without opt-in, ordinary crawls do not install or start a Twisted reactor and Deferred results
fail explicitly. `scrapy-redis`'s unchanged item pipeline is certified with the opt-in setting.

The deprecated `scrapy.utils.defer.process_chain()` and `process_parallel()` helpers are also
supported with Twisted installed. Chains pass each result to the next callback and pause for
returned Deferreds. Parallel callbacks receive the same input, run without waiting for one another,
and return results in callback order; the first failure propagates its original exception rather
than Twisted's `FirstError` wrapper. Both helpers preserve Scrapy 2.19's deprecation warnings.
They do not automatically await coroutine results: use `deferred_from_coro()` in a callback that
needs asyncio work.

The supported reactor must share the crawler's **running asyncio event loop**; an already-installed
different reactor, a reactor bound to another loop, and a mismatched `ASYNCIO_EVENT_LOOP` setting
raise errors. SpiderOxide starts Twisted's threadpool for `deferToThread` and stops it, cancels
delayed calls, and disconnects transports after the last concurrent crawler finishes. Repeated
and concurrent crawls work on the same event loop; a new event loop requires a new process
because Twisted's installed reactor remains bound to the original loop. Threadpool teardown
uses Twisted's internal cleanup hook to replace its unrestartable pool, which is covered by the
pinned Twisted integration tests. The reactor itself is not driven through Twisted's
`run()`/`stop()` lifecycle, since that would stop the asyncio loop owned by SpiderOxide. Thus
`reactor.running` remains false, reactor startup/shutdown triggers do not fire, and components
requiring them are not certified. Timers, `deferToThread`, Deferred errors, cancellation, and
timeouts are covered; browser execution is not. The Telnet console uses the asyncio reactor's
TCP listener directly and does not require the reactor's global `run()` lifecycle.

### Local control

Both control servers are **off by default**, unlike upstream Scrapy 2.19. To enable the HTTP
status server, install `spideroxide[remote-control]` and set `REMOTE_CONTROL_ENABLED=True`.
It listens only on `127.0.0.1`, on a random port, and authenticates every request with a
cryptographically generated Bearer token. A discoverable job file containing that token is
created under `$XDG_STATE_HOME/spideroxide/job_files` (or
`~/.local/state/spideroxide/job_files`), or under `REMOTE_CONTROL_JOBS_DIR` if set.
The directory must be private (mode 0700, owned by the current user) and job files have mode
0600. If this cannot be enforced, the server shuts down and no job file is left behind.
On platforms without POSIX owner/mode checks, the HTTP server is not configured.
Job files are deleted, tokens invalidated, and the listener closed on crawl shutdown.
Only grant filesystem access to trusted local users.

The Telnet console also defaults to **off**. To enable it, install
`spideroxide[twisted]`, set
`TWISTED_REACTOR="twisted.internet.asyncioreactor.AsyncioSelectorReactor"`, and set
`TELNETCONSOLE_ENABLED=True`. It uses Twisted Conch's authenticated interactive manhole on
`127.0.0.1` (or `::1`); non-loopback hosts and hostnames are rejected. The default port range
is 6023–6073; set `TELNETCONSOLE_PORT=[0]` to bind a random available port. With no
`TELNETCONSOLE_PASSWORD`, a strong random password is generated and written with the selected
port and username to a private 0600 job file in `$XDG_STATE_HOME/spideroxide/job_files` (or
`~/.local/state/spideroxide/job_files`); `TELNETCONSOLE_JOBS_DIR` overrides that location.
Generated credentials require POSIX ownership and mode checks; insecure or symlinked directories
are rejected, the listener is closed on failure, and the file is removed on crawl shutdown.
Alternatively set an explicit password of at least 16 characters, including on platforms
without POSIX private files; explicit passwords are never written to a job file. Passwords are
never logged. The listener is closed and existing clients disconnected at shutdown.

Telnet is **plaintext**, including its password and the arbitrary Python code entered at the
prompt. It must not be forwarded or exposed to a network, shared with untrusted local users, or
enabled in a process running untrusted spiders. Console variables include `crawler`, `engine`,
`spider`, `extensions`, `stats`, `settings`, `est`, `p`, and `prefs`; synchronous receivers of the
`update_telnet_vars` signal may add variables. Unlike Scrapy's default console, SpiderOxide
requires explicit opt-in and loopback binding, does not print passwords to logs, and requires
strong explicit passwords. Invalid configuration fails crawler startup; the console's listener
start/stop hooks are asynchronous and awaited during crawl lifecycle.

`POST /execute` is absent unless both `REMOTE_CONTROL_ENABLED=True` and
`REMOTE_CONTROL_EXECUTE_ENABLED=True`. Its `code` runs **arbitrary Python in the crawler
process** with access to `crawler` and a per-server `stash`; only enable this for trusted
operators. `REMOTE_CONTROL_CODE_MAX_BYTES` defaults to 64 KiB; response output and traceback
limits default to 64 KiB and 16 KiB. Async code can be cancelled at an await point according
to `REMOTE_CONTROL_TIMEOUT_DEFAULT` (30 seconds) and `REMOTE_CONTROL_TIMEOUT_MAX` (600
seconds). Like Scrapy's remote control, synchronous blocking Python code cannot be interrupted
by a timeout; neither endpoint is suitable for exposure to untrusted local users.

AutoThrottle adjusts Python-engine download slots through its public delay hook. The Rust engine
applies the same delay policy in its native slot manager; overriding AutoThrottle's `_adjust_delay`
hook in a subclass does not change the Rust policy.
StatsMailer emits its deprecation warning when enabled rather than when its shim module is
imported, since compatibility modules are registered eagerly.

Completed crawler and runner tasks resolve to SpiderOxide's `CrawlResult` instead of Scrapy's
`None`. Code that only awaits crawl completion is unchanged; callers may additionally inspect
items, statistics, and the close reason.

`scrapy.mail.MailSender.send()` returns a Twisted `Deferred` for live delivery on a running
asyncio loop when Twisted is installed; its callback resolves to `None`, and failures propagate
through its errback. Debug mode returns `None` without requiring Twisted. The native
`spideroxide.mail.MailSender.send()` still returns an `asyncio.Task` (or `None` in debug mode).
Unlike Scrapy, non-debug sends need a running asyncio loop even when a Twisted reactor is
installed. SMTP TLS uses verified certificates, unlike Scrapy's permissive legacy TLS context.
The full Deferred utility surface remains outside this subset.

The public Scrapy-named download exceptions inherit directly from `Exception`, as in Scrapy 2.19.
SpiderOxide's additional `DownloadError` is a separate native exception; catching it alone does
not catch the Scrapy-named exceptions. The downloader and HTTP cache handle both families.

`SignalManager.send_catch_log()` dispatches synchronous handlers immediately and returns Twisted
`Failure` records for exceptions when `spideroxide[twisted]` is installed. Without Twisted, handler
errors in this Scrapy-compatible method raise a clear dependency error; use `send_sync()` for
native `SignalFailure` records without Twisted. The asyncio-native `send()` remains awaitable,
and `send_catch_log_async()` supports concurrent asynchronous handlers, including Deferred
results with opt-in. Like Scrapy 2.19, `send_catch_log()` logs a handler-returned Deferred and
returns it unchanged without awaiting it; native `send_sync()` rejects asynchronous handlers.

`scrapy.utils.log.configure_logging()` bridges Twisted log events to Python's `twisted` logger
when Twisted is installed, without registering duplicate observers on repeated calls. Native
`spideroxide.logutils.configure_logging()` does not install this bridge; native-only logging
does not require Twisted.

SpiderOxide additionally exposes `scrapy.services.ServiceManager`, the `SERVICES` setting, and
`Crawler.get_service()` for dependency-ordered crawler services with synchronous or asynchronous
startup and shutdown hooks. Scrapy 2.19 has no corresponding runtime-service API.

## Unsupported private APIs

SpiderOxide does not claim compatibility for undocumented or private Scrapy implementation details,
including:

- Names beginning with `_` in any Scrapy module
- `scrapy.core.engine.ExecutionEngine`, `scrapy.core.scraper.Scraper`, and downloader slot internals
- Twisted reactor, Deferred, DNS, TLS, and protocol implementation internals
- Scrapy test helpers, benchmark servers, test-process helpers, and internal command helpers
- Private request fingerprint caches, weak-reference bookkeeping, and middleware adapter internals

Projects that depend on these surfaces must continue using upstream Scrapy until the dependency is
removed or an explicit compatibility API is added.
