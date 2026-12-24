"""Lets httpx send its requests with the platform's own fetch.

Without this, httpx opens raw sockets, which can't reach sites that are behind Cloudflare.
"""

import httpx
from js import AbortSignal
from pyodide.ffi import JsException
from workers import fetch

_SET_BY_FETCH = {"accept-encoding", "connection", "content-length", "host"}
_NO_LONGER_TRUE = {"content-encoding", "content-length", "transfer-encoding"}
"""fetch has already unpacked the body."""


class FetchTransport(httpx.AsyncBaseTransport):
    async def handle_async_request(self, request):
        options = {"body": body} if (body := await request.aread()) else {}
        try:
            response = await fetch(
                str(request.url),
                method=request.method,
                headers=_without(_SET_BY_FETCH, request.headers.items()),
                redirect="manual",
                signal=AbortSignal.timeout(request.extensions["timeout"]["read"] * 1000),
                **options,
            )
            content = await response.bytes()
        except (JsException, OSError) as error:
            raise httpx.TransportError("The request failed or took too long.") from error
        headers = _without(_NO_LONGER_TRUE, response.headers.items())
        return httpx.Response(response.status, headers=headers, content=content)


def _without(names, headers):
    return {name: value for name, value in headers if name.lower() not in names}
