"""Each shape step as strokes: positions and the material that goes there (SPEC-002)."""

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from numpy.typing import NDArray

from structures.core.build.turn import CLOCKWISE, OPPOSITE
from structures.domain.base import Cells
from structures.domain.spec import (
    BLANK,
    BoxStep,
    CylinderStep,
    EllipsoidStep,
    GridStep,
    PathStep,
    RoofStep,
    SpiralStep,
)
from structures.errors import SpecError

type Mask = NDArray[np.bool_]


@dataclass(frozen=True)
class Stroke:
    """Positions painted with one material."""

    cells: Cells
    material: str
    props: Mapping[str, str] = field(default_factory=dict)
    """Properties the shape decides, such as the direction of the stairs of a roof."""


@dataclass(frozen=True)
class Look:
    """What a shape needs to know about a material: is it a slab, stairs or a cube?"""

    kind: Callable[[str], str]


def block_box(start: tuple[int, ...], end: tuple[int, ...]) -> Cells:
    """Every position between two corners, both included."""
    ranges = [np.arange(min(a, b), max(a, b) + 1) for a, b in zip(start, end, strict=True)]
    return np.stack(np.meshgrid(*ranges, indexing="ij"), axis=-1).reshape(-1, 3).astype(np.int64)


def strokes(step: Any, look: Look) -> Iterator[Stroke]:
    """The strokes of one shape step, before copies."""
    makers: dict[type, Callable[[Any, Look], Iterator[Stroke]]] = {
        GridStep: _grid,
        BoxStep: _box,
        CylinderStep: _cylinder,
        EllipsoidStep: _ellipsoid,
        PathStep: _path,
        SpiralStep: _spiral,
        RoofStep: _roof,
    }
    for stroke in makers[type(step)](step, look):
        if len(stroke.cells):
            yield stroke


def _grid(step: GridStep, _look: Look) -> Iterator[Stroke]:
    places: dict[str, list[tuple[int, int, int]]] = {}
    layers = step.layers or (step.rows,) * step.depth
    for deep, rows in enumerate(layers):
        for down, row in enumerate(rows):
            for along, char in enumerate(row):
                if char in BLANK:
                    continue
                name = step.legend.get(char, char)
                place = _on_plane(step.plane, along, down, deep, (len(row), len(rows), len(layers)))
                places.setdefault(name, []).append(place)
    for name, found in places.items():
        yield Stroke(np.array(found, dtype=np.int64) + np.array(step.at), name)


def _on_plane(
    plane: str, along: int, down: int, deep: int, size: tuple[int, int, int]
) -> tuple[int, int, int]:
    """Offset from the lowest corner. ``deep`` goes up on the floor and inward on a side."""
    wide, tall, thick = size
    if plane == "floor":
        return along, deep, down
    up, inward, mirrored = tall - 1 - down, thick - 1 - deep, wide - 1 - along
    return {
        "south": (along, up, inward),
        "north": (mirrored, up, deep),
        "east": (inward, up, mirrored),
        "west": (deep, up, along),
    }[plane]


def _box(step: BoxStep, _look: Look) -> Iterator[Stroke]:
    cells = block_box(step.start, step.end)
    low, high = cells.min(axis=0), cells.max(axis=0)
    near = (cells - low < step.thickness) | (high - cells < step.thickness)
    yield from _hollow(
        cells,
        {
            "all": np.ones(len(cells), dtype=np.bool_),
            "walls": near[:, 0] | near[:, 2],
            "shell": near.any(axis=1),
            "edges": near.sum(axis=1) >= 2,
        }[step.part],
        step.block,
        step.inside,
    )


def _hollow(cells: Cells, wall: Mask, block: str, inside: str | None) -> Iterator[Stroke]:
    if inside is not None:
        yield Stroke(cells[~wall], inside)
    yield Stroke(cells[wall], block)


