"""Fences, walls, panes, stairs, doors: the shape the game gives them by their neighbors (SPEC-003).

A property that was written in the spec is never changed.
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from structures.core.blocks.kinds import DOUBLE_PLANTS, is_wall
from structures.core.build.grid import Grid
from structures.core.build.turn import CLOCKWISE, OFFSET, OPPOSITE, SIDES
from structures.domain.base import IVec3
from structures.domain.block import BlockState

type FullTest = Callable[[BlockState], bool]

_CLINGING = ("vine", "glow_lichen", "sculk_vein")
_BEFORE = {after: before for before, after in CLOCKWISE.items()}
_AIRS = frozenset({"air", "cave_air"})
_UNFENCED = ("_leaves", "pumpkin", "melon", "jack_o_lantern", "shulker_box", "barrier")


@dataclass
class _Joiner:
    grid: Grid
    full: FullTest

    def near(self, cell: IVec3, side: str) -> BlockState | None:
        """The neighbor on one side."""
        dx, dy, dz = OFFSET[side]
        return self.grid.at((cell[0] + dx, cell[1] + dy, cell[2] + dz))

    def holds(self, cell: IVec3, side: str) -> bool:
        """The neighbor on that side has a whole face toward this block."""
        state = self.near(cell, side)
        if state is None or state.path.endswith(_UNFENCED):
            return False
        if state.path.endswith("_stairs"):
            back = state.get("facing") == OPPOSITE[side]
            return back or (side == "up" and state.get("half") != "top") or (
                side == "down" and state.get("half") == "top"
            )
        if state.path.endswith("_slab"):
            kind = state.get("type") or "bottom"
            return kind == "double" or (side, kind) in {("up", "bottom"), ("down", "top")}
        return self.full(state)

    def joined(self, cell: IVec3, state: BlockState) -> BlockState:
        """The state with the properties its neighbors decide."""
        path = state.path
        if path.endswith("_leaves"):
            return state.with_defaults(persistent="true")
        if path.endswith("_fence"):
            return state.with_defaults(**self._links(cell, lambda s: self._fence(cell, state, s)))
        if path.endswith("_fence_gate"):
            facing = state.get("facing") or "north"
            aside = (self.near(cell, CLOCKWISE[facing]), self.near(cell, _BEFORE[facing]))
            walled = any(other is not None and is_wall(other) for other in aside)
            return state.with_defaults(in_wall=str(walled).lower())
        if path.endswith("_pane") or path == "iron_bars":
            return state.with_defaults(**self._links(cell, lambda s: self._pane(cell, s)))
        if path.endswith("_stairs"):
            return self._stairs(cell, state)
        if path in {"lantern", "soul_lantern"}:
            hangs = self.near(cell, "down") is None or not self._stands(cell)
            above = self.near(cell, "up")
            return state.with_defaults(
                hanging=str(hangs and above is not None and above.path != "air").lower()
            )
        if path in _CLINGING and not any(key in SIDES for key, _ in state.props):
            sides = (*SIDES, "up") if path == "vine" else (*SIDES, "up", "down")
            return state.with_defaults(**{s: str(self.holds(cell, s)).lower() for s in sides})
        return state

    def _stands(self, cell: IVec3) -> bool:
        below = self.near(cell, "down")
        return below is not None and below.path != "air"

    def _links(self, cell: IVec3, test: Callable[[str], bool]) -> dict[str, str]:
        return {side: str(test(side)).lower() for side in SIDES}

    def _fence(self, cell: IVec3, state: BlockState, side: str) -> bool:
        other = self.near(cell, side)
        if other is None:
            return False
        if other.path.endswith("_fence"):
            return ("nether_brick" in other.path) == ("nether_brick" in state.path)
        return self._gate(other, side) or self.holds(cell, side)

    def _pane(self, cell: IVec3, side: str) -> bool:
        other = self.near(cell, side)
        if other is None:
            return False
        joins = other.path.endswith("_pane") or other.path == "iron_bars" or is_wall(other)
        return joins or self.holds(cell, side)

    @staticmethod
    def _gate(other: BlockState, side: str) -> bool:
        """A gate continues the fence on its left and right."""
        if not other.path.endswith("_fence_gate"):
            return False
        return (other.get("facing") or "north") not in {side, OPPOSITE[side]}

    def _stairs(self, cell: IVec3, state: BlockState) -> BlockState:
        state = state.with_defaults(facing="north", half="bottom")
        facing = state.get("facing") or "north"
        shape = "straight"
        for toward, name, check in (
            (facing, "outer", OPPOSITE), (OPPOSITE[facing], "inner", None),
        ):  # fmt: skip
            other = self.near(cell, toward)
            turned = self._stair_facing(other, state)
            if turned is None or turned in {facing, OPPOSITE[facing]}:
                continue
            aside = self.near(cell, check[turned] if check else turned)
            if self._stair_facing(aside, state) == facing:
                continue
            shape = f"{name}_{'left' if turned == _BEFORE[facing] else 'right'}"
            break
        return state.with_defaults(shape=shape)

    @staticmethod
    def _stair_facing(other: BlockState | None, state: BlockState) -> str | None:
        if other is None or not other.path.endswith("_stairs"):
            return None
        if (other.get("half") or "bottom") != state.get("half"):
            return None
        return other.get("facing") or "north"

    def wall(self, cell: IVec3, state: BlockState) -> BlockState:
        """A wall; the block above must be final."""
        above = self.near(cell, "up")
        covered = above is not None and (self.full(above) or above.path.endswith(("_slab", "_stairs")))
        sides: dict[str, str] = {}
        for side in SIDES:
            other = self.near(cell, side)
            linked = other is not None and (
                is_wall(other) or self._gate(other, side) or self._pane(cell, side)
            )
            tall = covered or (above is not None and is_wall(above) and above.get(side) != "none")
            sides[side] = "none" if not linked else "tall" if tall else "low"
        north, east, south, west = (sides[side] for side in SIDES)
        line = north == south and east == west and (north == "none") != (east == "none")
        if above is not None and is_wall(above) and above.get("up") == "true":
            post = True
        elif line and "tall" in {north, east}:
            post = False
        else:
            rests = above is not None and not is_wall(above) and above.path not in _AIRS
            post = not line or rests
        return state.with_defaults(**sides, up=str(post).lower())


def connect(grid: Grid, full: FullTest) -> None:
    """Complete every block whose shape depends on its neighbors."""
    joiner = _Joiner(grid, full)
    _second_halves(grid)
    cells = _cells(grid, lambda state: not is_wall(state) and _joins(state))
    # Every answer comes from the blocks as they were, so the order does not matter.
    changes = [(cell, joiner.joined(cell, state)) for cell, state in cells]
    for cell, state in changes:
        grid.put(cell, state)
    for cell, state in sorted(_cells(grid, is_wall), key=lambda item: -item[0][1]):
        grid.put(cell, joiner.wall(cell, state))


def _joins(state: BlockState) -> bool:
    path = state.path
    endings = ("_leaves", "_fence", "_fence_gate", "_pane", "_stairs")
    return path.endswith(endings) or path in {"iron_bars", "lantern", "soul_lantern", *_CLINGING}


def _cells(grid: Grid, wanted: Callable[[BlockState], bool]) -> list[tuple[IVec3, BlockState]]:
    numbers = [index for index, state in enumerate(grid.states) if wanted(state)]
    found = np.argwhere(np.isin(grid.cells, numbers)).tolist()
    return [((x, y, z), grid.states[grid.cells[x, y, z]]) for x, y, z in found]


def _second_halves(grid: Grid) -> None:
    """The top of doors and tall plants, and the head of beds."""

    def tall(state: BlockState) -> bool:
        half = state.get("half")
        by_name = state.path.endswith("_door") or state.path in DOUBLE_PLANTS
        return half == "lower" or (half is None and by_name)

    for (x, y, z), state in _cells(grid, tall):
        # Written twice, one over the other, is still one door.
        if grid.at((x, y - 1, z)) == state.with_props(half="lower"):
            grid.put((x, y, z), state.with_props(half="upper"))
            continue
        grid.put((x, y, z), state.with_props(half="lower"))
        if y + 1 < grid.size[1]:
            grid.put((x, y + 1, z), state.with_props(half="upper"))
    for (x, y, z), state in _cells(
        grid, lambda state: state.path.endswith("_bed") and state.get("part") is None
    ):
        foot = state.with_defaults(facing="north", part="foot")
        grid.put((x, y, z), foot)
        dx, _, dz = OFFSET[foot.get("facing") or "north"]
        if grid.inside(np.array([[x + dx, y, z + dz]]))[0]:
            grid.put((x + dx, y, z + dz), foot.with_props(part="head"))
