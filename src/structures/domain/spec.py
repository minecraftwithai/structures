"""``StructureSpec``: a palette and the steps that build with it (SPEC-001)."""

from typing import Annotated, Any, Literal, Self

from pydantic import Field, field_validator, model_validator

from structures.domain.base import DomainModel, IVec3, Vec3
from structures.domain.block import BlockState
from structures.errors import SpecError

MAX_SIDE = 128
MAX_STEPS = 400
AIR = "air"
KEEP = "keep"
"""Built-in material: nothing here, the world's own terrain stays."""
BLANK = ". "
"""Characters of a drawing that do not paint."""

Name = Annotated[str, Field(pattern=r"^[a-z0-9_]{1,64}$")]
Side = Literal["north", "south", "east", "west"]
Mix = str | dict[str, float]
Chance = Annotated[float, Field(ge=0, le=1)]
Radius = Annotated[float, Field(ge=0, le=MAX_SIDE)]
Thickness = Annotated[int, Field(ge=1, le=MAX_SIDE)]
Turn = Literal[0, 90, 180, 270]


class Repeat(DomainModel):
    """Copies in a row."""

    count: int = Field(ge=1, le=MAX_SIDE, description="How many in total, with the first one.")
    offset: IVec3 = Field(description="From one copy to the next.")


class Spin(DomainModel):
    """Copies turned around a vertical line: write one side, get two or four."""

    count: Literal[2, 4] = 4
    center: tuple[float, float] | None = Field(
        None,
        description="x, z of the line, in blocks (5 is the middle of block 5). Default: "
        "the middle of the structure.",
    )


class _Step(DomainModel):
    id: str | None = Field(None, description="Name of the step, to correct it later.")


class _Shape(_Step):
    on: tuple[str, ...] | None = Field(
        None, description="Paint only over these materials ('keep' = still empty, 'air')."
    )
    chance: Chance = Field(1.0, description="Paint only some of the blocks.")
    repeat: tuple[Repeat, ...] = Field((), description="Copies in a row; two make a table.")
    spin: Spin | None = None
    mirror: Literal["x", "z"] | None = Field(
        None, description="Add a reflected copy: 'x' east-west, 'z' north-south."
    )

    @field_validator("repeat", mode="before")
    @classmethod
    def _one_repeat(cls, value: Any) -> Any:
        return (value,) if isinstance(value, (dict, Repeat)) else value


class GridStep(_Shape):
    """A drawing in text, one character per block: the freest step."""

    type: Literal["grid"]
    at: IVec3 = Field(description="Lowest x, y, z of the drawing.")
    plane: Literal["floor", "north", "south", "east", "west"] = Field(
        "floor",
        description="floor: seen from above, first row north, left is west. A side: a wall seen "
        "from OUTSIDE on that side, first row at the top.",
    )
    rows: tuple[str, ...] = Field((), description="'.' and space do not paint.")
    layers: tuple[tuple[str, ...], ...] = Field(
        (), description="Several drawings: going up (floor) or going in (a side)."
    )
    depth: Thickness = Field(1, description="Repeat 'rows' this many blocks, up or in.")
    legend: dict[str, str] = Field(
        {}, description="Character -> material, besides the one-character names of the palette."
    )

    @model_validator(mode="after")
    def _drawn(self) -> Self:
        if bool(self.rows) == bool(self.layers):
            msg = "a grid step needs 'rows' or 'layers' (one of them)"
            raise ValueError(msg)
        for number, layer in enumerate(self.layers or (self.rows,)):
            widths = [len(row) for row in layer]
            if len(set(widths)) > 1:
                msg = f"rows of layer {number} have different lengths: {widths}"
                raise ValueError(msg)
        return self


class BoxStep(_Shape):
    """A box between two corners, both included."""

    type: Literal["box"]
    start: IVec3
    end: IVec3
    block: str
    part: Literal["all", "walls", "shell", "edges"] = Field(
        "all", description="walls: the four sides; shell: also top and bottom; edges: the frame."
    )
    thickness: Thickness = 1
    inside: str | None = Field(None, description="What fills a hollow box, usually 'air'.")


