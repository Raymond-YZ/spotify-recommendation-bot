import random
from collections.abc import Collection, Sequence
from typing import Any

import pytest

from common_ground.desktop import connection
from common_ground.desktop.connection import Connection
from common_ground.desktop.settings import Settings
from common_ground.models import Playlist, SignInNeededError

from .samples import ARTISTS, playlist


class FakeSignIn:
    def __init__(self) -> None:
        self.valid = True
        self.browser_visits = 0

    async def get_token(self) -> str:
        if not self.valid:
            self.browser_visits += 1
            self.valid = True
        return "token"

    def forget(self) -> None:
        self.valid = False


class Library:
    """Replaces the calls into the shared package, and refuses the first few of them."""

    def __init__(self, refusals: int = 0) -> None:
        self.refusals = refusals
        self.calls: list[Any] = []

    def _answer(self, call: Any) -> None:
        self.calls.append(call)
        if len(self.calls) <= self.refusals:
            raise SignInNeededError("Sign in to Spotify again.")

    async def build_playlist(
        self,
        names: Sequence[str],
        spotify: object,
        lastfm: object,
        *,
        rng: random.Random,
        just_shown: Collection[str],
    ) -> Playlist:
        self._answer((names, just_shown))
        return playlist()

    async def save_playlist(self, client: object, name: str, text: str, uris: list[str]) -> str:
        self._answer((name, text, uris))
        return "https://open.spotify.com/playlist/saved"


def connect(library: Library, monkeypatch: pytest.MonkeyPatch) -> tuple[Connection, FakeSignIn]:
    async def save(*args: Any) -> str:
        return await library.save_playlist(*args)

    monkeypatch.setattr(connection, "build_playlist", library.build_playlist)
    monkeypatch.setattr(connection.SpotifyClient, "save_playlist", save)
    sign_in = FakeSignIn()
    return Connection(Settings("client", "key"), sign_in), sign_in


async def test_build_passes_the_tracks_to_avoid(monkeypatch: pytest.MonkeyPatch) -> None:
    library = Library()
    connected, _ = connect(library, monkeypatch)

    assert await connected.build(ARTISTS, ["a1"]) == playlist()
    assert library.calls == [(ARTISTS, ["a1"])]


async def test_save_names_the_list_after_its_artists(monkeypatch: pytest.MonkeyPatch) -> None:
    library = Library()
    connected, _ = connect(library, monkeypatch)

    assert await connected.save(playlist()) == "https://open.spotify.com/playlist/saved"
    [(name, _, uris)] = library.calls
    assert name == "Common Ground: Etta Corvane, Paper Weathervane and Slow Ferry Kids"
    assert uris[:2] == ["spotify:track:a0", "spotify:track:a1"]


async def test_a_refused_token_signs_in_again_and_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    library = Library(refusals=1)
    connected, sign_in = connect(library, monkeypatch)

    assert await connected.build(ARTISTS, ()) == playlist()
    assert sign_in.browser_visits == 1
    assert len(library.calls) == 2


async def test_it_signs_in_again_only_once(monkeypatch: pytest.MonkeyPatch) -> None:
    library = Library(refusals=9)
    connected, sign_in = connect(library, monkeypatch)

    with pytest.raises(SignInNeededError):
        await connected.build(ARTISTS, ())

    assert sign_in.browser_visits == 1
    assert len(library.calls) == 2
