"""Unit tests for the geometry-derived move engine and invariants."""

from __future__ import annotations

import pytest

from pocket_cube.constants import FACE_ORDER, STICKER_COUNT
from pocket_cube.geometry import (
    STICKER_INDEX,
    generate_face_permutation,
    invert_permutation,
)
from pocket_cube.moves import (
    MOVE_ORDER,
    MOVE_PERMUTATIONS,
    Move,
    apply_move,
    apply_moves,
    inverse_move,
    invert_sequence,
)
from pocket_cube.state import is_solved, solved_state, validate_state


def test_move_order_has_twelve_primitive_moves() -> None:
    assert len(MOVE_ORDER) == 12
    assert len(set(MOVE_ORDER)) == 12
    for face in FACE_ORDER:
        assert Move(face, True) in MOVE_ORDER
        assert Move(face, False) in MOVE_ORDER


def test_all_move_permutations_are_bijections() -> None:
    assert len(MOVE_PERMUTATIONS) == 12
    for move, perm in MOVE_PERMUTATIONS.items():
        assert len(perm) == STICKER_COUNT, f"Wrong length for {move}"
        assert set(perm) == set(range(STICKER_COUNT)), f"Not a bijection for {move}"


def test_ccw_geometry_matches_inverse_of_cw() -> None:
    for face in FACE_ORDER:
        cw_perm = generate_face_permutation(face, clockwise=True)
        ccw_perm = generate_face_permutation(face, clockwise=False)
        assert ccw_perm == invert_permutation(cw_perm)


def test_four_quarter_turns_return_to_original_state() -> None:
    base = apply_moves(solved_state(), (Move("R", True), Move("U", False)))
    for move in MOVE_ORDER:
        state = base
        for _ in range(4):
            state = apply_move(state, move)
        assert state == base, f"Four {move} turns did not return to original state"


def test_single_quarter_turn_changes_state() -> None:
    start = solved_state()
    for move in MOVE_ORDER:
        next_state = apply_move(start, move)
        assert next_state != start
        assert is_solved(next_state) is False


def test_move_and_inverse_cancel_out() -> None:
    start = solved_state()
    for face in FACE_ORDER:
        cw = Move(face, True)
        ccw = Move(face, False)
        assert apply_moves(start, (cw, ccw)) == start
        assert apply_moves(start, (ccw, cw)) == start


def test_moves_preserve_colour_counts_and_do_not_mutate_input() -> None:
    start = solved_state()
    snapshot = tuple(start)
    current = start
    for move in MOVE_ORDER:
        next_state = apply_move(current, move)
        validate_state(next_state)
        assert current == snapshot or current is not start
        current = next_state
    assert start == snapshot


def test_r_clockwise_permutation_direction() -> None:
    """Verify concrete sticker movement for R clockwise (F -> U -> B -> D -> F)."""
    state = apply_move(solved_state(), Move("R", True))
    # Looking at R (+x) from outside: UFR's F sticker moves to UBR's U slot.
    ubr_u_index = STICKER_INDEX[((1, 1, -1), (0, 1, 0))]
    assert state[ubr_u_index] == "F"
    # UFR's U sticker moves to UBR's B slot.
    ubr_b_index = STICKER_INDEX[((1, 1, -1), (0, 0, -1))]
    assert state[ubr_b_index] == "U"
    # L-face stickers must remain unchanged.
    for z in (-1, 1):
        for y in (-1, 1):
            l_idx = STICKER_INDEX[((-1, y, z), (-1, 0, 0))]
            assert state[l_idx] == "L"


def test_invert_sequence_undoes_arbitrary_sequence() -> None:
    sequence = (
        Move("R", True),
        Move("U", False),
        Move("F", True),
        Move("L", False),
        Move("D", True),
        Move("B", False),
    )
    scrambled = apply_moves(solved_state(), sequence)
    assert not is_solved(scrambled)

    undo = invert_sequence(sequence)
    assert len(undo) == len(sequence)
    assert undo[0] == inverse_move(sequence[-1])
    restored = apply_moves(scrambled, undo)
    assert restored == solved_state()


def test_invalid_move_raises() -> None:
    with pytest.raises(ValueError, match="Invalid move face"):
        Move("X", True)
    with pytest.raises(TypeError, match="must be a bool"):
        Move("U", "yes")  # type: ignore[arg-type]
