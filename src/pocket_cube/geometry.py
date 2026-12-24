"""3D geometry and deterministic 24-sticker slot indexing for the 2x2x2 cube."""

from __future__ import annotations

from pocket_cube.constants import (
    CORNER_POSITIONS,
    FACE_NORMALS,
    FACE_ORDER,
    NORMAL_TO_FACE,
    STICKER_COUNT,
    Vector3,
)

# Each sticker is uniquely identified by (corner_position, outward_normal).
StickerSlot = tuple[Vector3, Vector3]


def dot(a: Vector3, b: Vector3) -> int:
    """Return the integer dot product of two 3D vectors."""
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a: Vector3, b: Vector3) -> Vector3:
    """Return the integer cross product a x b of two 3D vectors."""
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def rotate_minus_90(v: Vector3, axis: Vector3) -> Vector3:
    """Rotate integer vector v by -90 degrees around unit axis (clockwise from +axis).

    Using the right-hand rule with the outward face normal as the axis,
    looking directly at the face from outside the cube corresponds to a
    -90 degree rotation for a clockwise turn.
    """
    proj = dot(axis, v)
    c = cross(axis, v)
    return (
        axis[0] * proj - c[0],
        axis[1] * proj - c[1],
        axis[2] * proj - c[2],
    )


def rotate_plus_90(v: Vector3, axis: Vector3) -> Vector3:
    """Rotate integer vector v by +90 degrees around unit axis (counter-clockwise)."""
    proj = dot(axis, v)
    c = cross(axis, v)
    return (
        axis[0] * proj + c[0],
        axis[1] * proj + c[1],
        axis[2] * proj + c[2],
    )


def _build_sticker_slots() -> tuple[StickerSlot, ...]:
    """Generate the 24 sticker slots in deterministic face-major order."""
    slots: list[StickerSlot] = []
    for face in FACE_ORDER:
        normal = FACE_NORMALS[face]
        for position in CORNER_POSITIONS:
            if dot(position, normal) == 1:
                slots.append((position, normal))
    assert len(slots) == STICKER_COUNT
    return tuple(slots)


STICKER_SLOTS: tuple[StickerSlot, ...] = _build_sticker_slots()

STICKER_INDEX: dict[StickerSlot, int] = {
    slot: index for index, slot in enumerate(STICKER_SLOTS)
}


def face_sticker_indices(face: str) -> tuple[int, ...]:
    """Return the four sticker indices belonging to the given face."""
    if face not in FACE_NORMALS:
        raise ValueError(f"Unknown face {face!r}; expected one of {FACE_ORDER}.")
    normal = FACE_NORMALS[face]
    return tuple(
        index for index, (_, slot_normal) in enumerate(STICKER_SLOTS) if slot_normal == normal
    )


def slot_colour(slot: StickerSlot) -> str:
    """Return the solved colour label for a sticker slot based on its outward normal."""
    _, normal = slot
    return NORMAL_TO_FACE[normal]


def generate_face_permutation(face: str, clockwise: bool = True) -> tuple[int, ...]:
    """Generate a 24-element source->destination permutation for a face quarter-turn.

    Convention:
        permutation[source_index] = destination_index, so applying it computes:
        new_state[destination_index] = old_state[source_index].
    """
    if face not in FACE_NORMALS:
        raise ValueError(f"Unknown face {face!r}; expected one of {FACE_ORDER}.")

    normal = FACE_NORMALS[face]
    rotate = rotate_minus_90 if clockwise else rotate_plus_90
    permutation: list[int] = []

    for source_index, (position, sticker_normal) in enumerate(STICKER_SLOTS):
        if dot(position, normal) == 1:
            rotated_position = rotate(position, normal)
            rotated_normal = rotate(sticker_normal, normal)
            destination_index = STICKER_INDEX[(rotated_position, rotated_normal)]
            permutation.append(destination_index)
        else:
            permutation.append(source_index)

    if len(set(permutation)) != STICKER_COUNT:
        raise RuntimeError(f"Generated non-bijective permutation for face {face!r}.")

    return tuple(permutation)


def invert_permutation(permutation: tuple[int, ...]) -> tuple[int, ...]:
    """Return the inverse of a source->destination permutation."""
    inverse = [0] * len(permutation)
    for source_index, destination_index in enumerate(permutation):
        inverse[destination_index] = source_index
    return tuple(inverse)


def _build_corner_cyclic_indices() -> tuple[tuple[Vector3, tuple[int, int, int]], ...]:
    """Return each corner position paired with its 3 sticker indices in right-handed order.

    Index 0 is always the U/D (+y or -y) face sticker slot, and indices 1 and 2
    follow counter-clockwise when viewing the corner from outside the cube.
    """
    corners: list[tuple[Vector3, tuple[int, int, int]]] = []
    for pos in CORNER_POSITIONS:
        px, py, pz = pos
        u_norm: Vector3 = (0, py, 0)
        x_norm: Vector3 = (px, 0, 0)
        z_norm: Vector3 = (0, 0, pz)
        if dot(cross(u_norm, x_norm), z_norm) > 0:
            n0, n1, n2 = u_norm, x_norm, z_norm
        else:
            n0, n1, n2 = u_norm, z_norm, x_norm
        corners.append(
            (
                pos,
                (
                    STICKER_INDEX[(pos, n0)],
                    STICKER_INDEX[(pos, n1)],
                    STICKER_INDEX[(pos, n2)],
                ),
            )
        )
    return tuple(corners)


CORNER_CYCLIC_INDICES: tuple[tuple[Vector3, tuple[int, int, int]], ...] = (
    _build_corner_cyclic_indices()
)


def generate_whole_cube_rotation(axis: Vector3) -> tuple[int, ...]:
    """Generate a 24-sticker permutation for rotating the entire cube -90° around axis."""
    permutation: list[int] = []
    for position, sticker_normal in STICKER_SLOTS:
        new_pos = rotate_minus_90(position, axis)
        new_norm = rotate_minus_90(sticker_normal, axis)
        permutation.append(STICKER_INDEX[(new_pos, new_norm)])
    return tuple(permutation)
