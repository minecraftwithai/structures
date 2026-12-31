"""From a spec to a grid of blocks (SPEC-002)."""

from collections.abc import Callable
from dataclasses import dataclass
from difflib import get_close_matches
from itertools import product

import numpy as np
from numpy.typing import NDArray

from structures.core.blocks.kinds import is_cube, shape_kind
from structures.core.build.connect import FullTest, connect
from structures.core.build.grid import KEEP_ID, Grid, PlacedEntity
from structures.core.build.noise import chosen, salt, smooth, uniform
from structures.core.build.shapes import Look, strokes
from structures.core.build.turn import CLOCKWISE, OFFSET, OPPOSITE, Transform
from structures.domain.base import Cells, IVec3
from structures.domain.block import AIR, BlockState
from structures.domain.spec import AIR as AIR_NAME
from structures.domain.spec import (
    KEEP,
    ErodeStep,
    PasteStep,
    ReplaceStep,
    ScatterStep,
    Shape,
    StructureSpec,
)
from structures.errors import SpecError

type Loader = Callable[[str], StructureSpec]

MAX_NESTING = 4
_NEIGHBORS = tuple(OFFSET.values())


@dataclass(frozen=True)
class Material:
    """Block states with their share of the total; ``None`` is the terrain."""

    states: tuple[BlockState | None, ...]
    limits: NDArray[np.float64]


@dataclass(frozen=True)
class Built:
    """The result of a spec."""

    grid: Grid
    empty_steps: tuple[str, ...]
    """Steps that painted nothing."""


def no_loader(name: str) -> StructureSpec:
    """Used where there are no saved structures."""
    msg = f"there is no structure named {name!r} to paste"
    raise SpecError(msg)


def build(
    spec: StructureSpec, load: Loader = no_loader, full: FullTest = is_cube, _depth: int = 0
) -> Built:
    """Paint every step in order and connect the blocks.

    Args:
        spec: What to build.
        load: Finds another structure by name, for ``paste``.
        full: Says whether a block is a full cube.

    Raises:
        SpecError: A step cannot be understood; the message says which one.
    """
    if _depth > MAX_NESTING:
        msg = "structures paste each other in a circle: paste one that does not use this one"
        raise SpecError(msg)
    painter = _Painter(spec, load, full, _depth)
    empty = []
    for index, step in enumerate(spec.steps):
        label = step.id or f"#{index}"
        try:
            painted = painter.paint(step, label)
        except SpecError as exc:
            msg = f"step {label} ({step.type}): {exc}"
            raise SpecError(msg) from exc
        if not painted:
            empty.append(f"{label} ({step.type})")
    painter.finish()
    return Built(painter.grid, tuple(empty))


