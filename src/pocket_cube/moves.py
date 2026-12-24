"""Move model, geometry-derived permutations, and state transitions."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from operator import itemgetter

from pocket_cube.constants import FACE_ORDER, STICKER_COUNT
from pocket_cube.geometry import generate_face_permutation, invert_permutation
from pocket_cube.state import CubeState


@dataclass(frozen=True)
class Move:
    """Represents a single primitive quarter-turn move under QTM."""

    face: str
    clockwise: bool = True

    def __post_init__(self) -> None:
        if self.face not in FACE_ORDER:
            raise ValueError(
                f"Invalid move face {self.face!r}; expected one of {FACE_ORDER}."
            )
        if not isinstance(self.clockwise, bool):
            raise TypeError(
                f"Move.clockwise must be a bool, got {type(self.clockwise).__name__}."
            )

    def __str__(self) -> str:
        return self.face if self.clockwise else f"{self.face}'"


# Deterministic order of the 12 primitive quarter-turn moves.
MOVE_ORDER: tuple[Move, ...] = (
    Move("U", True),
    Move("U", False),
    Move("D", True),
    Move("D", False),
    Move("L", True),
    Move("L", False),
    Move("R", True),
    Move("R", False),
    Move("F", True),
    Move("F", False),
    Move("B", True),
    Move("B", False),
)


def _build_move_permutations() -> dict[Move, tuple[int, ...]]:
    """Build all 12 primitive move permutations from 3D geometry."""
    permutations: dict[Move, tuple[int, ...]] = {}
    for face in FACE_ORDER:
        cw_perm = generate_face_permutation(face, clockwise=True)
        ccw_perm = invert_permutation(cw_perm)
        permutations[Move(face, True)] = cw_perm
        permutations[Move(face, False)] = ccw_perm
    return permutations


MOVE_PERMUTATIONS: dict[Move, tuple[int, ...]] = _build_move_permutations()

# Precomputed dest->src itemgetter appliers run index gathering at C speed while
# remaining equivalent to: new_state[dest] = old_state[src].
_MOVE_APPLIERS: dict[Move, Callable[[CubeState], CubeState]] = {
    move: itemgetter(*invert_permutation(perm))
    for move, perm in MOVE_PERMUTATIONS.items()
}


def apply_permutation(
    state: CubeState,
    permutation: tuple[int, ...],
) -> CubeState:
    """Apply a source->destination index permutation without mutating state.

    Follows the convention: new_state[destination_index] = old_state[source_index].
    """
    result = [""] * STICKER_COUNT
    for source_index, destination_index in enumerate(permutation):
        result[destination_index] = state[source_index]
    return tuple(result)


def apply_move(state: CubeState, move: Move) -> CubeState:
    """Apply a single primitive move to a cube state and return a new state."""
    applier = _MOVE_APPLIERS.get(move)
    if applier is None:
        raise ValueError(f"Unsupported move: {move!r}.")
    return applier(state)


def apply_moves(state: CubeState, moves: Iterable[Move]) -> CubeState:
    """Apply a sequence of moves in order and return the resulting cube state."""
    current = state
    for move in moves:
        current = apply_move(current, move)
    return current


def inverse_move(move: Move) -> Move:
    """Return the inverse of a primitive move."""
    return Move(move.face, not move.clockwise)


def invert_sequence(moves: Iterable[Move]) -> tuple[Move, ...]:
    """Return the inverse of a move sequence: (A, B, C)^-1 = (C^-1, B^-1, A^-1)."""
    return tuple(inverse_move(move) for move in reversed(tuple(moves)))
