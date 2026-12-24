"""Finds similar artists through ListenBrainz, as Spotify doesn't offer them to new apps.

ListenBrainz and its sister database MusicBrainz are open and need no key. In return, they ask
for a name and address in every request, and for no more than one request a second.
"""

import asyncio
from collections.abc import Iterable, Sequence
from typing import Any

import httpx

from common_ground.models import Artist, ServiceError, TooManyRequestsError

USER_AGENT = "CommonGround/2.0 ( https://github.com/Raymond-YZ/spotify-recommendation-bot )"

_IDS = "https://musicbrainz.org/ws/2/url"
_SIMILAR = "https://labs.api.listenbrainz.org/similar-artists/json"
_ALGORITHM = (
    "session_based_days_7500_session_300_contribution_5_threshold_10_limit_100_filter_True_skip_30"
)
"""Artists played in the same sitting, over the longest period on offer. The names are fixed."""

_SPOTIFY_ARTIST = "https://open.spotify.com/artist/"
_PAUSE = 1
"""Seconds between requests."""
_TRIES = 5
"""MusicBrainz turns requests away in busy seconds, so the next one often succeeds."""
_LONGEST_PAUSE = 5

type Matches = list[tuple[str, float]]
"""Names of similar artists, with scores from 0 to 1."""


class ListenBrainzClient:
    """`known` keeps answers by Spotify artist id, so that a shuffle asks for nothing twice."""

    def __init__(self, http: httpx.AsyncClient, known: dict[str, Matches] | None = None) -> None:
        self._http = http
        self._known = {} if known is None else known

    async def similar_to(self, artists: Sequence[Artist]) -> dict[str, Matches]:
        """Return each artist's similar artists, by name. Empty for an artist that isn't listed."""
        unknown = [artist for artist in artists if artist.id not in self._known]
        ids = await self._musicbrainz_ids(unknown) if unknown else {}
        # One request can ask about several artists, but its answer then lists an artist who is
        # near two of them under only one. Those are the artists that matter most here.
        for position, artist in enumerate(unknown):
            if artist.id not in ids:
                self._known[artist.id] = []
                continue
            if position:
                await asyncio.sleep(_PAUSE)
            self._known[artist.id] = await self._similar(ids[artist.id])
        return {artist.name: self._known[artist.id] for artist in artists}

    async def _musicbrainz_ids(self, artists: Iterable[Artist]) -> dict[str, str]:
        """Map Spotify artist ids to MusicBrainz ones. Unlike names, ids can't be mixed up."""
        links = [_SPOTIFY_ARTIST + artist.id for artist in artists]
        params = httpx.QueryParams({"resource": links, "inc": "artist-rels", "fmt": "json"})
        response = await self._get("MusicBrainz", _IDS, params)
        if response.status_code == httpx.codes.NOT_FOUND:
            return {}
        answer = _read("MusicBrainz", response)
        try:
            # The answer about a single link comes without the list.
            return {
                link["resource"].removeprefix(_SPOTIFY_ARTIST): relation["artist"]["id"]
                for link in answer.get("urls", [answer])
                for relation in link["relations"]
                if "artist" in relation
            }
        except (AttributeError, KeyError, TypeError) as error:
            raise _unreadable("MusicBrainz") from error

    async def _similar(self, musicbrainz_id: str) -> Matches:
        params = httpx.QueryParams({"artist_mbids": musicbrainz_id, "algorithm": _ALGORITHM})
        answer = _read("ListenBrainz", await self._get("ListenBrainz", _SIMILAR, params))
        try:
            scores = [(match["name"], float(match["score"])) for match in answer]
        except (KeyError, TypeError, ValueError) as error:
            raise _unreadable("ListenBrainz") from error
        # Scores count listeners' sittings, so without this a famous artist would outweigh others.
        highest = max((score for _, score in scores), default=1)
        return [(name, score / highest) for name, score in scores if score > 0]

    async def _get(self, service: str, url: str, params: httpx.QueryParams) -> httpx.Response:
        """Send a request, and again after a pause while the service is busy."""
        for tries_left in reversed(range(_TRIES)):
            try:
                response = await self._http.get(
                    url, params=params, headers={"User-Agent": USER_AGENT}
                )
            except httpx.HTTPError as error:
                raise ServiceError(
                    f"Couldn't reach {service}. Check your internet connection and try again."
                ) from error
            if response.status_code not in (
                httpx.codes.TOO_MANY_REQUESTS,
                httpx.codes.SERVICE_UNAVAILABLE,
            ):
                return response
            pause = _pause_wanted(response)
            if not tries_left or pause > _LONGEST_PAUSE:
                break
            await asyncio.sleep(pause)
        raise TooManyRequestsError(
            f"{service}, which finds similar artists, is busy. Wait a minute and try again."
        )


def _pause_wanted(response: httpx.Response) -> int:
    retry_after = response.headers.get("Retry-After", "")
    return max(_PAUSE, int(retry_after)) if retry_after.isdecimal() else _PAUSE


def _read(service: str, response: httpx.Response) -> Any:
    if not response.is_success:
        raise ServiceError(
            f"{service}, which finds similar artists, had a problem. Wait a minute and try again."
        )
    try:
        return response.json()
    except ValueError as error:
        raise _unreadable(service) from error


def _unreadable(service: str) -> ServiceError:
    return ServiceError(f"{service} sent an answer the app can't read. Try again in a minute.")
