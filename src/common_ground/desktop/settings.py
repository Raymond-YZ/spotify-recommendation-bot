"""The person's own settings, kept in their config folder and never in the app's folder."""

import json
import os
import sys
import tempfile
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path

APP_FOLDER = "Common Ground"
FILE_NAME = "settings.json"
CLIENT_ID_VARIABLE = "SPOTIFY_CLIENT_ID"


@dataclass(frozen=True, slots=True)
class Settings:
    client_id: str = ""

    @property
    def complete(self) -> bool:
        return bool(self.client_id)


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
    """Read the settings. The environment variable wins, so developers need no file."""
    return Settings(client_id_from_environment() or _read_file().client_id)


def save(settings: Settings) -> None:
    """Write the settings, unless they come from the environment and so can't be changed here."""
    if not client_id_from_environment():
        write_private(config_dir() / FILE_NAME, json.dumps(asdict(settings), indent=2))


def client_id_from_environment() -> str:
    return os.environ.get(CLIENT_ID_VARIABLE, "")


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


def _read_file() -> Settings:
    try:
        content = json.loads((config_dir() / FILE_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Settings()
    client_id = content.get("client_id") if isinstance(content, dict) else None
    return Settings(client_id) if isinstance(client_id, str) else Settings()
