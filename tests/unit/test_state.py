"""Unit tests for cube state representation and validation."""

from __future__ import annotations

from collections import Counter

import pytest

from pocket_cube.constants import COLOURS, STICKER_COUNT, STICKERS_PER_FACE
from pocket_cube.geometry import CORNER_CYCLIC_INDICES
from pocket_cube.moves import apply_moves
from pocket_cube.scramble import generate_scramble
from pocket_cube.state import (
    is_solved,
    is_solved_any_orientation,
    solved_orientations,
    solved_state,
    validate_reachable_state,
    validate_state,
)
from pocket_cube.validation import analyze_state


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


def test_solved_orientations_has_24_distinct_reachable_states() -> None:
    orientations = solved_orientations()
    assert len(orientations) == 24
    assert len(set(orientations)) == 24
    for orient in orientations:
        validate_reachable_state(orient)
        assert is_solved_any_orientation(orient) is True


def test_validate_reachable_state_accepts_legal_scrambles() -> None:
    for seed in (1, 7, 42, 99):
        scramble = generate_scramble(20, seed=seed)
        validate_reachable_state(scramble.state)
        analysis = analyze_state(scramble.state)
        assert analysis.is_physically_solvable is True
        assert analysis.twist_sum_mod_3 == 0


def test_validate_reachable_state_rejects_twisted_corner_and_swapped_stickers() -> None:
    # Twist one corner by cycling its 3 stickers -> breaks twist_sum % 3 == 0
    twisted = list(solved_state())
    _, (i0, i1, i2) = CORNER_CYCLIC_INDICES[0]
    twisted[i0], twisted[i1], twisted[i2] = twisted[i1], twisted[i2], twisted[i0]
    validate_state(tuple(twisted))  # Structural check alone still passes!
    with pytest.raises(ValueError, match="corner twist sum"):
        validate_reachable_state(tuple(twisted))

    analysis = analyze_state(tuple(twisted))
    assert analysis.is_structurally_valid is True
    assert analysis.is_physically_solvable is False
    assert analysis.twist_sum_mod_3 != 0

    # Swap two stickers on one corner (chirality / mirror flip)
    mirrored = list(solved_state())
    mirrored[i1], mirrored[i2] = mirrored[i2], mirrored[i1]
    with pytest.raises(ValueError, match="impossible colour arrangement"):
        validate_reachable_state(tuple(mirrored))

    # Impossible U+D colour on same corner
    ud_collision = list(solved_state())
    _, (j0, j1, j2) = CORNER_CYCLIC_INDICES[7]
    ud_collision[i0], ud_collision[j1] = ud_collision[j1], ud_collision[i0]
    with pytest.raises(ValueError, match="invalid U/D sticker count"):
        validate_reachable_state(tuple(ud_collision))
