"""The strip of winter landscape between the form and the playlist."""

import tkinter as tk

from common_ground.desktop.theme import FAR_HILL, GOLD, ROADS, SKY, SNOW, Theme

HEIGHT = 96
WALLS = ("#b05a4c", "#4a6f98", "#b98a45")
MEETING_WALL = "#34506f"
ROOF_EDGE = "#8fa9bf"
FIR = "#5d7f93"

type Point = tuple[float, float]


class Scene(tk.Canvas):
    """Three houses whose roads meet at a fourth. It is only decoration.

    The hill and the houses stay at the top. The roads run down through any height that is left.
    """

    def __init__(self, parent: tk.Misc, theme: Theme) -> None:
        super().__init__(
            parent, height=theme.px(HEIGHT), background=SKY, highlightthickness=0, borderwidth=0
        )
        self._px = theme.px
        self.bind("<Configure>", lambda event: self._draw(event.width, event.height))

    def _draw(self, width: int, height: int) -> None:
        self.delete("all")
        self._hill(width, height, FAR_HILL, (26, 10, 30, 14))
        self._hill(width, height, SNOW, (50, 34, 40, 46))
        homes = [(width * 0.16, 48), (width * 0.34, 42), (width * 0.82, 46)]
        meeting = width * 0.56, height - self._px(12 if height < self._px(HEIGHT * 2) else 60)
        for (x, y), road in zip(homes, ROADS, strict=True):
            self._road((x, self._px(y + 10)), meeting, road)
        for (x, y), wall in zip(homes, WALLS, strict=True):
            self._house(x, self._px(y), 0.75, wall)
        self._house(meeting[0], meeting[1] - self._px(6), 0.95, MEETING_WALL)
        for x, y, size in ((0.05, 60, 1.0), (0.085, 66, 0.7), (0.68, 56, 0.8), (0.94, 64, 1.0)):
            self._fir(width * x, self._px(y), size)

    def _hill(self, width: int, height: int, colour: str, ridge: tuple[int, ...]) -> None:
        step = width / (len(ridge) - 1)
        top: list[Point] = [(step * index, self._px(y)) for index, y in enumerate(ridge)]
        low = height + 1
        corners: list[Point] = [(width, low), (width, low), (0, low), (0, low)]
        # A repeated point makes a sharp corner in a smooth shape.
        points = [top[0], *top, top[-1], *corners]
        self.create_polygon(points, fill=colour, outline="", smooth=True)

    def _road(self, start: Point, end: Point, colour: str) -> None:
        (x1, y1), (x2, y2) = start, end
        halfway = (y1 + y2) / 2
        turns: list[Point] = [start, (x1, halfway), (x2, halfway), end]
        if y2 - y1 < self._px(HEIGHT):
            turns = [start, (x1, y2), ((x1 + x2) / 2, y2), end]
        self.create_line(turns, fill=colour, width=self._px(4), smooth=True)

    def _house(self, x: float, y: float, size: float, wall: str) -> None:
        def at(across: float, down: float) -> Point:
            return x + self._px(across * size), y + self._px(down * size)

        self.create_rectangle(at(-22, -10), at(22, 14), fill=wall, width=0)
        roof = [at(-29, -8), at(0, -32), at(29, -8)]
        self.create_polygon(roof, fill="#ffffff", outline=ROOF_EDGE)
        self.create_rectangle(at(-14, -5), at(-3, 6), fill=GOLD, width=0)
        self.create_rectangle(at(3, -5), at(14, 6), fill=GOLD, width=0)

    def _fir(self, x: float, y: float, size: float) -> None:
        for half, bottom, top in ((13, 0, -16), (9, -10, -26)):
            side, foot = self._px(half * size), y + self._px(bottom * size)
            tip = (x, y + self._px(top * size))
            self.create_polygon((x - side, foot), (x + side, foot), tip, fill=FIR, outline="")
