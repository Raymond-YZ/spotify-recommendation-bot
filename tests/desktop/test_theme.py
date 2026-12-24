import pytest

from common_ground.desktop.theme import (
    ERROR,
    INK,
    LOOKS,
    NIGHT,
    NIGHT_ERROR,
    SKY,
    SNOW,
    SOFT,
    Look,
)


def luminance(colour: str) -> float:
    def linear(part: str) -> float:
        value = int(part, 16) / 255
        return value / 12.92 if value <= 0.04045 else float(((value + 0.055) / 1.055) ** 2.4)

    red, green, blue = (linear(colour[i : i + 2]) for i in (1, 3, 5))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: str, other: str) -> float:
    dark, light = sorted((luminance(one), luminance(other)))
    return (light + 0.05) / (dark + 0.05)


TEXT = [(INK, SKY), (INK, SNOW), (SOFT, SNOW), (SOFT, SKY), (ERROR, SKY), (ERROR, SNOW)]
NIGHT_TEXT = [("#ffffff", NIGHT), (NIGHT_ERROR, NIGHT)]


@pytest.mark.parametrize(("text", "background"), TEXT + NIGHT_TEXT)
def test_text_is_readable(text: str, background: str) -> None:
    assert contrast(text, background) >= 4.5


@pytest.mark.parametrize("look", LOOKS.values(), ids=LOOKS.keys())
def test_buttons_are_readable_in_every_state(look: Look) -> None:
    assert contrast(look.text, look.fill) >= 4.5
    assert contrast(look.text, look.hover) >= 4.5
    assert contrast(look.disabled_text, look.disabled_fill) >= 3
    assert contrast(look.focus, look.behind) >= 3
