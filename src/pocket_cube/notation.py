"""Move notation parsing and formatting under Quarter-Turn Metric (QTM)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from pocket_cube.constants import FACE_ORDER
from pocket_cube.moves import Move

_FACE_NAMES: dict[str, str] = {
    "U": "Top (U)",
    "D": "Bottom (D)",
    "L": "Left (L)",
    "R": "Right (R)",
    "F": "Front (F)",
    "B": "Back (B)",
}

_DIRECTION_HINTS: dict[tuple[str, bool], str] = {
    ("U", True): "top layer to the left (clockwise looking from above)",
    ("U", False): "top layer to the right (counter-clockwise looking from above)",
    ("D", True): "bottom layer to the right (clockwise looking from below)",
    ("D", False): "bottom layer to the left (counter-clockwise looking from below)",
    ("R", True): "right side up/away from you (clockwise looking at Right)",
    ("R", False): "right side down/toward you (counter-clockwise looking at Right)",
    ("L", True): "left side down/toward you (clockwise looking at Left)",
    ("L", False): "left side up/away from you (counter-clockwise looking at Left)",
    ("F", True): "front face clockwise (to the right at the top)",
    ("F", False): "front face counter-clockwise (to the left at the top)",
    ("B", True): "back face clockwise looking from behind (left at the top from front)",
    ("B", False): "back face counter-clockwise looking from behind (right at the top from front)",
}


def parse_token(token: str) -> tuple[Move, ...]:
    """Parse a single move token into one or two primitive QTM moves.

    Supported formats:
        - ``F``  -> clockwise quarter-turn
        - ``F'`` -> counter-clockwise quarter-turn
        - ``F2`` -> half-turn expanded into two clockwise quarter-turns under QTM
    """
    if not token:
        raise ValueError("Empty move token.")

    face = token[0]
    suffix = token[1:]

    if face not in FACE_ORDER:
        raise ValueError(
            f"Invalid move token {token!r}: unknown face {face!r}. "
            f"Expected one of {FACE_ORDER}."
        )

    if suffix == "":
        return (Move(face, True),)
    if suffix == "'":
        return (Move(face, False),)
    if suffix == "2":
        # Under QTM, a 180-degree turn is two primitive quarter-turns.
        return (Move(face, True), Move(face, True))

    raise ValueError(
        f"Invalid move token {token!r}: unsupported suffix {suffix!r}. "
        "Expected '', \"'\", or '2'."
    )


def parse_scramble(text: str) -> tuple[Move, ...]:
    """Parse a whitespace-separated scramble string into primitive QTM moves."""
    if not isinstance(text, str):
        raise TypeError(f"Scramble text must be a str, got {type(text).__name__}.")

    tokens = text.split()
    moves: list[Move] = []
    for token in tokens:
        moves.extend(parse_token(token))
    return tuple(moves)


def format_move(move: Move) -> str:
    """Format a primitive Move in standard cube notation (e.g. R or R')."""
    return str(move)


def format_moves(moves: Iterable[Move]) -> str:
    """Format a sequence of primitive moves as a space-separated string."""
    return " ".join(format_move(move) for move in moves)


def describe_solution_steps(moves: Iterable[Move]) -> list[dict[str, Any]]:
    """Group primitive QTM moves into beginner-friendly step instructions.

    Consecutive identical quarter-turns (e.g. ``U U``) are grouped as ``U2`` (180°)
    for easier physical execution while retaining the underlying ``qtm_moves``.
    """
    move_list = list(moves)
    steps: list[dict[str, Any]] = []
    idx = 0
    while idx < len(move_list):
        current = move_list[idx]
        if idx + 1 < len(move_list) and move_list[idx + 1] == current:
            notation = f"{current.face}2"
            direction = "Half-Turn 180°"
            instruction = (
                f"Turn the {_FACE_NAMES[current.face]} face 180° (two quarter turns)."
            )
            qtm = [format_move(current), format_move(current)]
            idx += 2
        else:
            notation = format_move(current)
            direction = "Clockwise 90°" if current.clockwise else "Counter-Clockwise 90°"
            hint = _DIRECTION_HINTS[(current.face, current.clockwise)]
            instruction = f"Turn the {hint}."
            qtm = [notation]
            idx += 1

        steps.append(
            {
                "step_number": len(steps) + 1,
                "notation": notation,
                "face": current.face,
                "face_name": _FACE_NAMES[current.face],
                "direction": direction,
                "instruction": instruction,
                "qtm_moves": qtm,
            }
        )
    return steps
