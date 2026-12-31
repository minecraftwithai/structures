"""Registry of rules: a new rule only needs the decorator."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from structures.core.blocks.library import BlockLibrary
from structures.core.build.grid import Grid
from structures.core.space import Space
from structures.domain.report import Issue


@dataclass(frozen=True)
class Site:
    """What a rule can look at."""

    grid: Grid
    space: Space
    library: BlockLibrary
    empty_steps: tuple[str, ...] = ()


type Rule = Callable[[Site], Iterable[Issue]]

RULES: dict[str, Rule] = {}


def rule(code: str) -> Callable[[Rule], Rule]:
    """Register a rule under ``code``, the code of its issues."""

    def register(function: Rule) -> Rule:
        if code in RULES:
            msg = f"rule {code!r} is registered twice"
            raise ValueError(msg)
        RULES[code] = function
        return function

    return register
