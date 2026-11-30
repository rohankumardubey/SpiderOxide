from __future__ import annotations

import inspect
import json
import os
import subprocess
import sys
import warnings
from importlib.metadata import PackageNotFoundError, version
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def snapshot() -> dict[str, object]:
    from scrapy.utils.defer import process_chain, process_parallel
    from twisted.internet.defer import CancelledError, Deferred
    from twisted.python.failure import Failure

    def result(delivery: Deferred[object]) -> object:
        values: list[object] = []
        delivery.addBoth(values.append)
        assert len(values) == 1, "Deferred did not complete"
        return values[0]

    output: dict[str, object] = {
        "signatures": {
            function.__name__: [
                (parameter.name, parameter.kind.name)
                for parameter in inspect.signature(function).parameters.values()
            ]
            for function in (process_chain, process_parallel)
        }
    }
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        assert result(process_chain([], 9)) == 9
        assert result(process_parallel([], 9)) == []

        events: list[object] = []
        pending: Deferred[int] = Deferred()

        def first(value: int, increment: int, *, factor: int) -> int:
            events.append(("first", value, increment, factor))
            return value + increment

        def wait(value: int, increment: int, *, factor: int) -> Deferred[int]:
            events.append(("wait", value, increment, factor))
            return pending

        def last(value: int, increment: int, *, factor: int) -> int:
            events.append(("last", value, increment, factor))
            return (value + increment) * factor

        def callbacks():
            for callback in (first, wait, last):
                events.append("register")
                yield callback

        chain = process_chain(callbacks(), 2, 3, factor=4)
        assert events == ["register"] * 3 + [("first", 2, 3, 4), ("wait", 5, 3, 4)]
        completed: list[object] = []
        chain.addCallback(completed.append)
        assert completed == []
        pending.callback(7)
        assert completed == [40]
        output["chain"] = events

        original_error = ValueError("callback failed")

        def broken(value: int) -> int:
            raise original_error

        def skipped(value: int) -> int:
            raise AssertionError("chain continued after failure")

        failure = result(process_chain([broken, skipped], 1))
        assert isinstance(failure, Failure) and failure.value is original_error
        output["chain_error"] = failure.getErrorMessage()

        returned_failure = Failure(original_error)
        assert result(process_chain([lambda value: returned_failure], 1)) is returned_failure

        chain_cancelled: list[bool] = []
        blocked_chain: Deferred[int] = Deferred(lambda delivery: chain_cancelled.append(True))
        chain = process_chain([lambda value: blocked_chain, skipped], 1)
        chain.cancel()
        failure = result(chain)
        assert isinstance(failure, Failure) and failure.check(CancelledError)
        assert chain_cancelled == [True]

        workers: list[Deferred[int]] = [Deferred(), Deferred()]
        calls: list[tuple[int, int, int]] = []

        def worker(index: int):
            def invoke(value: int, increment: int, *, factor: int) -> Deferred[int]:
                calls.append((value, increment, factor))
                return workers[index]

            return invoke

        parallel = process_parallel([worker(0), worker(1)], 2, 3, factor=4)
        parallel_results: list[object] = []
        parallel.addCallback(parallel_results.append)
        assert calls == [(2, 3, 4), (2, 3, 4)]
        workers[1].callback(20)
        assert parallel_results == []
        workers[0].callback(10)
        assert parallel_results == [[10, 20]]
        output["parallel"] = parallel_results

        calls_after_error: list[int] = []
        parallel = process_parallel([broken, calls_after_error.append], 5)
        failure = result(parallel)
        assert isinstance(failure, Failure) and failure.value is original_error
        assert calls_after_error == [5]
        output["parallel_error"] = failure.getErrorMessage()

        workers = [Deferred(), Deferred()]
        parallel = process_parallel(
            [lambda value, pending=pending: pending for pending in workers], 0
        )
        workers[1].errback(original_error)
        failure = result(parallel)
        assert isinstance(failure, Failure) and failure.value is original_error
        workers[0].errback(RuntimeError("later failure"))
        assert result(workers[0]) is None

        cancellations: list[int] = []
        workers = [
            Deferred(lambda delivery: cancellations.append(0)),
            Deferred(lambda delivery: cancellations.append(1)),
        ]
        parallel = process_parallel([worker(0), worker(1)], 2, 3, factor=4)
        parallel.cancel()
        failure = result(parallel)
        assert isinstance(failure, Failure) and failure.check(CancelledError)
        assert cancellations == [0, 1]
        output["cancellation"] = cancellations

    output["warnings"] = [(str(warning.message), warning.category.__name__) for warning in caught]
    assert caught and all(
        Path(warning.filename).resolve() == Path(__file__).resolve() for warning in caught
    )
    return output


def run_snapshot(shim: bool) -> dict[str, object]:
    environment = dict(os.environ)
    environment.pop("SPIDEROXIDE_SCRAPY_COMPAT_ALLOW_CONFLICT", None)
    paths = [str(ROOT / "src")]
    if shim:
        paths.insert(0, str(ROOT / "compat" / "scrapy" / "src"))
        environment["SPIDEROXIDE_SCRAPY_COMPAT_ALLOW_CONFLICT"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(paths)
    process = subprocess.run(
        [sys.executable, __file__, "--snapshot"],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    assert "Unhandled error in Deferred" not in process.stderr, process.stderr
    return json.loads(process.stdout)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--snapshot":
        print(json.dumps(snapshot()))
    elif find_spec("twisted") is None:
        print("Deferred callback helpers skipped (Twisted not installed)")
    else:
        candidate = run_snapshot(shim=True)
        try:
            upstream_version = version("Scrapy")
        except PackageNotFoundError:
            upstream_version = None
        if upstream_version == "2.19.0":
            baseline = run_snapshot(shim=False)
            assert candidate == baseline, (candidate, baseline)
        print("Deferred callback helpers passed: chaining, ordering, failures, and cancellation")