def _cylinder(step: CylinderStep, _look: Look) -> Iterator[Stroke]:
    along = "xyz".index(step.axis)
    first, second = (axis for axis in range(3) if axis != along)
    reach = int(np.ceil(max(step.radius, step.top_radius or 0))) + 1
    center = np.array(step.center)
    low, high = np.floor(center - reach), np.ceil(center + reach)
    low[along], high[along] = round(center[along]), round(center[along]) + step.height - 1
    cells = block_box(tuple(low.astype(int)), tuple(high.astype(int)))
    offset = cells - center
    away = offset[:, first] ** 2 + offset[:, second] ** 2
    top = step.radius if step.top_radius is None else step.top_radius
    level = (cells[:, along] - low[along]) / max(step.height - 1, 1)
    radius = step.radius + (top - step.radius) * level + 0.5
    solid = away < radius**2
    # A slope closes itself: where the next layer is narrower, this one reaches under it.
    slope = abs(top - step.radius) / max(step.height - 1, 1)
    inner = away < np.clip(radius - max(step.wall or 0, slope + 0.5 * (slope > 0)), 0, None) ** 2
    wall = ~inner if step.wall else np.ones(len(cells), dtype=np.bool_)
    yield from _hollow(cells[solid], wall[solid], step.block, step.inside)


def _ellipsoid(step: EllipsoidStep, _look: Look) -> Iterator[Stroke]:
    radius = np.broadcast_to(np.array(step.radius, dtype=np.float64), 3) + 0.5
    center = np.array(step.center)
    low, high = np.floor(center - radius).astype(int), np.ceil(center + radius).astype(int)
    if step.half:
        middle = round(center[1])
        low[1], high[1] = (middle, high[1]) if step.half == "top" else (low[1], middle)
    cells = block_box(tuple(low), tuple(high))
    solid = (((cells - center) / radius) ** 2).sum(axis=1) < 1
    wall = np.ones(len(cells), dtype=np.bool_)
    if step.wall:
        smaller = np.clip(radius - step.wall, 1e-6, None)
        wall = (((cells - center) / smaller) ** 2).sum(axis=1) >= 1
    yield from _hollow(cells[solid], wall[solid], step.block, step.inside)


def _path(step: PathStep, _look: Look) -> Iterator[Stroke]:
    found: list[Cells] = []
    for a, b in zip(np.array(step.points[:-1]), np.array(step.points[1:]), strict=True):
        if step.radius <= 0:
            count = int(np.ceil(np.abs(b - a).max())) + 1
            line = a + (b - a) * np.linspace(0, 1, count)[:, None]
            found.append(np.floor(line + 0.5).astype(np.int64))
            continue
        reach = step.radius + 1
        low, high = np.minimum(a, b) - reach, np.maximum(a, b) + reach
        cells = block_box(tuple(np.floor(low).astype(int)), tuple(np.ceil(high).astype(int)))
        length = float(((b - a) ** 2).sum()) or 1.0
        part = np.clip(((cells - a) @ (b - a)) / length, 0, 1)
        offset = cells - (a + part[:, None] * (b - a))
        near = (offset**2).sum(axis=1) < (step.radius + 0.5) ** 2
        found.append(cells[near & (np.abs(offset[:, 1]) <= 0.5)] if step.flat else cells[near])
    yield Stroke(np.unique(np.concatenate(found), axis=0), step.block)


