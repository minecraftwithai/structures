"""``structures-mcp`` through the MCP client (SPEC-009)."""

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters
from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult, ImageContent, TextContent

from helpers.specs import HOUSE
from structures.adapters.mcp.paths import PathPolicy
from structures.adapters.mcp.server import INSTRUCTIONS, build_server
from structures.application import StructureService
from structures.domain.spec import StructureSpec

pytestmark = pytest.mark.anyio

TOOLS = {
    "get_building_guide", "find_blocks", "use_resources", "build_structure", "patch_structure",
    "view_structure", "list_structures", "get_structure_spec", "export_structure",
}  # fmt: skip


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def server(service: StructureService, tmp_path: Path) -> MCPServer:
    return build_server(service, PathPolicy(workdir=tmp_path / "out", allowed=(tmp_path,)))


def text(result: CallToolResult) -> str:
    block = result.content[0]
    assert isinstance(block, TextContent)
    return block.text


def examples() -> list[dict[str, Any]]:
    guide = StructureService(Path()).guide()
    found = [json.loads(block) for block in re.findall(r"```json\n(.*?)```", guide, re.S)]
    start = INSTRUCTIONS.index('{"name"')
    return [*found, json.JSONDecoder().raw_decode(INSTRUCTIONS[start:])[0]]


@pytest.mark.parametrize("example", examples(), ids=lambda item: item["name"])
def test_examples_are_built_without_warnings(
    service: StructureService, example: dict[str, Any]
) -> None:
    assert service.build(StructureSpec.model_validate(example)).report.issues == ()


async def test_tools_have_descriptions(server: MCPServer) -> None:
    async with Client(server) as client:
        tools = (await client.list_tools()).tools
    assert {tool.name for tool in tools} == TOOLS
    assert all(tool.description for tool in tools)


async def test_build_patch_and_view(server: MCPServer, tmp_path: Path) -> None:
    async with Client(server) as client:
        built = await client.call_tool("build_structure", {"spec": HOUSE})
        assert not built.is_error, text(built)
        assert json.loads(text(built))["report"]["issues"] == []
        assert isinstance(built.content[2], ImageContent)
        changes = [{"id": "door", "action": "remove"}]
        fixed = await client.call_tool("patch_structure", {"name": "house", "changes": changes})
        codes = {item["code"] for item in json.loads(text(fixed))["report"]["issues"]}
        assert "closed_room" in codes
        seen = await client.call_tool("view_structure", {"name": "house", "view": "floor"})
        assert isinstance(seen.content[1], ImageContent)
        spec = await client.call_tool("get_structure_spec", {"name": "house"})
        assert len(json.loads(text(spec))["steps"]) == 4
        (tmp_path / "assets").mkdir()
        out = await client.call_tool(
            "export_structure", {"name": "house", "folder": str(tmp_path), "namespace": "m"}
        )
        assert not out.is_error, text(out)


async def test_errors_say_what_to_do(server: MCPServer) -> None:
    async with Client(server) as client:
        lost = await client.call_tool("view_structure", {"name": "castle"})
        assert lost.is_error and "there is no structure named 'castle'" in text(lost)
        outside = await client.call_tool("use_resources", {"paths": ["/etc"]})
        assert outside.is_error and "STRUCTURES_ALLOWED_DIRS" in text(outside)


async def test_command_answers_over_stdio(tmp_path: Path) -> None:
    command = Path(sys.executable).parent / "structures-mcp"
    params = StdioServerParameters(
        command=str(command), env={**os.environ, "STRUCTURES_WORKDIR": str(tmp_path)}
    )
    async with Client(params) as client:
        guide = await client.call_tool("get_building_guide", {})
    assert "Building guide" in text(guide)
