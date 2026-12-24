"""Keeps one visit from sending more requests than the host allows."""

import httpx

from common_ground.models import TooManyRequestsError


class Allowance(httpx.AsyncBaseTransport):
    """Passes requests on until none are left."""

    def __init__(self, transport: httpx.AsyncBaseTransport, requests: int) -> None:
        self._transport = transport
        self._left = requests

    def left(self) -> int:
        return self._left

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if not self._left:
            # Only services that keep asking us to try again can use up everything.
            raise TooManyRequestsError("The music services turned too many requests away.")
        self._left -= 1
        return await self._transport.handle_async_request(request)
