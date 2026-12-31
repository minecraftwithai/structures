"""Randomness that depends only on the seed and the position.

Changing one step never changes the random choices of another one, so corrections stay local.
"""

import zlib

import numpy as np
from numpy.typing import NDArray

from structures.domain.base import Cells

Values = NDArray[np.float64]
_MIX = (0x9E3779B97F4A7C15, 0xBF58476D1CE4E5B9, 0x94D049BB133111EB)
_AXES = (0x8CB92BA72F3D8DD7, 0xD6E8FEB86659FD93, 0xA0761D6478BD642F)


def salt(seed: int, label: str) -> int:
    """A number for one use of randomness."""
    return zlib.crc32(label.encode()) | (seed & 0xFFFFFFFF) << 32


def uniform(cells: Cells, key: int) -> Values:
    """A number in [0, 1) for each position."""
    value = np.full(len(cells), key, dtype=np.uint64)
    with np.errstate(over="ignore"):
        for axis, factor in enumerate(_AXES):
            value ^= cells[:, axis].astype(np.uint64) * np.uint64(factor)
            value = _scramble(value)
    return (value >> np.uint64(11)).astype(np.float64) / float(1 << 53)


def _scramble(value: NDArray[np.uint64]) -> NDArray[np.uint64]:
    value = value + np.uint64(_MIX[0])
    value = (value ^ (value >> np.uint64(30))) * np.uint64(_MIX[1])
    value = (value ^ (value >> np.uint64(27))) * np.uint64(_MIX[2])
    return value ^ (value >> np.uint64(31))


def smooth(cells: Cells, key: int, scale: float) -> Values:
    """Like ``uniform``, but neighbors are alike: patches about ``scale`` blocks wide."""
    place = cells / scale
    base = np.floor(place).astype(np.int64)
    part = place - base
    part = part * part * (3 - 2 * part)
    total = np.zeros(len(cells))
    for corner in range(8):
        step = np.array([corner >> 2 & 1, corner >> 1 & 1, corner & 1])
        weight = np.where(step == 1, part, 1 - part).prod(axis=1)
        total += weight * uniform(base + step, key)
    return total


def chosen(cells: Cells, key: int, chance: float, patch: float = 0) -> NDArray[np.bool_]:
    """Which positions are picked: exactly ``chance`` of them in patches, about it when loose."""
    if chance >= 1:
        return np.ones(len(cells), dtype=np.bool_)
    if patch <= 0:
        return uniform(cells, key) < chance
    count = round(chance * len(cells))
    # A little loose noise, so that the borders of the patches are not clean.
    order = np.argsort(smooth(cells, key, patch) + 0.15 * uniform(cells, key + 1), kind="stable")
    picked = np.zeros(len(cells), dtype=np.bool_)
    picked[order[:count]] = True
    return picked
