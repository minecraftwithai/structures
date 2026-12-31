import time

import numpy as np
import pytest

from helpers.specs import made, spec
from structures.core.blocks.library import BlockLibrary
from structures.core.build.builder import build
from structures.core.build.grid import Grid
from structures.core.render.scene import SKY, Scene, draw
from structures.core.render.sheet import fit, plan, scene, sheet

RED = {"r": "minecraft:sand", "b": "minecraft:deepslate_tiles", "w": "stone"}
SAND, DARK = np.array([220, 210, 160]), np.array([54, 54, 56])


def bare(grid: Grid, library: BlockLibrary) -> Scene:
    return Scene(grid, library, np.ones(grid.size, dtype=np.bool_))


def has(image: np.ndarray, color: np.ndarray) -> bool:
    """Some pixel has this color in some light."""
    pixels = image[:, :, :3].reshape(-1, 3).astype(float)
    pixels = pixels[(pixels != np.array(SKY)).any(axis=1)]
    unit = pixels / np.linalg.norm(pixels, axis=1)[:, None]
    return bool((unit @ (color / np.linalg.norm(color)) > 0.9999).any())


@pytest.mark.parametrize(
    ("view", "front"),
    [
        ("south", (1, 1, 2)), ("north", (1, 1, 0)), ("east", (2, 1, 1)), ("west", (0, 1, 1)),
        ("top", (1, 2, 1)), ("south_east", (2, 2, 2)), ("south_west", (0, 2, 2)),
        ("north_west", (0, 2, 0)), ("north_east", (2, 2, 0)),
    ],
)  # fmt: skip
def test_the_block_in_front_hides_the_one_behind(
    library: BlockLibrary, view: str, front: tuple[int, int, int]
) -> None:
    grid = made(
        {"type": "box", "start": front, "end": [1, 1, 1], "block": "b"},
        {"type": "box", "start": [1, 1, 1], "end": [1, 1, 1], "block": "r"},
        size=(3, 3, 3), palette=RED,
    )  # fmt: skip
    image = draw(bare(grid, library), view, 16)
    assert has(image, DARK)
    assert not has(image, SAND)


def test_seams_are_closed(library: BlockLibrary) -> None:
    grid = made({"type": "box", "start": [0, 0, 0], "end": [2, 2, 2], "block": "w"},
                size=(3, 3, 3), palette=RED)  # fmt: skip
    image = draw(bare(grid, library), "south_east", 16)
    sky = (image[:, :, :3] == np.array(SKY)).all(axis=2)
    for row in sky:
        inside = np.flatnonzero(~row)
        assert not row[inside[0] : inside[-1] + 1].any()


def test_glass_shows_what_is_behind(library: BlockLibrary) -> None:
    grid = made({"type": "grid", "at": [0, 0, 0], "rows": ["r", "g"]}, size=(1, 1, 2),
                palette={"r": "sand", "g": "glass"})  # fmt: skip
    middle = draw(bare(grid, library), "south", 16)[8, 8, :3].astype(int)
    assert middle[0] < 220 * 0.8 + 5
    assert abs(middle - np.array([200, 220, 255]) * 0.8).max() > 5


def test_cut_shows_the_inside(library: BlockLibrary) -> None:
    grid = made(
        {"type": "box", "start": [0, 0, 0], "end": [4, 4, 4], "block": "w", "part": "shell"},
        {"type": "box", "start": [2, 1, 2], "end": [2, 1, 2], "block": "r"},
        size=(5, 5, 5), palette=RED,
    )  # fmt: skip
    assert not has(draw(bare(grid, library), "south_east", 16), SAND)
    shown = np.zeros(grid.size, dtype=np.bool_)
    shown[:, :, :3] = True
    assert has(draw(scene(grid, library, 0, shown=shown, front=2), "south_east", 16), SAND)
    assert has(plan(grid, library, 1, 16), SAND)


def test_sheet_is_always_the_same_and_fits(library: BlockLibrary) -> None:
    grid = build(spec({"type": "box", "start": [0, 0, 0], "end": [8, 8, 8], "block": "mix"})).grid
    first, again = sheet(grid, library, 0, (1,)), sheet(grid, library, 0, (1,))
    assert np.array_equal(first, again)
    assert first.shape[1] == 1500


def test_a_big_structure_fits_and_is_quick(library: BlockLibrary) -> None:
    grid = made({"type": "box", "start": [0, 0, 0], "end": [47, 47, 47], "block": "mix"},
                size=(48, 48, 48))  # fmt: skip
    start = time.perf_counter()
    image = sheet(grid, library, 0, (1, 10))
    assert time.perf_counter() - start < 10
    assert image.shape[0] < 3000
    assert fit(grid, "south_east", 700, 700) >= 4
