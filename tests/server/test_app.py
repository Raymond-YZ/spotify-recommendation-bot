import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx
import pytest

from common_ground import listenbrainz
from common_ground.web import app as web_app
from common_ground.web.app import MOST_REQUESTS, create_app
from server.services import BROKEN, BUSY, KEYS, NOBODY, Services, error_of

INVALID = (422, "invalid_request")
UNAVAILABLE = (503, "unavailable")


@pytest.fixture(autouse=True)
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(listenbrainz, "_PAUSE", 0.001)


@pytest.fixture
def services() -> Services:
    return Services()


@pytest.fixture
async def page(services: Services) -> AsyncIterator[httpx.AsyncClient]:
    async with visitor(services) as client:
        yield client


def visitor(services: httpx.AsyncBaseTransport, **options: Any) -> httpx.AsyncClient:
    app = create_app(services, options.get("credentials", KEYS))
    return httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="https://page")


async def ask(page: httpx.AsyncClient, *artists: str, **more: Any) -> httpx.Response:
    return await page.post("/api/playlist", json={"artists": artists, **more})


async def test_answers_in_the_agreed_shape(page: httpx.AsyncClient) -> None:
    response = await ask(page, " Etta Corvane ", "Slow Ferry Kids", "etta corvane", " ")

    assert response.status_code == 200
    answer = response.json()
    assert answer.keys() == {"artists", "tracks"}
    assert answer["artists"] == ["Etta Corvane", "Slow Ferry Kids"]
    assert len(answer["tracks"]) == 12
    typed = [track for track in answer["tracks"] if not track["near"]]
    similar = [track for track in answer["tracks"] if track["near"]]
    assert len(typed) == len(similar) == 6
    assert {track["artist"] for track in typed} == {"Etta Corvane", "Slow Ferry Kids"}
    assert any(track["near"] == ["Etta Corvane", "Slow Ferry Kids"] for track in similar)
    assert typed[0].keys() == {
        "id", "title", "artist", "url", "durationMs", "coverUrl", "near",
    }  # fmt: skip


async def test_avoids_tracks_that_were_just_shown(page: httpx.AsyncClient) -> None:
    first = (await ask(page, "Etta Corvane")).json()["tracks"]
    shown = [track["id"] for track in first]
    second = (await ask(page, "Etta Corvane", justShown=shown)).json()["tracks"]

    assert not {track["id"] for track in second} & set(shown)


async def test_an_unknown_artist_is_named(page: httpx.AsyncClient) -> None:
    response = await ask(page, "Etta Corvane", f" {NOBODY} ")

    assert error_of(response) == (404, "artist_not_found")
    assert response.json()["error"]["artist"] == NOBODY


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({"artists": []}, "at least one"),
        ({"artists": ["", "  "]}, "at least one"),
        ({"artists": list("abcdef")}, "up to 5"),
        ({"artists": ["a" * 101]}, "at most 100 characters"),
        ({"artists": "Etta"}, "can't read"),
        ({"artists": [3]}, "can't read"),
        ({}, "can't read"),
        ([], "can't read"),
        ({"artists": ["a"], "justShown": ["x"] * 101}, "can't read"),
    ],
)
async def test_explains_what_is_wrong_with_a_request(
    page: httpx.AsyncClient, services: Services, body: Any, message: str
) -> None:
    response = await page.post("/api/playlist", json=body)

    assert error_of(response) == INVALID
    assert message in response.json()["error"]["message"]
    assert not services.asked["musicbrainz.org"]


async def test_explains_a_body_that_is_not_text(page: httpx.AsyncClient) -> None:
    headers = {"Content-Type": "application/json"}

    response = await page.post("/api/playlist", content=b"\xff", headers=headers)

    assert error_of(response) == INVALID
    assert "can't read" in response.json()["error"]["message"]


@pytest.mark.parametrize("kind", ["text/plain", "application/x-www-form-urlencoded", ""])
async def test_reads_only_json(page: httpx.AsyncClient, kind: str) -> None:
    """Another site can make a visitor's browser send the other types, but not JSON."""
    headers = {"Content-Type": kind} if kind else {}
    body = b'{"artists": ["Etta"]}'

    assert error_of(await page.post("/api/playlist", content=body, headers=headers)) == INVALID


@pytest.mark.parametrize("path", ["/api/nope", "/docs"])
async def test_other_addresses_are_refused_as_json(page: httpx.AsyncClient, path: str) -> None:
    response = await page.get(path)

    assert error_of(response) == (404, "invalid_request")
    assert "nothing at this address" in response.json()["error"]["message"]


async def test_other_methods_are_refused_as_json(page: httpx.AsyncClient) -> None:
    response = await page.get("/api/playlist")

    assert error_of(response) == (405, "invalid_request")
    assert response.headers["Allow"] == "POST"
    assert "kind of request" in response.json()["error"]["message"]


async def test_other_sites_may_not_read_answers(page: httpx.AsyncClient) -> None:
    response = await page.post(
        "/api/playlist", json={"artists": ["Etta"]}, headers={"Origin": "https://elsewhere"}
    )
    assert not [name for name in response.headers if name.startswith("access-control")]


async def test_a_busy_or_broken_service(page: httpx.AsyncClient) -> None:
    busy = await ask(page, BUSY)
    assert error_of(busy) == (429, "too_many_requests")
    broken = await ask(page, BROKEN)
    assert error_of(broken) == UNAVAILABLE
    for text in (busy.text, broken.text):
        assert "Spotify" not in text, "Visitors can't act on the desktop app's explanations"


