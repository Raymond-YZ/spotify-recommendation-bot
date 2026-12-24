"""The API that the web page calls: artists in, playlist out."""

import asyncio
import logging
import random
import traceback
from collections.abc import Coroutine
from typing import Annotated, Any

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from pydantic.alias_generators import to_camel
from starlette.exceptions import HTTPException

from common_ground import models
from common_ground.listenbrainz import Answers, History, ListenBrainzClient
from common_ground.models import (
    ArtistNotFoundError,
    CommonGroundError,
    ServiceError,
    TooManyRequestsError,
)
from common_ground.playlist import build_playlist
from common_ground.spotify import SpotifyClient
from common_ground.web.allowance import Allowance
from common_ground.web.app_token import AppToken, Credentials
from common_ground.web.problems import SERVICES_BUSY, UNAVAILABLE, UNREADABLE, Code, problem

MOST_REQUESTS = 48
"""Cloudflare's free plan stops a visit at 50 outside requests."""
_REQUEST_TIMEOUT_S = 10
_BUILD_TIMEOUT_S = 40
"""The page gives up after 45 seconds. Until then an answer can still say what went wrong."""
_LONGEST_NAME = 100
_VISITOR_LEFT = 499
"""What nginx logs for this. Nobody receives it."""

_log = logging.getLogger(__name__)


class _Body(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)


class PlaylistRequest(_Body):
    artists: list[
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=_LONGEST_NAME)]
    ]
    just_shown: Annotated[list[str], Field(max_length=100)] = []


class PlaylistTrack(_Body):
    id: str
    title: str
    artist: str
    url: str
    duration_ms: int
    cover_url: str | None
    near: list[str]


class PlaylistAnswer(_Body):
    artists: list[str]
    tracks: list[PlaylistTrack]


def create_app(
    transport: httpx.AsyncBaseTransport,
    credentials: Credentials | None,
    known: Answers | None = None,
) -> FastAPI:
    """Make the app. `known` remembers similar artists, and is a plain dict if left out."""
    # FastAPI's own docs pages load scripts from elsewhere.
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    history = History() if known is None else History(known)
    app_token = AppToken(credentials) if credentials else None

    async def build(wanted: PlaylistRequest) -> models.Playlist:
        if app_token is None:
            raise ServiceError("The server has no Spotify keys.")
        allowance = Allowance(transport, MOST_REQUESTS)
        # Not closed here, as that would close the transport that all visits share.
        http = httpx.AsyncClient(transport=allowance, timeout=_REQUEST_TIMEOUT_S)
        return await build_playlist(
            wanted.artists,
            SpotifyClient(http, lambda: app_token.get(http), app_token.forget),
            ListenBrainzClient(http, history),
            rng=random.Random(),
            just_shown=frozenset(wanted.just_shown),
            requests_left=allowance.left,
        )

    @app.post("/api/playlist")
    async def playlist(wanted: PlaylistRequest, request: Request) -> PlaylistAnswer:
        try:
            async with asyncio.timeout(_BUILD_TIMEOUT_S):
                return _to_answer(await _while_waiting(request, build(wanted)))
        except (CommonGroundError, HTTPException):
            raise
        except TimeoutError as error:
            raise ServiceError("Building a playlist took too long.") from error
        except Exception as error:
            # Only where it happened: the error's own text can hold what the visitor typed.
            where = "".join(traceback.format_tb(error.__traceback__))
            _log.error("Unexpected %s\n%s", type(error).__name__, where)
            raise ServiceError("Something unexpected went wrong.") from None

    app.add_exception_handler(CommonGroundError, _on_failure)
    app.add_exception_handler(RequestValidationError, _on_invalid_request)
    app.add_exception_handler(HTTPException, _on_http_error)
    return app


async def _while_waiting[T](request: Request, work: Coroutine[Any, Any, T]) -> T:
    """Stop the work when the visitor leaves, as it would hold up the others."""
    working = asyncio.create_task(work)
    # The body is read, so all that can still arrive is that they left.
    leaving = asyncio.ensure_future(request.receive())
    try:
        await asyncio.wait((working, leaving), return_when=asyncio.FIRST_COMPLETED)
        if working.done():
            return working.result()
        raise HTTPException(_VISITOR_LEFT)
    finally:
        working.cancel()
        leaving.cancel()
        await asyncio.gather(working, leaving, return_exceptions=True)


def _to_answer(playlist: models.Playlist) -> PlaylistAnswer:
    return PlaylistAnswer(
        artists=list(dict.fromkeys(artist.name for artist in playlist.artists)),
        tracks=[
            PlaylistTrack(
                id=pick.track.id,
                title=pick.track.title,
                artist=pick.track.artist,
                url=pick.track.url,
                duration_ms=pick.track.duration_ms,
                cover_url=pick.track.cover_url,
                near=list(pick.near),
            )
            for pick in playlist.picks
        ],
    )


async def _on_failure(_: Request, error: Exception) -> JSONResponse:
    """The errors' own texts are for the desktop app, where people sign in themselves."""
    match error:
        case ArtistNotFoundError():
            return _refuse(404, "artist_not_found", str(error), artist=error.name)
        case TooManyRequestsError():
            _log.warning("%s", error)
            return _refuse(429, "too_many_requests", SERVICES_BUSY)
        case _ if type(error) is CommonGroundError:
            # Something the visitor can change, such as too many artists.
            return _refuse(422, "invalid_request", str(error))
        case _:
            _log.error("%s: %s", type(error).__name__, error)
            return _refuse(503, "unavailable", UNAVAILABLE)


async def _on_invalid_request(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)
    too_long = any(
        issue["type"] == "string_too_long" and "artists" in issue["loc"] for issue in error.errors()
    )
    message = f"Use at most {_LONGEST_NAME} characters for each artist." if too_long else UNREADABLE
    return _refuse(422, "invalid_request", message)


async def _on_http_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, HTTPException)
    match error.status_code:
        case 400:
            return _refuse(422, "invalid_request", UNREADABLE)
        case 405:
            message = "This address doesn't accept that kind of request."
        case _:
            message = "There is nothing at this address."
    return JSONResponse(problem("invalid_request", message), error.status_code, error.headers)


def _refuse(status: int, code: Code, message: str, **details: str) -> JSONResponse:
    return JSONResponse(problem(code, message, **details), status)
