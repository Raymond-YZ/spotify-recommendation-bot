"""Signs in to Spotify as the app itself, which is enough to search."""

import asyncio
import time
from dataclasses import dataclass, field

import httpx

from common_ground.models import ServiceError

_TOKENS = "https://accounts.spotify.com/api/token"
_MARGIN_S = 60
"""A token isn't used in its last minute, so that it can't run out halfway through a playlist."""


@dataclass(frozen=True, slots=True)
class Credentials:
    client_id: str
    client_secret: str = field(repr=False)


class AppToken:
    """The token that all visitors share, as Spotify gives one for an hour."""

    def __init__(self, credentials: Credentials) -> None:
        self._credentials = credentials
        self._token = ""
        self._good_until = 0.0
        self._asking = asyncio.Lock()

    async def get(self, http: httpx.AsyncClient) -> str:
        async with self._asking:
            if not self._token or time.monotonic() >= self._good_until:
                await self._ask(http)
            return self._token

    def forget(self, token: str) -> None:
        """Drop a token that Spotify refused, unless it was replaced already."""
        if token == self._token:
            self._token = ""

    async def _ask(self, http: httpx.AsyncClient) -> None:
        asked_at = time.monotonic()
        keys = httpx.BasicAuth(self._credentials.client_id, self._credentials.client_secret)
        try:
            response = await http.post(
                _TOKENS, data={"grant_type": "client_credentials"}, auth=keys
            )
        except httpx.HTTPError as error:
            raise ServiceError("Couldn't reach Spotify to sign in.") from error
        if not response.is_success:
            raise ServiceError(f"Spotify gave no token, but status {response.status_code}.")
        try:
            answer = response.json()
            self._token = str(answer["access_token"])
            self._good_until = asked_at + float(answer["expires_in"]) - _MARGIN_S
        except (KeyError, TypeError, ValueError) as error:
            raise ServiceError("Spotify sent a token the app can't read.") from error
