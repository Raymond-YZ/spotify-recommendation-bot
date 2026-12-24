from typing import Any

import httpx
import pytest

from common_ground import listenbrainz
from common_ground.listenbrainz import ListenBrainzClient, Matches
from common_ground.models import Artist, ServiceError, TooManyRequestsError

SIGUR_ROS = Artist("spotify-1", "Sigur Rós")
MUM = Artist("spotify-2", "múm")
BUSY = httpx.Response(503, headers={"Retry-After": "1"})


def link(artist: Artist) -> dict[str, Any]:
    """What MusicBrainz knows about an artist's page on Spotify."""
    relation = {"type": "free streaming", "artist": {"id": f"mb-{artist.id}", "name": "Any"}}
    return {
        "resource": f"https://open.spotify.com/artist/{artist.id}",
        "relations": [relation],
    }


def links(*artists: Artist) -> httpx.Response:
    return httpx.Response(200, json={"url-count": 9, "urls": [link(artist) for artist in artists]})


def similar(**scores: int) -> httpx.Response:
    rows = [{"artist_mbid": "id", "name": name, "score": score} for name, score in scores.items()]
    return httpx.Response(200, json=rows)


def answering(
    *responses: httpx.Response, known: dict[str, Matches] | None = None
) -> tuple[ListenBrainzClient, list[httpx.Request]]:
    """A client that gets these responses in order, and the requests that it sends."""
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return responses[len(requests) - 1]

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return ListenBrainzClient(http, known), requests


