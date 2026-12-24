"""Finds similar artists through Last.fm, as Spotify doesn't offer them to new apps."""

import logging
from typing import Any

import httpx

from common_ground.models import (
    CommonGroundError,
    NotAllowedError,
    ServiceError,
    TooManyRequestsError,
)

_API = "https://ws.audioscrobbler.com/2.0/"
_MOST_RESULTS = 100

_UNKNOWN_ARTIST = 6
_INVALID_KEY = 10
_SUSPENDED_KEY = 26
_RATE_LIMITED = 29


class _HideKey(logging.Filter):
    """httpx logs whole addresses, and Last.fm only accepts its key in the address."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(_without_key(value) for value in record.args)
        return True


def _without_key(value: object) -> object:
    if isinstance(value, httpx.URL) and "api_key" in value.params:
        return value.copy_set_param("api_key", "hidden")
    return value


logging.getLogger("httpx").addFilter(_HideKey())


class LastFmClient:
    def __init__(self, http: httpx.AsyncClient, api_key: str) -> None:
        self._http = http
        self._api_key = api_key

    async def similar_to(self, name: str) -> list[tuple[str, float]]:
        """Return similar artists with match scores from 0 to 1. Empty for an unknown artist."""
        response = await self._get_similar(name)
        if response.status_code == httpx.codes.TOO_MANY_REQUESTS:
            raise _error_for(_RATE_LIMITED)
        try:
            answer = response.json()
            # Last.fm reports errors in the body, sometimes with status 200.
            error_code = answer.get("error")
            if error_code is None:
                return _read_matches(answer)
        except (AttributeError, KeyError, TypeError, ValueError) as error:
            raise ServiceError(
                "Last.fm sent an answer the app can't read. Try again in a minute."
            ) from error
        if error_code == _UNKNOWN_ARTIST:
            return []
        raise _error_for(error_code)

    async def _get_similar(self, name: str) -> httpx.Response:
        params: dict[str, str | int] = {
            "method": "artist.getSimilar",
            "artist": name,
            "autocorrect": 1,
            "limit": _MOST_RESULTS,
            "format": "json",
            "api_key": self._api_key,
        }
        try:
            return await self._http.get(_API, params=params)
        except httpx.HTTPError as error:
            raise ServiceError(
                "Couldn't reach Last.fm. Check your internet connection and try again."
            ) from error


def _read_matches(answer: dict[str, Any]) -> list[tuple[str, float]]:
    matches = answer["similarartists"]["artist"]
    if isinstance(matches, dict):  # A single result can come without its list.
        matches = [matches]
    return [(match["name"], float(match["match"])) for match in matches]


def _error_for(code: int) -> CommonGroundError:
    if code in (_INVALID_KEY, _SUSPENDED_KEY):
        return NotAllowedError(
            "Last.fm didn't accept the API key. Check the key in the app's settings."
        )
    if code == _RATE_LIMITED:
        return TooManyRequestsError(
            "Last.fm is getting too many requests. Wait a few minutes and try again."
        )
    return ServiceError("Last.fm had a problem. Wait a minute and try again.")
