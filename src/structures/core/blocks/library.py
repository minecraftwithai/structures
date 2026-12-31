"""Block states and models of the game, read into faces that can be drawn (SPEC-004)."""

import io
import json
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from functools import cached_property
from math import cos, radians
from typing import Any

import numpy as np
from numpy.typing import NDArray
from PIL import Image

from structures.core.blocks import kinds
from structures.core.blocks.faces import (
    DIRECTIONS,
    Face,
    corners,
    facing,
    flat_uv,
    rotation,
)
from structures.core.blocks.fallback import special_faces
from structures.domain.base import RGBAImage
from structures.domain.block import BlockState

type Read = Callable[[str], bytes | None]
Json = dict[str, Any]

_DEFAULTS = {
    "facing": "north", "half": "bottom", "type": "bottom", "shape": "straight", "axis": "y",
    "face": "wall", "hinge": "left", "part": "foot", "vertical_direction": "up", "lit": "false",
    "thickness": "tip", "up": "true", "candles": "1", "layers": "1", "attachment": "floor",
    "leaves": "none", "mode": "compare", "orientation": "north_up", "level": "0",
}  # fmt: skip
_LIT = frozenset({"campfire", "soul_campfire", "redstone_torch", "redstone_wall_torch"})
_GRASS, _FOLIAGE = (145, 189, 89), (119, 171, 47)
_TINTS = {
    "spruce_leaves": (97, 153, 97), "birch_leaves": (128, 167, 85), "lily_pad": (32, 128, 48),
    "redstone_wire": (150, 0, 0), "vine": _FOLIAGE,
    "water": (63, 118, 228), "water_cauldron": (63, 118, 228),
}  # fmt: skip
_MISSING: RGBAImage = np.array(
    [[[248, 0, 248, 255], [0, 0, 0, 255]], [[0, 0, 0, 255], [248, 0, 248, 255]]], dtype=np.uint8
)
_MAX_PARENTS = 16


@dataclass(frozen=True)
class Looks:
    """How a block state is drawn, and what it hides."""

    faces: tuple[Face, ...]
    solid: frozenset[str]
    """Sides fully covered with no holes: they hide what is behind."""
    full: bool
    """Covers its six sides, holes or not (glass is full)."""


