import asyncio
import random
from collections import Counter

import httpx
import pytest

from common_ground import listenbrainz
from common_ground.listenbrainz import ListenBrainzClient
from common_ground.models import (
    Artist,
    ArtistNotFoundError,
    CommonGroundError,
    Playlist,
    ServiceError,
)
from common_ground.playlist import build_playlist, playlist_description, playlist_name
from common_ground.spotify import SpotifyClient


class FakeMusic:
    """Answers for Spotify and ListenBrainz from a small catalogue, and records what was asked."""

    def __init__(
        self,
        similar: dict[str, list[str]],
        without_tracks: tuple[str, ...] = (),
        spellings: dict[str, str] | None = None,
        similar_status: int = 200,
    ) -> None:
        self.similar = similar
        self.without_tracks = without_tracks
        self.spellings = spellings or {}
        self.similar_status = similar_status
        self.artist_searches: list[str] = []
        self.track_searches: list[str] = []
        self.running = 0
        self.most_running = 0

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        self.running += 1
        self.most_running = max(self.most_running, self.running)
        await asyncio.sleep(0)
        self.running -= 1
        params = request.url.params
        if request.url.host == "musicbrainz.org":
            return self._links(params.get_list("resource"))
        if request.url.host == "labs.api.listenbrainz.org":
            return self._similar(params["artist_mbids"])
        if params["type"] == "artist":
            return self._artists(params["q"])
        name = params["q"].removeprefix('artist:"').removesuffix('"')
        return self._tracks(name, int(params["offset"]))

    def _similar(self, name: str) -> httpx.Response:
        matches = [{"name": near, "score": 50} for near in self.similar.get(name, [])]
        return httpx.Response(self.similar_status, json=matches)

    def _links(self, resources: list[str]) -> httpx.Response:
        """Use each artist's name as the MusicBrainz id."""
        urls = [
            {"resource": link, "relations": [{"artist": {"id": link.partition("/artist/id-")[2]}}]}
            for link in resources
        ]
        return httpx.Response(200, json={"urls": urls})

    def _artists(self, query: str) -> httpx.Response:
        self.artist_searches.append(query)
        name = self.spellings.get(query, query)
        items = [{"id": f"id-{name}", "name": name}] if name in self.similar else []
        return httpx.Response(200, json={"artists": {"items": items}})

    def _tracks(self, name: str, offset: int) -> httpx.Response:
        self.track_searches.append(name)
        songs = 0 if name in self.without_tracks else 10
        items = [
            {
                "id": f"{name}-{n}",
                "name": f"Song {n}",
                "duration_ms": 200_000,
                "external_urls": {"spotify": f"https://open.spotify.com/track/{name}-{n}"},
                "artists": [{"id": f"id-{name}", "name": name}],
                "album": {"images": []},
            }
            for n in range(offset, offset + songs)
        ]
        return httpx.Response(200, json={"tracks": {"items": items}})


