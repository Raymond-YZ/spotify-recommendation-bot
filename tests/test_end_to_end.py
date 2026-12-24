"""Uses the whole app as a person would. Only Spotify, ListenBrainz and the browser are invented."""

import asyncio
import base64
import hashlib
import json
import threading
import time
import tkinter as tk
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
import requests
from desktop.browser import FakeBrowser
from desktop.window import Window, dialogs, texts

from common_ground import listenbrainz
from common_ground.desktop import auth, settings
from common_ground.desktop.auth import SignIn
from common_ground.desktop.connection import Connection
from common_ground.desktop.settings import Settings

NEIGHBOURS = {
    "Etta Corvane": ("Pale Kiosk", "Copper Almanac", "Hollis Underfern"),
    "Slow Ferry Kids": ("Pale Kiosk", "Bramble Transit", "Nadia Threlwick"),
}
ARTISTS = {*NEIGHBOURS, *(name for names in NEIGHBOURS.values() for name in names)}


class FakeInternet:
    """Spotify and ListenBrainz, which refuse what the real ones refuse."""

    def __init__(self) -> None:
        self.token = "first token"
        self.similar_status = 200
        self.similar_requests = 0
        self.refusal: httpx.Response | None = None
        """What Spotify answers instead, when it is set."""
        self.stuck = False
        self.reached = threading.Event()
        self.saved: dict[str, dict[str, Any]] = {}

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        self.reached.set()
        if self.stuck:
            await asyncio.sleep(60)
        if request.url.host in ("musicbrainz.org", "labs.api.listenbrainz.org"):
            self.similar_requests += 1
            assert "github.com" in request.headers["User-Agent"]
            if request.url.host == "musicbrainz.org":
                return self._links(request.url.params.get_list("resource"))
            return self._similar(request.url.params["artist_mbids"])
        assert request.url.host == "api.spotify.com"
        if self.refusal:
            return self.refusal
        if request.headers["Authorization"] != f"Bearer {self.token}":
            return httpx.Response(401, json={"error": {"status": 401}})
        match request.method, request.url.path.removeprefix("/v1").split("/"):
            case "GET", ["", "search"]:
                return self._search(request.url.params)
            case "POST", ["", "me", "playlists"]:
                return self._create(json.loads(request.content))
            case "POST", ["", "playlists", playlist_id, "items"]:
                self.saved[playlist_id]["uris"] = json.loads(request.content)["uris"]
                return httpx.Response(201, json={"snapshot_id": "snapshot"})
        return httpx.Response(404, json={"error": {"status": 404}})

    def _links(self, resources: list[str]) -> httpx.Response:
        urls = [
            {"resource": link, "relations": [{"artist": {"id": f"mb {name}"}}]}
            for link in resources
            if (name := link.partition("/artist/id of ")[2]) in ARTISTS
        ]
        return httpx.Response(200, json={"urls": urls})

    def _similar(self, musicbrainz_id: str) -> httpx.Response:
        near = NEIGHBOURS.get(musicbrainz_id.removeprefix("mb "), ())
        matches = [{"name": name, "score": 50} for name in near]
        return httpx.Response(self.similar_status, json=matches)

    def _search(self, asked: httpx.QueryParams) -> httpx.Response:
        if int(asked["limit"]) > 10:
            return httpx.Response(400, json={"error": {"status": 400, "message": "Invalid limit"}})
        name = asked["q"].removeprefix('artist:"').removesuffix('"')
        found = [name] if name in ARTISTS else []
        if asked["type"] == "artist":
            return httpx.Response(200, json={"artists": {"items": [_artist(n) for n in found]}})
        numbers = range(int(asked["offset"]), int(asked["offset"]) + 10)
        tracks = [_track(name, number) for name in found for number in numbers]
        return httpx.Response(200, json={"tracks": {"items": tracks}})

    def _create(self, playlist: dict[str, Any]) -> httpx.Response:
        playlist_id = f"playlist{len(self.saved) + 1}"
        self.saved[playlist_id] = playlist
        link = f"https://open.spotify.com/playlist/{playlist_id}"
        return httpx.Response(201, json={"id": playlist_id, "external_urls": {"spotify": link}})


