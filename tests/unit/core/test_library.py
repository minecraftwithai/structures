import json

import numpy as np

from helpers.game import files, png
from structures.core.blocks.library import BlockLibrary
from structures.domain.block import BlockState


def test_cube_hides_and_fills(library: BlockLibrary) -> None:
    looks = library.looks(BlockState.parse("stone"))
    assert len(looks.faces) == 6
    assert looks.full and len(looks.solid) == 6


def test_glass_fills_but_does_not_hide(library: BlockLibrary) -> None:
    looks = library.looks(BlockState.parse("glass"))
    assert looks.full and not looks.solid


def test_stairs_turn_with_the_state(library: BlockLibrary) -> None:
    for facing, axis, high in (("east", 0, True), ("west", 0, False), ("south", 2, True)):
        looks = library.looks(BlockState.parse(f"oak_stairs[facing={facing}]"))
        upper = [f.points for f in looks.faces if f.points[:, 1].min() >= 0.5 - 1e-9
                 and f.points[:, 1].max() > 0.9]  # fmt: skip
        middle = np.concatenate(upper)[:, axis].mean()
        assert (middle > 0.5) == high
        assert not looks.full


def test_multipart_draws_one_arm_per_link(library: BlockLibrary) -> None:
    alone = library.looks(BlockState.parse("oak_fence"))
    linked = library.looks(BlockState.parse("oak_fence[east=true,north=true]"))
    assert (len(alone.faces), len(linked.faces)) == (6, 18)
    assert library.properties("minecraft:oak_fence")["east"] == ("false", "true")


def test_missing_block_is_a_purple_cube(library: BlockLibrary) -> None:
    assert not library.knows("mymod:lamp")
    looks = library.looks(BlockState.parse("mymod:lamp"))
    assert looks.full
    assert (looks.faces[0].texture[0, 0] == (248, 0, 248, 255)).all()


def test_model_rotation_and_uvlock() -> None:
    side = {"texture": "#t", "uv": [0, 0, 8, 16]}
    content = files() | {
        "assets/m/blockstates/b.json": json.dumps(
            {"variants": {"": {"model": "m:block/b", "x": 90}}}
        ).encode(),
        "assets/m/models/block/b.json": json.dumps(
            {"textures": {"t": "m:block/b"},
             "elements": [{"from": [0, 0, 0], "to": [16, 16, 1], "faces": {"north": side}}]}
        ).encode(),
        "assets/m/textures/block/b.png": png((1, 2, 3)),
    }  # fmt: skip
    (face,) = BlockLibrary(content.get).looks(BlockState.parse("m:b")).faces
    assert face.side == "down"  # x 90 tips the front down, as in the game
    assert np.allclose(face.points[:, 1], 0)


def test_blocks_drawn_by_code_have_a_shape(library: BlockLibrary) -> None:
    for text in ("chest[facing=east]", "water", "red_bed[part=head]", "oak_wall_sign",
                 "skeleton_skull[rotation=2]", "white_banner"):  # fmt: skip
        looks = library.looks(BlockState.parse(text))
        assert looks.faces and not looks.full, text
        points = np.concatenate([face.points for face in looks.faces])
        assert points.min() > -0.25 and points.max() < 1.25
