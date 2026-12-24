"""Puts the app's icon on the window."""

import sys
import tkinter as tk
from pathlib import Path

# PyInstaller keeps this path when the folder is bundled as common_ground/desktop/assets.
ASSETS = Path(__file__).parent / "assets"


def set_icon(root: tk.Tk) -> None:
    if sys.platform == "win32":
        # The .ico has a drawing for each size, so the taskbar and the title bar are both sharp.
        root.iconbitmap(default=str(ASSETS / "icon.ico"))
        return
    picture = tk.PhotoImage(master=root, file=ASSETS / "icon.png")
    if sys.platform != "darwin":
        picture = picture.subsample(4)  # Some Linux desktops refuse an icon of 1024 pixels.
    root.iconphoto(True, picture)
