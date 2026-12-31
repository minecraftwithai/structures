"""Shared types and the base class of the domain models."""

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict

# Plain aliases (not ``type``): they stay inline in the JSON Schema.
IVec3 = tuple[int, int, int]
Vec3 = tuple[float, float, float]
RGBAImage = NDArray[np.uint8]
"""An image as ``(height, width, 4)``."""
Cells = NDArray[np.int64]
"""Block positions as ``(n, 3)``: x, y, z."""


class DomainModel(BaseModel):
    """Immutable, strict Pydantic model: unknown fields are rejected, assignment raises."""

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)
