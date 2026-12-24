"""The person's own keys, kept in their config folder and never in the app's folder."""

import json
import os
import sys
import tempfile
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path

APP_FOLDER = "Common Ground"
FILE_NAME = "settings.json"
ENVIRONMENT = {"client_id": "SPOTIFY_CLIENT_ID", "lastfm_key": "LASTFM_API_KEY"}


@dataclass(frozen=True, slots=True)
class Settings:
    client_id: str = ""
    lastfm_key: str = field(default="", repr=False)

    @property
    def complete(self) -> bool:
        return bool(self.client_id and self.lastfm_key)


def config_dir_for(platform: str, env: Mapping[str, str], home: Path) -> Path:
    if platform == "win32":
        base = Path(env.get("APPDATA") or home / "AppData" / "Roaming")
    elif platform == "darwin":
        base = home / "Library" / "Application Support"
    else:
        # The XDG specification says to ignore a relative path.
        xdg = Path(env.get("XDG_CONFIG_HOME", ""))
        base = xdg if xdg.is_absolute() else home / ".config"
    return base / APP_FOLDER


def config_dir() -> Path:
    return config_dir_for(sys.platform, os.environ, Path.home())


def load() -> Settings:
    """Read the settings. Environment variables win, so developers need no file."""
    values = _read_file() | _read_environment()
    return Settings(**values)


def save(settings: Settings) -> None:
    """Write the settings, but never copy a key from the environment into the file."""
    in_file = _read_file()
    kept = {name: in_file.get(name, "") for name in set_by_environment()}
    write_private(config_dir() / FILE_NAME, json.dumps(asdict(settings) | kept, indent=2))


def set_by_environment() -> set[str]:
    """The names of the settings that a saved file cannot change."""
    return set(_read_environment())


def write_private(path: Path, text: str) -> None:
    """Replace a file so that nobody else can read it, not even while it is being written."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent)  # mkstemp gives owner-only access
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            file.write(text)
        os.replace(temporary, path)
    except OSError:
        os.unlink(temporary)
        raise


def _read_file() -> dict[str, str]:
    try:
        content = json.loads((config_dir() / FILE_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(content, dict):
        return {}
    return {name: value for name in ENVIRONMENT if isinstance(value := content.get(name), str)}


def _read_environment() -> dict[str, str]:
    return {name: value for name, key in ENVIRONMENT.items() if (value := os.environ.get(key))}
