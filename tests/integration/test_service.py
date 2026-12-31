import json
from pathlib import Path

import pytest

from helpers.game import png
from helpers.specs import HOUSE
from structures.application import StructureService
from structures.core.export.nbt import load
from structures.domain.spec import StepChange, StructureSpec
from structures.errors import ConflictError, ResourceError, SpecError

SPEC = StructureSpec.model_validate(HOUSE)
WINDOW = {"id": "window", "type": "box", "start": [1, 2, 4], "end": [1, 2, 4], "block": "g"}


def change(**data: object) -> StepChange:
    return StepChange.model_validate(data)


def test_build_correct_and_export(service: StructureService, tmp_path: Path) -> None:
    built = service.build(SPEC)
    assert built.sheet_path.is_file() and built.nbt_path.is_file()
    assert built.report.issues == ()
    assert "minecraft:glass_pane" not in built.report.materials

    fixed = service.patch("house", [change(id="walls", action="after", step=WINDOW)])
    assert fixed.report.materials["minecraft:glass_pane"] == 1
    assert [step.id for step in service.load_spec("house").steps][2] == "window"

    mod = tmp_path / "mod"
    (mod / "assets").mkdir(parents=True)
    exported = service.export("house", mod, "mymod")
    assert exported.files == (mod / "data/mymod/structures/house.nbt",)
    assert exported.place_command == "/place template mymod:house"
    assert load(exported.files[0].read_bytes())["size"] == [9, 9, 9]


def test_patch_every_action(service: StructureService) -> None:
    service.build(SPEC)
    service.patch("house", [
        change(index=0, action="before", step=WINDOW | {"id": "first"}),
        change(action="append", step=WINDOW | {"id": "last"}),
        change(id="chest", action="remove"),
        change(id="floor", step={"type": "box", "start": [1, 0, 1], "end": [7, 0, 7],
                                   "block": "w"}),
    ], {"seed": 3})  # fmt: skip
    after = service.load_spec("house")
    assert [step.id for step in after.steps] == ["first", "floor", "walls", "door", "roof", "last"]
    assert after.seed == 3


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"id": "nope", "action": "remove"}, "there is no step 'nope'"),
        ({"index": 99, "action": "remove"}, "'id' or 'index'"),
        ({"id": "walls"}, "'step' is missing"),
    ],
)
def test_bad_patch_changes_nothing(
    service: StructureService, data: dict[str, object], message: str
) -> None:
    built = service.build(SPEC)
    before = built.spec_path.read_bytes()
    with pytest.raises(SpecError, match=message):
        service.patch("house", [change(**data)])
    assert built.spec_path.read_bytes() == before


def test_same_spec_same_files(service: StructureService) -> None:
    built = service.build(SPEC)
    files = [built.nbt_path.read_bytes(), built.sheet_path.read_bytes()]
    service.build(SPEC)
    assert files == [built.nbt_path.read_bytes(), built.sheet_path.read_bytes()]


def test_views(service: StructureService) -> None:
    service.build(SPEC)
    for view in ("south_east", "north", "floor"):
        assert service.view("house", view).path.is_file()
    part = service.view("house", "south_east", start=(0, 0, 0), end=(8, 2, 4)).path
    assert part.name == "house_south_east_part.png"
    with pytest.raises(SpecError, match="use south_east"):
        service.view("house", "behind")


def test_export_does_not_lose_the_work_of_others(service: StructureService, tmp_path: Path) -> None:
    service.build(SPEC)
    with pytest.raises(ResourceError, match="src/main/resources"):
        service.export("house", tmp_path / "out", "mymod")
    mod = tmp_path / "mod"
    (mod / "data").mkdir(parents=True)
    (path,) = service.export("house", mod, "mymod").files
    service.patch("house", [change(id="chest", action="remove")])
    service.export("house", mod, "mymod")  # its own file: replaced
    path.write_bytes(b"made in the game")
    with pytest.raises(ConflictError, match="Ask the user"):
        service.export("house", mod, "mymod")
    service.export("house", mod, "mymod", overwrite=True)
    assert path.read_bytes() != b"made in the game"
    with pytest.raises(SpecError, match="mod id"):
        service.export("house", mod, "My Mod")


def test_worldgen_files_are_exported(service: StructureService, tmp_path: Path) -> None:
    world = {"biomes": ["#minecraft:is_forest"]}
    service.build(StructureSpec.model_validate(HOUSE | {"worldgen": world}))
    (tmp_path / "data").mkdir()
    exported = service.export("house", tmp_path, "mymod")
    assert len(exported.files) == 5
    assert all(json.loads(path.read_text()) for path in exported.files if path.suffix == ".json")


def test_blocks_of_a_mod(service: StructureService, tmp_path: Path) -> None:
    mod = tmp_path / "res" / "assets" / "mymod"
    for folder in ("blockstates", "models/block", "textures/block"):
        (mod / folder).mkdir(parents=True)
    (mod / "blockstates/lamp.json").write_text('{"variants": {"": {"model": "mymod:block/lamp"}}}')
    (mod / "models/block/lamp.json").write_text(
        '{"parent": "minecraft:block/cube_all", "textures": {"all": "mymod:block/lamp"}}'
    )
    (mod / "textures/block/lamp.png").write_bytes(png((250, 200, 60)))
    step = {"type": "box", "start": [0, 0, 0], "end": [0, 0, 0], "block": "mymod:lamp"}
    lamp = StructureSpec.model_validate({"name": "lamp", "size": [1, 1, 1], "palette": {},
                                         "steps": [step]})  # fmt: skip
    assert [issue.code for issue in service.build(lamp).report.issues] == ["unknown_block"]
    assert service.use_resources([tmp_path / "res"]) == ["mymod:lamp"]
    assert service.build(lamp).report.issues == ()
    assert [item.name for item in service.find_blocks("lamp")] == ["mymod:lamp"]


def test_paste_a_saved_structure(service: StructureService) -> None:
    service.build(SPEC)
    row = {"name": "row", "size": [20, 9, 9], "palette": {}, "steps": [
        {"type": "paste", "structure": "house", "at": [0, 0, 0],
         "repeat": {"count": 2, "offset": [10, 0, 0]}}]}  # fmt: skip
    built = service.build(StructureSpec.model_validate(row))
    assert built.report.materials["minecraft:chest"] == 2
    assert [item.name for item in service.structures()] == ["row", "house"]


def test_unknown_structure_lists_the_saved(service: StructureService) -> None:
    service.build(SPEC)
    with pytest.raises(SpecError, match="saved: house"):
        service.load_spec("castle")
