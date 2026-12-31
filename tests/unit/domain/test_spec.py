import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

from helpers.specs import spec
from structures.domain.block import BlockState
from structures.errors import SpecError

BOX = {"type": "box", "start": [0, 0, 0], "end": [1, 1, 1], "block": "w"}
WORD = st.from_regex(r"[a-z][a-z_]{0,8}", fullmatch=True)


@given(WORD, WORD, st.dictionaries(WORD, WORD, max_size=4))
def test_block_state_round_trip(space: str, path: str, props: dict[str, str]) -> None:
    state = BlockState(f"{space}:{path}", tuple(sorted(props.items())))
    assert BlockState.parse(str(state)) == state


def test_block_without_namespace_is_of_the_game() -> None:
    assert str(BlockState.parse("oak_stairs[half=top, facing=east]")) == (
        "minecraft:oak_stairs[facing=east,half=top]"
    )


@pytest.mark.parametrize("text", ["", "Oak Planks", "oak_stairs[facing]", "oak_stairs[facing=east"])
def test_bad_block_teaches_how_to_write_it(text: str) -> None:
    with pytest.raises(SpecError, match="write it like"):
        BlockState.parse(text)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"extra": 1}, "extra"),
        ({"size": (0, 5, 5)}, "1 to 128"),
        ({"palette": {"w": {}}}, "a mix needs blocks"),
        ({"palette": {"w": {"stone": 0}}}, "above 0"),
        ({"palette": {"air": "stone"}}, "built in"),
        ({"palette": {"w": "Stone!"}}, "not a block"),
        ({"ground": 9}, "'ground' must be a layer"),
    ],
)
def test_invalid_spec_says_why(change: dict[str, object], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        spec(BOX, **change)  # type: ignore[arg-type]


def test_drawing_with_uneven_rows_is_refused() -> None:
    with pytest.raises(ValidationError, match="different lengths"):
        spec({"type": "grid", "at": [0, 0, 0], "rows": ["ww", "w"]})


def test_step_ids_are_unique() -> None:
    with pytest.raises(ValidationError, match="used twice: a"):
        spec(BOX | {"id": "a"}, BOX | {"id": "a"})
