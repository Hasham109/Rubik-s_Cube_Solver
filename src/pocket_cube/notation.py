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
    ("U", True): "Turn Top layer to the left (90° CW from above)",
    ("U", False): "Turn Top layer to the right (90° CCW from above)",
    ("D", True): "Turn Bottom layer to the right (90° CW from below)",
    ("D", False): "Turn Bottom layer to the left (90° CCW from below)",
    ("R", True): "Turn Right face away/up (90° CW looking at Right)",
    ("R", False): "Turn Right face toward/down (90° CCW looking at Right)",
    ("L", True): "Turn Left face toward/down (90° CW looking at Left)",
    ("L", False): "Turn Left face away/up (90° CCW looking at Left)",
    ("F", True): "Turn Front face clockwise (90° CW)",
    ("F", False): "Turn Front face counter-clockwise (90° CCW)",
    ("B", True): "Turn Back face clockwise from behind (90° CW)",
    ("B", False): "Turn Back face counter-clockwise from behind (90° CCW)",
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


def describe_move(move: Move) -> dict[str, str]:
    """Return human-readable label and turn guidance for a single primitive move."""
    notation = format_move(move)
    direction = "Clockwise 90°" if move.clockwise else "Counter-Clockwise 90°"
    return {
        "notation": notation,
        "face": move.face,
        "face_name": _FACE_NAMES[move.face],
        "direction": direction,
        "instruction": _DIRECTION_HINTS[(move.face, move.clockwise)],
    }


def describe_solution_steps(moves: Iterable[Move]) -> list[dict[str, Any]]:
    """Return step-by-step beginner guidance for a primitive QTM move sequence."""
    steps: list[dict[str, Any]] = []
    for step_number, move in enumerate(moves, start=1):
        info = describe_move(move)
        steps.append(
            {
                "step_number": step_number,
                **info,
            }
        )
    return steps
