"""The ``.nbt`` of a structure and the files that make it appear in the world (SPEC-007)."""

import zlib
from typing import Any

import numpy as np

from structures.core.blocks.kinds import is_container
from structures.core.build.grid import KEEP_ID, Grid
from structures.core.export.nbt import Float, dump, parse_text
from structures.domain.spec import Worldgen
from structures.errors import SpecError

_SINGULAR_FOLDERS = 3953
"""World version (1.21) from which data folders have singular names."""
MAX_REACH = 116


def structure_data(grid: Grid, world_version: int) -> dict[str, Any]:
    """The structure as the game stores it. Cells that were not painted are left out."""
    used = [number for number in np.unique(grid.cells).tolist() if number != KEEP_ID]
    place = {number: index for index, number in enumerate(used)}
    palette: list[dict[str, Any]] = []
    for number in used:
        state = grid.states[number]
        entry: dict[str, Any] = {"Name": state.name}
        if state.props:
            entry["Properties"] = dict(state.props)
        palette.append(entry)
    blocks: list[dict[str, Any]] = []
    # The game's own order: by height, so that what holds comes before what hangs.
    for y, z, x in np.argwhere(np.transpose(grid.cells, (1, 2, 0)) != KEEP_ID).tolist():
        number = int(grid.cells[x, y, z])
        block: dict[str, Any] = {"pos": [x, y, z], "state": place[number]}
        if (x, y, z) in grid.contents:
            loot, text = grid.contents[x, y, z]
            data = parse_text(text) if text else {}
            if loot:
                data["LootTable"] = loot if ":" in loot else f"minecraft:{loot}"
            state = grid.states[number]
            if "id" not in data and is_container(state) and state.name.startswith("minecraft:"):
                shared = state.path.endswith("shulker_box")
                data["id"] = "minecraft:shulker_box" if shared else state.name
            block["nbt"] = data
        blocks.append(block)
    entities = []
    for item in grid.entities:
        data = parse_text(item.nbt) if item.nbt else {}
        data = {"id": item.id, "Rotation": [Float(item.yaw), Float(0)], **data}
        entities.append(
            {
                "pos": [float(value) for value in item.at],
                "blockPos": [int(np.floor(value)) for value in item.at],
                "nbt": data,
            }
        )
    return {
        "DataVersion": world_version,
        "size": list(grid.size),
        "palette": palette,
        "blocks": blocks,
        "entities": entities,
    }


def structure_file(grid: Grid, world_version: int) -> bytes:
    """The content of the ``.nbt``."""
    return dump(structure_data(grid, world_version))


def structure_path(namespace: str, name: str, world_version: int) -> str:
    """Where the game looks for the ``.nbt`` in a mod or datapack."""
    folder = "structure" if world_version >= _SINGULAR_FOLDERS else "structures"
    return f"data/{namespace}/{folder}/{name}.nbt"


def worldgen_files(
    namespace: str, name: str, world: Worldgen, grid: Grid, ground: int
) -> dict[str, Any]:
    """The JSON files that make the game place the structure in new chunks."""
    full = f"{namespace}:{name}"
    base = f"data/{namespace}"
    reach = max(grid.size[0], grid.size[2])
    terrain = world.terrain or ("none" if ground else "beard_thin")
    if terrain != "none" and reach > MAX_REACH:
        msg = (
            f"'terrain' {terrain!r} works up to {MAX_REACH} blocks of width, and this has {reach}: "
            "use 'none'"
        )
        raise SpecError(msg)
    return {
        f"{base}/worldgen/structure/{name}.json": {
            "type": "minecraft:jigsaw",
            "biomes": f"#{namespace}:has_structure/{name}",
            "step": "surface_structures",
            "spawn_overrides": {},
            "terrain_adaptation": terrain,
            "start_pool": full,
            "size": 1,
            # The game puts layer 0 in place of the surface block; a cellar goes down.
            "start_height": {"absolute": -ground},
            "project_start_to_heightmap": "WORLD_SURFACE_WG",
            "max_distance_from_center": min(max(reach, 80), 128 if terrain == "none" else 116),
            "use_expansion_hack": False,
        },
        f"{base}/worldgen/template_pool/{name}.json": {
            "name": full,
            "fallback": "minecraft:empty",
            "elements": [
                {
                    "weight": 1,
                    "element": {
                        "element_type": "minecraft:single_pool_element",
                        "location": full,
                        "processors": "minecraft:empty",
                        "projection": "rigid",
                    },
                }
            ],
        },
        f"{base}/worldgen/structure_set/{name}.json": {
            "structures": [{"structure": full, "weight": 1}],
            "placement": {
                "type": "minecraft:random_spread",
                "spacing": world.spacing,
                "separation": world.separation,
                "salt": zlib.crc32(full.encode()) & 0x7FFFFFFF,
            },
        },
        f"{base}/tags/worldgen/biome/has_structure/{name}.json": {
            "replace": False,
            "values": list(world.biomes),
        },
    }
