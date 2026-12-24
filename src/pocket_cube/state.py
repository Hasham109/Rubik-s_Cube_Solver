"""Immutable 24-sticker cube state representation."""

from __future__ import annotations

from pocket_cube.geometry import STICKER_SLOTS, slot_colour
from pocket_cube.validation import validate_state

CubeState = tuple[str, ...]

_SOLVED_STATE: CubeState = tuple(slot_colour(slot) for slot in STICKER_SLOTS)


def solved_state() -> CubeState:
    """Return the immutable solved 24-sticker cube state."""
    return _SOLVED_STATE


def is_solved(state: CubeState) -> bool:
    """Return True if the given cube state matches the solved state."""
    return state == _SOLVED_STATE


__all__ = ["CubeState", "is_solved", "solved_state", "validate_state"]
