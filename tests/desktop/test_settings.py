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
    settings.save(Settings("client", "key"))

    assert settings.load() == Settings("client", "key")


def test_first_run_has_no_settings() -> None:
    assert not settings.load().complete


def test_one_missing_key_is_not_complete() -> None:
    assert not Settings("client", "").complete
    assert Settings("client", "key").complete


@pytest.mark.parametrize("content", ["{", "[]", "null", '{"client_id": 3}', "\ud800"])
def test_corrupt_file_counts_as_no_settings(config_folder: Path, content: str) -> None:
    config_folder.mkdir()
    (config_folder / "settings.json").write_bytes(content.encode("utf-8", "surrogatepass"))

    assert settings.load() == Settings("", "")


def test_environment_wins_over_the_file(monkeypatch: pytest.MonkeyPatch) -> None:
    settings.save(Settings("from file", "from file"))
    monkeypatch.setenv("LASTFM_API_KEY", "from environment")

    assert settings.load() == Settings("from file", "from environment")
    assert settings.set_by_environment() == {"lastfm_key"}


def test_saving_keeps_environment_keys_out_of_the_file(monkeypatch: pytest.MonkeyPatch) -> None:
    settings.save(Settings("old", "from file"))
    monkeypatch.setenv("LASTFM_API_KEY", "from environment")
    settings.save(Settings("new", "from environment"))
    monkeypatch.delenv("LASTFM_API_KEY")

    assert settings.load() == Settings("new", "from file")


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no owner-only file mode")
def test_file_is_readable_only_by_its_owner(config_folder: Path) -> None:
    settings.save(Settings("client", "key"))
    settings.save(Settings("client", "another key"))

    file = config_folder / "settings.json"
    assert stat.S_IMODE(file.stat().st_mode) == 0o600
    assert stat.S_IMODE(config_folder.stat().st_mode) == 0o700
    assert json.loads(file.read_text())["lastfm_key"] == "another key"
    assert list(config_folder.iterdir()) == [file]


def test_keys_stay_out_of_the_printed_form() -> None:
    assert "secret" not in repr(Settings("client", "secret"))
