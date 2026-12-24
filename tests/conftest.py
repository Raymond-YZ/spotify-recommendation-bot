import gc
import tkinter as tk
from collections.abc import Iterator
from contextlib import suppress
from pathlib import Path

import pytest

from common_ground.desktop import settings

# Tests leave many closed windows behind. Python could clean one up on a later test's worker thread,
# where deleting its fonts would wait for ever.
gc.disable()


@pytest.fixture
def config_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep tests away from the real settings of whoever runs them."""
    monkeypatch.setattr(settings, "config_dir", lambda: tmp_path / "config")
    monkeypatch.setattr("common_ground.desktop.auth.config_dir", lambda: tmp_path / "config")
    for variable in settings.ENVIRONMENT.values():
        monkeypatch.delenv(variable, raising=False)
    return tmp_path / "config"


@pytest.fixture
def root() -> Iterator[tk.Tk]:
    try:
        root = tk.Tk()
    except tk.TclError as error:
        pytest.skip(f"No display: {error}")
    yield root
    with suppress(tk.TclError):  # A test may have closed the window already.
        root.destroy()
