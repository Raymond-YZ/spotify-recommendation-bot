"""Draws the app icon: a lit house in the snow, where three roads meet.

Run it with `uv run python scripts/make_icon.py` after changing the drawing.
"""

from pathlib import Path

from PIL import Image, ImageDraw

ASSETS = Path(__file__).parent.parent / "src" / "common_ground" / "desktop" / "assets"
SIZE = 1024
DETAIL = 4
"""Drawn this many times larger, then scaled down, because Pillow draws hard edges."""

SKY_TOP, SKY_LOW = (150, 189, 220), (227, 237, 245)
FAR_HILL, SNOW, SNOW_EDGE = "#c3d7e7", "#f8fbfd", "#8fa9bf"
WALL, WINDOW, INK = "#34506f", "#f3b63f", "#1b2c42"
ROADS = ("#b23a2e", "#2a62a5", "#b07a12")

Point = tuple[float, float]


class Drawing:
    """Draws in the coordinates of the finished icon."""

    def __init__(self) -> None:
        self.image = _sky()
        self._draw = ImageDraw.Draw(self.image)

    def shape(self, points: list[Point], colour: str) -> None:
        self._draw.polygon([(x * DETAIL, y * DETAIL) for x, y in points], fill=colour)

    def box(self, left: float, top: float, right: float, bottom: float, colour: str) -> None:
        self.shape([(left, top), (right, top), (right, bottom), (left, bottom)], colour)

    def line(self, points: list[Point], start: float, end: float, colour: str) -> None:
        """A line that changes from one width to another, made of dots.

        Pillow's own lines show gaps at the joints and have one width.
        """
        for index, (x, y) in enumerate(points):
            width = start + (end - start) * index / len(points)
            x, y, radius = x * DETAIL, y * DETAIL, width / 2 * DETAIL
            self._draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=colour)


def _sky() -> Image.Image:
    column = Image.new("RGB", (1, SIZE))
    for y in range(SIZE):
        part = min(1.0, y / (SIZE * 0.62))
        mixed = [round(a + (b - a) * part) for a, b in zip(SKY_TOP, SKY_LOW, strict=True)]
        column.putpixel((0, y), (mixed[0], mixed[1], mixed[2]))
    return column.resize((SIZE * DETAIL, SIZE * DETAIL))


def curve(start: Point, pull_1: Point, pull_2: Point, end: Point) -> list[Point]:
    """Points on a cubic Bézier curve, close enough together to draw it with dots."""
    steps = 600
    points: list[Point] = []
    for step in range(steps + 1):
        t = step / steps
        weights = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t**2 * (1 - t), t**3)
        anchors = (start, pull_1, pull_2, end)
        x = sum(weight * anchor[0] for weight, anchor in zip(weights, anchors, strict=True))
        y = sum(weight * anchor[1] for weight, anchor in zip(weights, anchors, strict=True))
        points.append((x, y))
    return points


def draw_icon() -> Image.Image:
    drawing = Drawing()
    draw_hills(drawing)
    draw_roads(drawing)
    draw_house(drawing)
    return _rounded(drawing.image.resize((SIZE, SIZE), Image.Resampling.LANCZOS))


def draw_hills(drawing: Drawing) -> None:
    far = curve((0, 500), (260, 380), (520, 540), (1024, 400))
    near = curve((0, 640), (300, 530), (724, 530), (1024, 640))
    drawing.shape([*far, (1024, 1024), (0, 1024)], FAR_HILL)
    drawing.shape([*near, (1024, 1024), (0, 1024)], SNOW)


def draw_roads(drawing: Drawing) -> None:
    """The roads get wider towards the viewer, so that they lie on the snow."""
    door = (512.0, 640.0)
    left, middle, right = ROADS
    drawing.line(curve((-60, 850), (200, 850), (512, 830), door), 92, 48, left)
    drawing.line(curve((1084, 850), (824, 850), (512, 830), door), 92, 48, right)
    drawing.line(curve((400, 1090), (420, 930), (512, 900), door), 124, 48, middle)


def draw_house(drawing: Drawing) -> None:
    drawing.box(280, 390, 744, 656, WALL)
    roof: list[Point] = [(512, 130), (836, 400), (188, 400)]
    drawing.line(_outline(roof), 44, 44, SNOW_EDGE)
    drawing.line(_outline(roof), 24, 24, SNOW)
    drawing.shape(roof, SNOW)
    drawing.box(384, 462, 640, 600, WINDOW)
    drawing.box(501, 462, 523, 600, WALL)


def _outline(corners: list[Point]) -> list[Point]:
    points: list[Point] = []
    for (x1, y1), (x2, y2) in zip(corners, [*corners[1:], corners[0]], strict=True):
        points += [(x1 + (x2 - x1) * i / 400, y1 + (y2 - y1) * i / 400) for i in range(401)]
    return points


def _rounded(image: Image.Image) -> Image.Image:
    mask = Image.new("L", (SIZE * DETAIL, SIZE * DETAIL))
    edge = SIZE * DETAIL - 1
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, edge, edge), radius=228 * DETAIL, fill=255)
    rounded = image.convert("RGBA")
    rounded.putalpha(mask.resize((SIZE, SIZE), Image.Resampling.LANCZOS))
    return rounded


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    icon = draw_icon()
    icon.save(ASSETS / "icon.png", optimize=True)
    icon.save(ASSETS / "icon.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
    icon.save(ASSETS / "icon.icns")


if __name__ == "__main__":
    main()