def _artist(name: str) -> dict[str, str]:
    return {"id": f"id of {name}", "name": name}


def _track(artist: str, number: int) -> dict[str, Any]:
    track_id = f"{artist}-{number}".replace(" ", "")
    return {
        "id": track_id,
        "name": f"{artist} song {number}",
        "duration_ms": 200_000,
        "external_urls": {"spotify": f"https://open.spotify.com/track/{track_id}"},
        "artists": [_artist(artist)],
        "album": {"images": []},
    }


class FakeAccounts(requests.Session):
    """Spotify's token service. It checks PKCE, and refuses every refresh token as expired."""

    def __init__(self, internet: FakeInternet, browser: FakeBrowser) -> None:
        super().__init__()
        self._internet = internet
        self._browser = browser
        self.grants: list[str] = []

    def post(self, url: Any, data: Any = None, json: Any = None, **options: Any) -> Any:
        assert url == "https://accounts.spotify.com/api/token"
        self.grants.append(data["grant_type"])
        if data["grant_type"] == "refresh_token" or not self._proves_itself(data):
            return _reply(400, {"error": "invalid_grant"})
        token = {"access_token": self._internet.token, "refresh_token": "refresh"}
        return _reply(200, token | {"expires_in": 3600, "scope": auth.SCOPE})

    def _proves_itself(self, data: dict[str, str]) -> bool:
        digest = hashlib.sha256(data["code_verifier"].encode()).digest()
        challenge = base64.urlsafe_b64encode(digest).decode().rstrip("=")
        asked = self._browser.opened[-1]
        return (data["code"], challenge) == ("the-code", asked["code_challenge"])


def _reply(status: int, content: dict[str, Any]) -> requests.Response:
    response = requests.Response()
    response.status_code = status
    response._content = json.dumps(content).encode()
    return response


class Person(Window):
    """Someone at the window, with a browser and an internet connection."""

    def __init__(self, root: tk.Tk, port: int) -> None:
        self.internet = FakeInternet()
        self.browser = FakeBrowser()
        self.accounts = FakeAccounts(self.internet, self.browser)
        self._redirect_uri = f"http://127.0.0.1:{port}/callback"
        super().__init__(root, self._connect)

    def _connect(self, settings: Settings, on_waiting: Callable[[bool], None]) -> Connection:
        sign_in = SignIn(
            settings.client_id,
            on_waiting=on_waiting,
            open_browser=self.browser.open,
            http=self.accounts,
            redirect_uri=self._redirect_uri,
        )
        return Connection(sign_in, httpx.MockTransport(self.internet))

    def shuffle(self) -> None:
        self.app.shuffle_button.invoke()
        self.settle()

    def save(self) -> None:
        self.app.save_button.invoke()
        self.settle()

    def enter_client_id(self, client_id: str) -> None:
        self.wait_until(lambda: bool(dialogs(self.root)))
        [dialog] = dialogs(self.root)
        dialog.client_id.entry.delete(0, "end")
        dialog.client_id.entry.insert(0, client_id)
        dialog.save_button.invoke()

    @property
    def shown(self) -> set[str]:
        """The titles in the list."""
        return {text for text in texts(self.app.track_list) if " song " in text}

    @property
    def build_message(self) -> str:
        return str(self.app.build_message.cget("text"))


