import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from common_ground.models import (
    Artist,
    ArtistNotFoundError,
    CommonGroundError,
    NotAllowedError,
    ServiceError,
    SignInNeededError,
    TooManyRequestsError,
)
from common_ground.spotify import SpotifyClient

Handler = Callable[[httpx.Request], httpx.Response]


async def get_token() -> str:
    return "a-token"


def client(handler: Handler) -> SpotifyClient:
    return SpotifyClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), get_token)


def answering(*responses: httpx.Response) -> tuple[SpotifyClient, list[httpx.Request]]:
    """A client that gets these responses in order, and the requests that it sends."""
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return responses[len(requests) - 1]

    return client(handler), requests


def artist_item(artist_id: str, name: str) -> dict[str, Any]:
    return {
        "id": artist_id,
        "name": name,
        "type": "artist",
        "uri": f"spotify:artist:{artist_id}",
        "external_urls": {"spotify": f"https://open.spotify.com/artist/{artist_id}"},
        "images": [],
    }


def track_item(track_id: str, title: str, *artists: tuple[str, str]) -> dict[str, Any]:
    return {
        "id": track_id,
        "name": title,
        "type": "track",
        "uri": f"spotify:track:{track_id}",
        "duration_ms": 215_000,
        "explicit": False,
        "external_urls": {"spotify": f"https://open.spotify.com/track/{track_id}"},
        "artists": [artist_item(*artist) for artist in artists],
        "album": {
            "name": "Album",
            "images": [
                {"url": "https://i.scdn.co/image/large", "width": 640, "height": 640},
                {"url": "https://i.scdn.co/image/medium", "width": 300, "height": 300},
                {"url": "https://i.scdn.co/image/small", "width": 64, "height": 64},
            ],
        },
    }


def found(kind: str, *items: dict[str, Any]) -> httpx.Response:
    return httpx.Response(200, json={kind: {"items": list(items), "total": len(items)}})


async def test_find_artist_searches_with_the_sign_in() -> None:
    spotify, requests = answering(found("artists", artist_item("1", "Sigur Rós")))

    assert await spotify.find_artist("Sigur Rós") == Artist("1", "Sigur Rós")
    [request] = requests
    assert request.url.copy_with(query=None) == "https://api.spotify.com/v1/search"
    assert dict(request.url.params) == {
        "type": "artist",
        "q": "Sigur Rós",
        "limit": "10",
        "offset": "0",
    }
    assert request.headers["Authorization"] == "Bearer a-token"


async def test_find_artist_prefers_the_exact_name() -> None:
    spotify, _ = answering(
        found("artists", artist_item("1", "Beyoncé Tribute"), artist_item("2", "Beyoncé"))
    )

    assert (await spotify.find_artist("beyonce")).id == "2"


async def test_find_artist_falls_back_to_the_first_result() -> None:
    spotify, _ = answering(
        found("artists", artist_item("1", "Radiohead"), artist_item("2", "Radio Dept."))
    )

    assert (await spotify.find_artist("radiohed")).id == "1"


async def test_find_artist_says_which_artist_is_missing() -> None:
    spotify, _ = answering(found("artists"))

    with pytest.raises(ArtistNotFoundError) as caught:
        await spotify.find_artist("Nobody")
    assert caught.value.name == "Nobody"


async def test_tracks_by_reads_the_whole_track() -> None:
    spotify, requests = answering(
        found("tracks", track_item("t1", "Hoppípolla", ("1", "Sigur Rós")))
    )

    [track] = await spotify.tracks_by("Sigur Rós")

    assert (track.id, track.title, track.artist) == ("t1", "Hoppípolla", "Sigur Rós")
    assert track.url == "https://open.spotify.com/track/t1"
    assert track.duration_ms == 215_000
    assert track.cover_url == "https://i.scdn.co/image/medium"
    assert dict(requests[0].url.params) == {
        "type": "track",
        "q": 'artist:"Sigur Rós"',
        "limit": "10",
        "offset": "0",
    }


async def test_tracks_by_accepts_a_track_without_a_cover() -> None:
    item = track_item("t1", "Song", ("1", "A"))
    item["album"]["images"] = []
    spotify, _ = answering(found("tracks", item))

    [track] = await spotify.tracks_by("A")

    assert track.cover_url is None


async def test_tracks_by_keeps_quotes_out_of_the_query() -> None:
    spotify, requests = answering(
        found("tracks", track_item("t1", "Eat It", ("1", '"Weird Al" Yankovic')))
    )

    assert len(await spotify.tracks_by('"Weird Al" Yankovic')) == 1
    assert requests[0].url.params["q"] == 'artist:"Weird Al Yankovic"'


async def test_tracks_by_searches_with_plain_punctuation() -> None:
    name = "Guns N\N{RIGHT SINGLE QUOTATION MARK} Roses"
    spotify, requests = answering(
        found("tracks", track_item("t1", "Patience", ("1", "Guns N' Roses")))
    )

    assert len(await spotify.tracks_by(name)) == 1
    assert requests[0].url.params["q"] == 'artist:"Guns N\' Roses"'


async def test_tracks_by_names_the_wanted_artist_when_featured() -> None:
    spotify, _ = answering(
        found("tracks", track_item("t1", "Telephone", ("1", "Lady Gaga"), ("2", "Beyoncé")))
    )

    [track] = await spotify.tracks_by("Beyoncé", "2")

    assert track.artist == "Beyoncé"


