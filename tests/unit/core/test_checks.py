from typing import Any

import pytest

from helpers.specs import HOUSE, spec
from structures.core.blocks.library import BlockLibrary
from structures.core.build.builder import build
from structures.core.space import Space
from structures.core.validation import Site, check
from structures.domain.report import Report
from structures.domain.spec import StructureSpec

FLOOR = {"type": "box", "start": [0, 0, 0], "end": [8, 0, 8], "block": "w"}


def report(library: BlockLibrary, made: StructureSpec) -> Report:
    built = build(made)
    return check(Site(built.grid, Space(built.grid, made.ground), library, built.empty_steps))


def codes(library: BlockLibrary, *steps: dict[str, Any], **more: Any) -> set[str]:
    return {issue.code for issue in report(library, spec(*steps, **more)).issues}


def test_a_correct_house_is_quiet(library: BlockLibrary) -> None:
    found = report(library, StructureSpec.model_validate(HOUSE))
    assert found.issues == ()
    assert found.blocks == sum(found.materials.values())


def test_house_without_a_door(library: BlockLibrary) -> None:
    steps = [step for step in HOUSE["steps"] if step["id"] != "door"]
    found = report(library, StructureSpec.model_validate(HOUSE | {"steps": steps}))
    assert {issue.code for issue in found.issues} == {"closed_room", "out_of_reach"}


def put(block: str, x: int, y: int, z: int) -> dict[str, Any]:
    return {"type": "grid", "at": [x, y, z], "rows": ["a"], "legend": {"a": f"minecraft:{block}"}}


@pytest.mark.parametrize(
    ("steps", "code"),
    [
        ([put("stoen", 0, 0, 0)], "unknown_block"),
        ([put("oak_slab[type=side]", 0, 0, 0)], "unknown_state"),
        ([FLOOR, put("stone", 4, 4, 4)], "floating"),
        ([FLOOR, put("torch", 4, 3, 4)], "no_support"),
        ([FLOOR, put("wall_torch[facing=south]", 4, 1, 4)], "no_support"),
        (
            [FLOOR, put("glass_pane", 4, 1, 3), put("wall_torch[facing=south]", 4, 1, 4)],
            "no_support",
        ),
        ([FLOOR, put("grass", 4, 1, 4)], "no_support"),
        ([FLOOR, put("sand", 4, 3, 4)], "no_support"),
        ([FLOOR | {"end": [9, 0, 8]}], "clipped"),
        ([FLOOR, FLOOR | {"on": ["p"]}], "empty_step"),
    ],
)
def test_each_rule_finds_its_case(
    library: BlockLibrary, steps: list[dict[str, Any]], code: str
) -> None:
    assert code in codes(library, *steps)


@pytest.mark.parametrize(
    "steps",
    [
        [put("grass", 4, 1, 4)],  # over the world's own ground
        [FLOOR, put("torch", 4, 1, 4)],
        [FLOOR, put("stone", 4, 1, 3), put("wall_torch[facing=south]", 4, 1, 4)],
        [FLOOR, put("stone", 4, 1, 4), put("stone", 5, 2, 5)],  # joined by the edge
        [put("grass_block", 4, 0, 4), put("grass", 4, 1, 4)],
    ],
)
def test_what_is_held_is_quiet(library: BlockLibrary, steps: list[dict[str, Any]]) -> None:
    assert codes(library, *steps) == set()


def test_a_chest_needs_a_way_up(library: BlockLibrary) -> None:
    column = {"type": "box", "start": [4, 0, 4], "end": [4, 5, 4], "block": "w"}
    chest = put("chest", 4, 6, 4)
    assert codes(library, FLOOR, column, chest) == {"out_of_reach"}
    ladder = {
        "type": "box",
        "start": [4, 1, 5],
        "end": [4, 5, 5],
        "block": "minecraft:ladder[facing=south]",
    }
    assert codes(library, FLOOR, column, chest, ladder) == set()


def test_cellar_with_and_without_a_way_in(library: BlockLibrary) -> None:
    cellar = {"type": "box", "start": [2, 0, 2], "end": [6, 4, 6], "block": "w", "part": "shell",
              "inside": "air"}  # fmt: skip
    way = {
        "type": "box",
        "start": [4, 1, 3],
        "end": [4, 4, 3],
        "block": "minecraft:ladder[facing=south]",
    }
    assert codes(library, cellar, ground=4) == {"closed_room"}
    assert codes(library, cellar, way, ground=4) == set()


def test_entity_places(library: BlockLibrary) -> None:
    cat = {"id": "minecraft:cat"}
    assert codes(library, FLOOR, entities=[cat | {"at": [4, 0, 4]}]) == {"entity_place"}
    assert codes(library, FLOOR, entities=[cat | {"at": [4, 20, 4]}]) == {"entity_place"}
    assert codes(library, FLOOR, entities=[cat | {"at": [4, 1, 4]}]) == set()


def test_content_without_a_block(library: BlockLibrary) -> None:
    found = codes(library, FLOOR, contents=[{"at": [4, 3, 4], "loot": "chests/a"}])
    assert "lost_content" in found
