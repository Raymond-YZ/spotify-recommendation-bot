"""Runs network work on one background thread, so that the window never freezes.

tkinter may only be touched from the thread that made the window. So results go into a queue, and
the window's own timer takes them out.
"""

import asyncio
import threading
from collections.abc import Callable, Coroutine
from queue import Empty, SimpleQueue
from typing import Any, Protocol

POLL_MS = 40
CLOSE_TIMEOUT_S = 2


class Timer(Protocol):
    """The part of a tkinter window that the worker needs."""

    def after(self, ms: int, callback: Callable[[], None], /) -> str: ...
    def after_cancel(self, timer: str, /) -> None: ...


class Worker:
    def __init__(self, window: Timer) -> None:
        self._window = window
        self._calls: SimpleQueue[Callable[[], None]] = SimpleQueue()
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self._run_loop, name="common-ground-worker", daemon=True
        )
        self._thread.start()
        self._timer = window.after(POLL_MS, self._poll)

    def run[T](
        self,
        coroutine: Coroutine[Any, Any, T],
        on_done: Callable[[T], None],
        on_error: Callable[[Exception], None],
    ) -> Callable[[], None]:
        """Start a job. Returns a function that cancels it; then neither callback is called."""
        cancelled = False

        def deliver(callback: Callable[[], None]) -> None:
            self.post(lambda: None if cancelled else callback())

        async def job() -> None:
            try:
                result = await coroutine
            except Exception as error:
                failure = error
                deliver(lambda: on_error(failure))
            else:
                deliver(lambda: on_done(result))

        def cancel() -> None:
            nonlocal cancelled
            cancelled = True
            future.cancel()

        future = asyncio.run_coroutine_threadsafe(job(), self._loop)
        return cancel

    def post(self, call: Callable[[], None]) -> None:
        """Run a call on the window's thread. Safe to use from any thread."""
        self._calls.put(call)

    def close(self) -> None:
        """Cancel what is running and wait briefly for it to clean up."""
        self._window.after_cancel(self._timer)
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(CLOSE_TIMEOUT_S)

    def _poll(self) -> None:
        self._timer = self._window.after(POLL_MS, self._poll)
        while True:
            try:
                call = self._calls.get_nowait()
            except Empty:
                return
            call()

    def _run_loop(self) -> None:
        self._loop.run_forever()
        self._loop.run_until_complete(_cancel_other_tasks())
        self._loop.close()


async def _cancel_other_tasks() -> None:
    jobs = asyncio.all_tasks() - {asyncio.current_task()}
    for job in jobs:
        job.cancel()
    await asyncio.gather(*jobs, return_exceptions=True)
