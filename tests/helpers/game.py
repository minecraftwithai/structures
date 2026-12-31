"""A tiny invented game: a few blocks with the same file layout, and nothing of Mojang's."""

import io
import json
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

VERSION = "1.20.1"
WORLD = 3465
CUBES = {
    "stone": (120, 120, 120), "cobblestone": (100, 100, 100), "stone_bricks": (130, 130, 130),
    "mossy_stone_bricks": (100, 130, 90), "cracked_stone_bricks": (110, 110, 110),
    "mossy_cobblestone": (90, 110, 80), "andesite": (136, 136, 136), "oak_planks": (160, 130, 80),
    "spruce_planks": (110, 80, 50), "stripped_spruce_log": (115, 90, 55), "gravel": (130, 125, 125),
    "deepslate_tiles": (54, 54, 56), "grass_block": (90, 140, 60), "sand": (220, 210, 160),
}  # fmt: skip
GLASS = "glass"
STAIRS = ("oak_stairs", "stone_brick_stairs")
SLABS = ("oak_slab", "spruce_slab")
_CUBE_FACES = {
    "down": {"texture": "#all", "cullface": "down"}, "up": {"texture": "#all", "cullface": "up"},
    "north": {"texture": "#all", "cullface": "north"},
    "south": {"texture": "#all", "cullface": "south"},
    "west": {"texture": "#all", "cullface": "west"},
    "east": {"texture": "#all", "cullface": "east"},
}  # fmt: skip
_FACING_Y = {"north": 270, "east": 0, "south": 90, "west": 180}


def png(color: tuple[int, ...], size: int = 16) -> bytes:
    image = np.zeros((size, size, 4), dtype=np.uint8)
    image[:] = (*color, 255) if len(color) == 3 else color
    buffer = io.BytesIO()
    Image.fromarray(image).save(buffer, "PNG")
    return buffer.getvalue()


def _box(start: list[int], end: list[int]) -> dict[str, Any]:
    faces = {side: {"texture": "#all"} for side in _CUBE_FACES}
    return {"from": start, "to": end, "faces": faces}


def files() -> dict[str, bytes]:
    """Path -> content of every resource."""
    out: dict[str, bytes] = {
        "version.json": json.dumps({"name": VERSION, "world_version": WORLD}).encode()
    }

    def data(path: str, content: Any) -> None:
        out[f"assets/minecraft/{path}.json"] = json.dumps(content).encode()

    def model(name: str, parent: str, texture: str) -> dict[str, str]:
        data(f"models/block/{name}", {"parent": f"block/{parent}", "textures": {"all": texture}})
        return {"model": f"minecraft:block/{name}"}

    whole = {"from": [0, 0, 0], "to": [16, 16, 16], "faces": _CUBE_FACES}
    data("models/block/cube_all", {"elements": [whole]})
    data("models/block/stairs", {"elements": [_box([0, 0, 0], [16, 8, 16]),
                                              _box([8, 8, 0], [16, 16, 16])]})  # fmt: skip
    data("models/block/slab", {"elements": [_box([0, 0, 0], [16, 8, 16])]})
    data("models/block/slab_top", {"elements": [_box([0, 8, 0], [16, 16, 16])]})
    data("models/block/thin", {"elements": [_box([6, 0, 6], [10, 16, 10])]})
    data("models/block/arm", {"elements": [_box([7, 6, 0], [9, 15, 8])]})
    for name, color in CUBES.items():
        out[f"assets/minecraft/textures/block/{name}.png"] = png(color)
        data(f"blockstates/{name}", {"variants": {"": model(name, "cube_all", f"block/{name}")}})
    out["assets/minecraft/textures/block/glass.png"] = png((200, 220, 255, 60))
    data("blockstates/glass", {"variants": {"": model("glass", "cube_all", "block/glass")}})
    for name in STAIRS:
        made = model(name, "stairs", "block/stone")
        data(f"blockstates/{name}", {"variants": {
            f"facing={side},half={half},shape={shape}": made | {"y": y}
            for side, y in _FACING_Y.items() for half in ("bottom", "top")
            for shape in ("straight", "inner_left", "inner_right", "outer_left", "outer_right")
        }})  # fmt: skip
    for name in SLABS:
        data(f"blockstates/{name}", {"variants": {
            "type=bottom": model(name, "slab", "block/stone"),
            "type=top": model(f"{name}_top", "slab_top", "block/stone"),
            "type=double": model(f"{name}_double", "cube_all", "block/stone")}})  # fmt: skip
    for name in ("oak_fence", "glass_pane"):
        post, arm = model(name, "thin", "block/stone"), model(f"{name}_arm", "arm", "block/stone")
        turned = {"north": 0, "east": 90, "south": 180, "west": 270}
        data(f"blockstates/{name}", {"multipart": [{"apply": post}, *(
            {"when": {side: "true"}, "apply": arm | {"y": y}} for side, y in turned.items()
        )]})  # fmt: skip
    small = ("vine", "grass", "lantern", "ladder", "torch", "wall_torch", "cobweb", "white_carpet")
    for name in (*small, "oak_door", "spruce_door", "chest", "water", "cobblestone_wall"):
        data(f"blockstates/{name}", {"variants": {"": model(name, "thin", "block/stone")}})
    return out


def install(folder: Path) -> Path:
    """Write the game as the launcher does; returns the game folder."""
    target = folder / "versions" / VERSION
    target.mkdir(parents=True)
    with zipfile.ZipFile(target / f"{VERSION}.jar", "w") as jar:
        for name, content in files().items():
            jar.writestr(name, content)
    return folder
