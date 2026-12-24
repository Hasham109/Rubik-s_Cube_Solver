"""Validation helpers and physical reachability diagnostics for Pocket Cube states."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from pocket_cube.constants import COLOURS, STICKER_COUNT, STICKERS_PER_FACE, Vector3
from pocket_cube.geometry import CORNER_CYCLIC_INDICES, STICKER_SLOTS, slot_colour

_CANONICAL_SOLVED = tuple(slot_colour(slot) for slot in STICKER_SLOTS)

# Map each solved corner's canonical cyclic colour triple (U/D colour first) -> corner ID.
_SOLVED_CORNERS: dict[tuple[str, str, str], int] = {
    (_CANONICAL_SOLVED[i0], _CANONICAL_SOLVED[i1], _CANONICAL_SOLVED[i2]): corner_id
    for corner_id, (_, (i0, i1, i2)) in enumerate(CORNER_CYCLIC_INDICES)
}


@dataclass(frozen=True)
class StateAnalysis:
    """Diagnostic summary of a cube state's validity and solve progress."""

    is_structurally_valid: bool
    is_physically_solvable: bool
    solved_stickers: int
    total_stickers: int
    correct_corners: int
    twist_sum_mod_3: int | None
    progress_percent: float
    error_message: str = ""


def _corner_label(pos: Vector3) -> str:
    x_lbl = "R" if pos[0] == 1 else "L"
    y_lbl = "U" if pos[1] == 1 else "D"
    z_lbl = "F" if pos[2] == 1 else "B"
    return f"{y_lbl}{z_lbl}{x_lbl}"


def validate_state(state: tuple[str, ...]) -> None:
    """Validate structural consistency and colour counts of a cube state.

    Note:
        Checking that a state is a 24-element tuple with four stickers of each
        colour is a necessary structural check, not a proof that an arbitrary
        hand-entered sticker arrangement is physically reachable on a 2x2x2 cube.
        Use ``validate_reachable_state`` for full physical solvability checks.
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


def validate_reachable_state(state: tuple[str, ...]) -> None:
    """Validate that a 24-sticker state is physically reachable on a 2x2x2 cube.

    Verifies structural validity, checks that all 8 corners represent the 8
    distinct physical corner pieces with valid cyclic colour order, and enforces
    the 2x2x2 corner-twist invariant (sum of twists == 0 mod 3).
    """
    validate_state(state)

    seen_corners: set[int] = set()
    twist_sum = 0

    for pos, (i0, i1, i2) in CORNER_CYCLIC_INDICES:
        colours = (state[i0], state[i1], state[i2])
        ud_indices = [idx for idx, c in enumerate(colours) if c in ("U", "D")]
        if len(ud_indices) != 1:
            raise ValueError(
                f"Corner {_corner_label(pos)} has invalid U/D sticker count ({colours}). "
                "Each corner must contain exactly one U or D colour."
            )

        twist = ud_indices[0]
        canonical = (
            colours[twist],
            colours[(twist + 1) % 3],
            colours[(twist + 2) % 3],
        )
        corner_id = _SOLVED_CORNERS.get(canonical)
        if corner_id is None:
            raise ValueError(
                f"Corner {_corner_label(pos)} has impossible colour arrangement {colours}. "
                "Check if two stickers on this corner were swapped or mis-painted."
            )
        if corner_id in seen_corners:
            raise ValueError(
                f"Duplicate corner piece detected at {_corner_label(pos)} ({canonical})."
            )
        seen_corners.add(corner_id)
        twist_sum += twist

    if twist_sum % 3 != 0:
        raise ValueError(
            f"Cube is unsolvable: corner twist sum is {twist_sum % 3} (mod 3), expected 0. "
            "One corner on your physical cube may be twisted, or a corner's colours were entered rotated."
        )


def analyze_state(
    state: tuple[str, ...],
    reference_targets: tuple[tuple[str, ...], ...] | None = None,
) -> StateAnalysis:
    """Return non-raising progress and physical solvability diagnostics for UI/CLI."""
    try:
        validate_state(state)
    except (TypeError, ValueError) as exc:
        matched = (
            sum(a == b for a, b in zip(state, _CANONICAL_SOLVED))
            if isinstance(state, tuple) and len(state) == STICKER_COUNT
            else 0
        )
        return StateAnalysis(
            is_structurally_valid=False,
            is_physically_solvable=False,
            solved_stickers=matched,
            total_stickers=STICKER_COUNT,
            correct_corners=0,
            twist_sum_mod_3=None,
            progress_percent=round(100.0 * matched / STICKER_COUNT, 1),
            error_message=str(exc),
        )

    targets = (_CANONICAL_SOLVED,) if reference_targets is None else reference_targets
    best_target = max(
        targets,
        key=lambda t: sum(a == b for a, b in zip(state, t)),
    )
    matched_stickers = sum(a == b for a, b in zip(state, best_target))
    correct_corners = sum(
        1
        for _, (i0, i1, i2) in CORNER_CYCLIC_INDICES
        if (state[i0], state[i1], state[i2])
        == (best_target[i0], best_target[i1], best_target[i2])
    )

    twist_sum = 0
    for _, (i0, i1, i2) in CORNER_CYCLIC_INDICES:
        colours = (state[i0], state[i1], state[i2])
        ud = [idx for idx, c in enumerate(colours) if c in ("U", "D")]
        if len(ud) == 1:
            twist_sum += ud[0]

    try:
        validate_reachable_state(state)
        return StateAnalysis(
            is_structurally_valid=True,
            is_physically_solvable=True,
            solved_stickers=matched_stickers,
            total_stickers=STICKER_COUNT,
            correct_corners=correct_corners,
            twist_sum_mod_3=twist_sum % 3,
            progress_percent=round(100.0 * matched_stickers / STICKER_COUNT, 1),
        )
    except ValueError as exc:
        return StateAnalysis(
            is_structurally_valid=True,
            is_physically_solvable=False,
            solved_stickers=matched_stickers,
            total_stickers=STICKER_COUNT,
            correct_corners=correct_corners,
            twist_sum_mod_3=twist_sum % 3,
            progress_percent=round(100.0 * matched_stickers / STICKER_COUNT, 1),
            error_message=str(exc),
        )
