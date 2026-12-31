from pathlib import Path

import pytest

from helpers.game import files, install
from structures.application import StructureService
from structures.core.blocks.library import BlockLibrary


@pytest.fixture(scope="session")
def library() -> BlockLibrary:
    content = files()
    names = [
        f"minecraft:{path.rpartition('/')[2].removesuffix('.json')}"
        for path in content
        if "/blockstates/" in path
    ]
    return BlockLibrary(content.get, lambda: names)


@pytest.fixture(scope="session")
def game(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return install(tmp_path_factory.mktemp("minecraft"))


@pytest.fixture
def service(tmp_path: Path, game: Path) -> StructureService:
    return StructureService(tmp_path / "out", game)
