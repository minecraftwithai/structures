"""The single entry point of the use cases (SPEC-008)."""

import re
from collections.abc import Sequence
from importlib import resources
from pathlib import Path
from typing import Any

import numpy as np
from pydantic import ValidationError

from structures.core.blocks.library import BlockLibrary
from structures.core.build.builder import Built, build
from structures.core.export.structure import structure_file, structure_path, worldgen_files
from structures.core.render.scene import CORNERS, draw
from structures.core.render.sheet import MARK_NAMES, fit, plan, scene, sheet
from structures.core.space import Space
from structures.core.validation import Site, check
from structures.domain.base import IVec3
from structures.domain.report import (
    BlockInfo,
    BuildResult,
    ExportResult,
    SavedStructure,
    ViewResult,
)
from structures.domain.spec import StepChange, StructureSpec
from structures.errors import SpecError
from structures.infra.files import Workspace, json_bytes, png_bytes, write_all
from structures.infra.resources import GameFiles, minecraft_dir

RESOURCES = "resources.json"
VIEWS = (*CORNERS, "north", "south", "east", "west", "floor")
VIEW_WIDTH, VIEW_HEIGHT = 1500, 1300
MAX_FOUND = 80
_NAMESPACE = re.compile(r"[a-z0-9_.-]+")


class StructureService:
    """Build structures, look at them and take them to the game."""

    def __init__(self, workdir: Path, game_dir: Path | None = None) -> None:
        """Create the service.

        Args:
            workdir: Where results are written, one folder per structure.
            game_dir: The Minecraft folder; by default the usual one.
        """
        self.files = Workspace(workdir)
        self.game_dir = game_dir or minecraft_dir()
        self._libraries: dict[str | None, tuple[GameFiles, BlockLibrary]] = {}

    # ----------------------------------------------------------------------- queries

    def guide(self) -> str:
        """The building guide for the AI (SPEC-009)."""
        folder = resources.files("structures.application")
        return folder.joinpath("building_guide.md").read_text(encoding="utf-8")

    def find_blocks(self, query: str, version: str | None = None) -> list[BlockInfo]:
        """Blocks whose name has every word of the query, with their properties."""
        library = self._game(version)[1]
        words = query.lower().replace("_", " ").split()
        found = [name for name in library.names if all(word in name for word in words)]
        found.sort(key=lambda name: (len(name), name))
        return [
            BlockInfo(name=name, properties=library.properties(name)) for name in found[:MAX_FOUND]
        ]

    def structures(self) -> list[SavedStructure]:
        """Saved structures, newest first."""
        specs = [(name, self.load_spec(name)) for name in self.files.names()]
        return [
            SavedStructure(name=name, size=spec.size, path=self.files.spec_path(name))
            for name, spec in specs
        ]

    def load_spec(self, name: str) -> StructureSpec:
        """The saved spec of a structure."""
        return _spec(self.files.read_spec(name))

    # ----------------------------------------------------------------------- resources

    def resources(self) -> list[Path]:
        """Folders and jars of mods in use."""
        return [Path(item) for item in self.files.recall(RESOURCES) or []]

    def use_resources(self, paths: Sequence[Path]) -> list[str]:
        """Use the blocks of these mods from now on; returns the blocks they add."""
        found = sorted(set(GameFiles.find(self.game_dir, None, paths).blocks()))
        self.files.remember(RESOURCES, [str(path) for path in paths])
        self._libraries.clear()
        return [name for name in found if not name.startswith("minecraft:")]

    def _game(self, version: str | None) -> tuple[GameFiles, BlockLibrary]:
        if version not in self._libraries:
            game = GameFiles.find(self.game_dir, version, self.resources())
            self._libraries[version] = game, BlockLibrary(game.read, game.blocks)
        game, library = self._libraries[version]
        # The textures of a mod may change while this runs, so mods are read again.
        if self.resources():
            library = BlockLibrary(game.read, game.blocks)
        return game, library

    # ----------------------------------------------------------------------- building

    def build(self, spec: StructureSpec) -> BuildResult:
        """Build, check, draw and save a structure."""
        game, library = self._game(spec.version)
        built = self._built(spec, library)
        space = Space(built.grid, spec.ground)
        report = check(Site(built.grid, space, library, built.empty_steps))
        floors = space.floors()
        nbt = structure_file(built.grid, int(game.info()["world_version"]))
        name = spec.name
        saved = spec.model_dump(mode="json", exclude_defaults=True)
        folder = self.files.folder / name
        write_all(
            folder,
            {
                f"{name}.structure.json": json_bytes(saved),
                f"{name}.nbt": nbt,
                f"{name}_sheet.png": png_bytes(sheet(built.grid, library, spec.ground, floors)),
                f"{name}_report.json": json_bytes(report.model_dump(mode="json")),
            },
        )
        notes = [f"Minecraft {game.info()['name']}"]
        for index, item in enumerate(built.grid.entities):
            notes.append(f"{item.id} is the {MARK_NAMES[index % len(MARK_NAMES)]} mark")
        return BuildResult(
            name=name,
            sheet_path=folder / f"{name}_sheet.png",
            nbt_path=folder / f"{name}.nbt",
            spec_path=folder / f"{name}.structure.json",
            report=report,
            floors=floors,
            notes=tuple(notes),
        )

    def _built(self, spec: StructureSpec, library: BlockLibrary) -> Built:
        return build(spec, self.load_spec, library.is_full)

    def patch(
        self, name: str, changes: Sequence[StepChange], fields: dict[str, Any] | None = None
    ) -> BuildResult:
        """Change some steps of a saved structure, or other fields of its spec, and rebuild it."""
        spec = self.load_spec(name)
        steps = list(spec.steps)
        for change in changes:
            _apply(steps, change)
        data = spec.model_dump(mode="json", exclude_defaults=True) | (fields or {})
        data["steps"] = [step.model_dump(mode="json", exclude_unset=True) for step in steps]
        return self.build(_spec(data))

    def view(
        self,
        name: str,
        view: str = "south_east",
        level: int | None = None,
        start: IVec3 | None = None,
        end: IVec3 | None = None,
    ) -> ViewResult:
        """One larger picture of a saved structure.

        Args:
            name: The structure.
            view: A corner, a side or 'floor'.
            level: For 'floor', the height of the feet.
            start: With ``end``, draw only the blocks between these corners.
            end: The other corner.
        """
        if view not in VIEWS:
            msg = f"there is no view {view!r}: use {', '.join(VIEWS)}"
            raise SpecError(msg)
        spec = self.load_spec(name)
        library = self._game(spec.version)[1]
        grid = self._built(spec, library).grid
        if view == "floor":
            height = spec.ground + 1 if level is None else level
            image = plan(grid, library, height, fit(grid, "top", VIEW_WIDTH, VIEW_HEIGHT))
            label = f"floor_{height}"
        else:
            low = np.clip(np.minimum(start or 0, end or 0) if start and end else 0, 0, None)
            high = np.maximum(start, end) if start and end else np.array(grid.size) - 1
            low = np.broadcast_to(low, 3)
            shown = np.zeros(grid.size, dtype=np.bool_)
            shown[low[0] : high[0] + 1, low[1] : high[1] + 1, low[2] : high[2] + 1] = True
            whole = bool(shown.all())
            pixels = fit(grid, view, VIEW_WIDTH, VIEW_HEIGHT)
            image = draw(
                scene(grid, library, spec.ground, shown=shown, terrain=whole, people=whole),
                view,
                pixels,
            )
            label = view if whole else f"{view}_part"
        folder = self.files.folder / name
        write_all(folder, {f"{name}_{label}.png": png_bytes(image)})
        return ViewResult(path=folder / f"{name}_{label}.png")

    # ----------------------------------------------------------------------- export

    def export(
        self, name: str, folder: Path, namespace: str, *, overwrite: bool = False
    ) -> ExportResult:
        """Write the structure, and its world generation if it has one, in a mod or datapack."""
        if not _NAMESPACE.fullmatch(namespace):
            msg = f"{namespace!r} is not a mod id: use lower case letters, numbers and _"
            raise SpecError(msg)
        spec = self.load_spec(name)
        game, library = self._game(spec.version)
        world_version = int(game.info()["world_version"])
        grid = self._built(spec, library).grid
        content = {
            structure_path(namespace, name, world_version): structure_file(grid, world_version)
        }
        notes = [f"made for Minecraft {game.info()['name']}"]
        if spec.worldgen:
            made = worldgen_files(namespace, name, spec.worldgen, grid, spec.ground)
            content |= {path: json_bytes(data) for path, data in made.items()}
            notes.append(f"it appears only in new chunks; find it with /locate structure "
                         f"{namespace}:{name}")  # fmt: skip
        if spec.ground:
            notes.append(f"/place template puts layer 0 at the height you give: go down "
                         f"{spec.ground} block(s) for the ground to match")  # fmt: skip
        self.files.export(folder, content, overwrite=overwrite)
        return ExportResult(
            files=tuple(folder / path for path in content),
            place_command=f"/place template {namespace}:{name}",
            notes=tuple(notes),
        )


