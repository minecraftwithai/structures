import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from helpers.specs import look, made, spec
from structures.core.build.builder import build
from structures.core.build.turn import Transform
from structures.domain.block import BlockState
from structures.domain.spec import StructureSpec
from structures.errors import SpecError

FULL = {"type": "box", "start": [0, 0, 0], "end": [8, 8, 8], "block": "w"}


@pytest.mark.parametrize(
    ("plane", "left_top", "right_bottom"),
    [
        ("south", (0, 1, 0), (1, 0, 0)),
        ("north", (1, 1, 0), (0, 0, 0)),
        ("east", (0, 1, 1), (0, 0, 0)),
        ("west", (0, 1, 0), (0, 0, 1)),
        ("floor", (0, 0, 0), (1, 0, 1)),
    ],
)
def test_facade_is_drawn_as_seen_from_outside(
    plane: str, left_top: tuple[int, int, int], right_bottom: tuple[int, int, int]
) -> None:
    grid = made({"type": "grid", "plane": plane, "at": [0, 0, 0], "rows": ["w.", ".p"]})
    assert look(grid, *left_top) == "stone_bricks"
    assert look(grid, *right_bottom) == "oak_planks"
    assert grid.built().sum() == 2


def test_layers_go_inward_on_a_side() -> None:
    step = {"type": "grid", "at": [0, 0, 0], "layers": [["w"], ["p"]]}
    assert look(made(step | {"plane": "south"}), 0, 0, 1) == "stone_bricks"
    assert look(made(step | {"plane": "north"}), 0, 0, 0) == "stone_bricks"
    assert look(made(step | {"plane": "floor"}), 0, 1, 0) == "oak_planks"


STATES = (
    "oak_stairs[facing=east,half=top,shape=inner_left]", "oak_log[axis=x]",
    "vine[east=true,north=false,south=true,west=false]", "rail[shape=south_east]",
    "powered_rail[shape=ascending_west]", "oak_sign[rotation=3]", "oak_door[hinge=left]",
    "jigsaw[orientation=up_east]",
)  # fmt: skip


@pytest.mark.parametrize("text", STATES)
@given(turns=st.integers(0, 3), flip=st.sampled_from([None, "x", "z"]))
def test_turning_and_reflecting_can_be_undone(text: str, turns: int, flip: str | None) -> None:
    state = BlockState.parse(text)
    turned = Transform(turns).state(Transform(0, flip).state(state))
    assert Transform(0, flip).state(Transform((4 - turns) % 4).state(turned)) == state


def test_spin_makes_the_four_sides() -> None:
    grid = made({"type": "grid", "at": [4, 0, 8], "rows": ["s"], "spin": {}}, palette={
        "s": "ladder[facing=south]"})  # fmt: skip
    assert look(grid, 4, 0, 8) == "ladder[facing=south]"
    assert look(grid, 0, 0, 4) == "ladder[facing=west]"
    assert look(grid, 4, 0, 0) == "ladder[facing=north]"
    assert look(grid, 8, 0, 4) == "ladder[facing=east]"


def test_spin_between_blocks_explains_the_center() -> None:
    with pytest.raises(SpecError, match="'center'"):
        made(FULL | {"spin": {}}, size=(9, 9, 8))


def test_repeat_turns_with_the_shape() -> None:
    row = {"type": "box", "start": [4, 0, 8], "end": [4, 0, 8], "block": "w",
           "repeat": {"count": 2, "offset": [2, 0, 0]}, "spin": {}}  # fmt: skip
    grid = made(row)
    assert {tuple(cell) for cell in np.argwhere(grid.built()).tolist()} == {
        (4, 0, 8), (6, 0, 8), (0, 0, 4), (0, 0, 6), (4, 0, 0), (2, 0, 0), (8, 0, 4), (8, 0, 2),
    }  # fmt: skip


def test_same_seed_same_blocks() -> None:
    step = FULL | {"block": "mix"}
    first, again, other = made(step), made(step), made(step, seed=1)
    assert np.array_equal(first.cells, again.cells)
    assert not np.array_equal(first.cells, other.cells)
    share = first.count()["minecraft:stone"] / 729
    assert 0.4 < share < 0.6