def _spiral(step: SpiralStep, look: Look) -> Iterator[Stroke]:
    middle = np.array([step.center[0], 0, step.center[1]])
    reach = step.radius + 1
    low, high = np.floor(middle - reach).astype(int), np.ceil(middle + reach).astype(int)
    ring = block_box((low[0], 0, low[2]), (high[0], 0, high[2]))
    x, z = ring[:, 0] - middle[0], ring[:, 2] - middle[2]
    away = x**2 + z**2
    in_ring = (away < (step.radius + 0.5) ** 2) & (away > max(step.inner, 0) ** 2)
    in_ring |= (away == 0) & (step.inner < 0)
    if step.inner >= 0:
        in_ring &= away >= (step.inner + 0.5) ** 2
    ring, x, z = ring[in_ring], x[in_ring], z[in_ring]
    # 0 is north, growing clockwise seen from above.
    turn = np.degrees(np.arctan2(x, -z)) - step.start
    turn = (turn if step.clockwise else -turn) % 360 / 360
    kind = look.kind(step.block)
    per_block = 2 if kind == "slab" else 1
    first = np.floor(turn * step.rise * per_block + 1e-9).astype(np.int64)
    found: dict[str, list[Cells]] = {}
    for lap in range((step.top - step.bottom) // step.rise + 1):
        level = first + lap * step.rise * per_block
        cells = ring.copy()
        cells[:, 1] = step.bottom + level // per_block
        kept = cells[:, 1] <= step.top
        labels = _spiral_labels(kind, level, x, z, clockwise=step.clockwise)
        for label in sorted(set(labels[kept].tolist())):
            found.setdefault(label, []).append(cells[kept & (labels == label)])
    for label, parts in found.items():
        key, _, value = label.partition("=")
        yield Stroke(np.concatenate(parts), step.block, {key: value} if value else {})


def _spiral_labels(
    kind: str, level: NDArray[np.int64], x: Any, z: Any, *, clockwise: bool
) -> NDArray[np.str_]:
    if kind == "slab":
        return np.where(level % 2 == 0, "type=bottom", "type=top")
    if kind != "stairs":
        return np.full(len(level), "")
    # Stairs rise toward the way the spiral goes: north of the center, clockwise is east.
    vertical = np.abs(z) >= np.abs(x)
    side = np.where(
        vertical, np.where(z < 0, "north", "south"), np.where(x > 0, "east", "west")
    )
    ahead = CLOCKWISE if clockwise else {after: before for before, after in CLOCKWISE.items()}
    return np.array([f"facing={ahead[item]}" for item in side.tolist()])


def _roof(step: RoofStep, look: Look) -> Iterator[Stroke]:
    if look.kind(step.block) != "stairs":
        msg = f"the 'block' of a roof must be stairs, and {step.block!r} is not"
        raise SpecError(msg)
    x0, x1 = sorted((step.start[0], step.end[0]))
    z0, z1 = sorted((step.start[2], step.end[1]))
    base, out = step.start[1], step.overhang
    low, high = [x0 - out, z0 - out], [x1 + out, z1 + out]
    across = 1 if step.ridge == "x" else 0
    level = base - out
    while low[across] <= high[across] and low[0] <= high[0] and low[1] <= high[1]:
        flat = low[across] == high[across] or (step.style == "hip" and low[0] == high[0])
        flat = flat or (step.style == "hip" and low[1] == high[1])
        if flat:
            yield Stroke(
                block_box((low[0], level, low[1]), (high[0], level, high[1])),
                step.top or step.block,
                {} if step.top else {"facing": "north" if across else "west"},
            )
            break
        sides = {"north": (low[0], low[1], high[0], low[1]),
                 "south": (low[0], high[1], high[0], high[1]),
                 "west": (low[0], low[1], low[0], high[1]),
                 "east": (high[0], low[1], high[0], high[1])}  # fmt: skip
        used = ("north", "south") if across else ("west", "east")
        for side in used if step.style == "gable" else ("west", "east", "north", "south"):
            ax, az, bx, bz = sides[side]
            yield Stroke(
                block_box((ax, level, az), (bx, level, bz)), step.block, {"facing": OPPOSITE[side]}
            )
        if step.style == "gable":
            if step.gable and level >= base:
                yield from _gable_ends(step.gable, level, (x0, x1), (z0, z1), low, high, across)
            low[across] += 1
            high[across] -= 1
        else:
            low, high = [low[0] + 1, low[1] + 1], [high[0] - 1, high[1] - 1]
        level += 1


def _gable_ends(
    block: str,
    level: int,
    xs: tuple[int, int],
    zs: tuple[int, int],
    low: list[int],
    high: list[int],
    across: int,
) -> Iterator[Stroke]:
    if high[across] - low[across] < 2:
        return
    for end in xs if across else zs:
        if across:
            box = (end, level, low[1] + 1), (end, level, high[1] - 1)
        else:
            box = (low[0] + 1, level, end), (high[0] - 1, level, end)
        yield Stroke(block_box(*box), block)
