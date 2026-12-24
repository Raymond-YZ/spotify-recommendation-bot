"""Finds similar artists through ListenBrainz, as Spotify doesn't offer them to new apps.

ListenBrainz and its sister database MusicBrainz are open and need no key. In return, they ask
for a name and address in every request, and for no more than one request a second.
"""

import asyncio
import math
import time
from collections import Counter
from collections.abc import AsyncIterator, Iterable, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any, Protocol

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
"""Past this, telling the person to come back later is kinder than a silent wait."""
_LONGEST_QUEUE = 15
"""Different artists that may be ahead of ours. Asking about each one takes a second."""

type Matches = list[tuple[str, float]]
"""Names of similar artists, with scores from 0 to 1."""


class Answers(Protocol):
    """The part of a dict that is needed to remember answers, so that they can also be stored."""

    def get(self, artist_id: str, /) -> Matches | None: ...
    def __setitem__(self, artist_id: str, matches: Matches, /) -> None: ...


@dataclass(slots=True)
class History:
    """What one app's clients share, so that together they ask for little, and not too often."""

    known: Answers = field(default_factory=dict[str, Matches])
    """Answers by Spotify artist id. A shuffle asks for nothing twice."""
    next_turn: dict[str, float] = field(default_factory=dict)
    """When each service may be asked again, in seconds on the monotonic clock."""
    asking: asyncio.Lock = field(default_factory=asyncio.Lock)
    """Held by the one playlist that is asking. The next one may find its answers in `known`."""
    queued: Counter[str] = field(default_factory=Counter[str])
    """How many playlists wait for each artist that is being asked about, or will be."""


class ListenBrainzClient:
    def __init__(self, http: httpx.AsyncClient, history: History | None = None) -> None:
        self._http = http
        self._history = history or History()

    async def similar_to(self, artists: Sequence[Artist]) -> dict[str, Matches]:
        """Return each artist's similar artists, by name. Empty for an artist that isn't listed."""
        found: dict[str, Matches] = {}
        if unknown := self._recall(artists, found):
            async with self._place_in_queue(unknown):
                # A playlist that was ahead in the queue may have had the same artists.
                if unknown := self._recall(unknown, found):
                    await self._ask_about(unknown, found)
        return {artist.name: found[artist.id] for artist in artists}

    def _recall(self, artists: Iterable[Artist], found: dict[str, Matches]) -> list[Artist]:
        """Add the known answers to `found`, and return the artists that have none yet."""
        unknown = []
        for artist in artists:
            matches = self._history.known.get(artist.id)
            if matches is None:
                unknown.append(artist)
            else:
                found[artist.id] = matches
        return unknown

    @asynccontextmanager
    async def _place_in_queue(self, artists: Iterable[Artist]) -> AsyncIterator[None]:
        history = self._history
        if len(history.queued) > _LONGEST_QUEUE:
            raise _busy("ListenBrainz")
        ours = Counter(artist.id for artist in artists)
        history.queued += ours
        try:
            async with history.asking:
                yield
        finally:
            history.queued -= ours

    async def _ask_about(self, artists: Sequence[Artist], found: dict[str, Matches]) -> None:
        ids = await self._musicbrainz_ids(artists)
        # One request can ask about several artists, but its answer then lists an artist who is
        # near two of them under only one. Those are the artists that matter most here.
        for artist in artists:
            matches = await self._similar(ids[artist.id]) if artist.id in ids else []
            self._history.known[artist.id] = found[artist.id] = matches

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
            scores = [(match["name"], float(match["score"])) for match in answer if match["name"]]
        except (KeyError, TypeError, ValueError) as error:
            raise _unreadable("ListenBrainz") from error
        # Scores count listeners' sittings, so without this a famous artist would outweigh others.
        highest = max((score for _, score in scores), default=1)
        return [(name, score / highest) for name, score in scores if score > 0]

    async def _get(self, service: str, url: str, params: httpx.QueryParams) -> httpx.Response:
        """Send a request when it is our turn, and again while the service is busy."""
        for _ in range(_TRIES):
            await self._wait_for_turn(service)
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
            turns = self._history.next_turn
            turns[service] = max(turns[service], time.monotonic() + _pause_wanted(response))
        raise _busy(service)

    async def _wait_for_turn(self, service: str) -> None:
        """Wait, then take the turn. Nothing is taken when the wait is cancelled or too long."""
        turns = self._history.next_turn
        while (wait := turns.get(service, -math.inf) - time.monotonic()) > 0:
            if wait > _LONGEST_PAUSE:
                raise _busy(service)
            await asyncio.sleep(wait)
        turns[service] = time.monotonic() + _PAUSE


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


def _busy(service: str) -> TooManyRequestsError:
    return TooManyRequestsError(
        f"{service}, which finds similar artists, is busy. Wait a few minutes and try again."
    )


def _unreadable(service: str) -> ServiceError:
    return ServiceError(f"{service} sent an answer the app can't read. Try again in a minute.")
