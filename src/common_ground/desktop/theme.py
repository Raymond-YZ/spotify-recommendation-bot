"""Colours, type and sizes, matched to the web page: a winter day above, night below."""

import sys
import tkinter as tk
from dataclasses import dataclass
from tkinter import font, ttk
from typing import Literal

SKY = "#d3e3ef"
FAR_HILL = "#bfd4e4"
SNOW = "#f8fbfd"
RULE = "#d5dfe9"
INK = "#1b2c42"
SOFT = "#46586f"
ERROR = "#8a1229"
FIELD_EDGE = "#5f7a94"
FOCUS = "#205a94"
NIGHT = "#1c2c48"
NIGHT_TEXT = "#dce6f2"
NIGHT_ERROR = "#ffc4b8"
GOLD = "#f3b63f"
ROADS = ("#b23a2e", "#2a62a5", "#946200")

SERIFS = ("Newsreader", "Georgia", "Liberation Serif", "Times New Roman", "Times")


@dataclass(frozen=True, slots=True)
class Look:
    """The colours of one kind of button. `behind` is the surface it lies on."""

    fill: str
    text: str
    hover: str
    behind: str
    focus: str
    disabled_fill: str
    disabled_text: str


LOOKS = {
    "main": Look(INK, "#ffffff", "#32506f", SKY, FOCUS, "#b9cbd9", "#4f6178"),
    "sky": Look("#eef4f9", INK, "#ffffff", SKY, FOCUS, "#dde9f2", "#60738a"),
    "snow": Look("#dfe9f2", INK, "#cbdbe9", SNOW, FOCUS, "#edf2f7", "#66788d"),
    "gold": Look(GOLD, INK, "#ffd07a", NIGHT, "#ffffff", "#46597a", "#c3d0e0"),
    "dialog": Look(INK, "#ffffff", "#32506f", SNOW, FOCUS, "#b9cbd9", "#4f6178"),
}


class Theme:
    """Sizes and fonts for the screen that the window is on.

    Sizes are given in pixels at 100% scaling. Windows and Linux leave scaling to the app, while
    macOS does it by itself.
    """

    def __init__(self, root: tk.Tk) -> None:
        is_mac = root.tk.call("tk", "windowingsystem") == "aqua"
        self._root = root
        self._scale = 1.0 if is_mac else max(1.0, root.winfo_fpixels("1i") / 96)
        families = {name.casefold() for name in font.families(root)}
        serif = next((name for name in SERIFS if name.casefold() in families), SERIFS[-1])
        sans = str(font.nametofont("TkDefaultFont", root).actual("family"))
        self.title = self._font(serif, 28)
        self.heading = self._font(serif, 22)
        self.brand = self._font(serif, 18, "bold")
        self.track = self._font(serif, 18, "bold")
        self.text = self._font(sans, 14)
        self.strong = self._font(sans, 14, "bold")
        self.link = self._font(sans, 14, underline=True)
        self._style_scrollbar()

    def px(self, size: float) -> int:
        return round(size * self._scale)

    def _font(
        self,
        family: str,
        size: int,
        weight: Literal["normal", "bold"] = "normal",
        underline: bool = False,
    ) -> font.Font:
        pixels = -self.px(size)  # tkinter reads a negative size as pixels.
        return font.Font(self._root, family=family, size=pixels, weight=weight, underline=underline)

    def _style_scrollbar(self) -> None:
        style = ttk.Style(self._root)
        style.theme_use("clam")  # The native themes on macOS and Windows ignore colours.
        thumb = "#a9bccd"
        style.configure(
            "Vertical.TScrollbar",
            background=thumb,
            troughcolor=SNOW,
            bordercolor=SNOW,
            lightcolor=thumb,
            darkcolor=thumb,
            arrowcolor=INK,
            arrowsize=self.px(14),
            width=self.px(14),
        )
        style.map("Vertical.TScrollbar", background=[("disabled", SNOW), ("active", FIELD_EDGE)])


def use_real_pixels() -> None:
    """Ask Windows not to stretch the window, which would blur it. Call before making a window."""
    if sys.platform == "win32":
        from ctypes import windll

        windll.shcore.SetProcessDpiAwareness(1)
