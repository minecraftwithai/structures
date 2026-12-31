"""The installed game and the resources of mods (SPEC-004)."""

import json
import os
import re
import zipfile
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from structures.errors import ResourceError

ENV_MINECRAFT = "STRUCTURES_MINECRAFT_DIR"
"""Environment variable with the game folder (default ``~/.minecraft``)."""
_RELEASE = re.compile(r"\d+(\.\d+)+")
_BLOCKSTATE = re.compile(r"assets/([a-z0-9_.-]+)/blockstates/([a-z0-9_./-]+)\.json")


def minecraft_dir(environ: Mapping[str, str] = os.environ) -> Path:
    """Where the game is."""
    return Path(environ.get(ENV_MINECRAFT) or Path.home() / ".minecraft").expanduser()


def _order(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def installed(folder: Path) -> list[str]:
    """Installed releases, newest first."""
    names = [path.parent.name for path in folder.glob("versions/*/*.jar")
             if path.stem == path.parent.name and _RELEASE.fullmatch(path.stem)]  # fmt: skip
    return sorted(names, key=_order, reverse=True)


class GameFiles:
    """Reads resources: the mods' first, then the game's."""

    def __init__(self, jar: Path, extra: Sequence[Path] = ()) -> None:
        """Open the game.

        Args:
            jar: Client jar of the game.
            extra: Resource folders (with ``assets/``) and mod jars; the first one wins.
        """
        self.sources: list[Path | zipfile.ZipFile] = []
        for path in extra:
            if path.is_dir():
                self.sources.append(path)
            elif zipfile.is_zipfile(path):
                self.sources.append(zipfile.ZipFile(path))
            else:
                msg = f"{path} is not a resource folder or a jar: check the path"
                raise ResourceError(msg)
        self.game = zipfile.ZipFile(jar)
        self.sources.append(self.game)

    @classmethod
    def find(cls, folder: Path, version: str | None, extra: Sequence[Path] = ()) -> GameFiles:
        """The game of a version, or the newest installed.

        Raises:
            ResourceError: It is not installed; the message says what to do.
        """
        versions = installed(folder)
        chosen = version or (versions[0] if versions else None)
        jar = folder / "versions" / str(chosen) / f"{chosen}.jar"
        if chosen is None or not jar.is_file():
            have = ", ".join(versions) or "none"
            msg = (
                f"Minecraft {version or ''} was not found in {folder} (installed: {have}). Open "
                f"that version once in the launcher, use another 'version', or set {ENV_MINECRAFT}"
            )
            raise ResourceError(msg)
        return cls(jar, extra)

    def info(self) -> dict[str, Any]:
        """``version.json`` of the game: name and world version."""
        found: dict[str, Any] = json.loads(self.game.read("version.json"))
        return found

    def read(self, path: str) -> bytes | None:
        """The content of a resource, or ``None``."""
        for source in self.sources:
            if isinstance(source, zipfile.ZipFile):
                try:
                    return source.read(path)
                except KeyError:
                    continue
            target = source / path
            if target.is_file():
                return target.read_bytes()
        return None

    def blocks(self) -> Iterator[str]:
        """The names of every block."""
        for source in self.sources:
            if isinstance(source, zipfile.ZipFile):
                paths = source.namelist()
            else:
                paths = [path.relative_to(source).as_posix()
                         for path in source.glob("assets/*/blockstates/**/*.json")]  # fmt: skip
            for path in paths:
                match = _BLOCKSTATE.fullmatch(path)
                if match:
                    yield f"{match[1]}:{match[2]}"
