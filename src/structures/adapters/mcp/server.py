"""MCP server behind the ``structures-mcp`` command (stdio), for Claude Desktop and Claude Code.

Every tool calls ``StructureService`` only. Domain errors become tool errors whose message the
model reads; tools that draw return the picture.
"""

import argparse
import base64
import json
import os
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Any, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult, ImageContent, TextContent
from pydantic import Field

from structures.adapters.mcp.paths import PathPolicy
from structures.application import StructureService
from structures.domain.base import IVec3
from structures.domain.report import BuildResult
from structures.domain.spec import StepChange, StructureSpec
from structures.errors import StructuresError

SERVER_NAME = "structures"

INSTRUCTIONS = """\
Builds Minecraft (Java) structures: houses, towers, ruins, temples, castles, ships, giant trees.
You are the architect: you write a palette and steps, the tool places the blocks and returns a
sheet you can see (outside, cut open, floor plans, with the game's textures) and a report. There
is no list of building types: whatever the user describes can be built.

Before the first structure of a conversation, call get_building_guide (method, every step type,
examples). Block names and properties: find_blocks. Blocks of the user's mod: use_resources with
its src/main/resources folder, then write 'mymod:block'.

Flow: plan sizes and floors -> build_structure -> LOOK at the sheet and compare it with what was
asked, outside and inside -> correct steps with patch_structure (by step 'id'), as many times as
something is wrong -> view_structure for a closer look -> show the user -> when they approve and
want it in the game, export_structure.

x grows east, y up, z south; both corners of a box are included. A small example:
{"name": "well", "size": [5, 6, 5], "palette": {"w": {"cobblestone": 3, "mossy_cobblestone": 1},
"f": "oak_fence", "s": "oak_slab", "a": "water"}, "steps": [
{"id": "base", "type": "box", "start": [1, 0, 1], "end": [3, 0, 3], "block": "w"},
{"id": "rim", "type": "grid", "at": [1, 1, 1], "rows": ["www", "waw", "www"]},
{"id": "posts", "type": "grid", "at": [1, 2, 1], "depth": 2, "rows": ["f.f", "...", "f.f"]},
{"id": "roof", "type": "box", "start": [0, 4, 0], "end": [4, 4, 4], "block": "s"}]}

The report informs and never stops anything: a warning is fine when the description asks for it.
"""

Name = Annotated[str, Field(description="Name of a saved structure.")]


@contextmanager
def _tool_errors() -> Iterator[None]:
    """Turn structures errors into tool errors, whose message the model can act on."""
    try:
        yield
    except StructuresError as exc:
        raise ToolError(str(exc)) from exc


def _text(data: dict[str, Any]) -> TextContent:
    return TextContent(type="text", text=json.dumps(data, ensure_ascii=False))


def _image(path: Path) -> ImageContent:
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return ImageContent(type="image", data=data, mime_type="image/png")


def _built(result: BuildResult) -> CallToolResult:
    summary = {
        "name": result.name,
        "sheet_path": str(result.sheet_path),
        "nbt_path": str(result.nbt_path),
        "report": result.report.model_dump(mode="json"),
        "notes": list(result.notes),
    }
    caption = (
        "Sheet: outside from two corners, cut open, the south side and the floor plans. The "
        "figures are players, for scale; colored posts are the creatures."
    )
    return CallToolResult(
        content=[_text(summary), TextContent(type="text", text=caption), _image(result.sheet_path)]
    )


