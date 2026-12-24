"""The worker needs only `after` and `after_cancel` from tkinter, so a fake clock stands in."""

import asyncio
import threading
import time
from collections.abc import Callable, Iterator

import pytest

from common_ground.desktop.worker import Worker


class FakeRoot:
    def __init__(self) -> None:
        self.waiting: dict[str, Callable[[], None]] = {}
        self._count = 0

    def after(self, ms: int, callback: Callable[[], None]) -> str:
        self._count += 1
        self.waiting[str(self._count)] = callback
        return str(self._count)

    def after_cancel(self, timer: str) -> None:
        self.waiting.pop(timer, None)

    def run_until(self, done: Callable[[], bool], seconds: float = 3) -> None:
        deadline = time.monotonic() + seconds
        while not done():
            assert time.monotonic() < deadline, "The worker did not answer in time"
            self.tick()
            time.sleep(0.002)

    def tick(self) -> None:
        due, self.waiting = self.waiting, {}
        for callback in due.values():
            callback()


@pytest.fixture
def root() -> FakeRoot:
    return FakeRoot()


@pytest.fixture
def worker(root: FakeRoot) -> Iterator[Worker]:
    worker = Worker(root)
    yield worker
    worker.close()


def unexpected(value: object) -> None:
    raise AssertionError(f"Unexpected callback: {value!r}")


def test_result_arrives_on_the_window_thread(root: FakeRoot, worker: Worker) -> None:
    seen: list[tuple[str, int]] = []

    async def job() -> int:
        assert threading.get_ident() != window_thread
        return 12

    window_thread = threading.get_ident()
    worker.run(job(), lambda n: seen.append(("done", n * threading.get_ident())), unexpected)
    root.run_until(lambda: bool(seen))

    assert seen == [("done", 12 * window_thread)]


def test_failure_arrives_as_an_error(root: FakeRoot, worker: Worker) -> None:
    errors: list[Exception] = []

    async def job() -> None:
        raise ValueError("no")

    worker.run(job(), unexpected, errors.append)
    root.run_until(lambda: bool(errors))

    assert str(errors[0]) == "no"


def test_cancelled_job_calls_nobody_back(root: FakeRoot, worker: Worker) -> None:
    started, cleaned_up = threading.Event(), threading.Event()

    async def job() -> None:
        started.set()
        try:
            await asyncio.sleep(60)
        finally:
            cleaned_up.set()

    cancel = worker.run(job(), unexpected, unexpected)
    assert started.wait(3)
    cancel()

    assert cleaned_up.wait(3)
    root.tick()


def test_a_result_that_is_already_queued_is_dropped_on_cancel(
    root: FakeRoot, worker: Worker
) -> None:
    finished = threading.Event()

    async def job() -> None:
        asyncio.get_running_loop().call_later(0.02, finished.set)

    cancel = worker.run(job(), unexpected, unexpected)
    assert finished.wait(3)
    cancel()
    root.tick()


def test_post_runs_a_call_on_the_window_thread(root: FakeRoot, worker: Worker) -> None:
    seen: list[int] = []

    async def job() -> None:
        worker.post(lambda: seen.append(threading.get_ident()))

    worker.run(job(), lambda _: None, unexpected)
    root.run_until(lambda: bool(seen))

    assert seen == [threading.get_ident()]


def test_closing_mid_request_cancels_it_and_ends_the_thread(root: FakeRoot) -> None:
    worker = Worker(root)
    started, cleaned_up = threading.Event(), threading.Event()

    async def job() -> None:
        started.set()
        try:
            await asyncio.sleep(60)
        finally:
            cleaned_up.set()

    worker.run(job(), unexpected, unexpected)
    assert started.wait(3)
    worker.close()

    assert cleaned_up.is_set()
    assert root.waiting == {}
    assert "common-ground-worker" not in {thread.name for thread in threading.enumerate()}
