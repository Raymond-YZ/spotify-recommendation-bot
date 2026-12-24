"""Waits for the browser to come back from Spotify's sign-in page.

spotipy has a server for this too, but it blocks its thread until a request arrives. This one can
be cancelled, gives up after a while, and ignores requests that are not the answer.
"""

import asyncio
import contextlib
from collections.abc import Mapping
from http import HTTPStatus
from types import TracebackType
from typing import Self
from urllib.parse import parse_qsl, urlsplit

PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Common Ground</title>
<style>
body {{ margin: 0; min-height: 100vh; display: grid; place-items: center;
       background: linear-gradient(#bcd5e8, #f8fbfd); color: #1b2c42;
       font: 1.5rem/1.4 Newsreader, Georgia, serif; }}
</style>
<p>{message}</p>
</html>"""


class RedirectServer:
    """Listens on this computer only, for one redirect that carries the expected state."""

    def __init__(self, redirect_uri: str, state: str) -> None:
        self._address = urlsplit(redirect_uri)
        self._state = state
        self._answer: asyncio.Future[Mapping[str, str]] = asyncio.Future()

    async def __aenter__(self) -> Self:
        self._server = await asyncio.start_server(
            self._handle, self._address.hostname, self._address.port
        )
        return self

    async def __aexit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._server.close()
        self._server.close_clients()

    async def answer(self) -> Mapping[str, str]:
        """The parameters that Spotify added to the redirect."""
        return await self._answer

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            answer = self._read_answer(await reader.readline())
        except (ValueError, ConnectionError):  # A line too long, a bad address, or nobody there.
            answer = None
        if answer is None:
            await _reply(writer, HTTPStatus.NOT_FOUND, "There is nothing here.")
            return
        await _reply(writer, HTTPStatus.OK, "Done. Go back to Common Ground.")
        if not self._answer.done():
            self._answer.set_result(answer)

    def _read_answer(self, request_line: bytes) -> Mapping[str, str] | None:
        match request_line.decode("latin-1").split():
            case ["GET", target, _]:
                url = urlsplit(target)
            case _:
                return None
        values = dict(parse_qsl(url.query))
        expected = url.path == self._address.path and values.get("state") == self._state
        return values if expected else None


async def _reply(writer: asyncio.StreamWriter, status: HTTPStatus, message: str) -> None:
    body = PAGE.format(message=message).encode()
    head = (
        f"HTTP/1.1 {status.value} {status.phrase}\r\n"
        "Content-Type: text/html; charset=utf-8\r\n"
        f"Content-Length: {len(body)}\r\n"
        "Connection: close\r\n\r\n"
    )
    writer.write(head.encode() + body)
    with contextlib.suppress(ConnectionError):  # The answer counts even if the browser has left.
        await writer.drain()
    writer.close()
