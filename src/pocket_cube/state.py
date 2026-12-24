"""Immutable 24-sticker cube state representation."""

from __future__ import annotations

from collections import deque

from pocket_cube.geometry import (
    STICKER_SLOTS,
    generate_whole_cube_rotation,
    slot_colour,
)
from pocket_cube.validation import validate_reachable_state, validate_state

CubeState = tuple[str, ...]

_SOLVED_STATE: CubeState = tuple(slot_colour(slot) for slot in STICKER_SLOTS)


def _apply_perm(state: CubeState, perm: tuple[int, ...]) -> CubeState:
    out = [""] * len(state)
    for src, dst in enumerate(perm):
        out[dst] = state[src]
    return tuple(out)


def _build_solved_orientations() -> tuple[CubeState, ...]:
    """Generate all 24 physically equivalent whole-cube solved orientations."""
    rotations = (
        generate_whole_cube_rotation((1, 0, 0)),
        generate_whole_cube_rotation((0, 1, 0)),
        generate_whole_cube_rotation((0, 0, 1)),
    )
    seen: dict[CubeState, None] = {_SOLVED_STATE: None}
    queue: deque[CubeState] = deque([_SOLVED_STATE])
    while queue:
        current = queue.popleft()
        for perm in rotations:
            nxt = _apply_perm(current, perm)
            if nxt not in seen:
                seen[nxt] = None
                queue.append(nxt)
    return tuple(seen.keys())


_SOLVED_ORIENTATIONS: tuple[CubeState, ...] = _build_solved_orientations()
_SOLVED_ORIENTATIONS_SET: frozenset[CubeState] = frozenset(_SOLVED_ORIENTATIONS)


def solved_state() -> CubeState:
    """Return the immutable canonical solved 24-sticker cube state."""
    return _SOLVED_STATE


def solved_orientations() -> tuple[CubeState, ...]:
    """Return all 24 rotated solved states (useful when cube orientation is unanchored)."""
    return _SOLVED_ORIENTATIONS


def is_solved(state: CubeState) -> bool:
    """Return True if the given cube state matches the canonical solved state."""
    return state == _SOLVED_STATE


def is_solved_any_orientation(state: CubeState) -> bool:
    """Return True if all 6 faces are solid in any valid whole-cube orientation."""
    return state in _SOLVED_ORIENTATIONS_SET


__all__ = [
    "CubeState",
    "is_solved",
    "is_solved_any_orientation",
    "solved_orientations",
    "solved_state",
    "validate_reachable_state",
    "validate_state",
]
