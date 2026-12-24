"""Uses the real window the way a person does."""

import time
import tkinter as tk
from collections.abc import Callable

from common_ground.desktop import settings
from common_ground.desktop.app import App, Connect
from common_ground.desktop.settings_dialog import SettingsDialog


class Window:
    def __init__(self, root: tk.Tk, connect: Connect) -> None:
        self.root = root
        self.opened: list[str] = []
        self.app = App(root, settings.load(), connect, open_url=self.opened.append)
        root.update()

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


def texts(widget: tk.Misc) -> list[str]:
    own = [str(widget.cget("text"))] if isinstance(widget, tk.Label) else []
    return own + [text for child in widget.winfo_children() for text in texts(child)]


def dialogs(root: tk.Tk) -> list[SettingsDialog]:
    return [child for child in root.winfo_children() if isinstance(child, SettingsDialog)]
