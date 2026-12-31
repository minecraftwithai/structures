from typing import Any

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from helpers.specs import HOUSE, made, spec
from structures.core.build.builder import build
from structures.core.export.nbt import Byte, Float, IntArray, Long, Short, dump, load, parse_text
from structures.core.export.structure import structure_file, structure_path, worldgen_files
from structures.domain.spec import StructureSpec, Worldgen
from structures.errors import SpecError

NUMBER = st.integers(-(2**31), 2**31 - 1)
VALUE = st.recursive(
    st.one_of(NUMBER, st.text(max_size=8), st.floats(allow_nan=False),
              st.integers(-128, 127).map(Byte), st.integers(-(2**63), 2**63 - 1).map(Long)),
    lambda inner: st.dictionaries(st.text(max_size=5), inner, max_size=3),
    max_leaves=8,
)  # fmt: skip


@given(st.dictionaries(st.text(max_size=5), VALUE, max_size=4), st.lists(NUMBER, max_size=4))
def test_nbt_round_trip(data: dict[str, Any], numbers: list[int]) -> None:
    whole = data | {"numbers": numbers, "packed": IntArray(numbers)}
    assert load(dump(whole)) == whole
    assert dump(whole) == dump(whole)


def test_command_text_keeps_the_types() -> None:
    found = parse_text('{A:1b,b:2s,c:3,d:4L,e:5f,f:0.5,g:"a \\"b\\"",h:[1,2],i:[I;1,2],j:{k:yes}}')
    assert found == {"A": 1, "b": 2, "c": 3, "d": 4, "e": 5.0, "f": 0.5, "g": 'a "b"',
                     "h": [1, 2], "i": (1, 2), "j": {"k": "yes"}}  # fmt: skip
    kinds = [type(found[key]) for key in ("A", "b", "c", "d", "e", "f", "i")]
    assert kinds == [Byte, Short, int, Long, Float, float, IntArray]


@pytest.mark.parametrize("text", ["", "{", "{a}", "{a:1", "[1]", "{a:1} x", "{a:§}"])
def test_bad_command_text_shows_an_example(text: str) -> None:
    with pytest.raises(SpecError, match="NoAI:1b"):
        parse_text(text)


def test_file_has_every_block_content_and_creature() -> None:
    grid = build(StructureSpec.model_validate(HOUSE)).grid
    data = load(structure_file(grid, 3465))
    assert data["DataVersion"] == 3465
    assert data["size"] == [9, 9, 9]
    cells = np.full(grid.size, -1)
    for block in data["blocks"]:
        cells[tuple(block["pos"])] = block["state"]
        entry = data["palette"][block["state"]]
        x, y, z = block["pos"]
        state = grid.at((x, y, z))
        assert state is not None
        assert entry["Name"] == state.name
        assert entry.get("Properties", {}) == dict(state.props)
    assert np.array_equal(cells == -1, grid.cells == -1)
    (chest,) = (block for block in data["blocks"] if "nbt" in block)
    assert chest["nbt"] == {"id": "minecraft:chest", "LootTable": "minecraft:chests/simple_dungeon"}
    (cat,) = data["entities"]
    assert cat["pos"] == [4.5, 1, 4.5] and cat["blockPos"] == [4, 1, 4]
    assert cat["nbt"]["id"] == "minecraft:cat" and cat["nbt"]["Tame"] == 1


def test_terrain_is_left_out_and_air_is_kept() -> None:
    grid = made({"type": "box", "start": [0, 0, 0], "end": [1, 0, 0], "block": "air"})
    data = load(structure_file(grid, 3465))
    assert len(data["blocks"]) == 2 and data["palette"] == [{"Name": "minecraft:air"}]


def test_folder_follows_the_version() -> None:
    assert structure_path("m", "a", 3465) == "data/m/structures/a.nbt"
    assert structure_path("m", "a", 3953) == "data/m/structure/a.nbt"


def test_worldgen_points_to_itself() -> None:
    world = Worldgen(biomes=("#minecraft:is_forest",))
    grid = made({"type": "box", "start": [0, 0, 0], "end": [8, 0, 8], "block": "w"})
    content = worldgen_files("m", "a", world, grid, 0)
    structure = content["data/m/worldgen/structure/a.json"]
    assert structure["start_pool"] == "m:a" and structure["terrain_adaptation"] == "beard_thin"
    assert content["data/m/worldgen/structure_set/a.json"]["structures"][0]["structure"] == "m:a"
    pool = content["data/m/worldgen/template_pool/a.json"]
    assert pool["elements"][0]["element"]["location"] == "m:a"
    assert content["data/m/tags/worldgen/biome/has_structure/a.json"]["values"] == [
        "#minecraft:is_forest"
    ]
    buried = worldgen_files("m", "a", world, grid, 4)["data/m/worldgen/structure/a.json"]
    assert buried["start_height"] == {"absolute": -4} and buried["terrain_adaptation"] == "none"


def test_very_wide_structure_cannot_shape_the_ground() -> None:
    wide = build(spec({"type": "box", "start": [0, 0, 0], "end": [1, 0, 0], "block": "w"},
                      size=(120, 2, 2))).grid  # fmt: skip
    with pytest.raises(SpecError, match="use 'none'"):
        worldgen_files("m", "a", Worldgen(biomes=("a",)), wide, 0)