class _Painter:
    def __init__(self, spec: StructureSpec, load: Loader, full: FullTest, depth: int) -> None:
        self.spec, self.load, self.full, self.depth = spec, load, full, depth
        self.grid = Grid(spec.size)
        self.materials = {name: _material(mix) for name, mix in spec.palette.items()}
        self.materials[AIR_NAME] = _material(AIR.name)
        self.materials[KEEP] = _material(KEEP)

    # ------------------------------------------------------------------ materials

    def material(self, name: str) -> Material:
        """A material of the palette, or a block written in full."""
        if name in self.materials:
            return self.materials[name]
        if ":" in name:
            return _material(name)
        near = get_close_matches(name, self.materials, 3)
        hint = f"; did you mean {', '.join(near)}?" if near else ""
        msg = (
            f"{name!r} is not in the palette ({', '.join(sorted(self.materials))}){hint} "
            "Add it, or write the full block name with ':'"
        )
        raise SpecError(msg)

    def matching(self, names: tuple[str, ...]) -> NDArray[np.bool_]:
        """Where the blocks of these materials are now."""
        states = [state for name in names for state in self.material(name).states]
        found = self.grid.mask({state.name for state in states if state is not None})
        return found | (self.grid.cells == KEEP_ID) if None in states else found

    def _kind(self, name: str) -> str:
        first = self.material(name).states[0]
        return shape_kind(first.name) if first else "cube"

    # ------------------------------------------------------------------ painting

    def paint(self, step: object, label: str) -> int:
        """Paint one step; how many blocks it touched."""
        key = salt(self.spec.seed, label)
        match step:
            case ReplaceStep():
                return self._replace(step, key)
            case ErodeStep():
                return self._erode(step, key)
            case ScatterStep():
                return self._scatter(step, key)
            case PasteStep():
                return self._paste(step, key)
        assert isinstance(step, Shape)
        allowed = self.matching(step.on) if step.on is not None else None
        total = 0
        made = list(strokes(step, Look(self._kind)))
        for transform in self._copies(step):
            for stroke in made:
                cells = transform.cells(stroke.cells)
                material = self.material(stroke.material)
                total += self._put(
                    cells, material, dict(stroke.props), transform, key, step.chance, allowed
                )
        return total

    def _put(  # noqa: PLR0913, PLR0917
        self,
        cells: Cells,
        material: Material,
        props: dict[str, str],
        transform: Transform,
        key: int,
        chance: float,
        allowed: NDArray[np.bool_] | None,
    ) -> int:
        inside = self.grid.inside(cells)
        self.grid.clipped += int((~inside).sum())
        cells = cells[inside]
        if allowed is not None:
            cells = cells[allowed[cells[:, 0], cells[:, 1], cells[:, 2]]]
        cells = cells[chosen(cells, key, chance)]
        picks = np.searchsorted(material.limits, uniform(cells, key + 7), side="right")
        for index, state in enumerate(material.states):
            some = cells[picks == index]
            final = None
            if state is not None:
                final = transform.state(state.with_defaults(**props))
            self.grid.cells[some[:, 0], some[:, 1], some[:, 2]] = self.grid.number(final)
        return len(cells)

    def _copies(self, step: Shape) -> list[Transform]:
        """Every place where a shape goes: rows, then the reflection, then the turns."""
        shifts = [
            np.sum([np.array(row.offset) * n for row, n in zip(step.repeat, numbers, strict=True)],
                   axis=0, dtype=np.int64) if step.repeat else np.zeros(3, dtype=np.int64)
            for numbers in product(*(range(row.count) for row in step.repeat))
        ]  # fmt: skip
        flips = (None, step.mirror) if step.mirror else (None,)
        turns = {None: (0,), 2: (0, 2), 4: (0, 1, 2, 3)}[step.spin.count if step.spin else None]
        size = self.spec.size
        center = ((size[0] - 1) / 2, (size[2] - 1) / 2)
        if step.spin and step.spin.center:
            center = step.spin.center
        if step.spin and step.spin.count == 4 and (center[0] + center[1]) % 1:
            msg = (
                f"four turns around x {center[0]}, z {center[1]} fall between blocks: use "
                "'center' with both whole or both ending in .5, or count 2"
            )
            raise SpecError(msg)
        found = []
        for shift, flip, turn in product(shifts, flips, turns):
            # The row moves the shape before it is turned, so the shift turns too.
            moved = Transform(turn, flip).points(shift[None].astype(np.float64))[0]
            x, y, z = (round(value) for value in moved.tolist())
            found.append(Transform(turn, flip, center, (x, y, z)))
        return found

    def _paste(self, step: PasteStep, key: int) -> int:
        built = build(self.load(step.structure), self.load, self.full, self.depth + 1).grid
        turns = step.turn // 90
        width, _, deep = built.size
        # Turn around the corner and bring the lowest corner back to 0.
        back = {0: (0, 0), 1: (deep - 1, 0), 2: (width - 1, deep - 1), 3: (0, width - 1)}[turns]
        shift = (step.at[0] + back[0], step.at[1], step.at[2] + back[1])
        place = Transform(turns, None, (0.0, 0.0), shift)
        allowed = self.matching(step.on) if step.on is not None else None
        total = 0
        for copy in self._copies(step):
            for index, state in enumerate(built.states):
                cells = np.argwhere(built.cells == index).astype(np.int64)
                if not len(cells):
                    continue
                material = Material((copy.state(place.state(state)),), np.ones(1))
                moved = copy.cells(place.cells(cells))
                total += self._put(
                    moved, material, {}, Transform(), key, step.chance, allowed
                )
            for cell, content in built.contents.items():
                to = copy.cells(place.cells(np.array([cell], dtype=np.int64)))
                if self.grid.inside(to)[0]:
                    self.grid.contents[_ivec(to[0])] = content
            for item in built.entities:
                # Entities stand at the middle of a block, which turns like the block.
                point = np.array([item.at]) - np.array([[0.5, 0, 0.5]])
                x, y, z = (copy.points(place.points(point))[0] + [0.5, 0, 0.5]).tolist()
                yaw = -item.yaw if copy.flip == "x" else 180 - item.yaw if copy.flip else item.yaw
                yaw = (yaw + 90 * (turns + copy.turns)) % 360
                self.grid.entities.append(PlacedEntity(item.id, (x, y, z), yaw, item.nbt))
        return total

    # ------------------------------------------------------------------ finishes

    def _region(self, step: ReplaceStep | ErodeStep | ScatterStep) -> NDArray[np.bool_]:
        size = np.array(self.spec.size)
        start = np.array(step.start or (0, 0, 0))
        end = np.array(step.end) if step.end else size - 1
        low, high = np.clip(np.minimum(start, end), 0, size), np.clip(np.maximum(start, end), -1, size - 1)
        region = np.zeros(self.spec.size, dtype=np.bool_)
        region[low[0] : high[0] + 1, low[1] : high[1] + 1, low[2] : high[2] + 1] = True
        return region

    def _replace(self, step: ReplaceStep, key: int) -> int:
        cells = np.argwhere(self._region(step) & self.matching(step.on)).astype(np.int64)
        cells = cells[chosen(cells, key, step.chance, step.patch)]
        before = self.grid.cells[cells[:, 0], cells[:, 1], cells[:, 2]]
        total = 0
        # Stairs stay turned the same way when they become mossy stairs.
        for number in np.unique(before).tolist():
            old = self.grid.states[number] if number != KEEP_ID else None
            props = dict(old.props) if old else {}
            material = self.material(step.block)
            kept = Material(
                tuple(
                    state.with_defaults(**props) if state and old and _alike(state, old) else state
                    for state in material.states
                ),
                material.limits,
            )
            total += self._put(cells[before == number], kept, {}, Transform(), key, 1, None)
        return total

    def _erode(self, step: ErodeStep, key: int) -> int:
        built = self.grid.built() & self._region(step)
        if step.on is not None:
            built &= self.matching(step.on)
        wide, tall, deep = self.spec.size
        columns = built.any(axis=1)
        if not columns.any():
            return 0
        heights = np.arange(tall)[None, :, None]
        top = int(np.where(built, heights, -1).max())
        x, z = np.meshgrid(np.arange(wide), np.arange(deep), indexing="ij")
        flat = np.stack([x.ravel(), np.zeros(x.size), z.ravel()], axis=1).astype(np.int64)
        bite = smooth(flat, key, step.rough)
        found = bite[columns.ravel()]
        # Stretch the noise: some column always loses 'depth' and another almost nothing.
        bite = (bite - found.min()) / max(float(np.ptp(found)), 1e-9)
        if step.toward:
            dx, _, dz = OFFSET[step.toward]
            lean = (flat[:, 0] * dx + flat[:, 2] * dz).astype(np.float64)
            held = lean[columns.ravel()]
            lean = np.clip((lean - held.min()) / max(float(np.ptp(held)), 1e-9), 0, 1)
            bite = 0.35 * bite + 0.65 * lean**1.5
        bite = np.clip(bite + 0.12 * (uniform(flat, key + 1) - 0.5), 0, 1)
        line = top - np.round(bite * step.depth).reshape(wide, deep)
        gone = built & (heights > line[:, None, :])
        self.grid.cells[gone] = self.grid.number(None if step.leave == KEEP else AIR)
        return int(gone.sum())

    def _scatter(self, step: ScatterStep, key: int) -> int:
        holders = self.matching(step.on) & self._region(step)
        free = ~self.grid.built()
        # Below the ground, what was not painted is earth.
        buried = self.spec.ground + 1
        free[:, :buried] &= self.grid.cells[:, :buried] != KEEP_ID
        found: list[tuple[Cells, str | None]] = []
        sides = {"top": ("up",), "bottom": ("down",), "side": tuple(CLOCKWISE)}[step.face]
        taken = np.zeros_like(free)
        for toward in sides:
            cells = np.argwhere(holders).astype(np.int64) + np.array(OFFSET[toward])
            cells = cells[self.grid.inside(cells)]
            open_here = free[tuple(cells.T)] & ~taken[tuple(cells.T)]
            cells = cells[open_here]
            taken[tuple(cells.T)] = True
            found.append((cells, toward if step.face == "side" else None))
        everything = np.concatenate([cells for cells, _ in found])
        picked = chosen(everything, key, step.chance, step.patch)
        material, total, first = self.material(step.block), 0, 0
        down = np.array([0, 1 if step.face == "top" else -1, 0])
        for cells, side in found:
            some = cells[picked[first : first + len(cells)]]
            first += len(cells)
            low, high = step.length
            lengths = low + np.floor(uniform(some, key + 2) * (high - low + 1)).astype(np.int64)
            alive = np.ones(len(some), dtype=np.bool_)
            for index in range(high):
                place = some + down * index
                alive &= (lengths > index) & self.grid.inside(place)
                alive[alive] &= free[tuple(place[alive].T)]
                total += self._put(
                    place[alive], material, self._clinging(step.block, side), Transform(), key, 1,
                    None,
                )  # fmt: skip
        return total

    def _clinging(self, block: str, side: str | None) -> dict[str, str]:
        """How something hangs on the side of a block: vines name the wall, ladders look away."""
        first = self.material(block).states[0]
        if side is None or first is None:
            return {}
        if first.path in {"vine", "glow_lichen", "sculk_vein"}:
            return {OPPOSITE[side]: "true"}
        return {"facing": side} if first.path.endswith(("ladder", "wall_torch", "_button")) else {}

    # ------------------------------------------------------------------ the rest

    def finish(self) -> None:
        """Connect the blocks and add contents and creatures."""
        connect(self.grid, self.full)
        for item in self.spec.contents:
            self.grid.contents[item.at] = (item.loot, item.nbt)
        for being in self.spec.entities:
            x, y, z = being.at
            middle = (x + 0.5 if x % 1 == 0 else x, y, z + 0.5 if z % 1 == 0 else z)
            self.grid.entities.append(PlacedEntity(being.id, middle, being.yaw % 360, being.nbt))


def _alike(new: BlockState, old: BlockState) -> bool:
    """Same family: stairs for stairs, slab for slab, wall for wall."""
    return new.path.rpartition("_")[2] == old.path.rpartition("_")[2] or (
        shape_kind(new.name) == shape_kind(old.name) == "cube"
    )


def _material(mix: str | dict[str, float]) -> Material:
    blocks = {mix: 1.0} if isinstance(mix, str) else mix
    weights = np.cumsum(np.array(list(blocks.values()), dtype=np.float64))
    states = tuple(None if name == KEEP else BlockState.parse(name) for name in blocks)
    return Material(states, weights / weights[-1])


def _ivec(cell: NDArray[np.int64]) -> IVec3:
    x, y, z = cell.tolist()
    return x, y, z
