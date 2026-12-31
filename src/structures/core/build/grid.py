"""The blocks of a structure, position by position."""

from collections import Counter
from collections.abc import Collection, Iterable
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from structures.domain.base import Cells, IVec3, Vec3
from structures.domain.block import AIR, BlockState

KEEP_ID = -1


@dataclass(frozen=True, slots=True)
class PlacedEntity:
    """A creature at a point (block units, feet)."""

    id: str
    at: Vec3
    yaw: float
    nbt: str | None


@dataclass
class Grid:
    """Blocks by number: ``cells[x, y, z]`` is an index of ``states``, or -1 for the terrain."""

    size: IVec3
    states: list[BlockState] = field(default_factory=lambda: [AIR])
    contents: dict[IVec3, tuple[str | None, str | None]] = field(default_factory=dict)
    """Position -> loot table and data."""
    entities: list[PlacedEntity] = field(default_factory=list)
    clipped: int = 0
    """Blocks that fell outside."""

    def __post_init__(self) -> None:
        """Start empty."""
        self.cells: NDArray[np.int32] = np.full(self.size, KEEP_ID, dtype=np.int32)
        self._ids = {state: index for index, state in enumerate(self.states)}

    def number(self, state: BlockState | None) -> int:
        """The index of a state; ``None`` is the terrain."""
        if state is None:
            return KEEP_ID
        if state not in self._ids:
            self._ids[state] = len(self.states)
            self.states.append(state)
        return self._ids[state]

    def inside(self, cells: Cells) -> NDArray[np.bool_]:
        """Which positions are in the grid."""
        return np.asarray(((cells >= 0) & (cells < np.array(self.size))).all(axis=1))

    def at(self, position: Iterable[int]) -> BlockState | None:
        """The block at a position; ``None`` for the terrain and outside."""
        x, y, z = position
        if not (0 <= x < self.size[0] and 0 <= y < self.size[1] and 0 <= z < self.size[2]):
            return None
        index = self.cells[x, y, z]
        return None if index == KEEP_ID else self.states[index]

    def put(self, position: IVec3, state: BlockState | None) -> None:
        """Set one block."""
        self.cells[position] = self.number(state)

    def mask(self, names: Collection[str]) -> NDArray[np.bool_]:
        """Where the blocks with these full names are."""
        wanted = [index for index, state in enumerate(self.states) if state.name in names]
        return np.isin(self.cells, wanted)

    def built(self) -> NDArray[np.bool_]:
        """Where there is a block that is not air."""
        return self.cells > self._ids[AIR]

    def count(self) -> Counter[str]:
        """How many of each block, without the air."""
        numbers, counts = np.unique(self.cells[self.built()], return_counts=True)
        total: Counter[str] = Counter()
        for number, amount in zip(numbers.tolist(), counts.tolist(), strict=True):
            total[self.states[number].name] += amount
        return total