async def test_unavailable_without_keys(services: Services) -> None:
    async with visitor(services, credentials=None) as page:
        assert error_of(await ask(page, "Etta")) == UNAVAILABLE
    assert not services.asked


async def test_unavailable_when_spotify_refuses_the_keys(
    page: httpx.AsyncClient, services: Services, caplog: pytest.LogCaptureFixture
) -> None:
    services.token_answer = httpx.Response(400, json={"error": "invalid_client"})

    response = await ask(page, "Etta")

    assert error_of(response) == UNAVAILABLE
    assert "status 400" in caplog.text
    assert "the-secret" not in caplog.text + response.text


async def test_a_bug_is_logged_without_what_the_visitor_typed(
    page: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def fail(names: list[str], *_: object, **__: object) -> None:
        raise RuntimeError(f"Bad luck with {names}")

    monkeypatch.setattr(web_app, "build_playlist", fail)
    caplog.set_level(logging.DEBUG)

    assert error_of(await ask(page, "Private Taste")) == UNAVAILABLE
    assert "Unexpected RuntimeError" in caplog.text
    assert "in fail" in caplog.text
    assert "Private Taste" not in caplog.text


async def test_gives_up_before_the_page_does(monkeypatch: pytest.MonkeyPatch) -> None:
    async def stuck(_: httpx.Request) -> httpx.Response:
        await asyncio.sleep(60)
        raise AssertionError

    monkeypatch.setattr(web_app, "_BUILD_TIMEOUT_S", 0.01)
    async with visitor(httpx.MockTransport(stuck)) as page:
        assert error_of(await ask(page, "Etta")) == UNAVAILABLE


async def test_stops_when_the_visitor_leaves(caplog: pytest.LogCaptureFixture) -> None:
    """Over ASGI itself, as httpx can't leave halfway."""
    asked, left, stopped = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def stuck(_: httpx.Request) -> httpx.Response:
        asked.set()
        try:
            await asyncio.sleep(60)
        finally:
            stopped.set()
        raise AssertionError

    body = [{"type": "http.request", "body": b'{"artists": ["Etta"]}', "more_body": False}]

    async def receive() -> dict[str, Any]:
        if body:
            return body.pop()
        await left.wait()
        return {"type": "http.disconnect"}

    async def send(_: Any) -> None:
        pass

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/playlist",
        "query_string": b"",
        "headers": [(b"content-type", b"application/json")],
    }
    app = create_app(httpx.MockTransport(stuck), KEYS)
    visit = asyncio.create_task(app(scope, receive, send))  # type: ignore[arg-type]
    await asked.wait()
    assert not stopped.is_set()
    left.set()
    await asyncio.wait_for(visit, 1)

    assert stopped.is_set()
    assert not [record for record in caplog.records if record.name.startswith("common_ground")]


async def test_visitors_at_the_same_moment_share_token_and_lookups(
    page: httpx.AsyncClient, services: Services
) -> None:
    responses = await asyncio.gather(*(ask(page, "Etta", "Slow Ferry Kids") for _ in range(20)))

    assert {response.status_code for response in responses} == {200}
    assert services.tokens == 1
    assert services.asked["musicbrainz.org"] == 1
    assert services.asked["labs.api.listenbrainz.org"] == 2


async def test_an_expired_token_is_replaced(page: httpx.AsyncClient, services: Services) -> None:
    await ask(page, "Etta")
    services.tokens += 1  # Spotify no longer accepts the one that was handed out.

    assert (await ask(page, "Etta")).status_code == 200
    assert services.asked["accounts.spotify.com"] == 2


FIVE = ("One", "Two", "Three", "Four", "Five")


def without_tracks(services: Services) -> None:
    services.empty = {f"{name} Neighbour {number}" for name in FIVE for number in range(1, 40)}


async def test_stays_within_the_allowance_when_most_artists_have_no_tracks(
    page: httpx.AsyncClient, services: Services
) -> None:
    without_tracks(services)

    response = await ask(page, *FIVE)

    assert response.status_code == 200
    assert len(response.json()["tracks"]) == 12
    assert 40 < services.asked.total() <= MOST_REQUESTS


class Hesitant(httpx.AsyncBaseTransport):
    """Asks to send every request to the given hosts again, a number of times."""

    def __init__(self, services: Services, refusals: dict[str, int]) -> None:
        self.services = services
        self.refusals = refusals
        self.sent = 0
        self._refused: dict[str, int] = {}

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.sent += 1
        key = str(request.url)
        if self._refused.get(key, 0) < self.refusals.get(request.url.host, 0):
            self._refused[key] = self._refused.get(key, 0) + 1
            return httpx.Response(429, headers={"Retry-After": "0"})
        return await self.services.handle_async_request(request)


@pytest.fixture
def no_waiting(monkeypatch: pytest.MonkeyPatch) -> Callable[[], None]:
    return lambda: monkeypatch.setattr(listenbrainz, "_pause_wanted", lambda _: 0.001)


@pytest.mark.parametrize(
    ("refusals", "expected"),
    [
        ({"api.spotify.com": 1}, 200),
        ({"musicbrainz.org": 4, "labs.api.listenbrainz.org": 1}, 200),
        ({"musicbrainz.org": 4, "labs.api.listenbrainz.org": 4, "api.spotify.com": 1}, 429),
    ],
)
async def test_never_exceeds_the_allowance_when_services_hesitate(
    services: Services, refusals: dict[str, int], expected: int, no_waiting: Callable[[], None]
) -> None:
    no_waiting()
    without_tracks(services)
    transport = Hesitant(services, refusals)
    async with visitor(transport) as page:
        response = await ask(page, *FIVE)

    assert response.status_code == expected
    assert transport.sent <= MOST_REQUESTS
