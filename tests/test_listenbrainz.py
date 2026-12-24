import asyncio
from typing import Any

import httpx
import pytest

from common_ground import listenbrainz
from common_ground.listenbrainz import History, ListenBrainzClient
from common_ground.models import Artist, ServiceError, TooManyRequestsError

SIGUR_ROS = Artist("spotify-1", "Sigur Rós")
MUM = Artist("spotify-2", "múm")
BUSY = httpx.Response(503, headers={"Retry-After": "1"})
REAL_SLEEP = asyncio.sleep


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
    *responses: httpx.Response, history: History | None = None
) -> tuple[ListenBrainzClient, list[httpx.Request]]:
    """A client that gets these responses in order, and the requests that it sends."""
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return responses[len(requests) - 1]

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return ListenBrainzClient(http, history), requests


@pytest.fixture(autouse=True)
def pauses(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """The pauses that were asked for, on a clock that moves without waiting."""
    asked: list[float] = []

    async def sleep(seconds: float) -> None:
        asked.append(seconds)

    monkeypatch.setattr(listenbrainz.asyncio, "sleep", sleep)
    monkeypatch.setattr(listenbrainz.time, "monotonic", lambda: 100 + sum(asked))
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


async def test_an_unlisted_artist_does_not_hide_a_listed_one() -> None:
    client, _ = answering(links(MUM), similar(Björk=1))

    assert await client.similar_to([SIGUR_ROS, MUM]) == {"Sigur Rós": [], "múm": [("Björk", 1.0)]}


async def test_a_new_client_waits_for_its_turn_after_the_last_one(pauses: list[float]) -> None:
    history = History()
    first, _ = answering(links(SIGUR_ROS), similar(Björk=1), history=history)
    await first.similar_to([SIGUR_ROS])
    second, _ = answering(links(MUM), similar(Björk=1), history=history)
    await second.similar_to([MUM])

    assert pauses == [1], "The wait for MusicBrainz is long enough for ListenBrainz too"


async def test_what_was_found_before_a_failure_is_kept() -> None:
    history = History()
    failing = answering(
        links(SIGUR_ROS, MUM), similar(Björk=1), httpx.Response(500), history=history
    )[0]
    with pytest.raises(ServiceError):
        await failing.similar_to([SIGUR_ROS, MUM])

    client, requests = answering(links(MUM), similar(Amiina=1), history=history)
    await client.similar_to([SIGUR_ROS, MUM])
    assert len(requests) == 2


async def test_matches_without_a_name_or_score_are_left_out() -> None:
    rows = [{"name": None, "score": 9}, {"name": "Björk", "score": 2}, {"name": "X", "score": 0}]
    client, _ = answering(links(SIGUR_ROS), httpx.Response(200, json=rows))

    assert await client.similar_to([SIGUR_ROS]) == {"Sigur Rós": [("Björk", 1.0)]}


async def test_an_artist_few_people_play_is_near_nobody() -> None:
    client, _ = answering(links(SIGUR_ROS), similar())

    assert await client.similar_to([SIGUR_ROS]) == {"Sigur Rós": []}


async def test_asks_only_for_artists_that_are_not_known_yet() -> None:
    history = History()
    first, _ = answering(links(SIGUR_ROS), similar(Björk=1), history=history)
    await first.similar_to([SIGUR_ROS])

    second, requests = answering(links(MUM), similar(Amiina=1), history=history)
    assert await second.similar_to([SIGUR_ROS, MUM]) == {
        "Sigur Rós": [("Björk", 1.0)],
        "múm": [("Amiina", 1.0)],
    }
    assert requests[0].url.params.get_list("resource") == [
        "https://open.spotify.com/artist/spotify-2"
    ]

    third, requests = answering(history=history)
    await third.similar_to([SIGUR_ROS, MUM])
    assert not requests


@pytest.mark.parametrize("status", [429, 503])
async def test_tries_again_while_a_service_is_busy(status: int, pauses: list[float]) -> None:
    busy = httpx.Response(status, headers={"Retry-After": "2"})
    client, _ = answering(busy, busy, links(SIGUR_ROS), httpx.Response(status), similar(Björk=1))

    assert await client.similar_to([SIGUR_ROS]) == {"Sigur Rós": [("Björk", 1.0)]}
    assert pauses == [2, 2, 1]


async def test_waits_a_second_even_when_told_not_to_wait(pauses: list[float]) -> None:
    hasty = httpx.Response(503, headers={"Retry-After": "0"})
    client, _ = answering(hasty, links(SIGUR_ROS), similar())

    await client.similar_to([SIGUR_ROS])
    assert pauses == [1]


async def test_gives_up_after_five_tries() -> None:
    client, requests = answering(*[BUSY] * 9)

    with pytest.raises(TooManyRequestsError, match=r"^MusicBrainz, .* is busy"):
        await client.similar_to([SIGUR_ROS])
    assert len(requests) == 5


async def test_never_waits_for_long_not_even_on_the_next_try(pauses: list[float]) -> None:
    history = History()
    later = httpx.Response(503, headers={"Retry-After": "60"})
    client, requests = answering(later, links(SIGUR_ROS), similar(Björk=1), history=history)

    for _ in range(2):
        with pytest.raises(TooManyRequestsError):
            await client.similar_to([SIGUR_ROS])
    assert pauses == []
    assert len(requests) == 1, "It asked for a minute, so it gets one"

    pauses.append(60)  # The clock in these tests moves with the pauses.
    assert await client.similar_to([SIGUR_ROS]) == {"Sigur Rós": [("Björk", 1.0)]}


async def test_a_cancelled_wait_does_not_use_up_a_turn(monkeypatch: pytest.MonkeyPatch) -> None:
    async def cancelled(_: float) -> None:
        raise asyncio.CancelledError

    client, _ = answering(links(SIGUR_ROS, MUM), similar(Björk=1))
    monkeypatch.setattr(listenbrainz.asyncio, "sleep", cancelled)
    for _ in range(3):
        with pytest.raises(asyncio.CancelledError):
            await client.similar_to([SIGUR_ROS, MUM])

    assert client._history.next_turn["ListenBrainz"] == 101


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
    history = History()
    client, _ = answering(links(SIGUR_ROS), httpx.Response(500), history=history)

    with pytest.raises(ServiceError):
        await client.similar_to([SIGUR_ROS])
    assert history.known == {}


async def test_a_network_failure_is_a_service_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("too slow", request=request)

    client = ListenBrainzClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)))

    with pytest.raises(ServiceError, match="Couldn't reach MusicBrainz"):
        await client.similar_to([SIGUR_ROS])


