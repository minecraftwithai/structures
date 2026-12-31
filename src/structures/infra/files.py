"""Files on disk; writes are all or nothing (SPEC-007, SPEC-008)."""

import hashlib
import io
import json
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from PIL import Image

from structures.domain.base import RGBAImage
from structures.errors import ConflictError, ResourceError, SpecError

EXPORTS = "exports.json"
"""Remembers what was exported, to notice when someone else changed it."""


def png_bytes(image: RGBAImage) -> bytes:
    """An image as PNG."""
    buffer = io.BytesIO()
    Image.fromarray(image).convert("RGB").save(buffer, "PNG")
    return buffer.getvalue()


def json_bytes(data: Any) -> bytes:
    """Data as readable JSON."""
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()


def digest(content: bytes) -> str:
    """Fingerprint of a file."""
    return hashlib.sha256(content).hexdigest()


def write_all(folder: Path, files: Mapping[str, bytes]) -> None:
    """Write every file or none; names may have folders."""
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder, prefix=".tmp-") as staging:
        for index, payload in enumerate(files.values()):
            (Path(staging) / str(index)).write_bytes(payload)
        for index, name in enumerate(files):
            target = folder / name
            target.parent.mkdir(parents=True, exist_ok=True)
            (Path(staging) / str(index)).replace(target)


class Workspace:
    """The work dir: one folder per structure, and what the tool remembers."""

    def __init__(self, folder: Path) -> None:
        """Use ``folder``; it is created on the first write."""
        self.folder = folder

    def spec_path(self, name: str) -> Path:
        """Where the spec of a structure is saved."""
        return self.folder / name / f"{name}.structure.json"

    def read_spec(self, name: str) -> dict[str, Any]:
        """The saved spec.

        Raises:
            SpecError: There is no structure with that name.
        """
        path = self.spec_path(name)
        if not path.is_file():
            have = ", ".join(self.names()) or "none"
            msg = f"there is no structure named {name!r} (saved: {have})"
            raise SpecError(msg)
        found: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return found

    def names(self) -> list[str]:
        """Saved structures, newest first."""
        paths = sorted(self.folder.glob("*/*.structure.json"),
                       key=lambda path: (-path.stat().st_mtime, path.name))  # fmt: skip
        return [path.parent.name for path in paths]

    def remember(self, name: str, data: Any) -> None:
        """Keep a note between sessions."""
        write_all(self.folder, {name: json_bytes(data)})

    def recall(self, name: str) -> Any:
        """A note, or ``None``."""
        path = self.folder / name
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None

    def export(self, folder: Path, files: Mapping[str, bytes], *, overwrite: bool) -> None:
        """Write files in a mod or datapack, without losing changes made by others.

        Raises:
            ResourceError: ``folder`` is not a resource folder.
            ConflictError: A file there is not the one this tool wrote.
        """
        if not any((folder / mark).exists() for mark in ("assets", "data", "pack.mcmeta")):
            msg = (
                f"{folder} is not a resource folder (no assets/, data/ or pack.mcmeta in it): "
                "in a mod it is usually src/main/resources"
            )
            raise ResourceError(msg)
        known = self.recall(EXPORTS) or {}
        changed = []
        for name, content in files.items():
            path = folder / name
            found = path.read_bytes() if path.exists() else content
            if found != content and known.get(str(path)) != digest(found):
                changed.append(str(path))
        if changed and not overwrite:
            msg = (
                f"these files were not made by this tool, or were changed after it: "
                f"{', '.join(changed)}. Ask the user, then use another 'name' or overwrite=true"
            )
            raise ConflictError(msg)
        write_all(folder, files)
        self.remember(
            EXPORTS, known | {str(folder / name): digest(data) for name, data in files.items()}
        )