class CylinderStep(_Shape):
    """A cylinder, a cone (``top_radius``) or a ring (``wall``)."""

    type: Literal["cylinder"]
    center: Vec3 = Field(description="Middle of the base; 5 is the middle of block 5.")
    radius: Radius = Field(description="Radius 5 around a whole number is 11 blocks wide.")
    top_radius: Radius | None = None
    height: Thickness
    axis: Literal["x", "y", "z"] = "y"
    block: str
    wall: Thickness | None = Field(None, description="Hollow, with walls this thick.")
    inside: str | None = None


class EllipsoidStep(_Shape):
    """A ball or a dome."""

    type: Literal["ellipsoid"]
    center: Vec3
    radius: Radius | tuple[Radius, Radius, Radius]
    half: Literal["top", "bottom"] | None = Field(None, description="Only that half: a dome.")
    block: str
    wall: Thickness | None = None
    inside: str | None = None


class PathStep(_Shape):
    """A line through points: beams, roots, arches, tracks."""

    type: Literal["path"]
    points: tuple[Vec3, ...] = Field(min_length=2)
    radius: Radius = Field(0, description="0 is one block thick.")
    flat: bool = Field(False, description="Wide but one block high: roads and rivers.")
    block: str


class SpiralStep(_Shape):
    """Steps around a center. Slabs rise half a block at a time and are walked without jumping."""

    type: Literal["spiral"]
    center: tuple[float, float] = Field(description="x, z.")
    bottom: int = Field(description="y of the first step.")
    top: int = Field(description="y of the last step.")
    radius: Radius
    inner: float = Field(-1, ge=-1, description="Radius left free in the middle; -1 for none.")
    rise: int = Field(6, ge=2, le=32, description="Blocks up in one full turn.")
    start: float = Field(0, description="Degrees where it begins: 0 north, 90 east.")
    clockwise: bool = True
    block: str = Field(description="A slab, stairs or a full block.")


class RoofStep(_Shape):
    """A sloped roof of stairs over a rectangle."""

    type: Literal["roof"]
    start: IVec3 = Field(description="Corner over the walls; y is the first course over them.")
    end: tuple[int, int] = Field(description="x, z of the opposite corner.")
    style: Literal["gable", "hip"] = "gable"
    ridge: Literal["x", "z"] = Field("x", description="Direction of the ridge of a gable roof.")
    overhang: int = Field(1, ge=0, le=4)
    block: str = Field(description="Stairs; their direction is set for you.")
    top: str | None = Field(None, description="The ridge, when the width is odd. A slab or block.")
    gable: str | None = Field(None, description="Fills the triangles at both ends.")


class PasteStep(_Shape):
    """Another structure that was already built, with its contents."""

    type: Literal["paste"]
    structure: Name
    at: IVec3 = Field(description="Where its lowest corner goes, after turning.")
    turn: Turn = 0


class _Finish(_Step):
    start: IVec3 | None = Field(None, description="Limits; the whole structure by default.")
    end: IVec3 | None = None


class ReplaceStep(_Finish):
    """Swap some blocks: cracks, moss, wear."""

    type: Literal["replace"]
    on: tuple[str, ...] = Field(min_length=1)
    block: str
    chance: Chance = 1.0
    patch: float = Field(0, ge=0, le=32, description="Size of the patches; 0 is loose blocks.")


class ErodeStep(_Finish):
    """Ruin: eats the top of each column, more on one side if you want."""

    type: Literal["erode"]
    depth: float = Field(ge=0, le=MAX_SIDE, description="Most blocks eaten from the top.")
    rough: float = Field(4, ge=1, le=32, description="Width of the bites; small is jagged.")
    toward: Side | None = Field(None, description="The side that fell the most.")
    on: tuple[str, ...] | None = None
    leave: Literal["air", "keep"] = "air"


class ScatterStep(_Finish):
    """Put things on free faces: grass, moss carpet, vines, cobwebs, rubble."""

    type: Literal["scatter"]
    block: str
    on: tuple[str, ...] = Field(min_length=1, description="Materials that hold it.")
    face: Literal["top", "side", "bottom"] = "top"
    chance: Chance = 0.2
    patch: float = Field(0, ge=0, le=32)
    length: tuple[int, int] = Field((1, 1), description="Shortest and longest, e.g. vines.")

    @field_validator("length")
    @classmethod
    def _ordered(cls, value: tuple[int, int]) -> tuple[int, int]:
        if not 1 <= value[0] <= value[1] <= MAX_SIDE:
            msg = "'length' is [shortest, longest], from 1"
            raise ValueError(msg)
        return value