@pytest.fixture(autouse=True)
def no_pauses(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(listenbrainz, "_PAUSE", 0)


async def build(music: FakeMusic, *names: str, just_shown: tuple[str, ...] = ()) -> Playlist:
    async def get_token() -> str:
        return "a-token"

    async with httpx.AsyncClient(transport=httpx.MockTransport(music)) as http:
        return await build_playlist(
            names,
            SpotifyClient(http, get_token),
            ListenBrainzClient(http),
            rng=random.Random(1),
            just_shown=just_shown,
        )


def neighbours(prefix: str, count: int) -> list[str]:
    return [f"{prefix}{n:02}" for n in range(count)]


async def test_mixes_typed_and_similar_artists() -> None:
    music = FakeMusic({"A": ["Both", "Near A"], "B": ["Both", "Near B"], "C": []})

    playlist = await build(music, "A", "B", "C")

    assert playlist.artists == (Artist("id-A", "A"), Artist("id-B", "B"), Artist("id-C", "C"))
    assert len(playlist.picks) == 12
    assert {pick.track.artist: pick.near for pick in playlist.picks} == {
        "A": (),
        "B": (),
        "C": (),
        "Both": ("A", "B"),
        "Near A": ("A",),
        "Near B": ("B",),
    }


async def test_names_are_trimmed_and_repeats_dropped_before_searching() -> None:
    music = FakeMusic({"A": ["X"]})

    playlist = await build(music, "  A ", "", "   ", "a")

    assert [artist.name for artist in playlist.artists] == ["A"]
    assert music.artist_searches == ["A"]


async def test_two_spellings_of_one_artist_count_once() -> None:
    music = FakeMusic({"JAY-Z": ["Nas"]}, spellings={"Jay Z": "JAY-Z", "Jigga": "JAY-Z"})

    playlist = await build(music, "Jay Z", "Jigga")

    assert playlist.artists == (Artist("id-JAY-Z", "JAY-Z"),)


@pytest.mark.parametrize("names", [(), ("", "  "), tuple("ABCDEF")])
async def test_rejects_no_artists_and_too_many_without_searching(names: tuple[str, ...]) -> None:
    music = FakeMusic({name: [] for name in "ABCDEF"})

    with pytest.raises(CommonGroundError):
        await build(music, *names)
    assert music.artist_searches == []


async def test_five_artists_with_a_repeat_are_not_too_many() -> None:
    music = FakeMusic({name: [] for name in "ABCDE"})

    assert len((await build(music, *"ABCDE", "a")).artists) == 5


async def test_five_artists_that_share_nobody_still_mix() -> None:
    music = FakeMusic({name: neighbours(f"Near {name} ", 20) for name in "ABCDE"})

    playlist = await build(music, *"ABCDE")

    assert {f"Near {name} 00" for name in "ABCDE"} <= set(music.track_searches)

    assert sum(not pick.near for pick in playlist.picks) == 6
    assert len(playlist.picks) == 12


async def test_one_artist_is_enough() -> None:
    playlist = await build(FakeMusic({"A": neighbours("Near ", 20)}), "A")

    counts = Counter(pick.track.artist for pick in playlist.picks)
    assert len(playlist.picks) == 12
    assert counts["A"] == 6


async def test_one_artist_still_fills_half_with_other_tracks_after_a_shuffle() -> None:
    music = FakeMusic({"A": neighbours("Near ", 20)})
    first = await build(music, "A")
    shown = tuple(pick.track.id for pick in first.picks)

    second = await build(music, "A", just_shown=shown)

    assert sum(pick.track.artist == "A" for pick in second.picks) == 6
    assert not {pick.track.id for pick in second.picks} & set(shown)


async def test_looks_up_tracks_for_the_nearest_artists_only() -> None:
    music = FakeMusic({"A": [*neighbours("Near ", 50), "Shared"], "B": ["Shared"]})

    await build(music, "A", "B")

    assert sorted(music.track_searches) == ["A", "B", *neighbours("Near ", 9), "Shared"]


async def test_similar_artists_without_tracks_leave_room_for_typed_ones() -> None:
    music = FakeMusic({"A": ["X", "Y"], "B": []}, without_tracks=("X", "Y"))

    playlist = await build(music, "A", "B")

    assert Counter(pick.track.artist for pick in playlist.picks) == {"A": 6, "B": 6}


async def test_the_next_similar_artists_replace_those_without_tracks() -> None:
    near = neighbours("Near ", 25)
    music = FakeMusic({"A": near}, without_tracks=tuple(near[:12]))

    playlist = await build(music, "A")

    assert sum(bool(pick.near) for pick in playlist.picks) == 6
    assert sorted(set(music.track_searches) - {"A"}) == near[:22]


async def test_says_so_when_there_are_no_tracks_at_all() -> None:
    with pytest.raises(CommonGroundError):
        await build(FakeMusic({"A": ["X"]}, without_tracks=("A", "X")), "A")


async def test_just_shown_tracks_are_avoided() -> None:
    music = FakeMusic({"A": neighbours("X", 6), "B": []})
    first = await build(music, "A", "B")
    shown = tuple(pick.track.id for pick in first.picks)

    second = await build(music, "A", "B", just_shown=shown)

    assert not {pick.track.id for pick in second.picks} & set(shown)


async def test_runs_at_most_four_requests_at_once() -> None:
    music = FakeMusic({name: neighbours(f"Near {name} ", 5) for name in "ABCDE"})

    await build(music, *"ABCDE")

    assert music.most_running == 4


async def test_a_missing_artist_is_reported_by_name() -> None:
    with pytest.raises(ArtistNotFoundError) as caught:
        await build(FakeMusic({"A": []}), "A", "Nobody")
    assert caught.value.name == "Nobody"


async def test_listenbrainz_failures_are_not_hidden() -> None:
    with pytest.raises(ServiceError):
        await build(FakeMusic({"A": []}, similar_status=500), "A")


async def test_a_failure_stops_the_other_requests() -> None:
    answered: list[str] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        name = request.url.params["q"]
        if name != "Nobody":
            await asyncio.sleep(0.01)
        answered.append(name)
        return httpx.Response(200, json={"artists": {"items": []}})

    async def get_token() -> str:
        return "a-token"

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        spotify, similar = SpotifyClient(http, get_token), ListenBrainzClient(http)
        with pytest.raises(ArtistNotFoundError):
            await build_playlist(["A", "B", "Nobody"], spotify, similar, rng=random.Random(1))
        await asyncio.sleep(0.05)

    assert answered == ["Nobody"]


def artists(*names: str) -> list[Artist]:
    return [Artist(name, name) for name in names]


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (("A",), "Common Ground: A"),
        (("A", "B"), "Common Ground: A and B"),
        (("A", "B", "C"), "Common Ground: A, B and C"),
    ],
)
def test_playlist_name_lists_the_artists(names: tuple[str, ...], expected: str) -> None:
    assert playlist_name(artists(*names)) == expected


def test_a_long_playlist_name_counts_the_artists_that_do_not_fit() -> None:
    long_names = [letter * 30 for letter in "ABCDE"]

    assert playlist_name(artists(*long_names)) == (
        f"Common Ground: {'A' * 30}, {'B' * 30} and 3 more"
    )


def test_a_very_long_artist_name_is_cut() -> None:
    name = playlist_name(artists("A" * 200, "B"))

    assert len(name) == 100
    assert name.endswith("A…")


def test_playlist_description_names_the_artists_within_the_limit() -> None:
    assert "A, B and C" in playlist_description(artists("A", "B", "C"))
    assert len(playlist_description(artists(*(letter * 200 for letter in "ABCDE")))) <= 300
