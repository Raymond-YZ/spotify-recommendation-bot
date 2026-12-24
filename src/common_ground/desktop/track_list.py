"""The scrolling list of tracks."""

import tkinter as tk
from collections.abc import Callable
from functools import partial

from common_ground.desktop.state import duration_text
from common_ground.desktop.theme import RULE, SNOW, SOFT, Theme
from common_ground.desktop.widgets import Link, ScrollArea, Text
from common_ground.models import Pick, Playlist


class TrackList(ScrollArea):
    def __init__(self, parent: tk.Misc, theme: Theme, open_url: Callable[[str], object]) -> None:
        super().__init__(parent, theme)
        self._theme = theme
        self._open_url = open_url
        self.links: list[Link] = []

    def show(self, playlist: Playlist) -> None:
        for widget in self.inside.winfo_children():
            widget.destroy()
        self.links = [self._add_row(pick) for pick in playlist.picks]
        self._add_line()
        credit = "Tracks from Spotify, similar artists from ListenBrainz"
        source = Text(self.inside, credit, self._theme.text, SOFT)
        source.pack(fill="x", pady=self._theme.px(12))
        self.to_top()

    def _add_row(self, pick: Pick) -> Link:
        px, theme, track = self._theme.px, self._theme, pick.track
        self._add_line()
        row = tk.Frame(self.inside, background=SNOW)
        row.pack(fill="x", pady=px(9))
        row.columnconfigure(0, weight=1)
        for line, text in enumerate(
            (
                Text(row, track.title, theme.track),
                Text(row, track.artist, theme.text),
                Text(row, pick.reason, theme.text, SOFT),
            )
        ):
            text.grid(row=line, column=0, sticky="ew")
        length = Text(row, duration_text(track.duration_ms), theme.text, SOFT)
        length.grid(row=0, column=1, rowspan=3, padx=px(12))
        link = Link(row, theme, "Open in Spotify", partial(self._open_url, track.url))
        link.grid(row=0, column=2, rowspan=3, padx=(0, px(8)))
        return link

    def _add_line(self) -> None:
        tk.Frame(self.inside, background=RULE, height=self._theme.px(1)).pack(fill="x")
