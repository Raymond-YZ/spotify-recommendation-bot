"""Invented Spotify, MusicBrainz and ListenBrainz, which refuse what the real ones refuse."""

import asyncio
import base64
import json
from collections import Counter

import httpx

from common_ground.web.app_token import Credentials

KEYS = Credentials("the-id", "the-secret")

NOBODY = "Nobody"
"""Spotify can't find this artist."""
BUSY = "Too Busy"
"""Spotify answers with 429 to this one,"""
BROKEN = "Out Of Order"
"""and with 500 to this one."""
_SHARED = ("Pale Kiosk", "Copper Almanac", "Hollis Underfern", "Bramble Transit")
"""Near every artist."""


class Services(httpx.AsyncBaseTransport):
    """Knows every artist by any name, except for the ones above."""

    def __init__(self) -> None:
        self.asked: Counter[str] = Counter()
        """How many requests each host got."""
        self.tokens = 0
        self.token_answer: httpx.Response | None = None
        """What Spotify answers instead of a new token, when it is set."""
        self.valid_for = 3600
        self.empty: set[str] = set()
        """Artists without tracks."""

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.asked[request.url.host] += 1
        await asyncio.sleep(0)  # Give other visitors a turn, as a network would.
        match request.url.host:
            case "accounts.spotify.com":
                return self._token(request)
            case "api.spotify.com":
                if request.headers["Authorization"] != f"Bearer token {self.tokens}":
                    return httpx.Response(401, json={"error": {"status": 401}})
                return self._search(request.url.params)
            case "musicbrainz.org":
                return _links(request.url.params.get_list("resource"))
            case "labs.api.listenbrainz.org":
                return self._similar(request.url.params["artist_mbids"])
        raise AssertionError(f"Asked {request.url.host}")

    def _token(self, request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.content == b"grant_type=client_credentials"
        keys = base64.b64encode(b"the-id:the-secret").decode()
        assert request.headers["Authorization"] == f"Basic {keys}"
        if self.token_answer:
            return self.token_answer
        self.tokens += 1
        token = {"access_token": f"token {self.tokens}", "expires_in": self.valid_for}
        return httpx.Response(200, json=token)

    def _search(self, asked: httpx.QueryParams) -> httpx.Response:
        assert int(asked["limit"]) <= 10
        name = asked["q"].removeprefix('artist:"').removesuffix('"')
        if name == BUSY:
            return httpx.Response(429, headers={"Retry-After": "3600"})
        if name == BROKEN:
            return httpx.Response(500)
        if asked["type"] == "artist":
            found = [] if name == NOBODY else [_artist(name)]
            return httpx.Response(200, json={"artists": {"items": found}})
        first = int(asked["offset"])
        numbers = range(0) if name in self.empty else range(first, first + 10)
        return httpx.Response(200, json={"tracks": {"items": [_track(name, n) for n in numbers]}})

    def _similar(self, musicbrainz_id: str) -> httpx.Response:
        name = musicbrainz_id.removeprefix("mb of ")
        near = [*_SHARED, *(f"{name} Neighbour {number}" for number in range(1, 40))]
        rows = [{"name": other, "score": 100 - place} for place, other in enumerate(near)]
        return httpx.Response(200, json=rows)


def _links(resources: list[str]) -> httpx.Response:
    urls = [
        {
            "resource": link,
            "relations": [{"artist": {"id": f"mb of {link.partition('/artist/id of ')[2]}"}}],
        }
        for link in resources
    ]
    return httpx.Response(200, json={"urls": urls})


def _artist(name: str) -> dict[str, str]:
    return {"id": f"id of {name}", "name": name}


def _track(artist: str, number: int) -> dict[str, object]:
    track_id = f"{artist}-{number}".replace(" ", "")
    return {
        "id": track_id,
        "name": f"{artist} song {number}",
        "duration_ms": 180_000 + number * 7_000,
        "external_urls": {"spotify": f"https://open.spotify.com/track/{track_id}"},
        "artists": [_artist(artist)],
        "album": {"images": [{"url": f"/covers/{number}.svg"}]},
    }


def error_of(response: httpx.Response) -> tuple[int, str]:
    """The status and code of a refusal, after checking that it has the agreed shape."""
    error = json.loads(response.content)["error"]
    assert error["message"]
    return response.status_code, error["code"]
