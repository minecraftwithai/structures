"""What often goes wrong in a building (SPEC-006). Nothing here stops anything."""

from collections.abc import Iterator
from difflib import get_close_matches

import numpy as np
from numpy.typing import NDArray

from structures.core.blocks import kinds
from structures.core.build.turn import OFFSET, OPPOSITE
from structures.core.space import PAD, flood, pieces
from structures.core.validation.registry import RULES, Site, rule
from structures.domain.base import IVec3
from structures.domain.block import BlockState
from structures.domain.report import Issue, Report, Severity

SHOWN = 5
_CLINGING = frozenset({"vine", "glow_lichen", "sculk_vein"})
SMALL_GAP = 4
"""Closed holes with fewer blocks are normal inside walls and roofs."""


def _places(cells: NDArray[np.intp], pad: int = 0) -> tuple[IVec3, ...]:
    return tuple((x - pad, y, z - pad) for x, y, z in cells[:SHOWN].tolist())


def _warn(code: str, message: str, at: tuple[IVec3, ...] = ()) -> Issue:
    return Issue(code=code, severity=Severity.WARNING, message=message, at=at)


def _cells_of(site: Site, wanted: set[int]) -> NDArray[np.intp]:
    return np.argwhere(np.isin(site.grid.cells, sorted(wanted)))


@rule("unknown_block")
def _unknown_block(site: Site) -> Iterator[Issue]:
    names = {state.name for state in site.grid.states}
    for name in sorted(name for name in names if not site.library.knows(name)):
        cells = np.argwhere(site.grid.mask({name}))
        if not len(cells) or name in {"minecraft:air", "minecraft:cave_air"}:
            continue
        near = get_close_matches(name, site.library.names, 3)
        hint = (
            f"Did you mean {', '.join(near)}?"
            if near
            else ("For a block of a mod, give its resources folder with use_resources.")
        )
        yield _warn("unknown_block", f"{name} does not exist ({len(cells)} blocks). {hint}",
                    _places(cells))  # fmt: skip


@rule("unknown_state")
def _unknown_state(site: Site) -> Iterator[Issue]:
    for number, state in enumerate(site.grid.states):
        known = site.library.properties(state.name)
        for prop, value in state.props:
            if prop in known and value not in known[prop]:
                cells = _cells_of(site, {number})
                if len(cells):
                    yield _warn(
                        "unknown_state",
                        f"{state.name}: {prop} cannot be {value!r}, only {', '.join(known[prop])}",
                        _places(cells),
                    )


@rule("floating")
def _floating(site: Site) -> Iterator[Issue]:
    space = site.space
    earth = space.earth & ~space.built
    resting = space.built.copy()
    resting[:, 1:] &= earth[:, :-1]
    resting[:, space.ground + 1 + 1 :] = False
    resting[:, : space.ground + 1] = space.built[:, : space.ground + 1]
    loose = space.built & ~flood(resting, space.built, corners=True)
    if loose.any():
        parts = pieces(loose, corners=True)
        first = np.array([np.argwhere(part)[0] for part in parts])
        yield _warn(
            "floating",
            f"{len(parts)} part(s) in the air, {int(loose.sum())} blocks in all, not joined to "
            "the ground. Join them or remove them, unless that is the idea.",
            _places(first, PAD),
        )


@rule("closed_room")
def _closed_room(site: Site) -> Iterator[Issue]:
    space = site.space
    outside = np.zeros_like(space.open)
    outside[:, -1] = True
    shut = space.open & ~flood(outside, space.open)
    rooms = [part for part in pieces(shut) if part.sum() >= SMALL_GAP and
             (part[:, 1:] & part[:, :-1]).any()]  # fmt: skip
    if rooms:
        first = np.array([np.argwhere(room)[0] for room in rooms])
        sizes = ", ".join(str(int(room.sum())) for room in rooms[:SHOWN])
        yield _warn(
            "closed_room",
            f"{len(rooms)} closed room(s) with no way in ({sizes} blocks of air). Open a door, a "
            "stair or a hole, or fill the gap.",
            _places(first, PAD),
        )


@rule("out_of_reach")
def _out_of_reach(site: Site) -> Iterator[Issue]:
    space = site.space
    wanted = {i for i, state in enumerate(site.grid.states) if kinds.is_container(state)}
    cells = [tuple(cell) for cell in _cells_of(site, wanted).tolist()]
    cells += [cell for cell in site.grid.contents if cell not in cells]
    far = []
    for x, y, z in cells:
        if site.grid.at((x, y, z)) is not None and not space.touched[x + PAD, y, z + PAD]:
            far.append((x, y, z))
    if far:
        yield _warn(
            "out_of_reach",
            f"{len(far)} chest(s) or special block(s) the player does not reach on foot from "
            "outside. Check doors, stairs (one block up at a time) and headroom of 2 blocks.",
            tuple(far[:SHOWN]),
        )


