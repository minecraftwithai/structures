"""What was measured in a structure, and the results of the service (SPEC-006, SPEC-008)."""

from enum import StrEnum
from pathlib import Path

from pydantic import Field

from structures.domain.base import DomainModel, IVec3


class Severity(StrEnum):
    """How much attention an issue deserves; none of them stops the structure."""

    WARNING = "warning"
    INFO = "info"


class Issue(DomainModel):
    """Something that may be a mistake."""

    code: str
    severity: Severity
    message: str = Field(description="What it is, how many, and a suggestion.")
    at: tuple[IVec3, ...] = Field((), description="Some of the places.")


class Report(DomainModel):
    """What was measured in one structure."""

    size: IVec3
    blocks: int = Field(description="Blocks painted, without the air.")
    materials: dict[str, int] = Field(description="Most used blocks.")
    issues: tuple[Issue, ...] = ()


class BuildResult(DomainModel):
    """The files of a structure and its report."""

    name: str
    sheet_path: Path
    nbt_path: Path
    spec_path: Path
    report: Report
    floors: tuple[int, ...] = Field(description="Heights of the floor plans in the sheet.")
    notes: tuple[str, ...] = ()


class ViewResult(DomainModel):
    """A picture of a structure."""

    path: Path


class BlockInfo(DomainModel):
    """A block of the game or of a mod."""

    name: str
    properties: dict[str, tuple[str, ...]]


class SavedStructure(DomainModel):
    """A structure in the work dir."""

    name: str
    size: IVec3
    path: Path


class ExportResult(DomainModel):
    """Files written in a mod or datapack."""

    files: tuple[Path, ...]
    place_command: str
    notes: tuple[str, ...] = ()
