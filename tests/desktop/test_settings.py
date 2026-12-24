import json
import stat
import sys
from pathlib import Path

import pytest

from common_ground.desktop import settings
from common_ground.desktop.settings import Settings

HOME = Path("/home/etta")


pytestmark = pytest.mark.usefixtures("config_folder")


@pytest.mark.parametrize(
    ("platform", "env", "expected"),
    [
        ("win32", {"APPDATA": "/roaming"}, Path("/roaming/Common Ground")),
        ("win32", {}, HOME / "AppData/Roaming/Common Ground"),
        ("darwin", {}, HOME / "Library/Application Support/Common Ground"),
        ("linux", {"XDG_CONFIG_HOME": "/xdg"}, Path("/xdg/Common Ground")),
        ("linux", {}, HOME / ".config/Common Ground"),
        ("linux", {"XDG_CONFIG_HOME": "relative"}, HOME / ".config/Common Ground"),
    ],
)
def test_each_platform_has_its_config_folder(
    platform: str, env: dict[str, str], expected: Path
) -> None:
    assert settings.config_dir_for(platform, env, HOME) == expected


def test_saved_settings_load_again() -> None:
    settings.save(Settings("client"))

    assert settings.load() == Settings("client")


def test_first_run_has_no_settings() -> None:
    assert not settings.load().complete


def test_a_client_id_is_all_it_needs() -> None:
    assert Settings("client").complete


def test_a_file_from_before_with_a_lastfm_key_still_loads(config_folder: Path) -> None:
    config_folder.mkdir()
    (config_folder / "settings.json").write_text('{"client_id": "client", "lastfm_key": "key"}')

    assert settings.load() == Settings("client")


@pytest.mark.parametrize("content", ["{", "[]", "null", '{"client_id": 3}', "\ud800"])
def test_corrupt_file_counts_as_no_settings(config_folder: Path, content: str) -> None:
    config_folder.mkdir()
    (config_folder / "settings.json").write_bytes(content.encode("utf-8", "surrogatepass"))

    assert settings.load() == Settings("")


def test_environment_wins_over_the_file(monkeypatch: pytest.MonkeyPatch) -> None:
    settings.save(Settings("from file"))
    monkeypatch.setenv("SPOTIFY_CLIENT_ID", "from environment")

    assert settings.load() == Settings("from environment")
    assert settings.client_id_from_environment() == "from environment"


def test_saving_keeps_environment_values_out_of_the_file(monkeypatch: pytest.MonkeyPatch) -> None:
    settings.save(Settings("from file"))
    monkeypatch.setenv("SPOTIFY_CLIENT_ID", "from environment")
    settings.save(Settings("from environment"))
    monkeypatch.delenv("SPOTIFY_CLIENT_ID")

    assert settings.load() == Settings("from file")


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no owner-only file mode")
def test_file_is_readable_only_by_its_owner(config_folder: Path) -> None:
    settings.save(Settings("client"))
    settings.save(Settings("another client"))

    file = config_folder / "settings.json"
    assert stat.S_IMODE(file.stat().st_mode) == 0o600
    assert stat.S_IMODE(config_folder.stat().st_mode) == 0o700
    assert json.loads(file.read_text())["client_id"] == "another client"
    assert list(config_folder.iterdir()) == [file]
