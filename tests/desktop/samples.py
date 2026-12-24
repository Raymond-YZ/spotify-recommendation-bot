"""Invented music, and a stand-in for Spotify and ListenBrainz."""

import asyncio
from collections.abc import Collection, Sequence

from common_ground.models import Artist, Pick, Playlist, Track

ARTISTS = ("Etta Corvane", "Paper Weathervane", "Slow Ferry Kids")
SONGS = (
    ("Pockets full of chalk", "Slow Ferry Kids", ()),
    ("Bright side of the bus", "Eastbound Heron", ARTISTS),
    ("Ask the swimmer", "Etta Corvane", ()),
    ("Loose change choir", "Hollis Underfern", (ARTISTS[0], ARTISTS[2])),
    ("Call me from the platform", "Paper Weathervane", ()),
    ("Snow day rules", "Pale Kiosk", ARTISTS[:2]),
    ("Low tide arithmetic", "Slow Ferry Kids", ()),
    (
        "The long way to Marsh Street (live from the old harbour ballroom, second night)",
        "Nadia Threlwick",
        ARTISTS,
    ),
    ("Tell the lighthouse", "Etta Corvane", ()),
    ("Lost property", "Bramble Transit", ARTISTS[1:]),
    ("Quarter past August", "Paper Weathervane", ()),
    ("Winter coat in June", "Copper Almanac", (ARTISTS[0],)),
)


def playlist(prefix: str = "a") -> Playlist:
    return Playlist(
        artists=tuple(Artist(name.lower(), name) for name in ARTISTS),
        picks=tuple(
            Pick(
                Track(
                    id=f"{prefix}{number}",
                    title=title,
                    artist=artist,
                    url=f"https://open.spotify.com/track/{prefix}{number}",
                    duration_ms=132_000 + number * 17_400,
                ),
                near=near,
            )
            for number, (title, artist, near) in enumerate(SONGS)
        ),
    )


class FakeConnection:
    """Gives a new list each time, records what it was asked, and fails or waits on request."""

    SAVED_URL = "https://open.spotify.com/playlist/saved"

    def __init__(self) -> None:
        self.built: list[tuple[tuple[str, ...], tuple[str, ...]]] = []
        self.saved: list[Playlist] = []
        self.error: Exception | None = None
        self.stuck = False

    async def build(self, names: Sequence[str], just_shown: Collection[str]) -> Playlist:
        self.built.append((tuple(names), tuple(just_shown)))
        await self._answer()
        return playlist(prefix="abcdefgh"[len(self.built) - 1])

    async def save(self, playlist: Playlist) -> str:
        self.saved.append(playlist)
        await self._answer()
        return self.SAVED_URL

    async def _answer(self) -> None:
        if self.stuck:
            await asyncio.sleep(60)
        if self.error:
            raise self.error
