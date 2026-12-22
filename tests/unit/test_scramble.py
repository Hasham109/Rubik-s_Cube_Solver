"""Unit tests for deterministic seeded scramble generation."""

from __future__ import annotations

import pytest

from pocket_cube.moves import apply_moves
from pocket_cube.scramble import Scramble, generate_scramble
from pocket_cube.state import is_solved, solved_state, validate_state


def test_zero_length_scramble_returns_solved_state() -> None:
    scramble = generate_scramble(0, seed=42)
    assert isinstance(scramble, Scramble)
    assert scramble.moves == ()
    assert scramble.state == solved_state()
    assert is_solved(scramble.state) is True
    assert scramble.seed == 42


def test_same_seed_and_length_produce_identical_scramble() -> None:
    first = generate_scramble(10, seed=42)
    second = generate_scramble(10, seed=42)
    assert first.moves == second.moves
    assert first.state == second.state


def test_different_seeds_produce_different_scrambles() -> None:
    first = generate_scramble(10, seed=42)
    second = generate_scramble(10, seed=43)
    assert first.moves != second.moves


def test_scramble_respects_length_and_avoids_consecutive_same_face() -> None:
    scramble = generate_scramble(20, seed=123)
    assert len(scramble.moves) == 20
    for prev_move, curr_move in zip(scramble.moves, scramble.moves[1:]):
        assert prev_move.face != curr_move.face


def test_scramble_replay_matches_returned_state() -> None:
    scramble = generate_scramble(12, seed=99)
    validate_state(scramble.state)
    replayed = apply_moves(solved_state(), scramble.moves)
    assert replayed == scramble.state


def test_generate_scramble_rejects_invalid_length() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        generate_scramble(-1, seed=42)
    with pytest.raises(TypeError, match="must be an int"):
        generate_scramble(True, seed=42)  # type: ignore[arg-type]
