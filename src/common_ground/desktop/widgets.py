"""The few widgets that tkinter lacks, or draws differently on each platform."""

import math
import tkinter as tk
from collections.abc import Callable
from tkinter import font, ttk

from common_ground.desktop.theme import FIELD_EDGE, FOCUS, INK, LOOKS, SNOW, Theme

type Event = tk.Event[tk.Misc]


class Button(tk.Label):
    """A button drawn as a label, because the native one ignores its colours on macOS."""

    def __init__(
        self,
        parent: tk.Misc,
        theme: Theme,
        text: str,
        command: Callable[[], object],
        look: str,
    ) -> None:
        self._look = LOOKS[look]
        super().__init__(
            parent,
            text=text,
            font=theme.strong,
            padx=theme.px(14),
            pady=theme.px(7),
            borderwidth=0,
            highlightthickness=theme.px(3),
            highlightbackground=self._look.behind,
            highlightcolor=self._look.focus,
            disabledforeground=self._look.disabled_text,
        )
        self._command = command
        self.show(text, enabled=True)
        make_pressable(self, self.invoke)
        self.bind("<Enter>", lambda _: self._paint(self._look.hover))
        self.bind("<Leave>", lambda _: self._paint(self._look.fill))

    @property
    def enabled(self) -> bool:
        return str(self.cget("state")) != "disabled"

    def invoke(self) -> None:
        if self.enabled:
            self._command()

    def show(self, text: str, enabled: bool) -> None:
        self.configure(
            text=text,
            state="normal" if enabled else "disabled",
            cursor="hand2" if enabled else "arrow",
            takefocus=enabled,
        )
        self._paint(self._look.fill)

    def _paint(self, fill: str) -> None:
        self.configure(
            foreground=self._look.text,
            background=fill if self.enabled else self._look.disabled_fill,
        )


class Link(tk.Label):
    def __init__(
        self, parent: tk.Misc, theme: Theme, text: str, command: Callable[[], object]
    ) -> None:
        background = str(parent.cget("background"))
        super().__init__(
            parent,
            text=text,
            font=theme.link,
            foreground=INK,
            background=background,
            cursor="hand2",
            takefocus=True,
            padx=theme.px(4),
            pady=theme.px(4),
            borderwidth=0,
            highlightthickness=theme.px(3),
            highlightbackground=background,
            highlightcolor=FOCUS,
        )
        self.bind("<Enter>", lambda _: self.configure(foreground=FOCUS))
        self.bind("<Leave>", lambda _: self.configure(foreground=INK))
        make_pressable(self, command)


REPEAT_MS = 700
"""Key presses this close together count as one held key. Most keyboards wait 500 ms or less before they repeat a key."""


def make_pressable(widget: tk.Label, press: Callable[[], object]) -> None:
    """Let a label be pressed with the mouse, Enter or the space bar, as a button can."""

    last_key = -math.inf

    def on_key(event: Event) -> str:
        nonlocal last_key
        repeated = 0 <= event.time - last_key < REPEAT_MS
        last_key = event.time
        if not repeated:
            press()
        return "break"

    def on_release(event: Event) -> None:
        # Dragging off a button before letting go is how people change their mind.
        if 0 <= event.x < widget.winfo_width() and 0 <= event.y < widget.winfo_height():
            press()

    for key in ("<Return>", "<KP_Enter>", "<space>"):
        widget.bind(key, on_key)
    widget.bind("<Button-1>", lambda _: widget.focus_set())
    widget.bind("<ButtonRelease-1>", on_release)
    # Like a held key, a double click could undo what it did, once a button turns into Cancel.
    widget.bind("<Double-ButtonRelease-1>", lambda _: None)


class Text(tk.Label):
    """Left-aligned text that wraps to the width it is given."""

    def __init__(self, parent: tk.Misc, text: str, text_font: font.Font, colour: str = INK) -> None:
        super().__init__(
            parent,
            text=text,
            font=text_font,
            foreground=colour,
            background=str(parent.cget("background")),
            anchor="w",
            justify="left",
            padx=0,
            pady=0,
            borderwidth=0,
        )
        self.bind("<Configure>", lambda event: self.configure(wraplength=event.width))


