"""Drives the real window with a stand-in for Spotify and ListenBrainz. Needs a display."""

import time
import tkinter as tk
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from common_ground.desktop import auth, settings
from common_ground.desktop.__main__ import main
from common_ground.desktop.settings import Settings
from common_ground.models import ServiceError

from .samples import FakeConnection
from .window import Window, dialogs, texts


class Driver(Window):
    """The window, joined to a stand-in for the connection."""

    def __init__(self, root: tk.Tk) -> None:
        self.connection = FakeConnection()
        self.on_waiting: Callable[[bool], None] = lambda waiting: None
        super().__init__(root, self.connect)

    def connect(self, settings: Settings, on_waiting: Callable[[bool], None]) -> FakeConnection:
        self.on_waiting = on_waiting
        return self.connection


def click(widget: tk.Misc, at_ms: int) -> None:
    """Click near the right edge, which stays in place when the text of a button changes."""
    for event in ("<Button-1>", "<ButtonRelease-1>"):
        widget.event_generate(event, x=widget.winfo_width() - 9, y=9, time=at_ms)


@pytest.fixture
def driver(root: tk.Tk, config_folder: Path) -> Iterator[Driver]:
    settings.save(Settings("client"))
    driver = Driver(root)
    yield driver
    driver.app.close()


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
    assert "Tracks from Spotify, similar artists from ListenBrainz" in shown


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


def test_only_cancel_can_be_pressed_while_working(driver: Driver) -> None:
    driver.build()
    driver.connection.stuck = True
    driver.app.shuffle_button.invoke()
    driver.wait_until(lambda: len(driver.connection.built) == 2)

    others = (
        driver.app.artists,
        driver.app.build_button,
        driver.app.save_button,
        driver.app.settings_button,
    )
    assert {str(control.cget("state")) for control in others} == {"disabled"}
    assert driver.app.shuffle_button.cget("text") == "Cancel"

    driver.app.shuffle_button.invoke()

    assert not driver.app.state.busy
    assert driver.app.shuffle_button.cget("text") == "Shuffle again"
    assert len(driver.app.track_list.links) == 12, "The list stays"


def test_saving_cannot_be_cancelled_halfway(driver: Driver) -> None:
    driver.build()
    driver.connection.stuck = True
    driver.app.save_button.invoke()
    driver.wait_until(lambda: len(driver.connection.saved) == 1)

    assert driver.app.save_button.cget("text") == "Save to Spotify"
    assert str(driver.app.save_button.cget("state")) == "disabled"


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


def test_a_double_click_does_not_cancel_the_sign_in_it_started(driver: Driver) -> None:
    driver.connection.stuck = True
    driver.app.artists.insert(0, "Etta Corvane")
    click(driver.app.build_button, at_ms=1000)
    driver.on_waiting(True)
    driver.wait_until(lambda: driver.app.state.in_browser)

    click(driver.app.build_button, at_ms=1200)
    assert driver.app.state.in_browser

    click(driver.app.build_button, at_ms=3000)
    assert not driver.app.state.busy


def test_a_held_key_does_not_cancel_the_build_it_started(driver: Driver) -> None:
    driver.connection.stuck = True
    driver.app.artists.insert(0, "Etta Corvane")
    driver.app.build_button.focus_force()
    for at_ms in (1000, 1500, 1530, 1560, 2100):
        driver.app.build_button.event_generate("<Return>", time=at_ms)
    driver.wait_until(lambda: len(driver.connection.built) == 1)
    assert driver.app.state.busy

    driver.app.build_button.event_generate("<Return>", time=3000)
    assert not driver.app.state.busy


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


def test_first_run_asks_for_the_client_id(root: tk.Tk, config_folder: Path) -> None:
    driver = Driver(root)
    driver.wait_until(lambda: bool(dialogs(root)))
    [dialog] = dialogs(root)

    dialog.save_button.invoke()
    assert "Paste your Client ID here." in texts(dialog)

    dialog.client_id.entry.insert(0, "  client ")
    dialog.save_button.invoke()

    assert settings.load() == Settings("client")
    assert dialogs(root) == []
    driver.app.close()


def test_building_without_a_client_id_asks_for_it(root: tk.Tk, config_folder: Path) -> None:
    driver = Driver(root)
    dialogs(root)[0].destroy()

    driver.build()

    assert driver.app.build_message.cget("text") == "Add your Client ID in Settings first."
    assert len(dialogs(root)) == 1
    assert driver.connection.built == []
    driver.app.close()


def test_settings_that_cannot_be_saved_are_explained(driver: Driver, config_folder: Path) -> None:
    (config_folder / "settings.json").unlink()
    config_folder.rmdir()
    config_folder.write_text("A file is in the way of the folder")
    driver.app.settings_button.invoke()
    [dialog] = dialogs(driver.root)
    dialog.save_button.invoke()

    assert f"Couldn't save to {config_folder}." in texts(dialog)


def test_the_first_settings_window_opens_over_the_app(root: tk.Tk, config_folder: Path) -> None:
    driver = Driver(root)
    driver.wait_until(lambda: bool(dialogs(root)))
    [dialog] = dialogs(root)
    driver.wait_until(dialog.winfo_viewable)

    app_middle = root.winfo_rootx() + root.winfo_width() // 2
    assert abs(dialog.winfo_rootx() + dialog.winfo_width() // 2 - app_middle) <= 1
    driver.app.close()


def test_the_app_cannot_be_used_behind_the_settings(driver: Driver) -> None:
    driver.app.settings_button.invoke()
    [dialog] = dialogs(driver.root)

    driver.wait_until(lambda: driver.root.grab_current() is dialog)


def test_settings_open_only_once(driver: Driver) -> None:
    driver.app.settings_button.invoke()
    driver.app.settings_button.invoke()
    [dialog] = dialogs(driver.root)

    dialog.destroy()
    driver.app.settings_button.invoke()

    assert len(dialogs(driver.root)) == 1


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


def test_a_client_id_from_the_environment_cannot_be_edited(
    driver: Driver, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPOTIFY_CLIENT_ID", "from environment")
    driver.app.settings_button.invoke()
    [dialog] = dialogs(driver.root)

    assert dialog.client_id.entry.cget("state") == "disabled"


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
    settings.save(Settings("client"))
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
