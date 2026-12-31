"""Turning and reflecting block states along with their positions (SPEC-002)."""

from dataclasses import dataclass

import numpy as np

from structures.domain.base import Cells
from structures.domain.block import BlockState

CLOCKWISE = {"north": "east", "east": "south", "south": "west", "west": "north"}
OPPOSITE = {
    "north": "south", "south": "north", "east": "west", "west": "east", "up": "down", "down": "up",
}  # fmt: skip
OFFSET = {
    "north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0), "west": (-1, 0, 0),
    "up": (0, 1, 0), "down": (0, -1, 0),
}  # fmt: skip
SIDES = ("north", "east", "south", "west")
_LEFT_RIGHT = {"left": "right", "right": "left"}
_RAIL_ORDER = ("north", "south", "east", "west")


@dataclass(frozen=True, slots=True)
class Transform:
    """Reflect (``flip`` 'x' or 'z'), then turn clockwise around ``center``, then move."""

    turns: int = 0
    flip: str | None = None
    center: tuple[float, float] = (0.0, 0.0)
    shift: tuple[int, int, int] = (0, 0, 0)

    def cells(self, cells: Cells) -> Cells:
        """Where block positions end up."""
        moved = self.points(cells.astype(np.float64))
        return np.asarray(np.rint(moved), dtype=np.int64)

    def points(self, points: np.ndarray) -> np.ndarray:
        """Where points end up; ``center`` is measured in the same units."""
        x, z = points[:, 0] - self.center[0], points[:, 2] - self.center[1]
        x = -x if self.flip == "x" else x
        z = -z if self.flip == "z" else z
        for _ in range(self.turns % 4):
            x, z = -z, x
        out = np.stack([x + self.center[0], points[:, 1], z + self.center[1]], axis=1)
        return np.asarray(out + np.asarray(self.shift))

    def side(self, side: str) -> str:
        """Where a direction ends up."""
        if (self.flip == "x" and side in {"east", "west"}) or (
            self.flip == "z" and side in {"north", "south"}
        ):
            side = OPPOSITE[side]
        for _ in range(self.turns % 4):
            side = CLOCKWISE.get(side, side)
        return side

    def state(self, state: BlockState) -> BlockState:
        """The state a block has after moving."""
        if not state.props or (self.turns % 4 == 0 and self.flip is None):
            return state
        return BlockState(state.name, tuple(sorted(map(self._prop, state.props))))

    def _prop(self, item: tuple[str, str]) -> tuple[str, str]:
        key, value = item
        if key in SIDES:
            return self.side(key), value
        if key == "facing":
            return key, self.side(value)
        if key == "axis" and self.turns % 2:
            return key, {"x": "z", "z": "x"}.get(value, value)
        if key == "rotation":
            turned = int(value)
            if self.flip:
                turned = (16 if self.flip == "x" else 8) - turned
            return key, str((turned + 4 * self.turns) % 16)
        if key == "hinge" and self.flip:
            return key, _LEFT_RIGHT[value]
        if key == "orientation":
            return key, "_".join(self.side(part) for part in value.split("_"))
        if key == "shape":
            return key, self._shape(value)
        return item

    def _shape(self, value: str) -> str:
        first, _, second = value.partition("_")
        if second in _LEFT_RIGHT:  # stairs
            return f"{first}_{_LEFT_RIGHT[second]}" if self.flip else value
        if first == "ascending":
            return f"{first}_{self.side(second)}"
        if second in SIDES:  # rails
            ends = sorted((self.side(first), self.side(second)), key=_RAIL_ORDER.index)
            return "_".join(ends)
        return value
