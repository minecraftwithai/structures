"""NBT, the format of the game's data files: write, read, and the text form of commands."""

import gzip
import re
import struct
from collections.abc import Mapping
from typing import Any

from structures.errors import SpecError


class Byte(int):
    """An 8-bit number (also yes and no)."""


class Short(int):
    """A 16-bit number."""


class Long(int):
    """A 64-bit number."""


class Float(float):
    """A 32-bit number with decimals."""


class IntArray(tuple[int, ...]):
    """Numbers packed together, such as a UUID."""

    __slots__ = ()


_NUMBERS = {1: (">b", Byte), 2: (">h", Short), 3: (">i", int), 4: (">q", Long),
            5: (">f", Float), 6: (">d", float)}  # fmt: skip
_STRING, _LIST, _COMPOUND, _INT_ARRAY = 8, 9, 10, 11


def _tag(value: Any) -> int:
    match value:
        case bool() | Byte():
            return 1
        case Short():
            return 2
        case Long():
            return 4
        case int():
            return 3
        case Float():
            return 5
        case float():
            return 6
        case str():
            return _STRING
        case IntArray():
            return _INT_ARRAY
        case list() | tuple():
            return _LIST
        case Mapping():
            return _COMPOUND
    msg = f"{type(value).__name__} has no NBT form"
    raise TypeError(msg)


def _text(value: str) -> bytes:
    raw = value.encode("utf-8")
    return struct.pack(">H", len(raw)) + raw


def _payload(value: Any, tag: int) -> bytes:
    if tag in _NUMBERS:
        return struct.pack(_NUMBERS[tag][0], value)
    if tag == _STRING:
        return _text(value)
    if tag == _INT_ARRAY:
        return struct.pack(f">i{len(value)}i", len(value), *value)
    if tag == _LIST:
        kinds = {_tag(item) for item in value}
        if len(kinds) > 1:
            msg = "a list of NBT needs items of one type"
            raise SpecError(msg)
        kind = kinds.pop() if kinds else 0
        head = struct.pack(">bi", kind, len(value))
        return head + b"".join(_payload(item, kind) for item in value)
    parts = []
    for key, item in value.items():
        kind = _tag(item)
        parts += [struct.pack(">b", kind), _text(key), _payload(item, kind)]
    return b"".join(parts) + b"\0"


def dump(data: Mapping[str, Any]) -> bytes:
    """A compressed NBT file; the same data gives the same bytes."""
    return gzip.compress(struct.pack(">b", _COMPOUND) + _text("") + _payload(data, _COMPOUND),
                         mtime=0)  # fmt: skip


class _Reader:
    def __init__(self, raw: bytes) -> None:
        self.raw, self.place = raw, 0

    def take(self, layout: str) -> tuple[Any, ...]:
        found = struct.unpack_from(layout, self.raw, self.place)
        self.place += struct.calcsize(layout)
        return found

    def text(self) -> str:
        (length,) = self.take(">H")
        start, self.place = self.place, self.place + length
        return self.raw[start : self.place].decode("utf-8")

    def value(self, tag: int) -> Any:
        if tag in _NUMBERS:
            layout, kind = _NUMBERS[tag]
            return kind(self.take(layout)[0])
        if tag == _STRING:
            return self.text()
        if tag == _LIST:
            inner, length = self.take(">bi")
            return [self.value(inner) for _ in range(length)]
        if tag in {7, _INT_ARRAY, 12}:
            (length,) = self.take(">i")
            letter = {7: "b", _INT_ARRAY: "i", 12: "q"}[tag]
            return IntArray(self.take(f">{length}{letter}"))
        found: dict[str, Any] = {}
        while (inner := self.take(">b")[0]) != 0:
            name = self.text()
            found[name] = self.value(inner)
        return found


def load(content: bytes) -> dict[str, Any]:
    """Read a compressed NBT file."""
    reader = _Reader(gzip.decompress(content))
    reader.take(">b")
    reader.text()
    found: dict[str, Any] = reader.value(_COMPOUND)
    return found


_TOKEN = re.compile(
    r"""\s*(?:(?P<sign>[{}\[\]:,;])|"(?P<double>(?:\\.|[^"\\])*)"|'(?P<single>(?:\\.|[^'\\])*)'"""
    r"""|(?P<word>[A-Za-z0-9_.+-]+))\s*"""
)
_NUMBER = re.compile(r"([+-]?\d+)([bBsSlL]?)")
_DECIMAL = re.compile(r"([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)([fFdD]?)")
_WHOLE: dict[str, type[int]] = {"b": Byte, "s": Short, "l": Long, "": int}


def parse_text(text: str) -> dict[str, Any]:
    """Read data written as in the game's commands: ``{Lock:"key",Glowing:1b}``.

    Raises:
        SpecError: It is not written like that.
    """
    tokens: list[tuple[str, str]] = []
    place = 0
    while place < len(text):
        match = _TOKEN.match(text, place)
        if match is None:
            break
        kind = match.lastgroup or ""
        tokens.append((kind, match[kind]))
        place = match.end()
    parser = _TextParser(tokens)
    try:
        if place < len(text):
            raise ValueError
        found = parser.value()
        if not isinstance(found, dict) or parser.tokens:
            raise ValueError
    except (ValueError, IndexError) as exc:
        msg = f"{text!r} is not game data: write it as in a command, e.g. '{{NoAI:1b,Health:20f}}'"
        raise SpecError(msg) from exc
    return found


class _TextParser:
    def __init__(self, tokens: list[tuple[str, str]]) -> None:
        self.tokens = tokens

    def expect(self, sign: str) -> None:
        if self.tokens.pop(0) != ("sign", sign):
            raise ValueError

    def items(self, end: str) -> bool:
        """Whether another item follows; eats commas and the end."""
        if self.tokens[0] == ("sign", end):
            self.tokens.pop(0)
            return False
        return True

    def value(self) -> Any:
        kind, token = self.tokens.pop(0)
        if kind in {"double", "single"}:
            return re.sub(r"\\(.)", r"\1", token)
        if kind == "word":
            return _word(token)
        if token == "{":
            found: dict[str, Any] = {}
            while self.items("}"):
                if found:
                    self.expect(",")
                key_kind, key = self.tokens.pop(0)
                if key_kind == "sign":
                    raise ValueError
                self.expect(":")
                found[key] = self.value()
            return found
        if token != "[":
            raise ValueError
        packed = self.tokens[:2] == [("word", "I"), ("sign", ";")]
        if packed:
            del self.tokens[:2]
        listed: list[Any] = []
        while self.items("]"):
            if listed:
                self.expect(",")
            listed.append(self.value())
        return IntArray(listed) if packed else listed


def _word(word: str) -> Any:
    if word in {"true", "false"}:
        return Byte(word == "true")
    if match := _NUMBER.fullmatch(word):
        return _WHOLE[match[2].lower()](int(match[1]))
    if match := _DECIMAL.fullmatch(word):
        return Float(match[1]) if match[2] in {"f", "F"} else float(match[1])
    return word
