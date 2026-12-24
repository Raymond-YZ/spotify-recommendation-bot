"""PyInstaller settings for the Windows and macOS apps. Build with: pyinstaller common-ground.spec"""

import sys
import tomllib
from pathlib import Path

VERSION = tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"]
ASSETS = "src/common_ground/desktop/assets"
ICON = f"{ASSETS}/icon.icns" if sys.platform == "darwin" else f"{ASSETS}/icon.ico"

analysis = Analysis(
    ["main.py"],
    pathex=["src"],
    datas=[(ASSETS, "common_ground/desktop/assets")],
)
exe = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    exclude_binaries=True,
    name="Common Ground",
    icon=ICON,
    console=False,
)
folder = COLLECT(exe, analysis.binaries, analysis.datas, name="Common Ground")

if sys.platform == "darwin":
    BUNDLE(
        folder,
        name="Common Ground.app",
        icon=ICON,
        version=VERSION,
        bundle_identifier="dev.raymond-yz.common-ground",
    )
