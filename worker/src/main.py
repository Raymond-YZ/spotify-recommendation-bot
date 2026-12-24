"""Runs the server on Cloudflare: a light front door, and one object that does the work."""

import asyncio
import logging

from disconnects import with_disconnects
from fetch_transport import FetchTransport
from pyodide.ffi import create_proxy
from workers import DurableObject, Response, WorkerEntrypoint, asgi

from common_ground.web.app import create_app
from common_ground.web.app_token import Credentials
from common_ground.web.problems import ASKED_TOO_OFTEN, UNAVAILABLE, UNREADABLE, problem
from common_ground.web.stored_answers import StoredAnswers

LARGEST_BODY = 16_384
"""Bytes. Five long names and a hundred track ids fit in half of it."""


class Default(WorkerEntrypoint):
    """Answers every request to /api. The free plan gives it 10 ms, so it only guards the door."""

    async def fetch(self, request):
        try:
            headers = request.js_object.headers
            size = headers.get("content-length") or "0"
            if request.js_object.body and not (size.isdecimal() and 0 < int(size) <= LARGEST_BODY):
                return Response.json(problem("invalid_request", UNREADABLE), status=422)
            visitor = headers.get("cf-connecting-ip")
            allowed = await self.env.VISITOR_LIMIT.limit(key=visitor)
            if not allowed["success"]:
                return Response.json(problem("too_many_requests", ASKED_TOO_OFTEN), status=429)
            return await self.env.PLAYLISTS.getByName("everyone").fetch(request)
        except Exception as error:
            logging.error("The playlist server failed: %s", type(error).__name__)
            return Response.json(problem("unavailable", UNAVAILABLE), status=503)


class PlaylistServer(DurableObject):
    """Exists once, so all visitors share its memory and take turns asking ListenBrainz.

    It may use 30 s of processor time for each request, also on the free plan.
    """

    def __init__(self, ctx, env):
        super().__init__(ctx, env)
        sql = self.ctx.storage.sql
        client_id = getattr(self.env, "SPOTIFY_CLIENT_ID", None)
        client_secret = getattr(self.env, "SPOTIFY_CLIENT_SECRET", None)
        self._app = create_app(
            FetchTransport(),
            Credentials(client_id, client_secret) if client_id and client_secret else None,
            StoredAnswers(lambda statement, *values: sql.exec(statement, *values).toArray()),
        )

    async def fetch(self, request):
        left = asyncio.Event()
        signal = request.js_object.signal
        on_abort = create_proxy(lambda _: left.set())
        signal.addEventListener("abort", on_abort)
        try:
            app = with_disconnects(self._app, left)
            return await asgi.fetch(app, request, self.env, self.ctx)
        finally:
            signal.removeEventListener("abort", on_abort)
            on_abort.destroy()