class Field(tk.Entry):
    def __init__(self, parent: tk.Misc, theme: Theme) -> None:
        super().__init__(
            parent,
            font=theme.text,
            foreground=INK,
            background="#ffffff",
            disabledforeground="#4f6178",
            disabledbackground="#e6eff6",
            insertbackground=INK,
            selectbackground="#b9d3ea",
            selectforeground=INK,
            relief="flat",
            borderwidth=theme.px(7),
            highlightthickness=theme.px(2),
            highlightbackground=FIELD_EDGE,
            highlightcolor=FOCUS,
        )


class ScrollArea(tk.Frame):
    """A frame that scrolls. Put widgets in `inside`."""

    def __init__(self, parent: tk.Misc, theme: Theme) -> None:
        super().__init__(parent, background=SNOW)
        self._line = theme.px(48)
        self._canvas = tk.Canvas(
            self, background=SNOW, highlightthickness=0, borderwidth=0, yscrollincrement=1
        )
        bar = ttk.Scrollbar(self, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=bar.set)
        self.inside = tk.Frame(self._canvas, background=SNOW)
        window = self._canvas.create_window(0, 0, anchor="nw", window=self.inside)
        bar.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)
        self._canvas.bind(
            "<Configure>", lambda event: self._canvas.itemconfigure(window, width=event.width)
        )
        self.inside.bind("<Configure>", self._fit)
        self._listen()

    def to_top(self) -> None:
        self._canvas.yview_moveto(0)

    def _fit(self, event: Event) -> None:
        self._canvas.configure(scrollregion=(0, 0, event.width, event.height))

    def _listen(self) -> None:
        """Listen on the whole window, so that scrolling works wherever the pointer or focus is."""
        line, canvas = self._line, self._canvas
        self._scroll_on("<MouseWheel>", self._wheel_pixels)
        self._scroll_on("<Button-4>", lambda _: -line)
        self._scroll_on("<Button-5>", lambda _: line)
        self._scroll_on("<Up>", lambda _: -line)
        self._scroll_on("<Down>", lambda _: line)
        self._scroll_on("<Prior>", lambda _: line - canvas.winfo_height())
        self._scroll_on("<Next>", lambda _: canvas.winfo_height() - line)
        if tk.TkVersion >= 9:
            self._scroll_on("<TouchpadScroll>", lambda event: -vertical_part(event.delta))
        self.winfo_toplevel().bind("<FocusIn>", self._reveal, add="+")

    def _scroll_on(self, sequence: str, pixels: Callable[[Event], int]) -> None:
        self.winfo_toplevel().bind(sequence, lambda event: self._scroll(pixels(event)), add="+")

    def _scroll(self, pixels: int) -> None:
        if self.inside.winfo_height() > self._canvas.winfo_height():
            self._canvas.yview_scroll(pixels, "units")

    def _wheel_pixels(self, event: Event) -> int:
        """One notch is 120, except in Tk 8 on macOS, where it is 1."""
        notches = event.delta / 120 if abs(event.delta) >= 120 else event.delta
        return -round(notches * self._line)

    def _reveal(self, event: Event) -> None:
        """Scroll to what the keyboard focus moved to."""
        if not str(event.widget).startswith(f"{self.inside}."):
            return
        top = event.widget.winfo_rooty() - self._canvas.winfo_rooty()
        below = top + event.widget.winfo_height() - self._canvas.winfo_height()
        margin = self._line // 2
        if top < 0:
            self._scroll(top - margin)
        elif below > 0:
            self._scroll(below + margin)


def vertical_part(delta: int) -> int:
    """Tk 9 packs a touchpad's two directions into one number, the vertical one lowest."""
    low = delta & 0xFFFF
    return low - 0x10000 if low >= 0x8000 else low
