"""Unit tests for the 3D geometry/projection helpers in the Pygame visualizer."""

from __future__ import annotations

import math

from pocket_cube.moves import Move
from pocket_cube.state import solved_state
from pocket_cube.visualizer import (
    build_scene_quads,
    project_point,
    rotate_axis_angle,
    rotate_camera,
)


def test_rotate_axis_angle_quarter_turn() -> None:
    rotated = rotate_axis_angle((1.0, 1.0, 1.0), (1, 0, 0), -math.pi / 2.0)
    assert math.isclose(rotated[0], 1.0, abs_tol=1e-9)
    assert math.isclose(rotated[1], 1.0, abs_tol=1e-9)
    assert math.isclose(rotated[2], -1.0, abs_tol=1e-9)


def test_rotate_camera_and_project_point() -> None:
    cam = rotate_camera((0.0, 0.0, 1.0), yaw=0.0, pitch=0.0)
    assert cam == (0.0, 0.0, 1.0)
    px, py = project_point(cam, center_x=300.0, center_y=200.0)
    assert px == 300.0
    assert py == 200.0


def test_build_scene_quads_count_and_depth_sorting() -> None:
    # 8 cubies * 6 backing faces (48) + 24 stickers = 72 quads
    quads = build_scene_quads(
        solved_state(),
        yaw=-0.6,
        pitch=0.5,
        center_x=300.0,
        center_y=300.0,
        active_move=Move("R", True),
        move_progress=0.5,
    )
    assert len(quads) == 72
    depths = [q.avg_z for q in quads]
    assert depths == sorted(depths)
    assert all(len(q.points_2d) == 4 for q in quads)
