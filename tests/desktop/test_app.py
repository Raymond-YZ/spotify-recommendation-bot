"""Drives the real window with a stand-in for Spotify and Last.fm. Needs a display."""

import time
import tkinter as tk
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from common_ground.desktop import auth, settings
from common_ground.desktop.__main__ import main
from common_ground.desktop.app import App
from common_ground.desktop.settings import Settings
from common_ground.desktop.settings_dialog import SettingsDialog
from common_ground.models import ServiceError

from .samples import FakeConnection


class Driver:
    """Uses the window the way a person does."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.connection = FakeConnection()
        self.opened: list[str] = []
        self.on_waiting: Callable[[bool], None] = lambda waiting: None
        self.app = App(root, settings.load(), self.connect, open_url=self.opened.append)
        root.update()

    def connect(self, settings: Settings, on_waiting: Callable[[bool], None]) -> FakeConnection:
        self.on_waiting = on_waiting
        return self.connection

    def wait_until(self, done: Callable[[], bool]) -> None:
        deadline = time.monotonic() + 3
        while not done():
            assert time.monotonic() < deadline, "The window did not get there in time"
            self.root.update()
            time.sleep(0.005)

    def build(self, typed: str = "Etta Corvane") -> None:
        self.app.artists.delete(0, "end")
        self.app.artists.insert(0, typed)
        self.app.build_button.invoke()
        self.settle()

    def settle(self) -> None:
        self.wait_until(lambda: not self.app.state.busy)


@pytest.fixture
def driver(root: tk.Tk, config_folder: Path) -> Iterator[Driver]:
    settings.save(Settings("client", "key"))
    driver = Driver(root)
    yield driver
    driver.app.close()


def texts(widget: tk.Misc) -> list[str]:
    own = [str(widget.cget("text"))] if isinstance(widget, tk.Label) else []
    return own + [text for child in widget.winfo_children() for text in texts(child)]


def dialogs(root: tk.Tk) -> list[SettingsDialog]:
    return [child for child in root.winfo_children() if isinstance(child, SettingsDialog)]


def test_enter_builds_a_playlist_and_shows_every_track(driver: Driver) -> None:
    driver.app.artists.insert(0, "Etta Corvane, Slow Ferry Kids")
    driver.app.artists.focus_force()
    driver.app.artists.event_generate("<Return>")
    driver.settle()

    shown = texts(driver.app.track_list)
    assert driver.connection.built == [(("Etta Corvane", "Slow Ferry Kids"), ())]
    assert shown.count("Open in Spotify") == 12
    assert "Loose change choir" in shown
    assert "Near Etta Corvane and Slow Ferry Kids" in shown
    assert "Music data from Spotify" in shown


def test_shuffle_avoids_the_tracks_just_shown(driver: Driver) -> None:
    driver.build()
    driver.app.shuffle_button.invoke()
    driver.settle()

    names, just_shown = driver.connection.built[1]
    assert names == ("Etta Corvane", "Paper Weathervane", "Slow Ferry Kids")
    assert just_shown == tuple(f"a{n}" for n in range(12))


def test_a_playlist_is_saved_once_and_then_opened(driver: Driver) -> None:
    driver.build()
    driver.app.save_button.invoke()
    driver.app.save_button.invoke()
    driver.settle()
    assert driver.app.save_button.cget("text") == "Open playlist in Spotify"

    driver.app.save_button.invoke()

    assert len(driver.connection.saved) == 1
    assert driver.opened == [FakeConnection.SAVED_URL]


def test_everything_is_disabled_while_working(driver: Driver) -> None:
    driver.build()
    driver.connection.stuck = True
    driver.app.shuffle_button.invoke()
    driver.root.update()

    controls = (
        driver.app.artists,
        driver.app.build_button,
        driver.app.shuffle_button,
        driver.app.save_button,
        driver.app.settings_button,
    )
    assert {str(control.cget("state")) for control in controls} == {"disabled"}


def test_sign_in_can_be_cancelled(driver: Driver) -> None:
    driver.connection.stuck = True
    driver.app.artists.insert(0, "Etta Corvane")
    driver.app.build_button.invoke()
    driver.on_waiting(True)
    driver.wait_until(lambda: driver.app.state.in_browser)
    assert driver.app.build_button.cget("text") == "Cancel"

    driver.app.build_button.invoke()

    assert not driver.app.state.busy
    assert driver.app.build_button.cget("text") == "Build playlist"


def test_an_error_is_shown_next_to_what_failed(driver: Driver) -> None:
    driver.build()
    driver.connection.error = ServiceError("Couldn't reach Spotify.")
    driver.app.save_button.invoke()
    driver.settle()

    assert driver.app.save_message.cget("text") == "Couldn't reach Spotify."
    assert "Couldn't reach Spotify." not in driver.app.build_message.cget("text")


def test_saving_again_after_a_failure_is_the_persons_choice(driver: Driver) -> None:
    driver.build()
    driver.connection.error = ServiceError("There may be an empty playlist in your library.")
    driver.app.save_button.invoke()
    driver.settle()

    assert len(driver.connection.saved) == 1
    assert driver.app.save_button.cget("text") == "Save again"


def test_an_unexpected_error_is_not_shown_raw(driver: Driver) -> None:
    driver.connection.error = KeyError("tracks")
    driver.build()

    assert driver.app.build_message.cget("text") == "Something went wrong. Try again."


def test_bad_input_never_reaches_the_network(driver: Driver) -> None:
    driver.build(" , ")

    assert driver.app.build_message.cget("text") == "Type at least one artist."
    assert driver.connection.built == []


def test_first_run_asks_for_the_keys(root: tk.Tk, config_folder: Path) -> None:
    driver = Driver(root)
    driver.wait_until(lambda: bool(dialogs(root)))
    [dialog] = dialogs(root)

    dialog.save_button.invoke()
    assert "Paste your Client ID here." in texts(dialog)

    dialog.client_id.entry.insert(0, "  client ")
    dialog.lastfm_key.entry.insert(0, "key")
    dialog.save_button.invoke()

    assert settings.load() == Settings("client", "key")
    assert dialogs(root) == []
    driver.app.close()


def test_a_new_client_id_drops_the_old_sign_in(driver: Driver) -> None:
    settings.write_private(auth.default_token_file(), "{}")
    driver.app.settings_button.invoke()
    [dialog] = dialogs(driver.root)
    dialog.client_id.entry.insert("end", "2")
    dialog.save_button.invoke()

    assert not auth.is_signed_in()


def test_sign_out_is_offered_only_when_signed_in(driver: Driver) -> None:
    settings.write_private(auth.default_token_file(), "{}")
    driver.app.settings_button.invoke()
    [dialog] = dialogs(driver.root)
    dialog.sign_out_button.invoke()

    assert not auth.is_signed_in()
    assert dialog.sign_out_button.cget("state") == "disabled"


def test_a_key_from_the_environment_cannot_be_edited(
    driver: Driver, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LASTFM_API_KEY", "from environment")
    driver.app.settings_button.invoke()
    [dialog] = dialogs(driver.root)

    assert dialog.lastfm_key.entry.cget("state") == "disabled"
    assert dialog.client_id.entry.cget("state") == "normal"


def test_keyboard_focus_scrolls_a_track_into_view(driver: Driver) -> None:
    driver.root.geometry("640x700")
    driver.build()
    driver.root.update()
    last = driver.app.track_list.links[-1]
    last.focus_force()
    driver.root.update()

    area = driver.app.track_list
    assert area.winfo_rooty() <= last.winfo_rooty()
    assert last.winfo_rooty() + last.winfo_height() <= area.winfo_rooty() + area.winfo_height()
    last.event_generate("<Return>")
    assert driver.opened == ["https://open.spotify.com/track/a11"]


def test_closing_while_working_ends_cleanly(root: tk.Tk, config_folder: Path) -> None:
    settings.save(Settings("client", "key"))
    driver = Driver(root)
    driver.connection.stuck = True
    driver.app.artists.insert(0, "Etta Corvane")
    driver.app.build_button.invoke()

    started = time.monotonic()
    driver.app.close()

    assert time.monotonic() - started < 1


def test_smoke_test_opens_the_window_and_touches_nothing_else(
    config_folder: Path, monkeypatch: pytest.MonkeyPatch, root: tk.Tk
) -> None:
    def fail(*_: object) -> None:
        raise AssertionError("The smoke test must not go this far")

    monkeypatch.setattr(settings, "load", fail)
    monkeypatch.setattr("common_ground.desktop.__main__.connect", fail)

    main(["--smoke-test"])

    assert not config_folder.exists()
