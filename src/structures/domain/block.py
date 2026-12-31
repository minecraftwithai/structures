"""One block with its state, as the game writes it: ``minecraft:oak_stairs[facing=east]``."""

import re
from dataclasses import dataclass, field
from typing import Self

from structures.errors import SpecError

DEFAULT_NAMESPACE = "minecraft"
_NAME = re.compile(r"[a-z0-9_.-]+:[a-z0-9_./-]+")
_PROP = re.compile(r"([a-z0-9_]+)=([a-z0-9_]+)")


@dataclass(frozen=True, slots=True)
class BlockState:
    """A block name and the properties that were set (the others keep the game's default)."""

    name: str
    props: tuple[tuple[str, str], ...] = field(default=())

    @classmethod
    def parse(cls, text: str) -> Self:
        """Read ``name`` or ``name[key=value,...]``; without ``:`` it is a Minecraft block.

        Raises:
            SpecError: It is not written like that.
        """
        head, bracket, rest = text.strip().partition("[")
        name = head if ":" in head else f"{DEFAULT_NAMESPACE}:{head}"
        props: dict[str, str] = {}
        valid = _NAME.fullmatch(name) is not None and (not bracket or rest.endswith("]"))
        for item in rest.removesuffix("]").split(",") if rest.removesuffix("]") else []:
            match = _PROP.fullmatch(item.strip())
            valid = valid and match is not None
            if match:
                props[match[1]] = match[2]
        if not valid:
            msg = (
                f"{text!r} is not a block: write it like 'stone_bricks', 'mymod:block' or "
                "'oak_stairs[facing=east,half=top]'"
            )
            raise SpecError(msg)
        return cls(name, tuple(sorted(props.items())))

    @property
    def path(self) -> str:
        """The name without the namespace."""
        return self.name.partition(":")[2]

    def get(self, key: str) -> str | None:
        """The value of a property, or ``None`` when it was not set."""
        return dict(self.props).get(key)

    def with_props(self, **changes: str) -> BlockState:
        """The same block with some properties changed."""
        return BlockState(self.name, tuple(sorted({**dict(self.props), **changes}.items())))

    def with_defaults(self, **values: str) -> BlockState:
        """The same block with the properties that were not set yet."""
        return BlockState(self.name, tuple(sorted({**values, **dict(self.props)}.items())))

    def __str__(self) -> str:
        """The way the game writes it."""
        inner = ",".join(f"{key}={value}" for key, value in self.props)
        return f"{self.name}[{inner}]" if inner else self.name


AIR = BlockState("minecraft:air")
