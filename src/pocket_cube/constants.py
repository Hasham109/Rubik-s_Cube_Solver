"""Core constants for the 2x2x2 Pocket Cube model."""

from __future__ import annotations

Vector3 = tuple[int, int, int]

STICKER_COUNT: int = 24
STICKERS_PER_FACE: int = 4

# Fixed face order used to generate deterministic sticker indices.
FACE_ORDER: tuple[str, ...] = ("U", "D", "L", "R", "F", "B")
COLOURS: tuple[str, ...] = FACE_ORDER

# Right-handed 3D coordinate system:
# +x: Right (R), +y: Up (U), +z: Front (F)
FACE_NORMALS: dict[str, Vector3] = {
    "U": (0, 1, 0),
    "D": (0, -1, 0),
    "R": (1, 0, 0),
    "L": (-1, 0, 0),
    "F": (0, 0, 1),
    "B": (0, 0, -1),
}

NORMAL_TO_FACE: dict[Vector3, str] = {
    normal: face for face, normal in FACE_NORMALS.items()
}

# All 8 corner cubie positions in (±1, ±1, ±1) coordinates.
CORNER_POSITIONS: tuple[Vector3, ...] = tuple(
    (x, y, z)
    for x in (-1, 1)
    for y in (-1, 1)
    for z in (-1, 1)
)
