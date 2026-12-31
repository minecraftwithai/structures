from helpers.specs import look, made


def test_row_of_fences_links_only_along_the_row() -> None:
    grid = made({"type": "grid", "at": [0, 0, 0], "rows": ["fff", "..."]})
    assert look(grid, 1, 0, 0) == "oak_fence[east=true,north=false,south=false,west=true]"
    assert look(grid, 2, 0, 0) == "oak_fence[east=false,north=false,south=false,west=true]"


def test_fence_and_pane_hold_on_to_full_blocks() -> None:
    grid = made({"type": "grid", "at": [0, 0, 0], "rows": ["wfwgw", "....."]})
    assert look(grid, 1, 0, 0) == "oak_fence[east=true,north=false,south=false,west=true]"
    assert look(grid, 3, 0, 0) == "glass_pane[east=true,north=false,south=false,west=true]"


def test_wall_has_posts_at_the_ends_and_is_tall_under_a_block() -> None:
    grid = made(
        {"type": "grid", "at": [0, 0, 0], "rows": ["qqq"]},
        {"type": "grid", "at": [0, 1, 0], "rows": ["qqq"]},
    )
    assert look(grid, 1, 1, 0) == (
        "cobblestone_wall[east=low,north=none,south=none,up=false,west=low]"
    )
    assert "up=true" in look(grid, 0, 1, 0)
    assert "east=tall" in look(grid, 1, 0, 0)


def test_stairs_turn_at_the_corner() -> None:
    # A corner of the edge of a roof: one row climbs south, the other climbs east.
    palette = {"s": "oak_stairs[facing=south]", "e": "oak_stairs[facing=east]"}
    grid = made({"type": "grid", "at": [0, 0, 0], "rows": ["sss", "e..", "e.."]}, palette=palette)
    assert "shape=outer_left" in look(grid, 0, 0, 0)
    assert "shape=straight" in look(grid, 1, 0, 0)
    inner = made({"type": "grid", "at": [0, 0, 0], "rows": ["..e", "..e", "sse"]}, palette=palette)
    assert "shape=straight" in look(inner, 0, 0, 2)


def test_door_and_tall_plant_get_the_upper_half() -> None:
    grid = made(
        {"type": "grid", "at": [0, 0, 0], "rows": ["d.b"]}, palette={
            "d": "oak_door[facing=west]", "b": "rose_bush"},
    )  # fmt: skip
    assert look(grid, 0, 0, 0) == "oak_door[facing=west,half=lower]"
    assert look(grid, 0, 1, 0) == "oak_door[facing=west,half=upper]"
    assert look(grid, 2, 1, 0) == "rose_bush[half=upper]"


def test_door_drawn_twice_is_one_door() -> None:
    grid = made({"type": "grid", "plane": "south", "at": [0, 0, 0], "rows": ["d", "d"]})
    assert "half=lower" in look(grid, 0, 0, 0) and "half=upper" in look(grid, 0, 1, 0)
    assert look(grid, 0, 2, 0) == ""


def test_bed_gets_its_head() -> None:
    grid = made({"type": "grid", "at": [1, 0, 1], "rows": ["b"]}, palette={
        "b": "red_bed[facing=east]"})  # fmt: skip
    assert look(grid, 2, 0, 1) == "red_bed[facing=east,part=head]"


def test_what_was_written_is_not_changed() -> None:
    palette = {"f": "oak_fence[east=true]", "h": "oak_leaves[persistent=false]"}
    grid = made({"type": "grid", "at": [0, 0, 0], "rows": ["f.h"]}, palette=palette)
    assert "east=true" in look(grid, 0, 0, 0)
    assert look(grid, 2, 0, 0) == "oak_leaves[persistent=false]"


def test_lantern_hangs_when_there_is_only_a_ceiling() -> None:
    grid = made(
        {"type": "grid", "at": [0, 1, 0], "rows": ["l.l"], "legend": {"l": "minecraft:lantern"}},
        {"type": "grid", "at": [0, 2, 0], "rows": ["w"]},
        {"type": "grid", "at": [2, 0, 0], "rows": ["w"]},
    )
    assert look(grid, 0, 1, 0) == "lantern[hanging=true]"
    assert look(grid, 2, 1, 0) == "lantern[hanging=false]"


def test_wall_under_a_slab_has_no_post_in_the_middle_of_a_row() -> None:
    grid = made(
        {"type": "grid", "at": [0, 0, 0], "rows": ["qqq"]},
        {"type": "grid", "at": [0, 1, 0], "rows": ["ttt"]},
    )
    assert "up=false" in look(grid, 1, 0, 0) and "east=tall" in look(grid, 1, 0, 0)


def test_gate_between_walls_is_lower() -> None:
    palette = {"q": "cobblestone_wall", "g": "oak_fence_gate[facing=north]"}
    grid = made({"type": "grid", "at": [0, 0, 0], "rows": ["qgq.g"]}, palette=palette)
    assert "in_wall=true" in look(grid, 1, 0, 0) and "in_wall=false" in look(grid, 4, 0, 0)
    assert "east=low" in look(grid, 0, 0, 0)