@rule("entity_place")
def _entity_place(site: Site) -> Iterator[Issue]:
    for item in site.grid.entities:
        x, y, z = (int(np.floor(value + 1e-6)) for value in item.at)
        cell = (x, y, z)
        inside = all(0 <= value < side for value, side in zip(cell, site.grid.size, strict=True))
        if not inside:
            yield _warn("entity_place", f"{item.id} is outside the structure", (cell,))
        elif not site.space.open[x + PAD, y, z + PAD]:
            yield _warn("entity_place", f"{item.id} is inside a block", (cell,))
        elif not site.space.standing[x + PAD, y, z + PAD]:
            yield Issue(code="entity_place", severity=Severity.INFO, at=(cell,),
                        message=f"{item.id} has no floor under it or no room for the head"
                        )  # fmt: skip


@rule("no_support")
def _no_support(site: Site) -> Iterator[Issue]:
    lost: dict[str, list[IVec3]] = {}
    numbers = {i for i, state in enumerate(site.grid.states) if _picky(state)}
    for x, y, z in _cells_of(site, numbers).tolist():
        state = site.grid.at((x, y, z))
        assert state is not None
        if not _held(site, (x, y, z), state):
            lost.setdefault(state.path, []).append((x, y, z))
    for name, cells in lost.items():
        need = (
            "dirt or grass below" if name in kinds.NEEDS_SOIL else
            "a block to hold it (below, behind or above, as in the game)"
        )  # fmt: skip
        yield _warn("no_support", f"{len(cells)} {name} without {need}: the game drops it",
                    tuple(cells[:SHOWN]))  # fmt: skip


def _picky(state: BlockState) -> bool:
    return (
        kinds.needs_floor(state)
        or kinds.needs_wall(state)
        or state.path in kinds.NEEDS_SOIL | kinds.FALLING | _CLINGING | {"lantern", "soul_lantern"}
    )


def _held(site: Site, cell: IVec3, state: BlockState) -> bool:
    x, y, z = cell

    def firm(side: str) -> bool:
        dx, dy, dz = OFFSET[side]
        if y + dy < 0:
            return True
        return not site.space.open[x + dx + PAD, y + dy, z + dz + PAD]

    below = site.grid.at((x, y - 1, z))
    if state.get("half") == "upper":
        return below is not None and below.name == state.name
    if state.path in kinds.NEEDS_SOIL:
        return below.path in kinds.SOIL if below else y - 1 <= site.space.ground
    if kinds.needs_wall(state):
        dx, _, dz = OFFSET[OPPOSITE[state.get("facing") or "north"]]
        behind = site.grid.at((x + dx, y, z + dz))
        # Panes, fences and the like do not hold a torch.
        return behind is not None and (
            site.library.is_full(behind) or behind.path.endswith("_stairs")
        )
    if state.path in _CLINGING:
        above = site.grid.at((x, y + 1, z))
        hanging = state.path == "vine" and above is not None and above.path == "vine"
        return hanging or any(value == "true" and firm(side) for side, value in state.props)
    if state.path in {"lantern", "soul_lantern"}:
        above = site.grid.at((x, y + 1, z))
        return firm("down") or (above is not None and not kinds.is_open(above))
    return firm("down")


@rule("clipped")
def _clipped(site: Site) -> Iterator[Issue]:
    if site.grid.clipped:
        yield Issue(
            code="clipped",
            severity=Severity.INFO,
            message=f"{site.grid.clipped} painted blocks fell outside 'size' and were cut",
        )


@rule("empty_step")
def _empty_step(site: Site) -> Iterator[Issue]:
    if site.empty_steps:
        yield _warn(
            "empty_step",
            f"steps that painted nothing: {', '.join(site.empty_steps)}. Check positions and 'on'",
        )


@rule("lost_content")
def _lost_content(site: Site) -> Iterator[Issue]:
    lost = [cell for cell in site.grid.contents if not _is_block(site.grid.at(cell))]
    if lost:
        yield _warn("lost_content", f"{len(lost)} 'contents' with no block there",
                    tuple(lost[:SHOWN]))  # fmt: skip


def _is_block(state: BlockState | None) -> bool:
    return state is not None and state.path != "air"


def check(site: Site) -> Report:
    """Run every rule and count the blocks."""
    issues = [issue for found in RULES.values() for issue in found(site)]
    issues.sort(key=lambda issue: issue.severity != Severity.WARNING)
    counts = site.grid.count()
    return Report(
        size=site.grid.size,
        blocks=counts.total(),
        materials=dict(counts.most_common(12)),
        issues=tuple(issues),
    )
