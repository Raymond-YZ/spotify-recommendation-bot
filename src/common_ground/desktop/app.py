"""The window. It draws a State, and turns presses into jobs for the worker."""

import logging
import tkinter as tk
from collections.abc import Callable, Collection, Coroutine, Sequence
from typing import Any, Protocol

from common_ground.desktop import auth
from common_ground.desktop.icon import set_icon
from common_ground.desktop.scene import Scene
from common_ground.desktop.settings import Settings
from common_ground.desktop.settings_dialog import SettingsDialog
from common_ground.desktop.state import Job, State, parse_artists
from common_ground.desktop.theme import (
    ERROR,
    INK,
    NIGHT,
    NIGHT_ERROR,
    NIGHT_TEXT,
    SKY,
    SNOW,
    SOFT,
    Theme,
)
from common_ground.desktop.track_list import TrackList
from common_ground.desktop.widgets import Button, Field, Text
from common_ground.desktop.worker import Worker
from common_ground.models import CommonGroundError, Playlist

SIZE = (680, 800)
SMALLEST = (460, 520)
SCENE_NEEDS = 640
"""Below this window height, the tracks get the room that the landscape takes."""

logger = logging.getLogger(__name__)


class MusicSource(Protocol):
    def build(
        self, names: Sequence[str], just_shown: Collection[str]
    ) -> Coroutine[Any, Any, Playlist]: ...
    def save(self, playlist: Playlist) -> Coroutine[Any, Any, str]: ...


type Connect = Callable[[Settings, Callable[[bool], None]], MusicSource]
"""Makes a connection from the settings. It reports when it starts and stops waiting for the
browser, from any thread."""


