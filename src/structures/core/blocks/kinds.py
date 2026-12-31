"""What a block is, from its name: enough to connect, support and check without the game's files.

Names follow the game's own endings, and mods follow them too. When the game is installed, its
models say which blocks are full cubes; this module is the fallback.
"""

from structures.domain.block import BlockState

DOUBLE_PLANTS = frozenset(
    {"tall_grass", "large_fern", "sunflower", "lilac", "rose_bush", "peony", "pitcher_plant"}
)
CONTAINERS = ("chest", "barrel", "shulker_box")
FLUIDS = frozenset({"water", "lava"})
CLIMBABLE = frozenset(
    {"ladder", "vine", "scaffolding", "weeping_vines", "weeping_vines_plant", "twisting_vines",
     "twisting_vines_plant", "cave_vines", "cave_vines_plant"}
)  # fmt: skip
FALLING = frozenset({"sand", "red_sand", "gravel", "suspicious_sand", "suspicious_gravel"})
SOIL = frozenset(
    {"grass_block", "dirt", "coarse_dirt", "podzol", "rooted_dirt", "moss_block", "mycelium",
     "farmland", "mud", "muddy_mangrove_roots"}
)  # fmt: skip
NEEDS_SOIL = frozenset(
    {"grass", "short_grass", "fern", "dandelion", "poppy", "blue_orchid", "allium", "azure_bluet",
     "red_tulip", "orange_tulip", "white_tulip", "pink_tulip", "oxeye_daisy", "cornflower",
     "lily_of_the_valley", "sweet_berry_bush", "torchflower", "pink_petals"}
) | DOUBLE_PLANTS  # fmt: skip
_ON_FLOOR = frozenset(
    {"torch", "soul_torch", "redstone_torch", "redstone_wire", "repeater", "comparator", "snow",
     "brown_mushroom", "red_mushroom", "dead_bush"}
)  # fmt: skip
_OPEN = frozenset(
    {"air", "cave_air", "void_air", "structure_void", "light", "cobweb", "fire", "soul_fire",
     "glow_lichen", "sculk_vein", "lever", "tripwire", "tripwire_hook", "rail", "string",
     "nether_portal", "sugar_cane", "kelp", "kelp_plant", "seagrass", "tall_seagrass",
     "hanging_roots", "spore_blossom", "wheat", "carrots", "potatoes", "beetroots", "nether_wart",
     "crimson_roots", "warped_roots",
     "nether_sprouts", "crimson_fungus", "warped_fungus", "wither_rose", "bamboo_sapling"}
)  # fmt: skip
_OPEN_ENDINGS = (
    "_carpet", "_sapling", "_torch", "_button", "_pressure_plate", "_sign", "_banner", "_rail",
    "_coral", "_coral_fan", "_tulip",
)  # fmt: skip
_PARTIAL_ENDINGS = (
    "_stairs", "_slab", "_fence", "_fence_gate", "_wall", "_pane", "_door", "_trapdoor", "_bed",
    "_head", "_skull", "_candle", "chest", "_anvil", "lantern", "_bud", "_cluster",
)  # fmt: skip
_PARTIAL = frozenset(
    {"iron_bars", "chain", "anvil", "bell", "brewing_stand", "cake", "campfire", "soul_campfire",
     "candle", "cauldron", "water_cauldron", "lava_cauldron", "powder_snow_cauldron", "composter",
     "conduit", "daylight_detector", "decorated_pot", "dragon_egg", "enchanting_table", "end_rod",
     "end_portal_frame", "flower_pot", "grindstone", "hopper", "lectern", "lightning_rod",
     "pointed_dripstone", "stonecutter", "turtle_egg", "sniffer_egg", "bamboo", "cactus", "cocoa",
     "azalea", "flowering_azalea", "big_dripleaf", "small_dripleaf", "sea_pickle", "lily_pad"}
)  # fmt: skip


def shape_kind(name: str) -> str:
    """'slab', 'stairs' or 'cube', for shapes that depend on it."""
    if name.endswith("_slab"):
        return "slab"
    return "stairs" if name.endswith("_stairs") else "cube"


def is_open(state: BlockState) -> bool:
    """The player walks through it: air, plants, carpets, doors, open things."""
    path = state.path
    return (
        path in _OPEN
        or path in _ON_FLOOR
        or path in NEEDS_SOIL
        or path in CLIMBABLE
        or path in FLUIDS
        or path.endswith(_OPEN_ENDINGS)
        or path.endswith(("_door", "_fence_gate"))
        or (path.endswith("_trapdoor") and state.get("open") == "true")
    )


def is_cube(state: BlockState) -> bool:
    """Probably a full cube."""
    path = state.path
    if path.endswith("_slab"):
        return state.get("type") == "double"
    return not (
        is_open(state)
        or path in _PARTIAL
        or path.startswith("potted_")
        or path.endswith(_PARTIAL_ENDINGS)
    )


def is_container(state: BlockState) -> bool:
    """Holds loot."""
    return state.path.endswith(CONTAINERS)


def needs_floor(state: BlockState) -> bool:
    """Falls when there is nothing below."""
    path = state.path
    if path.endswith("_wall_torch") or path in {"wall_torch", "moss_carpet_side"}:
        return False
    return (
        path in _ON_FLOOR
        or path.endswith(("_carpet", "_pressure_plate", "_door", "_rail", "_sapling"))
        or path in {"rail", "carpet"}
    )


def needs_wall(state: BlockState) -> bool:
    """Hangs on the block behind it."""
    return state.path == "ladder" or state.path.endswith(
        ("wall_torch", "_wall_sign", "_wall_banner")
    )


def is_wall(state: BlockState) -> bool:
    """Cobblestone wall and its family."""
    return state.path.endswith("_wall")
