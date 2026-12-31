"""The sheet the AI looks at: outside, inside and floor by floor (SPEC-005)."""

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from structures.core.blocks.library import BlockLibrary, Looks
from structures.core.build.grid import Grid
from structures.core.render.font import text_mask
from structures.core.render.scene import CORNERS, SKY, Scene, draw, solid_box
from structures.domain.base import IVec3, RGBAImage

WIDTH = 1500
GAP = 12
TEXT_SCALE = 3
_INK = (28, 32, 40)
_GROUND = (112, 142, 82)
_MARKS = ((230, 60, 160), (250, 170, 40), (70, 90, 230), (240, 70, 50), (40, 200, 200))
MARK_NAMES = ("pink", "orange", "blue", "red", "teal")
_BORDER = 2
_BIGGEST = 48
_SMALLEST = 4


def scene(  # noqa: PLR0913
    grid: Grid,
    library: BlockLibrary,
    ground: int,
    *,
    shown: NDArray[np.bool_] | None = None,
    terrain: bool = True,
    people: bool = True,
    front: int | None = None,
) -> Scene:
    """The structure with a strip of ground, a player for scale and marks for the creatures.

    ``front`` is the last z with ground and people, for a view of the structure cut open.
    """
    visible = np.ones(grid.size, dtype=np.bool_) if shown is None else shown
    extras: dict[IVec3, Looks] = {}
    wide, _, deep = grid.size
    last = deep + _BORDER if front is None else front + 1
    if terrain:
        earth = _plain((0, 0, 0), (1, 1, 1), _GROUND)
        for x in range(-_BORDER, wide + _BORDER):
            for z in range(-_BORDER, last):
                inside = 0 <= x < wide and 0 <= z < deep
                if not inside or (visible[x, ground, z] and grid.cells[x, ground, z] == -1):
                    extras[x, ground, z] = earth
    if people:
        legs = Looks((*solid_box((0.25, 0, 0.35), (0.75, 0.75, 0.65), (62, 58, 130)),
                      *solid_box((0.25, 0.75, 0.35), (0.75, 1, 0.65), (0, 150, 150))),
                     frozenset(), full=False)  # fmt: skip
        head = Looks((*solid_box((0.25, 0, 0.35), (0.75, 0.4, 0.65), (0, 150, 150)),
                      *solid_box((0.25, 0.4, 0.25), (0.75, 0.85, 0.75), (190, 140, 110))),
                     frozenset(), full=False)  # fmt: skip
        for x, z in ((wide, deep), (-1, -1)):
            if z >= last:
                continue
            extras[x, ground + 1, z] = legs
            extras[x, ground + 2, z] = head
    for index, item in enumerate(grid.entities):
        x, y, z = (int(np.floor(value)) for value in item.at)
        color = _MARKS[index % len(_MARKS)]
        mark = _plain((0.3, 0, 0.3), (0.7, 1, 0.7), color)
        for cell in ((x, y, z), (x, y + 1, z)):
            state = grid.at(cell)
            in_view = all(0 <= v < s for v, s in zip(cell, grid.size, strict=True))
            if in_view and visible[cell] and (state is None or state.path == "air"):
                extras[cell] = mark
    return Scene(grid, library, visible, extras)


def _plain(
    start: tuple[float, float, float], end: tuple[float, float, float], color: tuple[int, ...]
) -> Looks:
    whole = start == (0, 0, 0) and end == (1, 1, 1)
    sides = frozenset({"north", "south", "east", "west", "up", "down"}) if whole else frozenset()
    return Looks(solid_box(start, end, color), sides, full=whole)


def plan(grid: Grid, library: BlockLibrary, level: int, pixels: int) -> RGBAImage:
    """A floor seen from above, cut at the height of the head; lower layers are darker."""
    shown = np.zeros(grid.size, dtype=np.bool_)
    shown[:, : level + 2] = True
    made = scene(grid, library, 0, shown=shown, terrain=False, people=False)
    light = np.array([1.0, 0.92, 0.62, 0.4])
    made.dim = lambda heights: light[np.clip(level + 1 - heights, 0, len(light) - 1)]
    return draw(made, "top", pixels)


def fit(grid: Grid, view: str, width: int, height: int) -> int:
    """The largest size of a block with which a view fits."""
    wide, tall, deep = (side + 2 * _BORDER for side in grid.size)
    if view in CORNERS:
        across, down = (wide + deep) / 2, (wide + deep) / 4 + tall * 0.62
    elif view == "top":
        across, down = wide, deep
    else:
        across, down = (wide if view in {"north", "south"} else deep), tall
    best = int(min(width / across, height / down))
    return max(min(best, _BIGGEST) // 4 * 4 if view in CORNERS else min(best, _BIGGEST), _SMALLEST)


def sheet(grid: Grid, library: BlockLibrary, ground: int, floors: Sequence[int]) -> RGBAImage:
    """Outside from two corners, cut open, and the plan of each floor."""
    column = (WIDTH - GAP) // 2
    middle = grid.size[2] // 2
    cut = np.zeros(grid.size, dtype=np.bool_)
    cut[:, :, : middle + 1] = True
    size = fit(grid, "south_east", column, 760)
    size = max(size, 8)
    outside = scene(grid, library, ground)
    pictures = [
        ("FROM SOUTH EAST", draw(outside, "south_east", size)),
        ("FROM NORTH WEST", draw(outside, "north_west", size)),
        (f"CUT AT Z {middle}, FROM SOUTH EAST", draw(
            scene(grid, library, ground, shown=cut, front=middle), "south_east", size)),
        ("SOUTH SIDE", draw(outside, "south", fit(grid, "south", column, 760))),
    ]  # fmt: skip
    count = min(max(len(floors), 2), 4)
    narrow = (WIDTH - GAP * (count - 1)) // count
    plans = [
        (f"FLOOR Y {level}, NORTH UP", plan(grid, library, level, fit(grid, "top", narrow, 700)))
        for level in floors
    ]
    rows = [_row(pictures[:2], column), _row(pictures[2:], column)]
    rows += [_row(plans[index : index + count], narrow) for index in range(0, len(plans), count)]
    return np.concatenate([part for row in rows for part in (row, _blank(GAP, row.shape[1]))])


def _blank(height: int, width: int) -> RGBAImage:
    image = np.zeros((height, width, 4), dtype=np.uint8)
    image[:] = (*SKY, 255)
    return image


def _row(pictures: Sequence[tuple[str, RGBAImage]], width: int) -> RGBAImage:
    head = 5 * TEXT_SCALE + 10
    tall = max(image.shape[0] for _, image in pictures) + head
    row = _blank(tall, WIDTH)
    for index, (title, image) in enumerate(pictures):
        left = index * (width + GAP)
        ink = text_mask(title, TEXT_SCALE)[:, : width - 8]
        area = row[5 : 5 + ink.shape[0], left + 4 : left + 4 + ink.shape[1]]
        area[ink[:, : area.shape[1]]] = (*_INK, 255)
        shown = image[:, : min(image.shape[1], WIDTH - left)]
        inset = max((width - shown.shape[1]) // 2, 0)
        shown = shown[:, : WIDTH - left - inset]
        row[head : head + shown.shape[0], left + inset : left + inset + shown.shape[1]] = shown
    return row
