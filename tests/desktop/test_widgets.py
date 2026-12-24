import pytest

from common_ground.desktop.widgets import vertical_part


@pytest.mark.parametrize(
    ("across", "down"), [(0, 5), (0, -5), (7, -300), (-7, 300)], ids=lambda value: str(value)
)
def test_touchpad_scroll_is_unpacked(across: int, down: int) -> None:
    packed = (across << 16) | (down & 0xFFFF)

    assert vertical_part(packed) == down