def test_changing_a_step_keeps_the_luck_of_the_others() -> None:
    wall = FULL | {"id": "wall", "block": "mix"}
    alone = made(wall)
    after = made({"type": "box", "start": [0, 0, 0], "end": [0, 0, 0], "block": "p"}, wall)
    assert alone.count() == after.count()


def test_on_only_paints_over_those_blocks() -> None:
    grid = made(
        {"type": "box", "start": [0, 0, 0], "end": [8, 0, 3], "block": "w"},
        {"type": "box", "start": [0, 0, 0], "end": [8, 0, 8], "block": "p", "on": ["w"]},
    )
    assert grid.count() == {"minecraft:oak_planks": 36}


def test_cylinder_is_round_and_hollow() -> None:
    grid = made({"type": "cylinder", "center": [4, 0, 4], "radius": 4, "height": 3, "block": "w",
                 "wall": 1, "inside": "air"})  # fmt: skip
    assert look(grid, 0, 0, 4) == look(grid, 8, 2, 4) == "stone_bricks"
    assert look(grid, 4, 1, 4) == "air"
    assert look(grid, 0, 0, 0) == ""
    assert np.array_equal(grid.cells, grid.cells[::-1]) and np.array_equal(
        grid.cells, np.swapaxes(grid.cells, 0, 2)
    )


def test_dome_keeps_only_the_top() -> None:
    grid = made({"type": "ellipsoid", "center": [4, 3, 4], "radius": 3, "half": "top",
                 "block": "w"})  # fmt: skip
    assert not grid.built()[:, :3].any()
    assert look(grid, 4, 6, 4) == "stone_bricks"


def test_flat_path_is_one_block_high() -> None:
    road = {"type": "path", "points": [[4, 1, 0], [4, 1, 8]], "radius": 1, "block": "p"}
    assert made(road | {"flat": True}).built().sum(axis=(0, 2)).tolist()[:3] == [0, 27, 0]
    assert made(road).built()[4, 2].any()


@pytest.mark.parametrize("clockwise", [True, False])
def test_spiral_rises_without_holes(clockwise: bool) -> None:
    grid = made({"type": "spiral", "center": [4, 4], "bottom": 0, "top": 7, "radius": 3, "inner": 1,
                 "rise": 8, "block": "t", "clockwise": clockwise})  # fmt: skip
    assert (grid.built().sum(axis=(0, 2))[:8] > 0).all()
    # North side: clockwise it is the start, and the east comes after.
    east, west = grid.built()[6:8, :, 4].any(axis=0), grid.built()[1:3, :, 4].any(axis=0)
    first, last = (east, west) if clockwise else (west, east)
    assert np.flatnonzero(first)[0] < np.flatnonzero(last)[0]


def test_roof_needs_stairs() -> None:
    with pytest.raises(SpecError, match="must be stairs"):
        made({"type": "roof", "start": [1, 1, 1], "end": [7, 7], "block": "w"})


def test_roof_slopes_up_to_the_ridge() -> None:
    grid = made({"type": "roof", "start": [1, 1, 1], "end": [7, 7], "block": "s", "top": "p",
                 "gable": "w"})  # fmt: skip
    assert look(grid, 4, 0, 0).startswith("oak_stairs[facing=south")
    assert look(grid, 4, 0, 8).startswith("oak_stairs[facing=north")
    assert look(grid, 4, 4, 4) == "oak_planks"
    assert look(grid, 1, 2, 4) == "stone_bricks"
    assert look(grid, 3, 2, 4) == ""


def test_hip_roof_turns_the_corners() -> None:
    grid = made({"type": "roof", "start": [1, 1, 1], "end": [7, 7], "block": "s", "top": "p",
                 "style": "hip"})  # fmt: skip
    assert "shape=outer" in look(grid, 0, 0, 0)
    assert look(grid, 4, 4, 4) == "oak_planks"


