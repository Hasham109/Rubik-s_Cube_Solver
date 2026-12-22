"""Validation helpers for Pocket Cube states."""

from __future__ import annotations

from collections import Counter

from pocket_cube.constants import COLOURS, STICKER_COUNT, STICKERS_PER_FACE


def validate_state(state: tuple[str, ...]) -> None:
    """Validate structural consistency and colour counts of a cube state.

    Note:
        Checking that a state is a 24-element tuple with four stickers of each
        colour is a necessary structural check, not a proof that an arbitrary
        hand-entered sticker arrangement is physically reachable on a 2x2x2 cube.
    """
    if not isinstance(state, tuple):
        raise TypeError(
            f"Cube state must be an immutable tuple, got {type(state).__name__}."
        )

    if len(state) != STICKER_COUNT:
        raise ValueError(
            f"Cube state must have exactly {STICKER_COUNT} stickers, got {len(state)}."
        )

    invalid_colours = sorted({colour for colour in state if colour not in COLOURS})
    if invalid_colours:
        raise ValueError(
            f"Cube state contains invalid colour label(s): {invalid_colours}. "
            f"Expected colours from {COLOURS}."
        )

    counts = Counter(state)
    bad_counts = {
        colour: counts.get(colour, 0)
        for colour in COLOURS
        if counts.get(colour, 0) != STICKERS_PER_FACE
    }
    if bad_counts:
        raise ValueError(
            f"Each colour must appear exactly {STICKERS_PER_FACE} times; "
            f"mismatched counts: {bad_counts}."
        )