class BlockLibrary:
    """Looks up blocks of the game and of mods."""

    def __init__(self, read: Read, names: Callable[[], Iterable[str]] = tuple) -> None:
        """Create the library.

        Args:
            read: Content of a resource (``assets/...``), or ``None``.
            names: Every block name, for searches.
        """
        self._read = read
        self._names = names
        self._looks: dict[BlockState, Looks] = {}
        self._textures: dict[str, RGBAImage] = {}
        self._models: dict[str, Json] = {}
        self._states: dict[str, Json | None] = {}

    @cached_property
    def names(self) -> tuple[str, ...]:
        """Every block, sorted."""
        return tuple(sorted(self._names()))

    def knows(self, name: str) -> bool:
        """The block exists in the game or in the given resources."""
        return self._definition(name) is not None

    def properties(self, name: str) -> dict[str, tuple[str, ...]]:
        """The properties that change how a block looks, with their values."""
        found: dict[str, set[str]] = {}
        definition = self._definition(name) or {}
        for key in definition.get("variants", {}):
            for item in filter(None, key.split(",")):
                prop, _, value = item.partition("=")
                found.setdefault(prop, set()).add(value)
        for part in definition.get("multipart", []):
            for prop, values in _conditions(part.get("when", {})):
                told = found.setdefault(prop, set())
                told.update(values.split("|"))
                # A part only names the values that draw something.
                told.update({"true", "false"} if told & {"true", "false"} else ())
                told.update({"none"} if told & {"low", "tall", "side"} else ())
        return {prop: tuple(sorted(values, key=_natural)) for prop, values in found.items()}

    def is_full(self, state: BlockState) -> bool:
        """The block fills its whole cell, so fences and torches hold on to it."""
        return self.looks(state).full if self.knows(state.name) else kinds.is_cube(state)

    def looks(self, state: BlockState) -> Looks:
        """The faces of a block state."""
        if state not in self._looks:
            faces = tuple(self._faces(state))
            solid = frozenset(side for side in DIRECTIONS if _covers(faces, side, opaque=True))
            full = all(_covers(faces, side, opaque=False) for side in DIRECTIONS)
            self._looks[state] = Looks(faces, solid, full)
        return self._looks[state]

    # ------------------------------------------------------------------ files

    def _json(self, path: str) -> Json | None:
        raw = self._read(path)
        if raw is None:
            return None
        try:
            data = json.loads(raw)
        except ValueError:
            return None
        return data if isinstance(data, dict) else None

    def _definition(self, name: str) -> Json | None:
        if name not in self._states:
            space, _, path = name.partition(":")
            self._states[name] = self._json(f"assets/{space}/blockstates/{path}.json")
        return self._states[name]

    def texture(self, name: str) -> RGBAImage:
        """A texture by name (its first frame), or the purple squares."""
        if name not in self._textures:
            space, path = _split(name)
            raw = self._read(f"assets/{space}/textures/{path}.png")
            image = _MISSING
            if raw is not None:
                with Image.open(io.BytesIO(raw)) as picture:
                    image = np.asarray(picture.convert("RGBA"))
                moving = self._read(f"assets/{space}/textures/{path}.png.mcmeta") is not None
                if moving and image.shape[0] > image.shape[1]:
                    image = image[: image.shape[1]]
            self._textures[name] = image
        return self._textures[name]

    def _model(self, name: str) -> Json:
        """A model with its textures and elements, after its parents."""
        if name not in self._models:
            textures: dict[str, str] = {}
            elements: list[Json] | None = None
            current: str | None = name
            for _ in range(_MAX_PARENTS):
                if current is None:
                    break
                space, path = _split(current)
                data = self._json(f"assets/{space}/models/{path}.json") or {}
                textures = {**data.get("textures", {}), **textures}
                elements = data.get("elements") if elements is None else elements
                current = data.get("parent")
            self._models[name] = {"textures": textures, "elements": elements or []}
        return self._models[name]

    # ------------------------------------------------------------------ faces

    def _faces(self, state: BlockState) -> Iterator[Face]:
        special = special_faces(state, self.texture)
        if special is not None:
            yield from special
            return
        definition = self._definition(state.name)
        chosen = list(self._chosen(state, definition)) if definition else []
        drawn = False
        for variant in chosen:
            for face in self._variant(variant, _tint(state)):
                drawn = True
                yield face
        if not drawn and not kinds.is_open(state):
            named = self._model(chosen[0]["model"])["textures"] if chosen else {}
            texture = self.texture(named["particle"]) if "particle" in named else _MISSING
            yield from _box_faces((0, 0, 0), (16, 16, 16), texture)

    def _chosen(self, state: BlockState, definition: Json) -> Iterator[Json]:
        known = self.properties(state.name)
        props = {prop: _usual(prop, values, state) for prop, values in known.items()}
        props |= dict(state.props)
        for key, variant in definition.get("variants", {}).items():
            wanted = [item.partition("=") for item in filter(None, key.split(","))]
            if all(props.get(prop) == value for prop, _, value in wanted):
                yield variant[0] if isinstance(variant, list) else variant
                return
        for part in definition.get("multipart", []):
            if _matches(part.get("when", {}), props):
                apply = part["apply"]
                yield apply[0] if isinstance(apply, list) else apply

    def _variant(self, variant: Json, tint: tuple[int, int, int]) -> Iterator[Face]:
        model = self._model(variant["model"])
        turn = rotation("y", -variant.get("y", 0)) @ rotation("x", -variant.get("x", 0))
        for element in model["elements"]:
            spin = _element_rotation(element.get("rotation"))
            for side, data in element.get("faces", {}).items():
                texture = self._named(model["textures"], data.get("texture", ""))
                start, end = element["from"], element["to"]
                uv = data.get("uv") or flat_uv(side, start, end)
                points = corners(side, start, end)
                if spin is not None:
                    points = spin(points)
                points = (points - 8) @ turn.T + 8
                normal = facing(turn @ np.array(DIRECTIONS[side]))
                map_ = np.array([[uv[0], uv[1]], [uv[0], uv[3]], [uv[2], uv[3]], [uv[2], uv[1]]])
                map_ = np.roll(map_, -(data.get("rotation", 0) // 90), axis=0)
                if variant.get("uvlock") and spin is None:
                    map_ = _world_uv(normal, points)
                cull = data.get("cullface")
                yield Face(
                    points / 16,
                    map_ / 16,
                    texture,
                    normal,
                    facing(turn @ np.array(DIRECTIONS[cull])) if cull in DIRECTIONS else None,
                    tint if data.get("tintindex", -1) >= 0 else None,
                    shaded=element.get("shade", True),
                )

    def _named(self, textures: dict[str, Any], name: str) -> RGBAImage:
        for _ in range(_MAX_PARENTS):
            if not name.startswith("#"):
                break
            found = textures.get(name[1:], "")
            name = found.get("sprite", "") if isinstance(found, dict) else found
        return self.texture(name) if name else _MISSING


def _split(name: str) -> tuple[str, str]:
    space, colon, path = name.partition(":")
    return (space, path) if colon else ("minecraft", name)


def _natural(value: str) -> tuple[int, str]:
    return (int(value), "") if value.isdigit() else (-1, value)


def _usual(prop: str, values: tuple[str, ...], state: BlockState) -> str:
    """The value the game most likely uses when nothing is written."""
    if prop == "lit" and state.path in _LIT:
        return "true"
    if prop == "half" and "lower" in values:
        return "lower"
    for value in (_DEFAULTS.get(prop, ""), "false", "none", "0"):
        if value in values:
            return value
    return values[0]


def _conditions(when: Json) -> Iterator[tuple[str, str]]:
    for key, value in when.items():
        if key in {"OR", "AND"}:
            for inner in value:
                yield from _conditions(inner)
        else:
            yield key, str(value).lower()


def _matches(when: Json, props: dict[str, str]) -> bool:
    if "OR" in when:
        return any(_matches(inner, props) for inner in when["OR"])
    if "AND" in when:
        return all(_matches(inner, props) for inner in when["AND"])
    return all(props.get(key) in value.split("|") for key, value in _conditions(when))


def _tint(state: BlockState) -> tuple[int, int, int]:
    path = state.path
    return _TINTS.get(path) or (_FOLIAGE if path.endswith("_leaves") else _GRASS)


def _element_rotation(data: Json | None) -> Callable[[NDArray[Any]], NDArray[Any]] | None:
    if not data or not data.get("angle"):
        return None
    origin = np.array(data.get("origin", (8, 8, 8)), dtype=np.float64)
    matrix = rotation(data["axis"], data["angle"])
    scale = np.ones(3)
    if data.get("rescale"):
        scale[["xyz".index(axis) for axis in "xyz" if axis != data["axis"]]] = 1 / cos(
            radians(data["angle"])
        )
    return lambda points: ((points - origin) @ matrix.T) * scale + origin


def _world_uv(side: str, points: NDArray[np.float64]) -> NDArray[np.float64]:
    """Texture coordinates by position in the block, for ``uvlock``."""
    x, y, z = points.T
    across, down = {
        "north": (16 - x, 16 - y), "south": (x, 16 - y), "west": (z, 16 - y),
        "east": (16 - z, 16 - y), "up": (x, z), "down": (x, 16 - z),
    }[side]  # fmt: skip
    return np.stack([across, down], axis=1)


def _box_faces(
    start: tuple[int, int, int], end: tuple[int, int, int], texture: RGBAImage
) -> Iterator[Face]:
    for side in DIRECTIONS:
        u0, v0, u1, v1 = flat_uv(side, start, end)
        uv = np.array([[u0, v0], [u0, v1], [u1, v1], [u1, v0]], dtype=np.float64) / 16
        yield Face(corners(side, start, end) / 16, uv, texture, side, side, None)


def _covers(faces: tuple[Face, ...], side: str, *, opaque: bool) -> bool:
    axis = next(index for index, value in enumerate(DIRECTIONS[side]) if value)
    border = max(DIRECTIONS[side][axis], 0)
    for face in faces:
        flat = face.points[:, [index for index in range(3) if index != axis]]
        if (
            face.side == side
            and np.allclose(face.points[:, axis], border)
            and np.allclose(flat.min(axis=0), 0)
            and np.allclose(flat.max(axis=0), 1)
            and (not opaque or bool((face.texture[:, :, 3] == 255).all()))
        ):
            return True
    return False
