"""The parts of Spotify's Web API that the app needs."""

import asyncio
from collections.abc import Awaitable, Callable, Iterator, Sequence
from contextlib import contextmanager
from typing import Any

import httpx

from common_ground.engine import normalise, plain_punctuation
from common_ground.models import (
    Artist,
    ArtistNotFoundError,
    CommonGroundError,
    NotAllowedError,
    ServiceError,
    SignInNeededError,
    TooManyRequestsError,
    Track,
)

_API = "https://api.spotify.com/v1"
_MOST_RESULTS = 10
"""The most that Spotify returns for one search."""
_LONGEST_PAUSE = 5
"""Seconds. Past this, telling the person to come back later is kinder than a frozen wait."""


class SpotifyClient:
    """`get_token` is asked before every request, so it can refresh a sign-in that ran out.

    `forget_token`, if given, is told which token Spotify refused. Then a new one is tried once.
    """

    def __init__(
        self,
        http: httpx.AsyncClient,
        get_token: Callable[[], Awaitable[str]],
        forget_token: Callable[[str], None] | None = None,
    ) -> None:
        self._http = http
        self._get_token = get_token
        self._forget_token = forget_token

    async def find_artist(self, name: str) -> Artist:
        answer = await self._search("artist", name)
        with _expected_shape():
            artists = [Artist(item["id"], item["name"]) for item in answer["artists"]["items"]]
        if not artists:
            raise ArtistNotFoundError(name)
        wanted = normalise(name)
        return next((artist for artist in artists if normalise(artist.name) == wanted), artists[0])

    async def tracks_by(
        self, name: str, artist_id: str | None = None, *, pages: int = 1
    ) -> list[Track]:
        """Find tracks that credit the artist, as search also returns tributes and near names.

        Without an id, the artist's name must match exactly.
        """
        # Spotify has no way to escape a quote inside a quoted search.
        quoted = " ".join(plain_punctuation(name).replace('"', " ").split())
        tracks: list[Track] = []
        for page in range(pages):
            answer = await self._search("track", f'artist:"{quoted}"', page)
            with _expected_shape():
                items = answer["tracks"]["items"]
                tracks += [
                    _to_track(item, credit["name"])
                    for item in items
                    if (credit := _find_credit(item["artists"], name, artist_id))
                ]
            if len(items) < _MOST_RESULTS:
                break
        return tracks

    async def save_playlist(self, name: str, description: str, uris: Sequence[str]) -> str:
        """Save a private playlist to the signed-in account and return its web link."""
        playlist = await self._request(
            "POST",
            "/me/playlists",
            json={"name": name, "description": description, "public": False},
        )
        with _expected_shape():
            playlist_id: str = playlist["id"]
            link: str = playlist["external_urls"]["spotify"]
        try:
            await self._request(
                "POST", f"/playlists/{playlist_id}/items", json={"uris": list(uris)}
            )
        except CommonGroundError as error:
            # Always a ServiceError: signing in and retrying would save a second playlist.
            raise ServiceError(
                f'{error} An empty playlist called "{name}" may be in your library.'
            ) from error
        return link

    async def _search(self, kind: str, query: str, page: int = 0) -> Any:
        params = {
            "type": kind,
            "q": query,
            "limit": _MOST_RESULTS,
            "offset": page * _MOST_RESULTS,
        }
        return await self._request("GET", "/search", params=params)

    async def _request(self, method: str, path: str, **content: Any) -> Any:
        response = await self._send(method, path, **content)
        pause = _pause_before_retry(response)
        if pause is not None:
            await asyncio.sleep(pause)
            response = await self._send(method, path, **content)
        _raise_for_refusal(response)
        try:
            return response.json()
        except ValueError as error:
            raise _unreadable() from error

    async def _send(self, method: str, path: str, **content: Any) -> httpx.Response:
        token = await self._get_token()
        response = await self._send_with(token, method, path, **content)
        if response.status_code == httpx.codes.UNAUTHORIZED and self._forget_token:
            self._forget_token(token)
            response = await self._send_with(await self._get_token(), method, path, **content)
        return response

    async def _send_with(
        self, token: str, method: str, path: str, **content: Any
    ) -> httpx.Response:
        headers = {"Authorization": f"Bearer {token}"}
        try:
            return await self._http.request(method, _API + path, headers=headers, **content)
        except httpx.HTTPError as error:
            raise ServiceError(
                "Couldn't reach Spotify. Check your internet connection and try again."
            ) from error


def _find_credit(
    credits: list[dict[str, Any]], name: str, artist_id: str | None
) -> dict[str, Any] | None:
    if artist_id is not None:
        return next((credit for credit in credits if credit["id"] == artist_id), None)
    wanted = normalise(name)
    return next((credit for credit in credits if normalise(credit["name"]) == wanted), None)


def _to_track(item: dict[str, Any], artist: str) -> Track:
    covers = item["album"]["images"]
    return Track(
        id=item["id"],
        title=item["name"],
        artist=artist,
        url=item["external_urls"]["spotify"],
        duration_ms=item["duration_ms"],
        # Largest first. The second is still sharp at the size a list shows, and loads faster.
        cover_url=covers[:2][-1]["url"] if covers else None,
    )


def _pause_before_retry(response: httpx.Response) -> int | None:
    """Return the seconds to wait before one more try, or None when it isn't worth trying."""
    retry_after = response.headers.get("Retry-After", "")
    if response.status_code != httpx.codes.TOO_MANY_REQUESTS or not retry_after.isdecimal():
        return None
    seconds = int(retry_after)
    return seconds if seconds <= _LONGEST_PAUSE else None


def _raise_for_refusal(response: httpx.Response) -> None:
    match response.status_code:
        case httpx.codes.UNAUTHORIZED:
            raise SignInNeededError("Your Spotify sign-in has ended. Sign in again to continue.")
        case httpx.codes.FORBIDDEN:
            raise NotAllowedError(
                "Spotify won't let this account use the app. Either the account isn't on the app's "
                "user list, or the Premium plan of the app's owner has ended: ask the owner to "
                "check both."
            )
        case httpx.codes.TOO_MANY_REQUESTS:
            raise TooManyRequestsError(
                "Spotify is getting too many requests. Wait a few minutes and try again."
            )
    if not response.is_success:
        raise ServiceError("Spotify had a problem. Wait a minute and try again.")


@contextmanager
def _expected_shape() -> Iterator[None]:
    """Turn a missing or misplaced part of an answer into an error that can be shown."""
    try:
        yield
    except (KeyError, TypeError) as error:
        raise _unreadable() from error


def _unreadable() -> ServiceError:
    return ServiceError("Spotify sent an answer the app can't read. Try again in a minute.")
