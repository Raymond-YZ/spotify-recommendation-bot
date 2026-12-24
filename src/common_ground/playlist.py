"""Builds a playlist: finds the typed artists, the artists near them, and tracks by both."""

import asyncio
import math
import random
from collections.abc import Awaitable, Callable, Collection, Iterable, Sequence

from common_ground.engine import (
    SimilarArtist,
    choose_picks,
    normalise,
    rank_similar,
    select_neighbours,
)
from common_ground.listenbrainz import ListenBrainzClient
from common_ground.models import Artist, CommonGroundError, Pick, Playlist
from common_ground.spotify import SpotifyClient

MAX_ARTISTS = 5
_SIMILAR_ARTISTS = 10
"""Enough to fill their half of the playlist, with spares so that shuffling changes it."""
_MOST_TRIED = 30
"""Some similar artists have no tracks, so others are tried in their place."""
_AT_ONCE = 4
"""Quick, without setting off Spotify's rate limit."""
_NAME_LIMIT = 100
_DESCRIPTION_LIMIT = 300


async def build_playlist(
    names: Sequence[str],
    spotify: SpotifyClient,
    listenbrainz: ListenBrainzClient,
    *,
    rng: random.Random,
    just_shown: Collection[str] = (),
    requests_left: Callable[[], float] = lambda: math.inf,
) -> Playlist:
    """Build a playlist from the typed artist names.

    `just_shown` holds the ids of tracks to avoid while their group has others. `requests_left`
    says how many requests may still be sent, for a server that may only send so many.
    """
    found = await _run_all(spotify.find_artist, _clean(names))
    artists = tuple({artist.id: artist for artist in found}.values())

    ranked = rank_similar(await listenbrainz.similar_to(artists))

    # One artist has to fill half the playlist alone, and again with other tracks on a shuffle.
    pages = 2 if len(artists) == 1 else 1

    async def picks_by(artist: Artist) -> list[Pick]:
        tracks = await spotify.tracks_by(artist.name, artist.id, pages=pages)
        return [Pick(track, ()) for track in tracks]

    async def picks_near(artist: SimilarArtist) -> list[Pick]:
        return [Pick(track, artist.near) for track in await spotify.tracks_by(artist.name)]

    async def similar_picks() -> list[list[Pick]]:
        """Some artists have no tracks under the name we know, so the next ones take their place."""
        waiting = select_neighbours(ranked, _MOST_TRIED)
        found: list[list[Pick]] = []
        while waiting and len(found) < _SIMILAR_ARTISTS:
            # Spotify can ask to send a request again, so each artist may need two.
            count = int(min(_SIMILAR_ARTISTS - len(found), requests_left() / 2))
            if count < 1:
                break
            found += filter(None, await _run_all(picks_near, waiting[:count]))
            waiting = waiting[count:]
        return found

    typed = await _run_all(picks_by, artists)
    similar = await similar_picks()
    picks = choose_picks(_flatten(typed), _flatten(similar), rng=rng, just_shown=just_shown)
    if not picks:
        raise CommonGroundError("Spotify has no tracks for these artists. Try other artists.")
    return Playlist(artists, picks)


def playlist_name(artists: Sequence[Artist]) -> str:
    return _with_names("Common Ground: ", artists, "", _NAME_LIMIT)


def playlist_description(artists: Sequence[Artist]) -> str:
    return _with_names("Music on and around ", artists, ".", _DESCRIPTION_LIMIT)


def _clean(names: Iterable[str]) -> list[str]:
    """Drop blanks and repeats, and check that a sensible number of names is left."""
    distinct: dict[str, str] = {}
    for name in names:
        if key := normalise(name):
            distinct.setdefault(key, name.strip())
    if not distinct:
        raise CommonGroundError("Type at least one artist.")
    if len(distinct) > MAX_ARTISTS:
        raise CommonGroundError(f"Type up to {MAX_ARTISTS} artists.")
    return list(distinct.values())


async def _run_all[T, R](function: Callable[[T], Awaitable[R]], items: Iterable[T]) -> list[R]:
    """Call the function for every item, a few at a time. The first failure stops the rest."""
    free = asyncio.Semaphore(_AT_ONCE)

    async def run(item: T) -> R:
        async with free:
            return await function(item)

    tasks = [asyncio.create_task(run(item)) for item in items]
    try:
        return await asyncio.gather(*tasks)
    finally:
        for task in tasks:
            task.cancel()


def _flatten(lists: Iterable[list[Pick]]) -> list[Pick]:
    return [pick for picks in lists for pick in picks]


def _with_names(before: str, artists: Sequence[Artist], after: str, limit: int) -> str:
    """Put the artists' names in a text, leaving out the last ones when it gets too long."""
    names = [artist.name for artist in artists]
    text = f"{before}{_join(names)}{after}"
    for shown in range(len(names) - 1, 0, -1):
        if len(text) <= limit:
            break
        text = f"{before}{_join([*names[:shown], f'{len(names) - shown} more'])}{after}"
    return text if len(text) <= limit else f"{text[: limit - 1]}…"


def _join(names: Sequence[str]) -> str:
    *others, last = names
    return f"{', '.join(others)} and {last}" if others else last
