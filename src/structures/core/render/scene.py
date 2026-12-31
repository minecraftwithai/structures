"""Pictures of a grid of blocks (SPEC-005).

Every block is drawn once per different look (a small sprite) and the sprites are put together
from the farthest to the nearest. Blocks never leave their own cell, so that order is exact.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from structures.core.blocks.faces import DIRECTIONS, Face, facing, rotation
from structures.core.blocks.library import BlockLibrary, Looks
from structures.core.build.grid import Grid
from structures.domain.base import IVec3, RGBAImage

type Mask = NDArray[np.bool_]
SKY = (166, 190, 214)
_LIGHT = {"up": 1.0, "down": 0.5, "north": 0.8, "south": 0.8, "east": 0.62, "west": 0.62}
_SEE_THROUGH = ("glass", "ice", "water", "slime_block", "honey_block")
_MIN_ALPHA = 25
CORNERS = ("south_east", "south_west", "north_west", "north_east")
"""Corners to look from, each a quarter turn after the other."""
_FLAT_TURNS = {"south": 0, "west": 1, "north": 2, "east": 3, "top": 0}


@dataclass(frozen=True)
class Camera:
    """Where one step along each axis goes on the picture, after turning the scene."""

    turns: int
    across: IVec3
    """Pixels to the right for one block east, up and south."""
    down: IVec3
    """Pixels down for one block east, up and south."""
    toward: IVec3
    """Grows toward the viewer."""

    @classmethod
    def look(cls, view: str, pixels: int) -> Camera:
        """A camera by name: a corner, a side or 'top'. ``pixels`` is the width of a block."""
        if view in CORNERS:
            half = max(pixels // 4 * 2, 2)
            tall = round(half * 1.2247)
            turns = CORNERS.index(view)
            return cls(turns, (half, 0, -half), (half // 2, -tall, half // 2), (1, 1, 1))
        if view == "top":
            return cls(0, (pixels, 0, 0), (0, 0, pixels), (0, 1, 0))
        return cls(_FLAT_TURNS[view], (pixels, 0, 0), (0, -pixels, 0), (0, 0, 1))


@dataclass
class Scene:
    """What to draw: blocks, plus simple colored boxes such as the ground."""

    grid: Grid
    library: BlockLibrary
    shown: Mask
    """Which cells of the grid are drawn."""
    extras: dict[IVec3, Looks] = field(default_factory=dict)
    """Things that are not blocks, by cell; they may be outside the grid."""
    dim: Callable[[NDArray[np.int64]], NDArray[np.float64]] | None = None
    """How much light each height gets."""


def solid_box(
    start: tuple[float, float, float], end: tuple[float, float, float], color: tuple[int, ...]
) -> tuple[Face, ...]:
    """A box of one color, in blocks."""
    from structures.core.blocks.faces import corners  # noqa: PLC0415

    texture = np.array([[[*color[:3], color[3] if len(color) > 3 else 255]]], dtype=np.uint8)
    uv = np.array([[0, 0], [0, 1], [1, 1], [1, 0]], dtype=np.float64)
    return tuple(Face(corners(side, start, end), uv, texture, side, None) for side in DIRECTIONS)


def draw(scene: Scene, view: str, pixels: int) -> RGBAImage:
    """Draw the scene from a corner, a side or the top, cropped to what is in it."""
    camera = Camera.look(view, pixels)
    cells, numbers, hidden, looks = _visible(scene, camera)
    if not len(cells):
        blank = np.zeros((8, 8, 4), dtype=np.uint8)
        blank[:] = (*SKY, 255)
        return blank
    turned = _turn(cells, camera.turns)
    left = turned @ np.array(camera.across)
    top = turned @ np.array(camera.down)
    order = np.argsort(turned @ np.array(camera.toward), kind="stable")
    light = scene.dim(cells[:, 1]) if scene.dim else np.ones(len(cells))
    sprites: dict[tuple[int, int, float], tuple[RGBAImage, Mask, bool, int, int]] = {}
    margin = _reach(camera)
    x0, y0 = int(left.min()) - margin, int(top.min()) - margin
    wide, tall = int(left.max()) - x0 + margin, int(top.max()) - y0 + margin
    canvas = np.zeros((tall, wide, 3), dtype=np.uint8)
    canvas[:] = SKY
    painted = np.zeros((tall, wide), dtype=np.bool_)
    for index in order.tolist():
        key = (int(numbers[index]), int(hidden[index]), round(float(light[index]), 2))
        if key not in sprites:
            sprites[key] = _sprite(looks[key[0]], key[1], camera, key[2])
        sprite, mask, clear, dx, dy = sprites[key]
        if not mask.size:
            continue
        x, y = int(left[index]) - x0 + dx, int(top[index]) - y0 + dy
        area = np.s_[y : y + mask.shape[0], x : x + mask.shape[1]]
        if clear:
            alpha = sprite[:, :, 3:].astype(np.uint16)
            canvas[area] = (
                (sprite[:, :, :3] * alpha + canvas[area] * (255 - alpha)) // 255
            ).astype(np.uint8)
        else:
            np.copyto(canvas[area], sprite[:, :, :3], where=mask[:, :, None])
        painted[area] |= mask
    rows, columns = np.flatnonzero(painted.any(axis=1)), np.flatnonzero(painted.any(axis=0))
    if not len(rows):
        rows = columns = np.array([0])
    crop = canvas[rows[0] : rows[-1] + 1, columns[0] : columns[-1] + 1]
    return np.dstack([crop, np.full(crop.shape[:2], 255, dtype=np.uint8)])


def _turn(cells: NDArray[np.int64], turns: int) -> NDArray[np.int64]:
    """Turn the scene so that the chosen side looks at the camera."""
    x, y, z = cells.T
    for _ in range(turns):
        # South west comes to where south east was: a quarter turn against the clock.
        x, z = z, -x
    return np.stack([x, y, z], axis=1)


def _visible(
    scene: Scene, camera: Camera
) -> tuple[NDArray[np.int64], NDArray[np.int64], NDArray[np.int64], list[Looks]]:
    """Cells to draw, their look, and which of their sides are covered (as bits)."""
    grid = scene.grid
    pad = 3
    shape = tuple(side + 2 * pad for side in grid.size)
    numbers = np.full(shape, -1, dtype=np.int64)
    inner = np.s_[pad:-pad, pad:-pad, pad:-pad]
    numbers[inner] = np.where(scene.shown & grid.built(), grid.cells, -1)
    looks = [scene.library.looks(state) for state in grid.states]
    names = [state.path for state in grid.states]
    known: dict[int, int] = {}
    for cell, look in scene.extras.items():
        place = tuple(value + pad for value in cell)
        if all(0 <= value < side for value, side in zip(place, shape, strict=True)):
            if id(look) not in known:
                known[id(look)] = len(looks)
                looks.append(look)
                names.append("")
            numbers[place] = known[id(look)]
    hidden = np.zeros(shape, dtype=np.int64)
    clear = np.array([any(word in name for word in _SEE_THROUGH) for name in names] + [False])
    for bit, (side, offset) in enumerate(DIRECTIONS.items()):
        back = facing(-np.array(offset))
        solid = np.array([back in look.solid for look in looks] + [False])
        near = np.roll(numbers, tuple(-value for value in offset), axis=(0, 1, 2))
        same = (near == numbers) & clear[numbers]
        hidden |= (solid[near] | same).astype(np.int64) << bit
        del side
    seen = [side for side in DIRECTIONS if _faces_camera(side, camera)]
    bits = sum(1 << list(DIRECTIONS).index(side) for side in seen)
    drawn = (numbers >= 0) & ((hidden & bits) != bits)
    cells = np.argwhere(drawn).astype(np.int64)
    at = tuple(cells.T)
    return cells - pad, numbers[at], hidden[at] & bits, looks


def _faces_camera(side: str, camera: Camera) -> bool:
    turned = _turn(np.array([DIRECTIONS[side]], dtype=np.int64), camera.turns)
    return int((turned @ np.array(camera.toward))[0]) > 0


def _reach(camera: Camera) -> int:
    return 2 * (sum(map(abs, camera.across)) + sum(map(abs, camera.down))) + 4


def _sprite(
    looks: Looks, hidden: int, camera: Camera, light: float
) -> tuple[RGBAImage, Mask, bool, int, int]:
    """One block, drawn alone: picture, where it paints, see-through or not, and its corner."""
    names = list(DIRECTIONS)
    turn = rotation("y", 90 * camera.turns)
    shown = [
        face for face in looks.faces
        if face.cull is None or not hidden >> names.index(face.cull) & 1
    ]  # fmt: skip
    drawn = []
    for face in shown:
        points = (face.points - 0.5) @ turn.T + 0.5
        flat = np.stack([points @ np.array(camera.across), points @ np.array(camera.down)], axis=1)
        drawn.append((float(points.mean(axis=0) @ np.array(camera.toward)), points, flat, face))
    empty = np.zeros((0, 0), dtype=np.bool_)
    if not drawn:
        return np.zeros((0, 0, 4), dtype=np.uint8), empty, False, 0, 0
    # The turned cell keeps its corner at (0, 0, 0), but the scene turns around the corner.
    everything = np.concatenate([flat for _, _, flat, _ in drawn])
    low = np.floor(everything.min(axis=0)).astype(int)
    size = np.ceil(everything.max(axis=0)).astype(int) - low + 1
    color = np.zeros((size[1], size[0], 4), dtype=np.float64)
    depth = np.full((size[1], size[0]), -np.inf)
    for _, points, flat, face in sorted(drawn, key=lambda item: item[0]):
        _paint(color, depth, points, flat - low, face, camera, light)
    picture = np.clip(np.rint(color), 0, 255).astype(np.uint8)
    mask = picture[:, :, 3] > 0
    clear = bool((picture[mask][:, 3] < 255).any())
    return picture, mask, clear, int(low[0]), int(low[1])


def _paint(  # noqa: PLR0913, PLR0917
    color: NDArray[np.float64],
    depth: NDArray[np.float64],
    points: NDArray[np.float64],
    flat: NDArray[np.float64],
    face: Face,
    camera: Camera,
    light: float,
) -> None:
    """Paint one face where nothing nearer was painted."""
    origin, along, down = flat[0], flat[3] - flat[0], flat[1] - flat[0]
    area = along[0] * down[1] - along[1] * down[0]
    if area < 1e-6:  # seen from behind, or from the edge
        return
    low = np.floor(flat.min(axis=0)).astype(int)
    high = np.minimum(np.ceil(flat.max(axis=0)).astype(int) + 1, [color.shape[1], color.shape[0]])
    x, y = np.meshgrid(np.arange(low[0], high[0]) + 0.5, np.arange(low[1], high[1]) + 0.5)
    x, y = x - origin[0], y - origin[1]
    a = (x * down[1] - y * down[0]) / area
    b = (along[0] * y - along[1] * x) / area
    inside = (a >= 0) & (a < 1) & (b >= 0) & (b < 1)
    if not inside.any():
        return
    a, b = a[inside], b[inside]
    uv = (
        face.uv[0] + a[:, None] * (face.uv[3] - face.uv[0]) + b[:, None] * (face.uv[1] - face.uv[0])
    )
    tall, wide = face.texture.shape[:2]
    # Stay inside the face's part of the texture at its borders.
    column = np.clip(np.floor(uv[:, 0] * wide - 1e-6 * np.sign(uv[:, 0])), 0, wide - 1).astype(int)
    row = np.clip(np.floor(uv[:, 1] * tall - 1e-6 * np.sign(uv[:, 1])), 0, tall - 1).astype(int)
    texel = face.texture[row, column].astype(np.float64)
    toward = np.array(camera.toward)
    near = (points[0] + a[:, None] * (points[3] - points[0])
            + b[:, None] * (points[1] - points[0])) @ toward  # fmt: skip
    rows, columns = np.nonzero(inside)
    rows, columns = rows + low[1], columns + low[0]
    kept = (texel[:, 3] > _MIN_ALPHA) & (near >= depth[rows, columns] - 1e-6)
    rows, columns, texel, near = rows[kept], columns[kept], texel[kept], near[kept]
    shade = light * (_LIGHT[face.side] if face.shaded else 1.0)
    tint = np.array(face.tint or (255, 255, 255)) / 255
    alpha = texel[:, 3:] / 255
    under = color[rows, columns]
    left = under[:, 3:] / 255 * (1 - alpha)
    total = alpha + left
    color[rows, columns, :3] = (texel[:, :3] * tint * shade * alpha + under[:, :3] * left) / total
    color[rows, columns, 3] = total[:, 0] * 255
    opaque = texel[:, 3] == 255
    depth[rows[opaque], columns[opaque]] = near[opaque]
