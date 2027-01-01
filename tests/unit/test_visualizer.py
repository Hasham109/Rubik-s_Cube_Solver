"""Unit tests for the 3D geometry/projection helpers in the Pygame visualizer."""

from __future__ import annotations

import math
from pathlib import Path

from pocket_cube.moves import Move
from pocket_cube.state import solved_state
from pocket_cube.visualizer import (
    WinSummary,
    build_guide_arrow_2d,
    build_scene_quads,
    build_win_summary,
    create_confetti,
    describe_move_in_view,
    is_face_facing_camera,
    pick_sticker_at_point,
    project_point,
    resolve_camera_face,
    rotate_axis_angle,
    rotate_camera,
    target_camera_angles_for_face,
    update_confetti,
    view_face_for_cube_face,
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


def test_resolve_camera_face_identity_and_rotated() -> None:
    # Default-like front view (yaw=0, pitch=0)
    for face in ("U", "D", "L", "R", "F", "B"):
        assert resolve_camera_face(face, yaw=0.0, pitch=0.0) == face

    # Orbit 180 degrees around Y: Back becomes Front, Left becomes Right
    assert resolve_camera_face("F", yaw=math.pi, pitch=0.0) == "B"
    assert resolve_camera_face("B", yaw=math.pi, pitch=0.0) == "F"
    assert resolve_camera_face("R", yaw=math.pi, pitch=0.0) == "L"
    assert resolve_camera_face("L", yaw=math.pi, pitch=0.0) == "R"
    assert resolve_camera_face("U", yaw=math.pi, pitch=0.0) == "U"
    assert resolve_camera_face("D", yaw=math.pi, pitch=0.0) == "D"


def test_guide_arrow_highlight_and_sticker_picking() -> None:
    quads = build_scene_quads(
        solved_state(),
        yaw=0.0,
        pitch=0.0,
        center_x=300.0,
        center_y=300.0,
        highlight_face="F",
    )
    highlighted = [q for q in quads if q.highlighted]
    # 4 corners on F face * 3 stickers per corner = 12 stickers on the turning F slice
    assert len(highlighted) == 12

    # Pick front-most sticker by testing the centroid of the very last rendered sticker quad
    front_sticker = next(q for q in reversed(quads) if q.sticker_index is not None)
    cx = sum(pt[0] for pt in front_sticker.points_2d) / 4.0
    cy = sum(pt[1] for pt in front_sticker.points_2d) / 4.0
    assert pick_sticker_at_point(quads, cx, cy) == front_sticker.sticker_index

    cw_arc, cw_tip = build_guide_arrow_2d(
        Move("F", True), yaw=0.0, pitch=0.0, center_x=300.0, center_y=300.0
    )
    ccw_arc, ccw_tip = build_guide_arrow_2d(
        Move("F", False), yaw=0.0, pitch=0.0, center_x=300.0, center_y=300.0
    )
    assert len(cw_arc) == 17
    assert len(ccw_arc) == 17
    assert len(cw_tip) == 3
    assert cw_arc != ccw_arc


def test_view_relative_guide_adapts_when_orbiting_sides() -> None:
    # Internal move on Back (Blue) face
    move_b = Move("B", True)

    # From front view (yaw=0): B is Back
    assert view_face_for_cube_face("B", yaw=0.0, pitch=0.0) == "B"
    assert is_face_facing_camera("B", yaw=0.0, pitch=0.0) is False
    desc_front = describe_move_in_view(move_b, yaw=0.0, pitch=0.0, view_relative=True)
    assert desc_front["notation"] == "B"
    assert desc_front["view_face"] == "B"

    # Orbit 180 degrees so Blue (B) is now directly in Front of the player
    assert view_face_for_cube_face("B", yaw=math.pi, pitch=0.0) == "F"
    assert is_face_facing_camera("B", yaw=math.pi, pitch=0.0) is True
    desc_back = describe_move_in_view(
        move_b, yaw=math.pi, pitch=0.0, view_relative=True
    )
    assert desc_back["notation"] == "F"
    assert desc_back["view_face"] == "F"
    assert "Front" in desc_back["face_label"]
    assert "Blue" in desc_back["face_label"]

    # Orbit target angles bring every face into front view
    for face in ("U", "D", "L", "R", "F", "B"):
        ty, tp = target_camera_angles_for_face(face)
        assert is_face_facing_camera(face, ty, tp) is True
        assert resolve_camera_face("F", ty, tp) == face


def test_win_summary_tracks_personal_best_and_confetti(tmp_path: Path) -> None:
    scores_file = tmp_path / "scores.json"

    first = build_win_summary(
        15.0,
        moves_used=6,
        scramble_length=6,
        solution_length=6,
        scramble="R U F' L D' B",
        scores_path=scores_file,
    )
    assert isinstance(first, WinSummary)
    assert first.is_new_best is True
    assert first.total_solves == 1
    assert first.moves_used == 6

    # Slower solve -> not a new best
    slower = build_win_summary(
        25.0,
        moves_used=8,
        scramble_length=6,
        solution_length=None,
        scramble="U R F' L D' B",
        scores_path=scores_file,
    )
    assert slower.is_new_best is False
    assert slower.best_score == first.score
    assert slower.total_solves == 2

    # Faster solve -> new personal best
    faster = build_win_summary(
        4.0,
        moves_used=5,
        scramble_length=6,
        solution_length=5,
        scramble="F R U' L D' B",
        scores_path=scores_file,
    )
    assert faster.is_new_best is True
    assert faster.best_score == faster.score
    assert faster.tier == "Grandmaster"
    assert faster.total_solves == 3

    particles = create_confetti(1020, 680, count=20, seed=42)
    assert len(particles) == 20
    initial_ys = [p.y for p in particles]
    update_confetti(particles, dt=0.5, width=1020, height=680)
    assert [p.y for p in particles] != initial_ys
