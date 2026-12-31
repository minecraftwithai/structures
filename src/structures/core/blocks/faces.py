"""Faces of blocks: four corners with a texture."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import cos, radians, sin
from typing import Any

import numpy as np
from numpy.typing import NDArray

from structures.domain.base import RGBAImage

DIRECTIONS: dict[str, tuple[int, int, int]] = {
    "north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0), "east": (1, 0, 0),
    "up": (0, 1, 0), "down": (0, -1, 0),
}  # fmt: skip


@dataclass(frozen=True, eq=False)
class Face:
    """A four-sided face; corners go top left, bottom left, bottom right, top right."""

    points: NDArray[np.float64]
    """Corners in blocks (0 to 1), as ``(4, 3)``."""
    uv: NDArray[np.float64]
    """The same corners in the texture (0 to 1), as ``(4, 2)``."""
    texture: RGBAImage
    side: str
    """The direction it looks to, or the nearest one."""
    cull: str | None
    """Hidden when the neighbor on this side is solid."""
    tint: tuple[int, int, int] | None = None
    shaded: bool = True


def corners(side: str, start: Sequence[float], end: Sequence[float]) -> NDArray[np.float64]:
    """The corners of one side of a box, as that side is seen from outside."""
    (x0, y0, z0), (x1, y1, z1) = start, end
    return np.array(
        {
            "north": ((x1, y1, z0), (x1, y0, z0), (x0, y0, z0), (x0, y1, z0)),
            "south": ((x0, y1, z1), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1)),
            "west": ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)),
            "east": ((x1, y1, z1), (x1, y0, z1), (x1, y0, z0), (x1, y1, z0)),
            "up": ((x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)),
            "down": ((x0, y0, z1), (x0, y0, z0), (x1, y0, z0), (x1, y0, z1)),
        }[side],
        dtype=np.float64,
    )


def flat_uv(
    side: str, start: Sequence[float], end: Sequence[float]
) -> tuple[float, float, float, float]:
    """The part of the texture a side shows when the model does not say."""
    (x0, y0, z0), (x1, y1, z1) = start, end
    return {
        "north": (16 - x1, 16 - y1, 16 - x0, 16 - y0),
        "south": (x0, 16 - y1, x1, 16 - y0),
        "west": (z0, 16 - y1, z1, 16 - y0),
        "east": (16 - z1, 16 - y1, 16 - z0, 16 - y0),
        "up": (x0, z0, x1, z1),
        "down": (x0, 16 - z1, x1, 16 - z0),
    }[side]


def rotation(axis: str, degrees: float) -> NDArray[np.float64]:
    """A right-handed turn around an axis."""
    c, s = cos(radians(degrees)), sin(radians(degrees))
    return np.array(
        {
            "x": ((1, 0, 0), (0, c, -s), (0, s, c)),
            "y": ((c, 0, s), (0, 1, 0), (-s, 0, c)),
            "z": ((c, -s, 0), (s, c, 0), (0, 0, 1)),
        }[axis],
        dtype=np.float64,
    )


def facing(normal: NDArray[Any]) -> str:
    """The direction nearest to a vector."""
    return max(DIRECTIONS, key=lambda side: float(normal @ np.array(DIRECTIONS[side])))
