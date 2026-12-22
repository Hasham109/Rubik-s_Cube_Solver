"""Deterministic seeded scramble generator for the 2x2x2 Pocket Cube."""

from __future__ import annotations

import random
from dataclasses import dataclass

from pocket_cube.moves import MOVE_ORDER, Move, apply_moves
from pocket_cube.state import CubeState, solved_state


@dataclass(frozen=True)
class Scramble:
    """A generated scramble sequence paired with its resulting cube state."""

    moves: tuple[Move, ...]
    state: CubeState
    seed: int | None


def generate_scramble(length: int, seed: int | None = None) -> Scramble:
    """Generate a reproducible random-walk scramble of ``length`` primitive moves.

    Consecutive turns of the same face are avoided to reduce trivial cancellations.
    Note that ``length`` is the number of generated moves, not necessarily the
    shortest QTM distance from the resulting state back to solved.
    """
    if isinstance(length, bool) or not isinstance(length, int):
        raise TypeError(f"Scramble length must be an int, got {type(length).__name__}.")
    if length < 0:
        raise ValueError(f"Scramble length must be non-negative, got {length}.")

    if length == 0:
        return Scramble(moves=(), state=solved_state(), seed=seed)

    rng = random.Random(seed)
    chosen_moves: list[Move] = []
    last_face: str | None = None

    for _ in range(length):
        candidates = [move for move in MOVE_ORDER if move.face != last_face]
        move = rng.choice(candidates)
        chosen_moves.append(move)
        last_face = move.face

    moves_tuple = tuple(chosen_moves)
    resulting_state = apply_moves(solved_state(), moves_tuple)
    return Scramble(moves=moves_tuple, state=resulting_state, seed=seed)
