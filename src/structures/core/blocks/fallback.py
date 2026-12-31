"""Blocks the game draws with code and not with a model: fluids, chests, beds, signs, heads.

Simple shapes with the closest texture. They only have to be recognized in a picture.
"""

from collections.abc import Callable, Iterator, Sequence

import numpy as np

from structures.core.blocks.faces import DIRECTIONS, Face, corners, facing, flat_uv, rotation
from structures.domain.base import RGBAImage
from structures.domain.block import BlockState

type Texture = Callable[[str], RGBAImage]

_WATER = (63, 118, 228)
_CHESTS = {"chest": "normal", "trapped_chest": "trapped", "ender_chest": "ender"}
_YAW = {"north": 180, "south": 0, "west": 90, "east": 270}
_HEADS = {
    "skeleton": "bone_block_side", "wither_skeleton": "coal_block", "zombie": "moss_block",
    "creeper": "lime_wool", "piglin": "pink_terracotta", "dragon": "black_concrete",
    "player": "terracotta",
}  # fmt: skip


def special_faces(state: BlockState, texture: Texture) -> Iterator[Face] | None:
    """The faces of a block that has no model, or ``None`` when it has one."""
    if ":" in state.name and not state.name.startswith("minecraft:"):
        return None
    path = state.path
    if path in {"water", "lava"}:
        top = 14 if state.get("level") in {None, "0"} else 9
        tint = _WATER if path == "water" else None
        still = texture(f"block/{path}_still")
        return _box((0, 0, 0), (16, top, 16), still, 0, tint, cull=True)
    yaw = _yaw(state)
    if path in _CHESTS:
        return _chest(texture(f"entity/chest/{_CHESTS[path]}"), yaw)
    if path.endswith("_bed"):
        return _bed(state, texture, yaw)
    if path.endswith(("_wall_banner", "_banner")):
        cloth = texture(f"block/{path.removesuffix('_banner').removesuffix('_wall')}_wool")
        if "wall" in path:
            return _box((1, 0, 0), (15, 14, 1), cloth, yaw)
        return _box((1, 2, 7), (15, 16, 9), cloth, yaw)
    if path.endswith("_sign"):
        kind = path.removesuffix("_sign").removesuffix("_hanging").removesuffix("_wall")
        wood = texture(f"block/{kind.removesuffix('_hanging')}_planks")
        if "wall" in path:
            return _box((0, 4, 0), (16, 12, 2), wood, yaw)
        return _box((0, 7, 7), (16, 15, 9), wood, yaw)
    if path.endswith(("_head", "_skull")) and "piston" not in path:
        kind = path.rpartition("_")[0].removesuffix("_wall")
        look = texture(f"block/{_HEADS.get(kind, 'terracotta')}")
        if "wall" in path:
            return _box((4, 4, 0), (12, 12, 8), look, yaw)
        return _box((4, 0, 4), (12, 8, 12), look, yaw)
    if path == "decorated_pot":
        return _box((1, 0, 1), (15, 16, 15), texture("block/terracotta"), 0)
    return None


def _yaw(state: BlockState) -> float:
    turned = state.get("rotation")
    if turned is not None:
        return int(turned) * 22.5
    return _YAW.get(state.get("facing") or "north", 0)


def _box(  # noqa: PLR0913
    start: Sequence[float],
    end: Sequence[float],
    texture: RGBAImage,
    yaw: float,
    tint: tuple[int, int, int] | None = None,
    *,
    cull: bool = False,
) -> Iterator[Face]:
    """A box that looks south when ``yaw`` is 0, like creatures do."""
    turn = rotation("y", -yaw)
    for side in DIRECTIONS:
        u0, v0, u1, v1 = flat_uv(side, start, end)
        uv = np.array([[u0, v0], [u0, v1], [u1, v1], [u1, v0]], dtype=np.float64) / 16
        points = (corners(side, start, end) - 8) @ turn.T + 8
        yield Face(points / 16, uv, texture, facing(turn @ np.array(DIRECTIONS[side])),
                   side if cull else None, tint)  # fmt: skip


def _chest(texture: RGBAImage, yaw: float) -> Iterator[Face]:
    """The three boxes of a chest, each unfolded in its 64x64 texture."""
    boxes = (((1, 0, 1), (15, 10, 15), (0, 19)), ((1, 9, 1), (15, 14, 15), (0, 0)),
             ((7, 7, 15), (9, 11, 16), (0, 0)))  # fmt: skip
    turn = rotation("y", -yaw)
    for start, end, (u, v) in boxes:
        wide, tall, deep = (b - a for a, b in zip(start, end, strict=True))
        # Chest textures are stored upside down: the top of the box is at the bottom.
        areas = {
            "down": (u + deep, v, wide, deep), "up": (u + deep + wide, v, wide, deep),
            "west": (u, v + deep, deep, tall), "south": (u + deep, v + deep, wide, tall),
            "east": (u + deep + wide, v + deep, deep, tall),
            "north": (u + 2 * deep + wide, v + deep, wide, tall),
        }  # fmt: skip
        for side, (left, top, across, down) in areas.items():
            u0, v0, u1, v1 = left, top + down, left + across, top
            uv = np.array([[u0, v0], [u0, v1], [u1, v1], [u1, v0]], dtype=np.float64) / 64
            points = (corners(side, start, end) - 8) @ turn.T + 8
            yield Face(points / 16, uv, texture, facing(turn @ np.array(DIRECTIONS[side])), None)


def _bed(state: BlockState, texture: Texture, yaw: float) -> Iterator[Face]:
    color = texture(f"block/{state.path.removesuffix('_bed')}_wool")
    yield from _box((0, 3, 0), (16, 9, 16), color, yaw)
    yield from _box((0, 0, 0), (16, 3, 16), texture("block/oak_planks"), yaw)
    if state.get("part") == "head":
        # The pillow is on the side the bed looks to.
        yield from _box((1, 9, 8), (15, 10, 15), texture("block/white_wool"), yaw)