class App:
    def __init__(
        self,
        root: tk.Tk,
        settings: Settings,
        connect: Connect,
        open_url: Callable[[str], object],
    ) -> None:
        self._root = root
        self._settings = settings
        self._connect = connect
        self._open_url = open_url
        self._source: MusicSource | None = None
        self._dialog: SettingsDialog | None = None
        self._cancel: Callable[[], None] = lambda: None
        self._theme = Theme(root)
        self.state = State()
        self._worker = Worker(root)

        self._set_up_window()
        self._build_header()
        self._scene = Scene(root, self._theme)
        self._build_results()
        self._build_footer()
        self._arrange()
        self._draw(self.state)

        self.artists.focus_set()
        if not settings.complete:
            root.update()  # Until the window is on the screen, nothing can be centred over it.
            self._open_settings()

    def close(self) -> None:
        self._worker.close()
        self._root.destroy()

    # Building the window

    def _set_up_window(self) -> None:
        root, px = self._root, self._theme.px
        root.title("Common Ground")
        root.configure(background=SNOW)
        set_icon(root)
        room = root.winfo_screenwidth(), root.winfo_screenheight() - px(80)
        width, height = (min(px(size), most) for size, most in zip(SIZE, room, strict=True))
        root.geometry(f"{width}x{height}+{(room[0] - width) // 2}+{(room[1] - height) // 2}")
        root.minsize(min(px(SMALLEST[0]), width), min(px(SMALLEST[1]), height))
        root.protocol("WM_DELETE_WINDOW", self.close)

    def _build_header(self) -> None:
        theme, px = self._theme, self._theme.px
        self._header = tk.Frame(self._root, background=SKY, padx=px(24), pady=px(12))
        self._header.columnconfigure(0, weight=1)
        Text(self._header, "Common Ground", theme.brand).grid(sticky="ew")
        self.settings_button = Button(self._header, theme, "Settings", self._open_settings, "sky")
        self.settings_button.grid(row=0, column=1, sticky="e")
        title = Text(self._header, "Build a playlist from the music artists share", theme.title)
        title.grid(row=1, columnspan=2, sticky="ew", pady=(px(8), px(12)))
        label = Text(self._header, "Artists, separated by commas", theme.strong)
        label.grid(row=2, columnspan=2, sticky="ew", pady=(0, px(4)))
        self.artists = Field(self._header, theme)
        self.artists.grid(row=3, column=0, sticky="ew", pady=px(3))
        self.artists.bind("<Return>", lambda _: self._build())
        self.artists.bind("<KP_Enter>", lambda _: self._build())
        self.build_button = Button(self._header, theme, "", self._press_build, "main")
        self.build_button.grid(row=3, column=1, sticky="ns", padx=(px(6), 0))
        self.build_message = Text(self._header, "", theme.text)
        self.build_message.grid(row=4, columnspan=2, sticky="ew", pady=(px(6), 0))

    def _build_results(self) -> None:
        theme, px = self._theme, self._theme.px
        self._results = tk.Frame(self._root, background=SNOW)
        self._results.columnconfigure(0, weight=1)
        self._results.rowconfigure(2, weight=1)
        Text(self._results, "Your playlist", theme.heading).grid(sticky="ew", padx=(px(24), 0))
        self.shuffle_button = Button(self._results, theme, "", self._press_shuffle, "snow")
        self.shuffle_button.grid(row=0, column=1, padx=px(24))
        self.shuffle_message = Text(self._results, "", theme.text)
        self.shuffle_message.grid(row=1, columnspan=2, sticky="ew", padx=px(24), pady=(0, px(8)))
        self.track_list = TrackList(self._results, theme, self._open_url)
        self.track_list.grid(row=2, columnspan=2, sticky="nsew", padx=(px(24), 0))

    def _build_footer(self) -> None:
        theme, px = self._theme, self._theme.px
        self._footer = tk.Frame(self._root, background=NIGHT, padx=px(24), pady=px(12))
        self._footer.columnconfigure(0, weight=1)
        self.save_message = Text(self._footer, "", theme.text)
        self.save_message.grid(sticky="ew", padx=(0, px(12)))
        self.save_button = Button(self._footer, theme, "", self._press_save, "gold")
        self.save_button.grid(row=0, column=1)

    def _arrange(self) -> None:
        px = self._theme.px
        self._root.columnconfigure(0, weight=1)
        self._header.grid(row=0, sticky="ew")
        self._scene.grid(row=1, sticky="nsew")
        self._results.grid(row=2, sticky="nsew", pady=(px(8), 0))
        self._footer.grid(row=3, sticky="ew")
        self._root.bind("<Configure>", self._make_room, add="+")

    def _make_room(self, event: "tk.Event[tk.Misc]") -> None:
        if event.widget is self._root:
            self._share_height(event.height)

    def _share_height(self, height: int) -> None:
        """The landscape fills the window until there are tracks. Then it makes room for them."""
        has_tracks = self.state.playlist is not None
        self._root.rowconfigure(1, weight=0 if has_tracks else 1)
        self._root.rowconfigure(2, weight=1 if has_tracks else 0)
        if has_tracks and height < self._theme.px(SCENE_NEEDS):
            self._scene.grid_remove()
        else:
            self._scene.grid()

    # Showing the state

    def _draw(self, state: State) -> None:
        if state.playlist and state.playlist is not self.state.playlist:
            self.track_list.show(state.playlist)
        self.state = state
        for part in (self._results, self.save_button):
            part.grid() if state.playlist else part.grid_remove()
        self._share_height(self._root.winfo_height())

        self.artists.configure(state="disabled" if state.busy else "normal")
        self.settings_button.show("Settings", not state.busy)
        self._draw_job(Job.BUILD, self.build_button, "Build playlist")
        self._draw_job(Job.SHUFFLE, self.shuffle_button, "Shuffle again")
        self._draw_job(Job.SAVE, self.save_button, self._save_text())
        self._draw_message(Job.BUILD, self.build_message, INK, ERROR)
        self._draw_message(Job.SHUFFLE, self.shuffle_message, SOFT, ERROR)
        self._draw_message(Job.SAVE, self.save_message, NIGHT_TEXT, NIGHT_ERROR)

    def _draw_job(self, job: Job, button: Button, text: str) -> None:
        """While the browser is open, the button that started the job can cancel it."""
        if self.state.in_browser and self.state.job is job:
            button.show("Cancel", enabled=True)
        else:
            button.show(text, enabled=not self.state.busy)

    def _draw_message(self, job: Job, label: Text, colour: str, error_colour: str) -> None:
        failed = bool(self.state.error_of(job))
        label.configure(text=self.state.message(job), foreground=error_colour if failed else colour)

    def _save_text(self) -> str:
        if self.state.saved_url:
            return "Open playlist in Spotify"
        return "Save again" if self.state.error_of(Job.SAVE) else "Save to Spotify"

    # Answering presses

    def _press_build(self) -> None:
        self._cancel_job() if self.state.busy else self._build()

    def _press_shuffle(self) -> None:
        self._cancel_job() if self.state.busy else self._shuffle()

    def _press_save(self) -> None:
        if self.state.busy:
            self._cancel_job()
        elif self.state.saved_url:
            self._open_url(self.state.saved_url)
        else:
            self._save()

    def _build(self) -> None:
        if self.state.busy:
            return
        try:
            names = parse_artists(self.artists.get())
        except CommonGroundError as error:
            self._draw(self.state.refused(Job.BUILD, str(error)))
            return
        self._run(Job.BUILD, lambda source: source.build(names, ()), self._show_playlist)

    def _shuffle(self) -> None:
        playlist = self.state.playlist
        if playlist:
            names = [artist.name for artist in playlist.artists]
            shown = [pick.track.id for pick in playlist.picks]
            self._run(Job.SHUFFLE, lambda source: source.build(names, shown), self._show_playlist)

    def _save(self) -> None:
        playlist = self.state.playlist
        if playlist and self.state.can_save:
            self._run(
                Job.SAVE,
                lambda source: source.save(playlist),
                lambda url: self._draw(self.state.saved(url)),
            )

    def _run[T](
        self,
        job: Job,
        start: Callable[[MusicSource], Coroutine[Any, Any, T]],
        on_done: Callable[[T], None],
    ) -> None:
        if not self._settings.complete:
            self._draw(self.state.refused(job, "Add your Client ID in Settings first."))
            self._open_settings()
            return
        if self._source is None:
            self._source = self._connect(self._settings, self._on_waiting)
        self._draw(self.state.start(job))
        self._cancel = self._worker.run(start(self._source), on_done, self._show_failure)

    def _cancel_job(self) -> None:
        self._cancel()
        self._draw(self.state.cancelled())

    def _show_playlist(self, playlist: Playlist) -> None:
        self._draw(self.state.built(playlist))

    def _show_failure(self, error: Exception) -> None:
        if isinstance(error, CommonGroundError):
            message = str(error)
        else:
            logger.error("Unexpected error", exc_info=error)
            message = "Something went wrong. Try again."
        self._draw(self.state.failed(message))

    def _on_waiting(self, waiting: bool) -> None:
        self._worker.post(lambda: self._draw(self.state.browser(waiting)))

    # Settings

    def _open_settings(self) -> None:
        if self._dialog and self._dialog.winfo_exists():
            self._dialog.lift()
            return
        self._dialog = SettingsDialog(
            self._root, self._theme, self._settings, self._use_settings, self._open_url
        )

    def _use_settings(self, settings: Settings) -> None:
        if settings.client_id != self._settings.client_id:
            auth.sign_out()  # A sign-in belongs to the Client ID that it was made with.
        self._settings = settings
        self._source = None
        self._draw(self.state.cancelled())
