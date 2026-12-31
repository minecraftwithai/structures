import json
from pathlib import Path

import pytest

from structures.errors import ResourceError
from structures.infra.resources import GameFiles, installed


def test_missing_game_says_what_to_do(tmp_path: Path) -> None:
    with pytest.raises(ResourceError, match="STRUCTURES_MINECRAFT_DIR"):
        GameFiles.find(tmp_path, None)


def test_missing_version_lists_the_installed(game: Path) -> None:
    assert installed(game) == ["1.20.1"]
    with pytest.raises(ResourceError, match=r"installed: 1\.20\.1"):
        GameFiles.find(game, "1.7.10")


def test_the_mod_wins_over_the_game(game: Path, tmp_path: Path) -> None:
    states = tmp_path / "assets" / "minecraft" / "blockstates"
    states.mkdir(parents=True)
    (states / "stone.json").write_text(json.dumps({"mine": True}))
    files = GameFiles.find(game, None, [tmp_path])
    assert b"mine" in (files.read("assets/minecraft/blockstates/stone.json") or b"")
    assert files.read("assets/minecraft/nothing.json") is None
    assert files.info()["world_version"] == 3465


def test_bad_resource_path(game: Path, tmp_path: Path) -> None:
    with pytest.raises(ResourceError, match="not a resource folder"):
        GameFiles.find(game, None, [tmp_path / "missing"])