def test_replace_keeps_the_direction_of_the_stairs() -> None:
    palette = {"a": "oak_stairs[facing=west,half=top]", "b": "stone_brick_stairs"}
    grid = made(
        {"type": "grid", "at": [0, 0, 0], "rows": ["a"]},
        {"type": "replace", "on": ["a"], "block": "b"},
        palette=palette,
    )
    assert look(grid, 0, 0, 0) == "stone_brick_stairs[facing=west,half=top,shape=straight]"


def test_replace_in_patches_takes_the_asked_share() -> None:
    grid = made(FULL, {"type": "replace", "on": ["w"], "block": "k", "chance": 0.3, "patch": 3})
    assert grid.count()["minecraft:cracked_stone_bricks"] == round(0.3 * 729)


def test_erode_eats_the_top_toward_a_side() -> None:
    grid = made(FULL, {"type": "erode", "depth": 6, "toward": "east"})
    heights = grid.built().sum(axis=1)
    assert heights[0].mean() > heights[8].mean() + 2
    assert heights.min() >= 2
    # Nothing is left hanging over a hole.
    assert (np.diff(grid.built().astype(int), axis=1) <= 0).all()


def test_scatter_puts_things_on_free_faces_only() -> None:
    floor = {"type": "box", "start": [0, 0, 0], "end": [8, 0, 8], "block": "w"}
    grid = made(
        floor,
        {"type": "box", "start": [0, 1, 0], "end": [8, 1, 3], "block": "p"},
        {"type": "scatter", "block": "k", "on": ["w"], "chance": 1},
    )
    assert grid.count()["minecraft:cracked_stone_bricks"] == 45


def test_hanging_vines_know_their_wall() -> None:
    grid = made(
        {"type": "box", "start": [4, 1, 4], "end": [4, 6, 4], "block": "w"},
        {"type": "scatter", "block": "v", "on": ["w"], "face": "side", "chance": 1,
         "start": [4, 6, 4], "end": [4, 6, 4], "length": [3, 3]},
    )  # fmt: skip
    assert "west=true" in look(grid, 5, 6, 4) and "west=true" in look(grid, 5, 4, 4)
    assert look(grid, 5, 3, 4) == ""


@pytest.mark.parametrize("turn", [0, 90, 180, 270])
def test_pasted_and_turned_is_like_built_and_turned(turn: int) -> None:
    part = StructureSpec.model_validate({
        "name": "part", "size": [3, 2, 2],
        "palette": {"a": "oak_stairs[facing=east]", "b": "stone"},
        "steps": [{"type": "grid", "at": [0, 0, 0], "rows": ["a.b", "b.."]}],
        "contents": [{"at": [2, 0, 0], "nbt": "{a:1}"}],
        "entities": [{"id": "minecraft:cat", "at": [1, 0, 0]}],
    })  # fmt: skip
    built = build(
        spec({"type": "paste", "structure": "part", "at": [2, 0, 3], "turn": turn}),
        lambda _name: part,
    ).grid
    first = {0: (2, 3), 90: (3, 3), 180: (4, 4), 270: (2, 5)}[turn]
    facing = {0: "east", 90: "south", 180: "west", 270: "north"}[turn]
    assert f"facing={facing}" in look(built, first[0], 0, first[1])
    assert built.built().sum() == 3
    (cell,) = built.contents
    assert look(built, *cell) == "stone"
    entity = built.entities[0]
    x, _, z = (int(value) for value in entity.at)
    assert look(built, x, 0, z) == "" and entity.yaw == turn


def test_structures_that_paste_each_other_are_refused() -> None:
    circle = spec({"type": "paste", "structure": "test", "at": [0, 0, 0]})
    with pytest.raises(SpecError, match="in a circle"):
        build(circle, lambda _name: circle)


def test_unknown_material_suggests_the_close_ones() -> None:
    with pytest.raises(SpecError, match=r"step door \(box\).*did you mean mix"):
        made(FULL | {"id": "door", "block": "mxi"})


def test_what_falls_outside_is_counted() -> None:
    grid = made({"type": "box", "start": [7, 0, 0], "end": [9, 0, 0], "block": "w"})
    assert grid.clipped == 1


def test_steps_that_paint_nothing_are_named() -> None:
    built = build(spec(FULL, FULL | {"id": "lost", "on": ["p"]}))
    assert built.empty_steps == ("lost (box)",)
