"""Guards the layer dependency rule (PLAN §3.1, SPEC-000).

Every module under ``src/structures`` is parsed with :mod:`ast` and each import is checked
against the rules table below. Standard-library imports are always allowed. Imports inside
``if TYPE_CHECKING:`` blocks are checked too: the rule is about design, not runtime cost.

To change what a layer may import, update the SPEC first, then ``RULES``.
"""

from __future__ import annotations

import ast
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

PACKAGE = "structures"
SRC_ROOT = Path(__file__).resolve().parents[1] / "src"
ROOT_LAYER = ""  # the package's own ``__init__.py``


@dataclass(frozen=True)
class LayerRule:
    """What a layer may import.

    Attributes:
        internal: Project layers (first component after ``structures.``) it may import.
        external: Third-party top-level modules it may import; ``None`` means any.
    """

    internal: frozenset[str]
    external: frozenset[str] | None


def _rule(internal: set[str], external: set[str] | None) -> LayerRule:
    return LayerRule(frozenset(internal), None if external is None else frozenset(external))


RULES: dict[str, LayerRule] = {
    ROOT_LAYER: _rule(set(), set()),
    "errors": _rule({"errors"}, set()),
    "domain": _rule({"domain", "errors"}, {"pydantic", "numpy"}),
    "core": _rule({"core", "domain", "errors"}, {"numpy", "PIL"}),
    "infra": _rule({"infra", "domain", "errors"}, {"PIL", "numpy"}),
    "application": _rule({"application", "core", "domain", "infra", "errors"}, None),
    "adapters": _rule({"adapters", "application", "domain", "errors"}, None),
}

IO_NAMES = frozenset({"open", "print", "input"})
IO_METHODS = frozenset({"read_text", "read_bytes", "write_text", "write_bytes", "mkdir", "unlink"})


@dataclass(frozen=True)
class Violation:
    """A forbidden import found in a module."""

    path: Path
    line: int
    imported: str
    reason: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: imports {self.imported!r} ({self.reason})"


def _module_name(path: Path, src_root: Path) -> tuple[str, bool]:
    """Return the dotted module name of ``path`` and whether it is a package ``__init__``."""
    parts = list(path.relative_to(src_root).with_suffix("").parts)
    is_package = parts[-1] == "__init__"
    if is_package:
        parts.pop()
    return ".".join(parts), is_package


def _layer_of(module: str) -> str:
    parts = module.split(".")
    return parts[1] if len(parts) > 1 else ROOT_LAYER


def _imported_modules(tree: ast.Module, module: str, is_package: bool) -> list[tuple[int, str]]:
    """List ``(line, absolute module name)`` for every import, resolving relative ones."""
    package_parts = module.split(".") if is_package else module.split(".")[:-1]
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend((node.lineno, alias.name) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                found.append((node.lineno, node.module or ""))
                continue
            base = ".".join(package_parts[: len(package_parts) - node.level + 1])
            if node.module:
                found.append((node.lineno, f"{base}.{node.module}"))
            else:
                found.extend((node.lineno, f"{base}.{alias.name}") for alias in node.names)
    return found


def _check_import(layer: str, rule: LayerRule, imported: str) -> str | None:
    """Return the reason ``imported`` is forbidden for ``layer``, or ``None`` if allowed."""
    top = imported.split(".", maxsplit=1)[0]
    if top == PACKAGE:
        target = _layer_of(imported)
        if target not in rule.internal:
            shown = target or f"{PACKAGE} (package root)"
            return f"layer {layer!r} must not import layer {shown!r}"
        return None
    if top in sys.stdlib_module_names:
        return None
    if rule.external is not None and top not in rule.external:
        return f"layer {layer!r} must not import third-party module {top!r}"
    return None


def find_violations(src_root: Path) -> list[Violation]:
    """Scan ``src_root/structures`` and return every import that breaks ``RULES``."""
    violations: list[Violation] = []
    for path in sorted((src_root / PACKAGE).rglob("*.py")):
        module, is_package = _module_name(path, src_root)
        layer = _layer_of(module)
        rule = RULES.get(layer)
        if rule is None:
            violations.append(Violation(path, 1, module, f"unknown layer {layer!r}"))
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for line, imported in _imported_modules(tree, module, is_package):
            reason = _check_import(layer, rule, imported)
            if reason is not None:
                violations.append(Violation(path, line, imported, reason))
    return violations


def find_io(src_root: Path) -> list[Violation]:
    """Every call in ``core`` that reads or writes files or the terminal."""
    found: list[Violation] = []
    for path in sorted((src_root / PACKAGE / "core").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if (isinstance(func, ast.Name) and func.id in IO_NAMES) or (
                isinstance(func, ast.Attribute) and func.attr in IO_METHODS
            ):
                found.append(Violation(path, node.lineno, ast.unparse(func), "core does no I/O"))
    return found


# --------------------------------------------------------------------------- tests


def test_project_respects_layer_rules() -> None:
    assert (SRC_ROOT / PACKAGE / "__init__.py").is_file()
    violations = [*find_violations(SRC_ROOT), *find_io(SRC_ROOT)]
    assert violations == [], "\n".join(map(str, violations))


def _write(root: Path, relative: str, source: str) -> None:
    path = root / PACKAGE / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")


@pytest.mark.parametrize(
    ("relative", "source"),
    [
        ("core/bad.py", "from structures.application import service\n"),
        ("core.build/bad.py", "from ...adapters import mcp\n"),
        ("core/bad.py", "from structures.infra import files\n"),
        ("core/bad.py", "import mcp\n"),
        ("domain/bad.py", "from PIL import Image\n"),
        ("domain/bad.py", "import structures.core\n"),
        ("infra/bad.py", "from structures.core import geometry\n"),
        ("adapters/mcp/bad.py", "from structures.core.build import shapes\n"),
        ("adapters/mcp/bad.py", "from ...infra import files\n"),
        ("newlayer/mod.py", "import os\n"),
    ],
)
def test_forbidden_import_is_reported(tmp_path: Path, relative: str, source: str) -> None:
    _write(tmp_path, relative, source)
    violations = find_violations(tmp_path)
    assert len(violations) == 1, violations
    assert violations[0].path == tmp_path / PACKAGE / relative


@pytest.mark.parametrize(
    ("relative", "source"),
    [
        ("core/ok.py", "import numpy as np\nfrom structures.domain import base\n"),
        ("core.build/ok.py", "from . import shapes\nfrom ..render import frame\n"),
        ("application/ok.py", "from structures.infra import files\n"),
        (
            "adapters/mcp/ok.py",
            "from mcp.server import MCPServer\nfrom ...errors import SpecError\n",
        ),
    ],
)
def test_allowed_import_is_accepted(tmp_path: Path, relative: str, source: str) -> None:
    _write(tmp_path, relative, source)
    assert find_violations(tmp_path) == []


@pytest.mark.parametrize("source", ["print('x')\n", "def f(p):\n    return p.read_text()\n"])
def test_io_in_core_is_reported(tmp_path: Path, source: str) -> None:
    _write(tmp_path, "core/bad.py", source)
    assert len(find_io(tmp_path)) == 1