def _apply(steps: list[Any], change: StepChange) -> None:
    if change.action == "append":
        place = len(steps)
    elif change.id is not None:
        ids = [step.id for step in steps]
        if change.id not in ids:
            have = ", ".join(item for item in ids if item) or "none has an id, use 'index'"
            msg = f"there is no step {change.id!r}: {have}"
            raise SpecError(msg)
        place = ids.index(change.id)
    elif change.index is not None and 0 <= change.index < len(steps):
        place = change.index
    else:
        msg = f"say which step with 'id' or 'index' (0 to {len(steps) - 1})"
        raise SpecError(msg)
    if change.action == "remove":
        del steps[place]
        return
    if change.step is None:
        msg = f"'step' is missing: action {change.action!r} needs the new step"
        raise SpecError(msg)
    if change.action == "replace":
        kept = change.step
        steps[place] = kept if kept.id else kept.model_copy(update={"id": steps[place].id})
    else:
        steps.insert(place + (change.action == "after"), change.step)


def _spec(data: dict[str, Any]) -> StructureSpec:
    try:
        return StructureSpec.model_validate(data)
    except ValidationError as exc:
        found = "; ".join(
            f"{'.'.join(map(str, error['loc']))}: {error['msg']}" for error in exc.errors()[:5]
        )
        msg = f"the spec is not valid: {found}"
        raise SpecError(msg) from exc