class SlowServices:
    """Knows every artist, and answers only when it is told to go on."""

    def __init__(self) -> None:
        self.go_on = asyncio.Event()
        self.asked: list[str] = []

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        params = request.url.params
        self.asked.append(params.get("artist_mbids", "ids"))
        await self.go_on.wait()
        if request.url.host == "musicbrainz.org":
            ids = [link.rpartition("/")[2] for link in params.get_list("resource")]
            return links(*(Artist(id, id) for id in ids))
        return similar(Björk=1)

    def client(self, history: History) -> ListenBrainzClient:
        return ListenBrainzClient(httpx.AsyncClient(transport=httpx.MockTransport(self)), history)


async def let_others_run() -> None:
    for _ in range(20):
        await REAL_SLEEP(0)


async def test_playlists_at_the_same_time_ask_once_for_the_same_artist() -> None:
    history, services = History(), SlowServices()
    first = asyncio.create_task(services.client(history).similar_to([SIGUR_ROS]))
    second = asyncio.create_task(services.client(history).similar_to([MUM, SIGUR_ROS]))
    await let_others_run()
    services.go_on.set()

    assert await first == {"Sigur Rós": [("Björk", 1.0)]}
    assert await second == {"Sigur Rós": [("Björk", 1.0)], "múm": [("Björk", 1.0)]}
    assert services.asked == ["ids", "mb-spotify-1", "ids", "mb-spotify-2"]
    assert not history.queued


async def test_someone_who_leaves_makes_way_for_the_next() -> None:
    history, services = History(), SlowServices()
    leaving = asyncio.create_task(services.client(history).similar_to([SIGUR_ROS]))
    staying = asyncio.create_task(services.client(history).similar_to([SIGUR_ROS]))
    await let_others_run()
    leaving.cancel()
    services.go_on.set()

    assert await staying == {"Sigur Rós": [("Björk", 1.0)]}
    assert not history.queued


async def test_a_long_queue_turns_people_away_unless_the_answer_is_known() -> None:
    history, services = History(), SlowServices()
    history.known[MUM.id] = []
    waiting = [
        asyncio.create_task(
            services.client(history).similar_to([Artist(f"{n}{letter}", "") for letter in "abcd"])
        )
        for n in range(4)
    ]
    await let_others_run()

    with pytest.raises(TooManyRequestsError):
        await services.client(history).similar_to([SIGUR_ROS])
    assert await services.client(history).similar_to([MUM]) == {"múm": []}

    services.go_on.set()
    await asyncio.gather(*waiting)
    assert await services.client(history).similar_to([SIGUR_ROS])


async def test_a_crowd_that_wants_the_same_artist_is_no_long_queue() -> None:
    history, services = History(), SlowServices()
    crowd = [
        asyncio.create_task(services.client(history).similar_to([SIGUR_ROS])) for _ in range(50)
    ]
    await let_others_run()
    services.go_on.set()

    await asyncio.gather(*crowd)
    assert services.asked == ["ids", "mb-spotify-1"]


async def test_a_busy_answer_never_brings_the_next_turn_forward() -> None:
    history = History()

    def handler(_: httpx.Request) -> httpx.Response:
        history.next_turn["MusicBrainz"] = 160
        return BUSY

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    with pytest.raises(TooManyRequestsError):
        await ListenBrainzClient(http, history).similar_to([SIGUR_ROS])
    assert history.next_turn["MusicBrainz"] == 160
