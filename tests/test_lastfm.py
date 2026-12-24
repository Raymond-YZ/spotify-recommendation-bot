import logging
import traceback
from typing import Any

import httpx
import pytest

from common_ground.lastfm import LastFmClient
from common_ground.models import (
    CommonGroundError,
    NotAllowedError,
    ServiceError,
    TooManyRequestsError,
)

KEY = "not-a-real-key"


def answering(response: httpx.Response) -> tuple[LastFmClient, list[httpx.Request]]:
    """A client that gets this response, and the requests that it sends."""
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return response

    return LastFmClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), KEY), requests


def match(name: str, score: str) -> dict[str, Any]:
    return {
        "name": name,
        "match": score,
        "url": f"https://www.last.fm/music/{name}",
        "streamable": "0",
        "image": [],
    }


def similar(artists: object) -> httpx.Response:
    return httpx.Response(
        200, json={"similarartists": {"artist": artists, "@attr": {"artist": "A"}}}
    )


async def test_reads_names_and_scores() -> None:
    lastfm, requests = answering(similar([match("Múm", "1"), match("Björk", "0.532")]))

    assert await lastfm.similar_to("Sigur Rós") == [("Múm", 1.0), ("Björk", 0.532)]
    [request] = requests
    assert request.url.copy_with(query=None) == "https://ws.audioscrobbler.com/2.0/"
    assert dict(request.url.params) == {
        "method": "artist.getSimilar",
        "artist": "Sigur Rós",
        "autocorrect": "1",
        "limit": "100",
        "format": "json",
        "api_key": KEY,
    }


async def test_reads_a_single_result_sent_without_a_list() -> None:
    lastfm, _ = answering(similar(match("Múm", "0.5")))

    assert await lastfm.similar_to("A") == [("Múm", 0.5)]


async def test_reads_an_empty_result() -> None:
    lastfm, _ = answering(similar([]))

    assert await lastfm.similar_to("A") == []


@pytest.mark.parametrize("status", [200, 404])
async def test_an_unknown_artist_is_near_nobody(status: int) -> None:
    lastfm, _ = answering(
        httpx.Response(status, json={"error": 6, "message": "The artist could not be found"})
    )

    assert await lastfm.similar_to("Nobody") == []


@pytest.mark.parametrize(
    ("status", "code", "error"),
    [
        (200, 10, NotAllowedError),
        (403, 10, NotAllowedError),
        (403, 26, NotAllowedError),
        (200, 29, TooManyRequestsError),
        (429, 29, TooManyRequestsError),
        (200, 8, ServiceError),
        (503, 11, ServiceError),
    ],
)
async def test_error_codes_become_errors_for_people(
    status: int, code: int, error: type[CommonGroundError]
) -> None:
    lastfm, _ = answering(httpx.Response(status, json={"error": code, "message": "Details"}))

    with pytest.raises(error):
        await lastfm.similar_to("A")


@pytest.mark.parametrize(
    ("status", "body", "error"),
    [
        (429, "<html>", TooManyRequestsError),
        (502, "<html>", ServiceError),
        (500, "{}", ServiceError),
        (200, "<html>", ServiceError),
        (200, "[]", ServiceError),
        (200, "{}", ServiceError),
        (200, '{"similarartists": {"artist": [{"name": "A", "match": "high"}]}}', ServiceError),
    ],
)
async def test_unreadable_answers_become_errors_for_people(
    status: int, body: str, error: type[CommonGroundError]
) -> None:
    lastfm, _ = answering(httpx.Response(status, text=body))

    with pytest.raises(error):
        await lastfm.similar_to("A")


async def test_a_network_failure_does_not_reveal_the_key() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("too slow", request=request)

    lastfm = LastFmClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), KEY)

    with pytest.raises(ServiceError) as caught:
        await lastfm.similar_to("A")
    assert KEY not in "".join(traceback.format_exception(caught.value))


async def test_request_logs_do_not_reveal_the_key(caplog: pytest.LogCaptureFixture) -> None:
    lastfm, _ = answering(similar([]))

    with caplog.at_level(logging.DEBUG):
        await lastfm.similar_to("A")

    assert "ws.audioscrobbler.com" in caplog.text
    assert KEY not in caplog.text
