"""Unit tests for 2x2x2 cube geometry and deterministic sticker indexing."""

from __future__ import annotations

from collections import Counter

import pytest

from pocket_cube.constants import (
    CORNER_POSITIONS,
    FACE_NORMALS,
    FACE_ORDER,
    STICKER_COUNT,
    STICKERS_PER_FACE,
)
from pocket_cube.geometry import (
    STICKER_INDEX,
    STICKER_SLOTS,
    dot,
    face_sticker_indices,
)


def test_corner_positions_count_and_coordinates() -> None:
    assert len(CORNER_POSITIONS) == 8
    assert len(set(CORNER_POSITIONS)) == 8
    for x, y, z in CORNER_POSITIONS:
        assert x in (-1, 1)
        assert y in (-1, 1)
        assert z in (-1, 1)


def test_sticker_slots_count_and_uniqueness() -> None:
    assert len(STICKER_SLOTS) == STICKER_COUNT == 24
    assert len(set(STICKER_SLOTS)) == 24


def test_sticker_index_is_bijection() -> None:
    assert len(STICKER_INDEX) == STICKER_COUNT
    assert set(STICKER_INDEX.values()) == set(range(STICKER_COUNT))
    for slot, index in STICKER_INDEX.items():
        assert STICKER_SLOTS[index] == slot


def test_each_face_has_four_stickers_and_lies_on_face() -> None:
    for face in FACE_ORDER:
        indices = face_sticker_indices(face)
        assert len(indices) == STICKERS_PER_FACE == 4
        normal = FACE_NORMALS[face]
        for idx in indices:
            position, slot_normal = STICKER_SLOTS[idx]
            assert slot_normal == normal
            assert dot(position, normal) == 1


def test_each_corner_has_three_stickers() -> None:
    corner_counts = Counter(position for position, _ in STICKER_SLOTS)
    assert len(corner_counts) == 8
    for position in CORNER_POSITIONS:
        assert corner_counts[position] == 3


def test_face_sticker_indices_rejects_unknown_face() -> None:
    with pytest.raises(ValueError, match="Unknown face"):
        face_sticker_indices("X")
