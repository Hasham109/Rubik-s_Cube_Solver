"""Unit tests for scramble notation parsing and formatting."""

from __future__ import annotations

import pytest

from pocket_cube.constants import FACE_ORDER
from pocket_cube.moves import Move
from pocket_cube.notation import (
    describe_solution_steps,
    format_move,
    format_moves,
    parse_scramble,
    parse_token,
)


def test_parse_all_primitive_tokens() -> None:
    for face in FACE_ORDER:
        assert parse_token(face) == (Move(face, True),)
        assert parse_token(f"{face}'") == (Move(face, False),)


def test_parse_half_turn_expands_to_two_quarter_turns() -> None:
    for face in FACE_ORDER:
        assert parse_token(f"{face}2") == (Move(face, True), Move(face, True))


def test_parse_scramble_sequence_and_whitespace() -> None:
    moves = parse_scramble("  R   U' \t F2  L  D' B2 ")
    assert moves == (
        Move("R", True),
        Move("U", False),
        Move("F", True),
        Move("F", True),
        Move("L", True),
        Move("D", False),
        Move("B", True),
        Move("B", True),
    )


def test_parse_empty_scramble_returns_empty_tuple() -> None:
    assert parse_scramble("") == ()
    assert parse_scramble("   \t\n  ") == ()


@pytest.mark.parametrize(
    "bad_token",
    ["X", "r", "U3", "R''", "2U", "U'2", "FU"],
)
def test_parse_rejects_malformed_tokens(bad_token: str) -> None:
    with pytest.raises(ValueError, match=bad_token):
        parse_scramble(f"R {bad_token} U")


def test_format_move_and_format_moves() -> None:
    assert format_move(Move("R", True)) == "R"
    assert format_move(Move("R", False)) == "R'"
    parsed = parse_scramble("R U' F2 L'")
    assert format_moves(parsed) == "R U' F F L'"
    assert format_moves(()) == ""


def test_describe_solution_steps_groups_half_turns() -> None:
    moves = parse_scramble("R U2 F'")
    steps = describe_solution_steps(moves)
    assert len(steps) == 3
    assert steps[0]["notation"] == "R"
    assert steps[0]["direction"] == "Clockwise 90°"
    assert steps[1]["notation"] == "U2"
    assert steps[1]["direction"] == "Half-Turn 180°"
    assert steps[1]["qtm_moves"] == ["U", "U"]
    assert steps[2]["notation"] == "F'"
    assert steps[2]["direction"] == "Counter-Clockwise 90°"
