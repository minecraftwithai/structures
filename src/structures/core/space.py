"""Where a player can stand, walk and look for things in a structure."""

from dataclasses import dataclass
from functools import cached_property
from itertools import product

import numpy as np
from numpy.typing import NDArray

from structures.core.blocks import kinds
from structures.core.build.grid import KEEP_ID, Grid

type Mask = NDArray[np.bool_]
PAD = 2
HEAD = 4
MAX_DROP = 3
ARM = 2
_UP = np.array([0, 1, 0])


@dataclass
class Space:
    """The grid with a strip of terrain around it. Masks are indexed ``[x + PAD, y, z + PAD]``."""

    grid: Grid
    ground: int

    def _padded(self, wanted: NDArray[np.bool_], outside: Mask) -> Mask:
        """A mask of block states, spread over the padded space; terrain comes from ``outside``."""
        full = outside.copy()
        inner = full[PAD:-PAD, : self.grid.size[1], PAD:-PAD]
        painted = self.grid.cells != KEEP_ID
        inner[painted] = wanted[self.grid.cells[painted]]
        return full

    @cached_property
    def earth(self) -> Mask:
        """The world's terrain where nothing was painted: solid up to the ground layer."""
        wide, tall, deep = self.grid.size
        earth = np.zeros((wide + 2 * PAD, tall + HEAD, deep + 2 * PAD), dtype=np.bool_)
        earth[:, : self.ground + 1] = True
        return earth

    @cached_property
    def open(self) -> Mask:
        """The body of the player fits."""
        wanted = np.array([kinds.is_open(state) for state in self.grid.states])
        return self._padded(wanted, ~self.earth)

    @cached_property
    def climbable(self) -> Mask:
        """Ladders and vines."""
        wanted = np.array([state.path in kinds.CLIMBABLE for state in self.grid.states])
        return self._padded(wanted, np.zeros_like(self.earth))

    @cached_property
    def built(self) -> Mask:
        """Blocks of the structure that are not air."""
        full = np.zeros_like(self.earth)
        full[PAD:-PAD, : self.grid.size[1], PAD:-PAD] = self.grid.built()
        return full

    @cached_property
    def standing(self) -> Mask:
        """Cells where the feet of a player can be."""
        tall = np.array([state.path.endswith(("_fence", "_wall")) for state in self.grid.states])
        floor = ~self.open & ~self._padded(tall, np.zeros_like(self.earth))
        found = np.zeros_like(self.earth)
        found[:, 1:-1] = self.open[:, 1:-1] & self.open[:, 2:] & floor[:, :-2]
        found[:, 1:-1] |= self.climbable[:, 1:-1] & self.open[:, 2:]
        return found

    @cached_property
    def walked(self) -> Mask:
        """Cells reached on foot from outside: steps, stairs, ladders and small drops."""
        found = np.zeros_like(self.earth)
        edge = np.ones_like(self.earth)
        edge[1:-1, :, 1:-1] = False
        level = self.ground + 1
        found[:, level] = (edge & self.standing)[:, level]
        front = np.argwhere(found)
        while len(front):
            front = self._next(front, found)
            found[tuple(front.T)] = True
        return found

    def _next(self, cells: NDArray[np.intp], found: Mask) -> NDArray[np.intp]:
        steps = []
        above = self._get(self.open, cells + _UP * 2)
        for move in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            beside = cells + np.array((move[0], 0, move[1]))
            steps.append(beside[above & self._get(self.standing, beside + _UP)] + _UP)
            free = self._get(self.open, beside) & self._get(self.open, beside + _UP)
            for drop in range(MAX_DROP + 1):
                lower = beside - _UP * drop
                free = free & self._get(self.open, lower)
                steps.append(lower[free & self._get(self.standing, lower)])
        hanging = cells[self._get(self.climbable, cells)]
        steps.append(hanging + _UP)
        steps.append(cells - _UP)
        after = np.concatenate(steps)
        after = after[self._get(self.standing, after) & ~self._get(found, after)]
        return np.unique(after, axis=0)

    def _get(self, mask: Mask, cells: NDArray[np.intp]) -> Mask:
        inside = ((cells >= 0) & (cells < np.array(mask.shape))).all(axis=1)
        out = np.zeros(len(cells), dtype=np.bool_)
        out[inside] = mask[tuple(cells[inside].T)]
        return out

    @cached_property
    def touched(self) -> Mask:
        """Cells the player gets to with the hand from where they walked."""
        found = self.walked.copy()
        found[:, 1:] |= found[:, :-1]
        for _ in range(ARM):
            found = found | (dilate(found) & self.open)
        return dilate(found)

    def floors(self, most: int = 4) -> tuple[int, ...]:
        """Heights (of the feet) with the most room to stand under a roof or walls, bottom up."""
        inner = self.standing[PAD:-PAD, :, PAD:-PAD].copy()
        inner &= np.maximum.accumulate(self.built[PAD:-PAD, ::-1, PAD:-PAD], axis=1)[:, ::-1]
        sizes = inner.sum(axis=(0, 2))
        found: list[int] = []
        for level in np.argsort(-sizes, kind="stable").tolist():
            if len(found) == most or sizes[level] < max(4, sizes.max() / 4):
                break
            if all(abs(level - other) >= 3 for other in found):
                found.append(level)
        return tuple(sorted(found)) or (min(self.ground + 1, self.grid.size[1] - 1),)


def dilate(mask: Mask) -> Mask:
    """The mask and its neighbors on the six sides."""
    out = mask.copy()
    out[1:] |= mask[:-1]
    out[:-1] |= mask[1:]
    out[:, 1:] |= mask[:, :-1]
    out[:, :-1] |= mask[:, 1:]
    out[:, :, 1:] |= mask[:, :, :-1]
    out[:, :, :-1] |= mask[:, :, 1:]
    return out


_ALL_AROUND = np.array([move for move in product((-1, 0, 1), repeat=3) if any(move)])
_SIX_SIDES = _ALL_AROUND[np.abs(_ALL_AROUND).sum(axis=1) == 1]


def flood(seeds: Mask, within: Mask, *, corners: bool = False) -> Mask:
    """Everything in ``within`` joined to the seeds by the sides, or also by edges and corners."""
    found = seeds & within
    front = np.argwhere(found)
    moves = _ALL_AROUND if corners else _SIX_SIDES
    limit = np.array(within.shape)
    while len(front):
        near = (front[:, None] + moves).reshape(-1, 3)
        near = near[((near >= 0) & (near < limit)).all(axis=1)]
        near = near[within[tuple(near.T)] & ~found[tuple(near.T)]]
        found[tuple(near.T)] = True
        front = np.unique(near, axis=0)
    return found


def pieces(mask: Mask, most: int = 20, *, corners: bool = False) -> list[Mask]:
    """The separate parts of a mask, at most ``most`` of them."""
    left = mask.copy()
    found: list[Mask] = []
    while len(found) < most and left.any():
        seed = np.zeros_like(left)
        seed[tuple(np.argwhere(left)[0])] = True
        part = flood(seed, left, corners=corners)
        found.append(part)
        left &= ~part
    return found