@pytest.fixture(autouse=True)
def pauses(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """The pauses that were asked for, without the waiting."""
    asked: list[float] = []

    async def sleep(seconds: float) -> None:
        asked.append(seconds)

    monkeypatch.setattr(listenbrainz.asyncio, "sleep", sleep)
    return asked


async def test_finds_similar_artists_by_spotify_id() -> None:
    client, requests = answering(links(SIGUR_ROS), similar(Múm=200, Björk=50))

    assert await client.similar_to([SIGUR_ROS]) == {"Sigur Rós": [("Múm", 1.0), ("Björk", 0.25)]}

    ids, near = requests
    assert ids.url.copy_with(query=None) == "https://musicbrainz.org/ws/2/url"
    assert dict(ids.url.params) == {
        "resource": "https://open.spotify.com/artist/spotify-1",
        "inc": "artist-rels",
        "fmt": "json",
    }
    assert (
        near.url.copy_with(query=None) == "https://labs.api.listenbrainz.org/similar-artists/json"
    )
    assert near.url.params["artist_mbids"] == "mb-spotify-1"
    assert near.url.params["algorithm"].startswith("session_based_days_7500_")


async def test_every_request_says_who_is_asking() -> None:
    client, requests = answering(links(SIGUR_ROS), similar(Björk=1))

    await client.similar_to([SIGUR_ROS])

    assert [request.headers["User-Agent"] for request in requests] == [
        "CommonGround/2.0 ( https://github.com/Raymond-YZ/spotify-recommendation-bot )"
    ] * 2


async def test_asks_for_all_ids_at_once_and_then_one_artist_a_second(pauses: list[float]) -> None:
    client, requests = answering(links(MUM, SIGUR_ROS), similar(Björk=5), similar(Björk=9))

    found = await client.similar_to([SIGUR_ROS, MUM])

    assert found == {"Sigur Rós": [("Björk", 1.0)], "múm": [("Björk", 1.0)]}
    assert requests[0].url.params.get_list("resource") == [
        "https://open.spotify.com/artist/spotify-1",
        "https://open.spotify.com/artist/spotify-2",
    ]
    assert [request.url.params["artist_mbids"] for request in requests[1:]] == [
        "mb-spotify-1",
        "mb-spotify-2",
    ]
    assert pauses == [1]


async def test_reads_the_answer_about_a_single_link() -> None:
    client, _ = answering(httpx.Response(200, json=link(SIGUR_ROS)), similar(Björk=1))

    assert await client.similar_to([SIGUR_ROS]) == {"Sigur Rós": [("Björk", 1.0)]}


@pytest.mark.parametrize("ids", [httpx.Response(404, json={"error": "Not Found"}), links()])
async def test_an_unlisted_artist_is_near_nobody(ids: httpx.Response) -> None:
    client, requests = answering(ids)

    assert await client.similar_to([SIGUR_ROS]) == {"Sigur Rós": []}
    assert len(requests) == 1


async def test_an_artist_few_people_play_is_near_nobody() -> None:
    client, _ = answering(links(SIGUR_ROS), similar())

    assert await client.similar_to([SIGUR_ROS]) == {"Sigur Rós": []}


async def test_asks_only_for_artists_that_are_not_known_yet() -> None:
    known: dict[str, Matches] = {}
    first, _ = answering(links(SIGUR_ROS), similar(Björk=1), known=known)
    await first.similar_to([SIGUR_ROS])

    second, requests = answering(links(MUM), similar(Amiina=1), known=known)
    assert await second.similar_to([SIGUR_ROS, MUM]) == {
        "Sigur Rós": [("Björk", 1.0)],
        "múm": [("Amiina", 1.0)],
    }
    assert requests[0].url.params.get_list("resource") == [
        "https://open.spotify.com/artist/spotify-2"
    ]

    third, requests = answering(known=known)
    await third.similar_to([SIGUR_ROS, MUM])
    assert not requests


@pytest.mark.parametrize("status", [429, 503])
async def test_tries_again_while_a_service_is_busy(status: int, pauses: list[float]) -> None:
    busy = httpx.Response(status, headers={"Retry-After": "2"})
    client, _ = answering(busy, busy, links(SIGUR_ROS), httpx.Response(status), similar(Björk=1))

    assert await client.similar_to([SIGUR_ROS]) == {"Sigur Rós": [("Björk", 1.0)]}
    assert pauses == [2, 2, 1]


async def test_gives_up_after_five_tries() -> None:
    client, requests = answering(*[BUSY] * 9)

    with pytest.raises(TooManyRequestsError, match=r"^MusicBrainz, .* is busy"):
        await client.similar_to([SIGUR_ROS])
    assert len(requests) == 5


async def test_does_not_wait_for_long(pauses: list[float]) -> None:
    client, _ = answering(httpx.Response(503, headers={"Retry-After": "60"}))

    with pytest.raises(TooManyRequestsError):
        await client.similar_to([SIGUR_ROS])
    assert pauses == []


@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(500, text="<html>"),
        httpx.Response(400, text="No such algorithm"),
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json=[{"name": "Björk"}]),
        httpx.Response(200, json=[{"name": "Björk", "score": "high"}]),
        httpx.Response(200, json=None),
    ],
)
async def test_failures_become_errors_for_people(answer: httpx.Response) -> None:
    """A failure must not look like an artist without similar ones."""
    client, _ = answering(links(SIGUR_ROS), answer)

    with pytest.raises(ServiceError, match=r"^ListenBrainz"):
        await client.similar_to([SIGUR_ROS])


@pytest.mark.parametrize("body", ["[]", "null", "{}", '{"urls": [{}]}', '{"urls": 3}', "<html>"])
async def test_unreadable_ids_become_errors_for_people(body: str) -> None:
    client, _ = answering(httpx.Response(200, text=body))

    with pytest.raises(ServiceError, match=r"^MusicBrainz"):
        await client.similar_to([SIGUR_ROS])


async def test_a_failure_is_not_remembered() -> None:
    known: dict[str, Matches] = {}
    client, _ = answering(links(SIGUR_ROS), httpx.Response(500), known=known)

    with pytest.raises(ServiceError):
        await client.similar_to([SIGUR_ROS])
    assert known == {}


async def test_a_network_failure_is_a_service_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("too slow", request=request)

    client = ListenBrainzClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)))

    with pytest.raises(ServiceError, match="Couldn't reach MusicBrainz"):
        await client.similar_to([SIGUR_ROS])