@pytest.fixture(autouse=True)
def no_pauses(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(listenbrainz, "_PAUSE", 0)


@pytest.fixture
def new_person(root: tk.Tk, config_folder: Path, unused_tcp_port: int) -> Iterator[Person]:
    person = Person(root, unused_tcp_port)
    yield person
    person.app.close()


@pytest.fixture
def person(root: tk.Tk, config_folder: Path, unused_tcp_port: int) -> Iterator[Person]:
    """Someone who has entered their Client ID."""
    settings.save(Settings("client"))
    person = Person(root, unused_tcp_port)
    yield person
    person.app.close()


def save_token(name: str, expires_in: int) -> None:
    token = {"access_token": name, "refresh_token": "refresh", "scope": auth.SCOPE}
    expires_at = int(time.time()) + expires_in
    settings.write_private(
        auth.default_token_file(), json.dumps(token | {"expires_at": expires_at})
    )


def test_from_the_first_run_to_a_saved_playlist(new_person: Person) -> None:
    person = new_person
    person.enter_client_id("client")

    person.build("Etta Corvane, Slow Ferry Kids")
    first = person.shown
    assert len(first) == 12
    assert sum(title.startswith(tuple(NEIGHBOURS)) for title in first) == 6
    assert "Near Etta Corvane and Slow Ferry Kids" in texts(person.app.track_list)

    person.shuffle()
    second = person.shown
    assert len(second) == 12
    assert first.isdisjoint(second)
    assert person.internet.similar_requests == 3, "A shuffle asks ListenBrainz for nothing new"

    person.save()
    [playlist] = person.internet.saved.values()
    assert playlist["name"] == "Common Ground: Etta Corvane and Slow Ferry Kids"
    assert playlist["public"] is False
    assert len(playlist["uris"]) == 12
    assert {uri.removeprefix("spotify:track:") for uri in playlist["uris"]} == {
        title.replace(" song ", "-").replace(" ", "") for title in second
    }

    person.app.save_button.invoke()
    assert person.opened == ["https://open.spotify.com/playlist/playlist1"]
    assert len(person.browser.opened) == 1, "One sign-in is enough for all of it"


def test_a_misspelled_artist_can_be_corrected(person: Person) -> None:
    person.build("Eta Corvan")
    assert person.build_message.startswith('Couldn\'t find "Eta Corvan" on Spotify.')
    assert person.shown == set()

    person.build("Etta Corvane")
    assert person.build_message.startswith("Up to 5")
    assert len(person.shown) == 12


def test_an_expired_refresh_token_signs_in_again(person: Person) -> None:
    save_token("old token", expires_in=-10)

    person.build()

    assert person.accounts.grants == ["refresh_token", "authorization_code"]
    assert len(person.shown) == 12


def test_a_token_that_spotify_withdrew_signs_in_again(person: Person) -> None:
    save_token("withdrawn token", expires_in=3600)

    person.build()

    assert person.accounts.grants == ["authorization_code"]
    assert len(person.shown) == 12


def test_too_many_requests_are_explained_and_the_list_stays(person: Person) -> None:
    person.build()
    before = person.shown
    person.internet.refusal = httpx.Response(429, headers={"Retry-After": "3600"})

    person.shuffle()
    assert person.app.shuffle_message.cget("text").startswith("Spotify is getting too many")
    assert person.shown == before

    person.internet.refusal = None
    person.shuffle()
    assert person.shown.isdisjoint(before)


def test_a_listenbrainz_failure_is_explained_and_can_be_retried(person: Person) -> None:
    person.internet.similar_status = 500
    person.build()
    assert person.build_message.startswith("ListenBrainz, which finds similar artists, had a")
    assert person.shown == set()

    person.internet.similar_status = 200
    person.build()

    assert len(person.shown) == 12


def test_closing_during_a_request_ends_cleanly(
    root: tk.Tk, config_folder: Path, unused_tcp_port: int
) -> None:
    settings.save(Settings("client"))
    person = Person(root, unused_tcp_port)
    save_token(person.internet.token, expires_in=3600)
    person.internet.stuck = True
    person.app.artists.insert(0, "Etta Corvane")
    person.app.build_button.invoke()
    assert person.internet.reached.wait(3)

    started = time.monotonic()
    person.app.close()

    assert time.monotonic() - started < 1
    assert "common-ground-worker" not in {thread.name for thread in threading.enumerate()}
