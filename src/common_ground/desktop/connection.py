"""Joins the window to Spotify and Last.fm."""

import random
from collections.abc import Awaitable, Callable, Collection, Sequence
from typing import Protocol

import httpx

from common_ground.desktop.settings import Settings
from common_ground.lastfm import LastFmClient
from common_ground.models import Playlist, SignInNeededError
from common_ground.playlist import build_playlist, playlist_description, playlist_name
from common_ground.spotify import SpotifyClient

TIMEOUT_S = 15


class TokenSource(Protocol):
    async def get_token(self) -> str: ...
    def forget(self) -> None: ...


class Connection:
    def __init__(
        self,
        settings: Settings,
        sign_in: TokenSource,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._settings = settings
        self._sign_in = sign_in
        self._transport = transport

    async def build(self, names: Sequence[str], just_shown: Collection[str]) -> Playlist:
        async def build(http: httpx.AsyncClient, spotify: SpotifyClient) -> Playlist:
            lastfm = LastFmClient(http, self._settings.lastfm_key)
            return await build_playlist(
                names, spotify, lastfm, rng=random.Random(), just_shown=just_shown
            )

        return await self._signed_in(build)

    async def save(self, playlist: Playlist) -> str:
        async def save(http: httpx.AsyncClient, spotify: SpotifyClient) -> str:
            return await spotify.save_playlist(
                playlist_name(playlist.artists),
                playlist_description(playlist.artists),
                [pick.track.uri for pick in playlist.picks],
            )

        return await self._signed_in(save)

    async def _signed_in[T](
        self, call: Callable[[httpx.AsyncClient, SpotifyClient], Awaitable[T]]
    ) -> T:
        """Make a call, and once more after a new sign-in if Spotify refuses the token."""
        async with httpx.AsyncClient(timeout=TIMEOUT_S, transport=self._transport) as http:
            spotify = SpotifyClient(http, self._sign_in.get_token)

            async def attempt() -> T:
                # Signing in first means that a failed sign-in is reported before other work starts.
                await self._sign_in.get_token()
                return await call(http, spotify)

            try:
                return await attempt()
            except SignInNeededError:
                self._sign_in.forget()
                return await attempt()
