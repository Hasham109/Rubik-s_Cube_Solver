"""Unit tests for LIFO CubeHistory undo and redo stacks."""

from __future__ import annotations

import pytest

from pocket_cube.history import CubeHistory, HistoryEntry
from pocket_cube.moves import Move, apply_move, apply_moves
from pocket_cube.state import is_solved, solved_state


def test_history_apply_undo_redo_sequence() -> None:
    history = CubeHistory()
    assert is_solved(history.current_state)
    assert history.can_undo is False
    assert history.can_redo is False

    m1 = Move("R", True)
    m2 = Move("U", False)
    s1 = history.apply(m1)
    s2 = history.apply(m2)

    assert history.undo_count == 2
    assert history.redo_count == 0
    assert history.move_history == (m1, m2)
    assert history.current_state == apply_moves(solved_state(), (m1, m2))

    # Undo m2
    undone_2 = history.undo()
    assert isinstance(undone_2, HistoryEntry)
    assert undone_2.move == m2
    assert history.current_state == s1
    assert history.undo_count == 1
    assert history.redo_count == 1

    # Undo m1 -> back to solved
    undone_1 = history.undo()
    assert undone_1.move == m1
    assert is_solved(history.current_state)
    assert history.can_undo is False
    assert history.redo_count == 2

    # Redo m1 and m2
    redone_1 = history.redo()
    assert redone_1.move == m1
    assert history.current_state == s1

    redone_2 = history.redo()
    assert redone_2.move == m2
    assert history.current_state == s2
    assert history.can_redo is False


def test_new_move_clears_redo_stack() -> None:
    history = CubeHistory()
    history.apply(Move("R", True))
    history.apply(Move("U", True))
    history.undo()
    assert history.can_redo is True

    m3 = Move("F", False)
    history.apply(m3)
    assert history.can_redo is False
    assert history.move_history == (Move("R", True), m3)


def test_record_edit_and_undo_redo_sticker_change() -> None:
    history = CubeHistory()
    edited = list(solved_state())
    edited[0] = "R"
    edited_tuple = tuple(edited)

    history.record_edit(edited_tuple, description="Paint sticker 0 -> R")
    assert history.undo_count == 1
    assert history.move_history == ()

    entry = history.undo()
    assert entry.move is None
    assert is_solved(history.current_state)

    history.redo()
    assert history.current_state == edited_tuple

    # No-op edit should not push an entry
    history.record_edit(edited_tuple)
    assert history.undo_count == 1


def test_undo_redo_empty_raises_and_reset_clears() -> None:
    history = CubeHistory()
    with pytest.raises(IndexError, match="Nothing to undo"):
        history.undo()
    with pytest.raises(IndexError, match="Nothing to redo"):
        history.redo()

    custom = apply_move(solved_state(), Move("L", True))
    history.apply(Move("U", True))
    history.reset(custom)
    assert history.current_state == custom
    assert history.undo_count == 0
    assert history.redo_count == 0
