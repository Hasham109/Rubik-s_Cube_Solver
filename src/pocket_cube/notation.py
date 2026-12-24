"""Move notation parsing and formatting under Quarter-Turn Metric (QTM)."""

from __future__ import annotations

from collections.abc import Iterable

from pocket_cube.constants import FACE_ORDER
from pocket_cube.moves import Move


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