Finish = ReplaceStep | ErodeStep | ScatterStep
Shape = (
    GridStep | BoxStep | CylinderStep | EllipsoidStep | PathStep | SpiralStep | RoofStep | PasteStep
)
Step = Annotated[Shape | Finish, Field(discriminator="type")]


class Content(DomainModel):
    """What is inside or written on a block that was built."""

    at: IVec3
    loot: str | None = Field(None, description="Loot table, e.g. 'minecraft:chests/simple_dungeon'")
    nbt: str | None = Field(None, description="Data as in a command: '{Text1:\"...\",Lock:1b}'.")


class Entity(DomainModel):
    """A creature that comes with the structure."""

    id: str = Field(pattern=r"^[a-z0-9_.-]+:[a-z0-9_./-]+$")
    at: Vec3 = Field(description="Block of its feet; it stands in the middle of it.")
    yaw: float = Field(0, description="Where it looks: 0 south, 90 west, 180 north, 270 east.")
    nbt: str | None = Field(None, description="Data as in a command, e.g. '{NoAI:1b}'.")


class Worldgen(DomainModel):
    """Makes the structure appear in new worlds."""

    biomes: tuple[str, ...] = Field(min_length=1, description="Ids, or tags with '#'.")
    spacing: int = Field(32, ge=2, le=4096, description="Average chunks between two.")
    separation: int = Field(8, ge=0, le=4095, description="Fewest chunks between two.")
    terrain: Literal["none", "beard_thin", "beard_box", "bury"] | None = Field(
        None, description="How the ground adapts. Default: beard_thin, or none with a cellar."
    )

    @model_validator(mode="after")
    def _apart(self) -> Self:
        if self.separation >= self.spacing:
            msg = "'separation' must be smaller than 'spacing'"
            raise ValueError(msg)
        return self


class StructureSpec(DomainModel):
    """A structure: x grows east, y up, z south; steps are painted in order."""

    name: Name
    size: IVec3 = Field(description="x, y, z in blocks.")
    ground: int = Field(0, ge=0, description="Layer in place of the grass; below it is buried.")
    version: str | None = Field(None, description="Minecraft version, e.g. '1.20.1'.")
    seed: int = 0
    palette: dict[str, Mix] = Field(
        description="Material -> block, or a mix {block: weight}. One-character names are also "
        "used in drawings."
    )
    steps: tuple[Step, ...] = Field(min_length=1, max_length=MAX_STEPS)
    contents: tuple[Content, ...] = ()
    entities: tuple[Entity, ...] = ()
    worldgen: Worldgen | None = None

    @field_validator("size")
    @classmethod
    def _fits(cls, value: IVec3) -> IVec3:
        if not all(1 <= side <= MAX_SIDE for side in value):
            msg = f"each side goes from 1 to {MAX_SIDE} blocks"
            raise ValueError(msg)
        return value

    @field_validator("palette")
    @classmethod
    def _materials(cls, value: dict[str, Mix]) -> dict[str, Mix]:
        for name, mix in value.items():
            if name in {AIR, KEEP} or name in BLANK:
                msg = f"material {name!r} is built in: choose another name"
                raise ValueError(msg)
            blocks = {mix: 1.0} if isinstance(mix, str) else mix
            if not blocks or min(blocks.values()) <= 0:
                msg = f"material {name!r}: a mix needs blocks, all with a weight above 0"
                raise ValueError(msg)
            for block in blocks:
                if block != KEEP:
                    try:
                        BlockState.parse(block)
                    except SpecError as exc:
                        raise ValueError(str(exc)) from exc
        return value

    @model_validator(mode="after")
    def _step_ids(self) -> Self:
        ids = [step.id for step in self.steps if step.id]
        repeated = sorted({item for item in ids if ids.count(item) > 1})
        if repeated:
            msg = f"step ids used twice: {', '.join(repeated)}"
            raise ValueError(msg)
        if self.ground >= self.size[1]:
            msg = "'ground' must be a layer of the structure (0 to size y - 1)"
            raise ValueError(msg)
        return self


class StepChange(DomainModel):
    """One correction of a saved spec."""

    id: str | None = Field(None, description="Step to replace, remove or insert after.")
    index: int | None = Field(None, description="Its position (from 0), when it has no id.")
    action: Literal["replace", "remove", "after", "before", "append"] = "replace"
    step: Step | None = Field(None, description="The new step; not used by 'remove'.")