def build_server(
    service: StructureService | None = None, policy: PathPolicy | None = None
) -> MCPServer:
    """Create the MCP server with its tools.

    Args:
        service: The facade to call; by default one writing to ``policy.workdir``.
        policy: Allowed paths; by default read from the environment.

    Returns:
        The server, ready to ``run()``.
    """
    policy = policy or PathPolicy.from_env(dict(os.environ))
    service = service or StructureService(policy.workdir)
    server = MCPServer(SERVER_NAME, instructions=INSTRUCTIONS)

    @server.tool()
    def get_building_guide() -> str:
        """How to build well: method, every kind of step, and complete examples.

        Read it before the first structure of a conversation.
        """
        return service.guide()

    @server.tool()
    def find_blocks(
        query: Annotated[str, Field(description="Words of the name, e.g. 'mossy stone'.")],
        version: Annotated[str | None, Field(description="Default: the newest installed.")] = None,
    ) -> dict[str, Any]:
        """Blocks of the game, and of the mods in use, with the properties they can have."""
        with _tool_errors():
            found = service.find_blocks(query, version)
            return {"blocks": {item.name: item.properties for item in found}}

    @server.tool()
    def use_resources(
        paths: Annotated[
            list[str],
            Field(description="Folders with assets/ inside, or mod jars. Replaces the last list."),
        ],
    ) -> dict[str, Any]:
        """Use the blocks of a mod, with its textures. It is remembered."""
        with _tool_errors():
            added = service.use_resources([policy.check(Path(path)) for path in paths])
            return {"blocks_added": added}

    @server.tool(structured_output=False)
    def build_structure(spec: StructureSpec) -> CallToolResult:
        """Build a structure, or replace the one with the same name; returns the sheet."""
        with _tool_errors():
            return _built(service.build(spec))

    @server.tool(structured_output=False)
    def patch_structure(
        name: Name,
        changes: Annotated[list[StepChange], Field(description="Made in order.")],
        fields: Annotated[
            dict[str, Any] | None,
            Field(
                description="Other fields of the spec to replace whole: palette, size, seed, "
                "contents, entities, worldgen..."
            ),
        ] = None,
    ) -> CallToolResult:
        """Correct some steps of a saved structure without sending it all again."""
        with _tool_errors():
            return _built(service.patch(name, changes, fields))

    @server.tool(structured_output=False)
    def view_structure(
        name: Name,
        view: Annotated[
            Literal[
                "south_east",
                "south_west",
                "north_west",
                "north_east",
                "north",
                "south",
                "east",
                "west",
                "floor",
            ],
            Field(description="A corner, a side, or a floor plan."),
        ] = "south_east",
        level: Annotated[int | None, Field(description="For 'floor': y of the feet.")] = None,
        start: Annotated[
            IVec3 | None,
            Field(description="With 'end': draw only what is between, e.g. to see inside."),
        ] = None,
        end: IVec3 | None = None,
    ) -> CallToolResult:
        """One larger picture, from anywhere, whole or only a part."""
        with _tool_errors():
            result = service.view(name, view, level, start, end)
            return CallToolResult(content=[_text({"path": str(result.path)}), _image(result.path)])

    @server.tool()
    def list_structures() -> dict[str, Any]:
        """Saved structures, newest first; any of them can be used in a 'paste' step."""
        with _tool_errors():
            return {"structures": [item.model_dump(mode="json") for item in service.structures()]}

    @server.tool()
    def get_structure_spec(name: Name) -> dict[str, Any]:
        """The saved spec of a structure, to go on with it."""
        with _tool_errors():
            spec = service.load_spec(name)
        data: dict[str, Any] = spec.model_dump(mode="json", exclude_defaults=True)
        return data

    @server.tool()
    def export_structure(
        name: Name,
        folder: Annotated[
            str, Field(description="Resources of a mod (src/main/resources) or a datapack.")
        ],
        namespace: Annotated[str, Field(description="Mod id.")],
        overwrite: Annotated[
            bool,
            Field(description="Discard changes others made in these files. Only after asking."),
        ] = False,
    ) -> dict[str, Any]:
        """Write the .nbt (and world generation, with 'worldgen') where the game reads it.

        Only when the user asked for it. Tell them the notes.
        """
        with _tool_errors():
            result = service.export(
                name, policy.check(Path(folder)), namespace, overwrite=overwrite
            )
            data: dict[str, Any] = result.model_dump(mode="json")
            return data

    return server


def main(argv: Sequence[str] | None = None) -> None:
    """Run the ``structures-mcp`` server over stdio (console-script entry point).

    Args:
        argv: Command-line arguments; defaults to ``sys.argv[1:]``.
    """
    parser = argparse.ArgumentParser(
        prog="structures-mcp",
        description=(
            "structures MCP server (stdio), for Claude Desktop or Claude Code. Environment: "
            "STRUCTURES_WORKDIR (output folder, default ~/structures-out), "
            "STRUCTURES_MINECRAFT_DIR (the game, default ~/.minecraft) and "
            "STRUCTURES_ALLOWED_DIRS (readable folders, default home), separated by ':' or ';' "
            "on Windows."
        ),
    )
    parser.parse_args(argv)
    build_server().run()