async def test_tracks_by_reads_further_pages_until_one_is_not_full() -> None:
    full, last = (
        [track_item(f"{page}{n}", "Song", ("1", "Low")) for n in range(size)]
        for page, size in (("a", 10), ("b", 3))
    )
    spotify, requests = answering(found("tracks", *full), found("tracks", *last))

    assert len(await spotify.tracks_by("Low", "1", pages=5)) == 13
    assert [request.url.params["offset"] for request in requests] == ["0", "10"]


async def test_tracks_by_id_drops_namesakes() -> None:
    spotify, _ = answering(
        found(
            "tracks",
            track_item("t1", "Lithium", ("1", "Nirvana")),
            track_item("t2", "Rainbow Chaser", ("2", "Nirvana")),
        )
    )

    assert [track.id for track in await spotify.tracks_by("Nirvana", "2")] == ["t2"]


async def test_tracks_by_name_drops_similar_names() -> None:
    spotify, _ = answering(
        found(
            "tracks",
            track_item("t1", "Hit", ("1", "The Beyonce Band")),
            track_item("t2", "Halo", ("2", "Beyoncé")),
        )
    )

    [track] = await spotify.tracks_by("BEYONCE")

    assert (track.id, track.artist) == ("t2", "Beyoncé")


async def test_save_playlist_creates_a_private_playlist_and_fills_it() -> None:
    link = "https://open.spotify.com/playlist/p1"
    spotify, requests = answering(
        httpx.Response(201, json={"id": "p1", "external_urls": {"spotify": link}}),
        httpx.Response(201, json={"snapshot_id": "s1"}),
    )

    assert await spotify.save_playlist("Mix", "About it", ["spotify:track:t1"]) == link
    create, fill = requests
    assert (create.method, create.url.path) == ("POST", "/v1/me/playlists")
    assert json.loads(create.content) == {
        "name": "Mix",
        "description": "About it",
        "public": False,
    }
    assert (fill.method, fill.url.path) == ("POST", "/v1/playlists/p1/items")
    assert json.loads(fill.content) == {"uris": ["spotify:track:t1"]}


@pytest.mark.parametrize("status", [401, 403, 500])
async def test_save_playlist_warns_of_an_empty_playlist(status: int) -> None:
    link = "https://open.spotify.com/playlist/p1"
    spotify, _ = answering(
        httpx.Response(201, json={"id": "p1", "external_urls": {"spotify": link}}),
        httpx.Response(status),
    )

    with pytest.raises(ServiceError, match='empty playlist called "Mix"'):
        await spotify.save_playlist("Mix", "About it", ["spotify:track:t1"])


async def test_a_refused_account_learns_both_likely_causes() -> None:
    spotify, _ = answering(httpx.Response(403))

    with pytest.raises(NotAllowedError, match=r"user list.*Premium"):
        await spotify.find_artist("A")


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (400, ServiceError),
        (401, SignInNeededError),
        (403, NotAllowedError),
        (404, ServiceError),
        (429, TooManyRequestsError),
        (500, ServiceError),
        (503, ServiceError),
    ],
)
async def test_refusals_become_errors_for_people(
    status: int, error: type[CommonGroundError]
) -> None:
    spotify, requests = answering(httpx.Response(status, json={"error": {"status": status}}))

    with pytest.raises(error):
        await spotify.find_artist("A")
    assert len(requests) == 1


@pytest.mark.parametrize("failure", [httpx.ConnectError, httpx.ReadTimeout])
async def test_network_failures_are_service_errors(failure: type[httpx.RequestError]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise failure("no route", request=request)

    with pytest.raises(ServiceError):
        await client(handler).find_artist("A")


@pytest.mark.parametrize(
    "body", ["<html>", "[]", "null", "{}", '{"artists": null}', '{"artists": {"items": [{}]}}']
)
async def test_unreadable_answers_are_service_errors(body: str) -> None:
    spotify, _ = answering(httpx.Response(200, text=body))

    with pytest.raises(ServiceError):
        await spotify.find_artist("A")


@pytest.fixture
def pauses(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """The pauses that the client asks for, which then take no time."""
    asked: list[float] = []

    async def sleep(seconds: float) -> None:
        asked.append(seconds)

    monkeypatch.setattr("common_ground.spotify.asyncio.sleep", sleep)
    return asked


async def test_waits_and_tries_again_when_asked_to_slow_down(pauses: list[float]) -> None:
    spotify, _ = answering(
        httpx.Response(429, headers={"Retry-After": "5"}), found("artists", artist_item("1", "A"))
    )

    assert (await spotify.find_artist("A")).id == "1"
    assert pauses == [5]


async def test_gives_up_when_the_second_try_is_refused_too(pauses: list[float]) -> None:
    slow_down = httpx.Response(429, headers={"Retry-After": "1"})
    spotify, requests = answering(slow_down, slow_down)

    with pytest.raises(TooManyRequestsError):
        await spotify.find_artist("A")
    assert len(requests) == 2


@pytest.mark.parametrize("retry_after", ["6", "86400", "Wed, 21 Oct 2026 07:28:00 GMT", "-1"])
async def test_does_not_wait_for_long(retry_after: str, pauses: list[float]) -> None:
    spotify, requests = answering(httpx.Response(429, headers={"Retry-After": retry_after}))

    with pytest.raises(TooManyRequestsError):
        await spotify.find_artist("A")
    assert (len(requests), pauses) == (1, [])
