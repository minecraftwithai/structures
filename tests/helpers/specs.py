"""Short ways to write specs."""

from typing import Any

from structures.core.build.builder import build
from structures.core.build.grid import Grid
from structures.domain.spec import StructureSpec

PALETTE = {
    "w": "stone_bricks", "k": "cracked_stone_bricks", "p": "oak_planks", "f": "oak_fence",
    "s": "oak_stairs", "e": "oak_stairs[facing=east]", "t": "oak_slab", "g": "glass_pane",
    "d": "oak_door[facing=south]", "c": "chest[facing=south]", "v": "vine", "q": "cobblestone_wall",
    "mix": {"stone": 1, "andesite": 1},
}  # fmt: skip

HOUSE: dict[str, Any] = {
    "name": "house", "size": [9, 9, 9],
    "palette": PALETTE,
    "steps": [
        {"id": "floor", "type": "box", "start": [1, 0, 1], "end": [7, 0, 7], "block": "p"},
        {"id": "walls", "type": "box", "start": [1, 1, 1], "end": [7, 3, 7], "block": "w",
         "part": "walls", "inside": "air"},
        {"id": "door", "type": "grid", "at": [4, 1, 7], "rows": ["d"]},
        {"id": "roof", "type": "roof", "start": [1, 4, 1], "end": [7, 7], "block": "s",
         "top": "p", "gable": "p"},
        {"id": "chest", "type": "grid", "at": [2, 1, 2], "rows": ["c"]},
    ],
    "contents": [{"at": [2, 1, 2], "loot": "chests/simple_dungeon"}],
    "entities": [{"id": "minecraft:cat", "at": [4, 1, 4], "nbt": "{Tame:1b}"}],
}  # fmt: skip


def spec(
    *steps: dict[str, Any], size: tuple[int, int, int] = (9, 9, 9), **more: Any
) -> StructureSpec:
    data = {"name": "test", "size": size, "palette": PALETTE, "steps": steps} | more
    return StructureSpec.model_validate(data)


def made(*steps: dict[str, Any], size: tuple[int, int, int] = (9, 9, 9), **more: Any) -> Grid:
    return build(spec(*steps, size=size, **more)).grid


def look(grid: Grid, x: int, y: int, z: int) -> str:
    """The block at a place, without 'minecraft:'; '' where the terrain stays."""
    state = grid.at((x, y, z))
    return str(state).removeprefix("minecraft:") if state else ""
