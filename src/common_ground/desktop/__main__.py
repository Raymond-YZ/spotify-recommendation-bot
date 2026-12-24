"""Starts the desktop app."""

import argparse
import tkinter as tk
import webbrowser
from collections.abc import Callable, Sequence

from common_ground.desktop import settings
from common_ground.desktop.app import App
from common_ground.desktop.auth import SignIn
from common_ground.desktop.connection import Connection
from common_ground.desktop.settings import Settings
from common_ground.desktop.theme import use_real_pixels


def connect(settings: Settings, on_waiting: Callable[[bool], None]) -> Connection:
    return Connection(settings, SignIn(settings.client_id, on_waiting=on_waiting))


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="common-ground")
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="open the window, close it and exit, to prove that a packaged app starts",
    )
    smoke_test = parser.parse_args(arguments).smoke_test

    use_real_pixels()
    root = tk.Tk(className="Common Ground")
    if smoke_test:
        app = App(root, Settings("smoke", "test"), connect, webbrowser.open)
        root.update()
        app.close()
        return
    App(root, settings.load(), connect, webbrowser.open)
    root.mainloop()


if __name__ == "__main__":
    main()
