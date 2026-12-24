"""The Worker's way to tell the app that a visitor left."""

import asyncio
import importlib.util
from pathlib import Path
from typing import Any

SOURCE = Path(__file__).parents[2] / "worker" / "src" / "disconnects.py"
spec = importlib.util.spec_from_file_location("disconnects", SOURCE)
assert spec and spec.loader
disconnects = importlib.util.module_from_spec(spec)
spec.loader.exec_module(disconnects)


async def run(kind: str, messages: list[dict[str, Any]], reads: int) -> list[dict[str, Any]]:
    """What an app receives if the visitor has already left."""
    received = []

    async def app(_: Any, receive: Any, __: Any) -> None:
        for _ in range(reads):
            received.append(await receive())

    async def receive() -> dict[str, Any]:
        return messages.pop(0)

    left = asyncio.Event()
    left.set()
    await disconnects.with_disconnects(app, left)({"type": kind}, receive, None)
    return received


async def test_the_whole_body_comes_before_the_disconnect() -> None:
    first = {"type": "http.request", "body": b"a", "more_body": True}
    last = {"type": "http.request", "body": b"", "more_body": False}

    received = await run("http", [first, last], reads=3)

    assert received == [first, last, {"type": "http.disconnect"}]


async def test_starting_and_stopping_the_app_is_left_alone() -> None:
    messages = [{"type": "lifespan.startup"}, {"type": "lifespan.shutdown"}]

    assert await run("lifespan", list(messages), reads=2) == messages
