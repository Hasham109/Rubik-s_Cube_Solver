"""Unit tests for cube state representation and validation."""

from __future__ import annotations

from collections import Counter

import pytest

from pocket_cube.constants import COLOURS, STICKER_COUNT, STICKERS_PER_FACE
from pocket_cube.state import is_solved, solved_state, validate_state


def test_solved_state_is_immutable_24_tuple() -> None:
    state = solved_state()
    assert isinstance(state, tuple)
    assert len(state) == STICKER_COUNT == 24
    assert hash(state) is not None


def test_solved_state_has_four_of_each_colour() -> None:
    state = solved_state()
    counts = Counter(state)
    for colour in COLOURS:
        assert counts[colour] == STICKERS_PER_FACE == 4


def test_is_solved_true_for_solved_state_and_false_for_modified() -> None:
    state = solved_state()
    assert is_solved(state) is True

    # Swap two stickers of different colours to verify inequality check.
    modified = list(state)
    first_u = modified.index("U")
    first_d = modified.index("D")
    modified[first_u], modified[first_d] = modified[first_d], modified[first_u]
    assert is_solved(tuple(modified)) is False


def test_validate_state_accepts_solved_state() -> None:
    validate_state(solved_state())


def test_validate_state_rejects_non_tuple() -> None:
    with pytest.raises(TypeError, match="immutable tuple"):
        validate_state(list(solved_state()))  # type: ignore[arg-type]


def test_validate_state_rejects_wrong_length() -> None:
    with pytest.raises(ValueError, match="exactly 24 stickers"):
        validate_state(solved_state()[:-1])


def test_validate_state_rejects_invalid_colour() -> None:
    bad = list(solved_state())
    bad[0] = "X"
    with pytest.raises(ValueError, match="invalid colour"):
        validate_state(tuple(bad))


def test_validate_state_rejects_wrong_colour_counts() -> None:
    bad = list(solved_state())
    first_d = bad.index("D")
    bad[first_d] = "U"
    with pytest.raises(ValueError, match="exactly 4 times"):
        validate_state(tuple(bad))
