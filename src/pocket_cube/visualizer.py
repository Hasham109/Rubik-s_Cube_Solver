"""Interactive 3D Pocket Cube visualizer & guided solver using Pygame (optional UI)."""

from __future__ import annotations

import argparse
import math
import random
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from pocket_cube.constants import COLOURS, CORNER_POSITIONS, FACE_NORMALS, Vector3
from pocket_cube.geometry import STICKER_SLOTS, cross, dot
from pocket_cube.history import CubeHistory
from pocket_cube.moves import Move, apply_move, inverse_move
from pocket_cube.notation import describe_move, format_moves
from pocket_cube.scoring import (
    DEFAULT_SCORES_PATH,
    load_scores,
    record_solve_score,
    summarize_scores,
)
from pocket_cube.scramble import generate_scramble
from pocket_cube.search import (
    SearchResult,
    bfs_solve,
    bidirectional_bfs_solve,
    ida_star_solve,
)
from pocket_cube.state import CubeState, is_solved, solved_state
from pocket_cube.validation import validate_state

FloatVec3 = tuple[float, float, float]

STICKER_RGB: dict[str, tuple[int, int, int]] = {
    "U": (245, 245, 245),  # White
    "D": (255, 213, 0),    # Yellow
    "L": (255, 109, 0),    # Orange
    "R": (213, 0, 0),      # Red
    "F": (0, 168, 67),     # Green
    "B": (0, 81, 186),     # Blue
}

FACE_COLOUR_NAMES: dict[str, str] = {
    "U": "White",
    "D": "Yellow",
    "L": "Orange",
    "R": "Red",
    "F": "Green",
    "B": "Blue",
}

CUBIE_BODY_RGB = (22, 26, 33)
BG_RGB = (15, 19, 26)
PANEL_RGB = (24, 30, 40)
TEXT_RGB = (230, 237, 243)
MUTED_RGB = (139, 148, 158)
ACCENT_RGB = (88, 166, 255)
GUIDE_RGB = (56, 217, 245)
GUIDE_SHADOW_RGB = (10, 14, 20)
OK_RGB = (63, 185, 80)
WARN_RGB = (248, 81, 73)


def _tangents_for_normal(normal: Vector3) -> tuple[FloatVec3, FloatVec3]:
    """Return two orthonormal tangent vectors perpendicular to an axis-aligned normal."""
    nx, ny, nz = normal
    if nx != 0:
        return (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    if ny != 0:
        return (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)
    return (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)


def _right_handed_tangents(normal: Vector3) -> tuple[FloatVec3, FloatVec3]:
    """Return unit tangents (u, v) such that u x v == normal."""
    u: Vector3 = (0, 0, 1) if normal[0] != 0 else (1, 0, 0)
    v = cross(normal, u)
    return (
        (float(u[0]), float(u[1]), float(u[2])),
        (float(v[0]), float(v[1]), float(v[2])),
    )


def build_quad(
    center: FloatVec3,
    normal: Vector3,
    half_size: float,
    outward_offset: float = 0.0,
) -> tuple[FloatVec3, FloatVec3, FloatVec3, FloatVec3]:
    """Build a 4-vertex 3D quad centered on a cubie face."""
    u, v = _tangents_for_normal(normal)
    cx = center[0] + normal[0] * (0.5 + outward_offset)
    cy = center[1] + normal[1] * (0.5 + outward_offset)
    cz = center[2] + normal[2] * (0.5 + outward_offset)

    corners: list[FloatVec3] = []
    for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        corners.append(
            (
                cx + half_size * (su * u[0] + sv * v[0]),
                cy + half_size * (su * u[1] + sv * v[1]),
                cz + half_size * (su * u[2] + sv * v[2]),
            )
        )
    return (corners[0], corners[1], corners[2], corners[3])


def rotate_axis_angle(vec: FloatVec3, axis: Vector3, angle_rad: float) -> FloatVec3:
    """Rotate a 3D point around a unit axis using Rodrigues' rotation formula."""
    if angle_rad == 0.0:
        return vec
    kx, ky, kz = float(axis[0]), float(axis[1]), float(axis[2])
    vx, vy, vz = vec
    cos_a = math.cos(angle_rad)
    sin_a = math.sin(angle_rad)
    k_dot_v = kx * vx + ky * vy + kz * vz
    cx = ky * vz - kz * vy
    cy = kz * vx - kx * vz
    cz = kx * vy - ky * vx
    one_minus_cos = 1.0 - cos_a
    return (
        vx * cos_a + cx * sin_a + kx * k_dot_v * one_minus_cos,
        vy * cos_a + cy * sin_a + ky * k_dot_v * one_minus_cos,
        vz * cos_a + cz * sin_a + kz * k_dot_v * one_minus_cos,
    )


def rotate_camera(vec: FloatVec3, yaw: float, pitch: float) -> FloatVec3:
    """Apply camera yaw (around Y) then pitch (around X) to a 3D point."""
    x, y, z = vec
    cy, sy = math.cos(yaw), math.sin(yaw)
    x1 = x * cy + z * sy
    z1 = -x * sy + z * cy

    cp, sp = math.cos(pitch), math.sin(pitch)
    y2 = y * cp - z1 * sp
    z2 = y * sp + z1 * cp
    return (x1, y2, z2)


def project_point(
    vec: FloatVec3,
    center_x: float,
    center_y: float,
    fov: float = 520.0,
    distance: float = 5.2,
) -> tuple[float, float]:
    """Project a camera-space 3D point onto 2D screen coordinates."""
    x, y, z = vec
    denom = max(0.5, distance - z)
    scale = fov / denom
    return (center_x + x * scale, center_y - y * scale)


@dataclass(frozen=True)
class RenderQuad:
    """A depth-sorted 2D polygon ready for Pygame rendering."""

    points_2d: tuple[tuple[float, float], ...]
    colour: tuple[int, int, int]
    avg_z: float
    sticker_index: int | None = None
    highlighted: bool = False


def build_scene_quads(
    state: CubeState,
    yaw: float,
    pitch: float,
    center_x: float,
    center_y: float,
    active_move: Move | None = None,
    move_progress: float = 0.0,
    highlight_face: str | None = None,
) -> list[RenderQuad]:
    """Build and depth-sort all 3D cubie faces and sticker quads for one frame."""
    turn_axis: Vector3 | None = None
    turn_angle = 0.0
    if active_move is not None:
        turn_axis = FACE_NORMALS[active_move.face]
        target_angle = -math.pi / 2.0 if active_move.clockwise else math.pi / 2.0
        turn_angle = target_angle * move_progress

    highlight_normal = FACE_NORMALS[highlight_face] if highlight_face is not None else None

    def _transform(pt: FloatVec3, cubie_pos: Vector3) -> FloatVec3:
        p = pt
        if turn_axis is not None and dot(cubie_pos, turn_axis) == 1:
            p = rotate_axis_angle(p, turn_axis, turn_angle)
        return rotate_camera(p, yaw, pitch)

    quads: list[RenderQuad] = []

    # 1. Dark backing faces for all 8 cubies so the cube looks solid from any angle.
    for cubie_pos in CORNER_POSITIONS:
        cubie_center = (cubie_pos[0] * 0.5, cubie_pos[1] * 0.5, cubie_pos[2] * 0.5)
        for normal in FACE_NORMALS.values():
            corners_3d = build_quad(cubie_center, normal, half_size=0.495)
            cam_pts = tuple(_transform(pt, cubie_pos) for pt in corners_3d)
            avg_z = sum(pt[2] for pt in cam_pts) / 4.0
            pts_2d = tuple(project_point(pt, center_x, center_y) for pt in cam_pts)
            quads.append(RenderQuad(points_2d=pts_2d, colour=CUBIE_BODY_RGB, avg_z=avg_z))

    # 2. Coloured stickers slightly offset outward so they sort cleanly in front.
    for idx, (cubie_pos, normal) in enumerate(STICKER_SLOTS):
        cubie_center = (cubie_pos[0] * 0.5, cubie_pos[1] * 0.5, cubie_pos[2] * 0.5)
        corners_3d = build_quad(
            cubie_center, normal, half_size=0.42, outward_offset=0.008
        )
        cam_pts = tuple(_transform(pt, cubie_pos) for pt in corners_3d)
        avg_z = sum(pt[2] for pt in cam_pts) / 4.0
        pts_2d = tuple(project_point(pt, center_x, center_y) for pt in cam_pts)
        colour = STICKER_RGB[state[idx]]
        is_highlighted = (
            highlight_normal is not None and dot(cubie_pos, highlight_normal) == 1
        )
        quads.append(
            RenderQuad(
                points_2d=pts_2d,
                colour=colour,
                avg_z=avg_z,
                sticker_index=idx,
                highlighted=is_highlighted,
            )
        )

    # Painter's algorithm: draw farthest (smallest z) first.
    quads.sort(key=lambda q: q.avg_z)
    return quads


def build_guide_arrow_2d(
    move: Move,
    yaw: float,
    pitch: float,
    center_x: float,
    center_y: float,
    phase: float = 0.0,
    segments: int = 16,
) -> tuple[list[tuple[float, float]], tuple[tuple[float, float], tuple[float, float], tuple[float, float]]]:
    """Build a 3D curved directional arrow hovering above the target face.

    Returns (arc_points_2d, (wing_left_2d, tip_2d, wing_right_2d)) in screen coords.
    The arc sweeps strictly clockwise (-angle) or counter-clockwise (+angle)
    around the face outward normal, matching ``rotate_minus_90`` / ``rotate_plus_90``.
    """
    normal = FACE_NORMALS[move.face]
    u, v = _right_handed_tangents(normal)
    lift = 1.14
    radius = 0.62

    # Animate sweep start smoothly along the arc while preserving direction.
    sweep = math.pi * 0.85
    phase_offset = (phase % 1.0) * (math.pi * 2.0) * (-1.0 if move.clockwise else 1.0)
    base_angle = (math.pi * 0.75 if move.clockwise else -math.pi * 0.25) + phase_offset
    direction = -1.0 if move.clockwise else 1.0

    def _point_at(theta: float, r: float = radius) -> FloatVec3:
        cu = math.cos(theta) * r
        sv = math.sin(theta) * r
        return (
            normal[0] * lift + cu * u[0] + sv * v[0],
            normal[1] * lift + cu * u[1] + sv * v[1],
            normal[2] * lift + cu * u[2] + sv * v[2],
        )

    arc_2d: list[tuple[float, float]] = []
    for i in range(segments + 1):
        theta = base_angle + direction * sweep * (i / segments)
        cam = rotate_camera(_point_at(theta), yaw, pitch)
        arc_2d.append(project_point(cam, center_x, center_y))

    tip_theta = base_angle + direction * sweep
    back_theta = tip_theta - direction * 0.34
    tip_pt = project_point(rotate_camera(_point_at(tip_theta), yaw, pitch), center_x, center_y)
    wing_outer = project_point(
        rotate_camera(_point_at(back_theta, radius + 0.16), yaw, pitch),
        center_x,
        center_y,
    )
    wing_inner = project_point(
        rotate_camera(_point_at(back_theta, radius - 0.16), yaw, pitch),
        center_x,
        center_y,
    )
    return arc_2d, (wing_outer, tip_pt, wing_inner)


def _point_in_convex_quad(
    px: float, py: float, quad: tuple[tuple[float, float], ...]
) -> bool:
    """Return True if (px, py) lies inside a 2D convex polygon."""
    sign = 0
    n = len(quad)
    for i in range(n):
        x1, y1 = quad[i]
        x2, y2 = quad[(i + 1) % n]
        cross_z = (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1)
        if abs(cross_z) < 1e-9:
            continue
        cur = 1 if cross_z > 0 else -1
        if sign == 0:
            sign = cur
        elif sign != cur:
            return False
    return sign != 0


def pick_sticker_at_point(
    quads: Sequence[RenderQuad], px: float, py: float
) -> int | None:
    """Return the front-most sticker_index under (px, py), or None."""
    for quad in reversed(quads):
        if quad.sticker_index is not None and _point_in_convex_quad(
            px, py, quad.points_2d
        ):
            return quad.sticker_index
    return None


_OPPOSITE_FACE: dict[str, str] = {
    "U": "D",
    "D": "U",
    "L": "R",
    "R": "L",
    "F": "B",
    "B": "F",
}


def camera_face_mapping(yaw: float, pitch: float) -> dict[str, str]:
    """Return mapping {view_face: internal_cube_face} for the current camera angle.

    Selects three mutually orthogonal axes in camera space:
    - Front (F) = face pointing most toward the viewer (+z), Back (B) = opposite
    - Right (R) = remaining face pointing most right (+x), Left (L) = opposite
    - Up (U)    = remaining face pointing most up (+y), Down (D) = opposite
    """
    cam_normals = {
        face: rotate_camera(
            (float(n[0]), float(n[1]), float(n[2])), yaw=yaw, pitch=pitch
        )
        for face, n in FACE_NORMALS.items()
    }

    front = max(cam_normals, key=lambda f: cam_normals[f][2])
    back = _OPPOSITE_FACE[front]

    remaining = [f for f in cam_normals if f not in (front, back)]
    right = max(remaining, key=lambda f: cam_normals[f][0])
    left = _OPPOSITE_FACE[right]

    remaining_ud = [f for f in remaining if f not in (right, left)]
    up = max(remaining_ud, key=lambda f: cam_normals[f][1])
    down = _OPPOSITE_FACE[up]

    return {
        "F": front,
        "B": back,
        "R": right,
        "L": left,
        "U": up,
        "D": down,
    }


def resolve_camera_face(key_face: str, yaw: float, pitch: float) -> str:
    """Map a user-pressed face (U/D/L/R/F/B) to the cube face matching the camera view."""
    return camera_face_mapping(yaw, pitch)[key_face]


def view_face_for_cube_face(cube_face: str, yaw: float, pitch: float) -> str:
    """Map an internal cube face to the current camera-relative face (F/B/U/D/L/R)."""
    mapping = camera_face_mapping(yaw, pitch)
    for view_face, internal_face in mapping.items():
        if internal_face == cube_face:
            return view_face
    return cube_face


def is_face_facing_camera(face: str, yaw: float, pitch: float) -> bool:
    """Return True if the face outward normal points toward the camera."""
    n = FACE_NORMALS[face]
    cam_n = rotate_camera((float(n[0]), float(n[1]), float(n[2])), yaw=yaw, pitch=pitch)
    return cam_n[2] > -0.05


def describe_move_in_view(
    move: Move,
    yaw: float,
    pitch: float,
    view_relative: bool = True,
) -> dict[str, str]:
    """Describe a move relative to the current camera orientation (or fixed frame)."""
    display_face = (
        view_face_for_cube_face(move.face, yaw, pitch) if view_relative else move.face
    )
    info = describe_move(Move(display_face, move.clockwise))
    colour_name = FACE_COLOUR_NAMES[move.face]
    return {
        **info,
        "colour": colour_name,
        "cube_face": move.face,
        "view_face": display_face,
        "face_label": f"{info['face_name']} / {colour_name}",
    }


def target_camera_angles_for_face(face: str) -> tuple[float, float]:
    """Return comfortable (yaw, pitch) camera angles that bring ``face`` into front view."""
    if face == "F":
        return (-0.42, 0.36)
    if face == "R":
        return (-math.pi / 2.0 - 0.25, 0.36)
    if face == "B":
        return (math.pi - 0.35, 0.36)
    if face == "L":
        return (math.pi / 2.0 + 0.25, 0.36)
    if face == "U":
        return (-0.35, 1.15)
    return (-0.35, -1.15)


@dataclass(frozen=True)
class WinSummary:
    """Summary metrics displayed in the post-solve Congratulations window."""

    score: int
    tier: str
    elapsed_seconds: float
    moves_used: int
    scramble: str
    best_score: int
    best_time_seconds: float
    total_solves: int
    is_new_best: bool


@dataclass
class ConfettiParticle:
    """Animated celebration particle rendered behind/around the Win window."""

    x: float
    y: float
    vx: float
    vy: float
    size: int
    colour: tuple[int, int, int]


def build_win_summary(
    elapsed_seconds: float,
    *,
    moves_used: int,
    scramble_length: int,
    solution_length: int | None,
    scramble: str,
    scores_path: Path = DEFAULT_SCORES_PATH,
) -> WinSummary:
    """Record a completed solve score and compute celebration summary metrics."""
    prior_records = load_scores(scores_path)
    prior_best = summarize_scores(prior_records)["best_score"]

    record = record_solve_score(
        elapsed_seconds,
        source="pygame",
        scramble_length=scramble_length,
        solution_length=solution_length,
        scramble=scramble,
        path=scores_path,
    )
    all_records = prior_records + [record]
    summary = summarize_scores(all_records)
    is_new_best = prior_best is None or record.score > prior_best

    return WinSummary(
        score=record.score,
        tier=record.tier,
        elapsed_seconds=record.elapsed_seconds,
        moves_used=moves_used,
        scramble=scramble,
        best_score=int(summary["best_score"]),
        best_time_seconds=float(summary["best_time_seconds"]),
        total_solves=int(summary["total_solves"]),
        is_new_best=is_new_best,
    )


def create_confetti(
    width: int,
    height: int,
    count: int = 70,
    seed: int | None = None,
) -> list[ConfettiParticle]:
    """Generate confetti particles in the six Pocket Cube sticker colours."""
    rng = random.Random(seed)
    palette = tuple(STICKER_RGB.values())
    particles: list[ConfettiParticle] = []
    for _ in range(count):
        particles.append(
            ConfettiParticle(
                x=rng.uniform(0.0, float(width)),
                y=rng.uniform(-float(height) * 0.6, float(height) * 0.35),
                vx=rng.uniform(-45.0, 45.0),
                vy=rng.uniform(90.0, 210.0),
                size=rng.randint(5, 10),
                colour=rng.choice(palette),
            )
        )
    return particles


def update_confetti(
    particles: list[ConfettiParticle],
    dt: float,
    width: int,
    height: int,
) -> None:
    """Advance confetti positions and wrap particles falling past the bottom."""
    for p in particles:
        p.x = (p.x + p.vx * dt) % float(width)
        p.y += p.vy * dt
        if p.y > height + 12:
            p.y = -12.0


def _solve_with_algorithm(state: CubeState, algorithm: str) -> SearchResult:
    if algorithm == "bfs":
        return bfs_solve(state, max_seconds=10.0)
    if algorithm == "idastar":
        return ida_star_solve(state, max_seconds=10.0)
    return bidirectional_bfs_solve(state, max_seconds=10.0)


def run_visualizer(initial_algorithm: str = "bibfs") -> int:
    """Launch the interactive Pygame 3D Pocket Cube visualizer & guided solver."""
    try:
        import pygame
    except ImportError as exc:
        raise ImportError(
            "Pygame is required for the 3D desktop visualizer. "
            "Install it with: pip install 'pygame>=2.5'"
        ) from exc

    pygame.init()
    width, height = 1020, 680
    screen = pygame.display.set_mode((width, height))
    pygame.display.set_caption("Pocket Cube Solver (2x2x2) — 3D Guided Solver")
    clock = pygame.time.Clock()
    title_font = pygame.font.SysFont("segoeui,arial,sans-serif", 22, bold=True)
    win_title_font = pygame.font.SysFont("segoeui,arial,sans-serif", 32, bold=True)
    win_score_font = pygame.font.SysFont("segoeui,arial,sans-serif", 28, bold=True)
    body_font = pygame.font.SysFont("consolas,monospace", 15)
    small_font = pygame.font.SysFont("segoeui,arial,sans-serif", 14)

    win_card_w, win_card_h = 460, 370
    win_card_rect = pygame.Rect(
        (width - win_card_w) // 2, (height - win_card_h) // 2, win_card_w, win_card_h
    )
    play_again_rect = pygame.Rect(win_card_rect.left + 32, win_card_rect.bottom - 66, 188, 42)
    close_win_rect = pygame.Rect(win_card_rect.right - 220, win_card_rect.bottom - 66, 188, 42)
    dim_overlay = pygame.Surface((width, height), pygame.SRCALPHA)
    dim_overlay.fill((8, 12, 18, 185))

    history = CubeHistory()
    state = history.current_state
    algorithm = initial_algorithm
    yaw = -0.62
    pitch = 0.48
    dragging = False
    drag_distance = 0.0

    # Queue items: (move_to_animate, record_in_history)
    move_queue: list[tuple[Move, bool]] = []
    active_move: Move | None = None
    active_record = False
    move_progress = 0.0
    turn_duration = 0.28  # seconds per animated quarter-turn

    # Ghost preview animation (wiggles upcoming slice 0 -> 38 deg -> 0 without changing state)
    hint_pulse = 0.0
    hint_active = False

    solution_moves: list[Move] = []
    solution_index = 0
    auto_play = False
    auto_pause_remaining = 0.0
    show_guide = True
    edit_mode = False
    view_relative_keys = True
    status_text = "Solved. Space=Scramble | E=Paint unsolved cube"
    last_scramble_text = "-"
    last_metrics_text = "-"
    last_score_text = "-"
    solve_start_time: float | None = None
    last_scramble_len = 0
    moves_made_count = 0
    guide_phase = 0.0
    win_summary: WinSummary | None = None
    confetti: list[ConfettiParticle] = []

    face_key_map = {
        pygame.K_u: "U",
        pygame.K_d: "D",
        pygame.K_l: "L",
        pygame.K_r: "R",
        pygame.K_f: "F",
        pygame.K_b: "B",
    }

    # Smooth camera orbit target (used by O shortcut to focus on upcoming face)
    cam_anim: tuple[float, float, float, float, float] | None = None

    last_quads: list[RenderQuad] = []

    def _trigger_undo() -> None:
        nonlocal state, solution_index, auto_play, hint_active, status_text
        if active_move is not None or move_queue:
            return
        hint_active = False
        auto_play = False
        if solution_index > 0:
            solution_index -= 1
            move_queue.append((inverse_move(solution_moves[solution_index]), False))
            status_text = f"Rewound step {solution_index + 1}/{len(solution_moves)}."
            return
        if history.can_undo:
            solution_moves.clear()
            solution_index = 0
            entry = history.undo()
            if entry.move is not None:
                move_queue.append((inverse_move(entry.move), False))
                status_text = f"Undoing {entry.move}..."
            else:
                state = history.current_state
                status_text = f"Undid: {entry.description}"
        else:
            status_text = "Nothing to undo."

    def _trigger_redo() -> None:
        nonlocal state, solution_index, auto_play, hint_active, status_text
        if active_move is not None or move_queue:
            return
        hint_active = False
        auto_play = False
        if history.can_redo:
            solution_moves.clear()
            solution_index = 0
            entry = history.redo()
            if entry.move is not None:
                move_queue.append((entry.move, False))
                status_text = f"Redoing {entry.move}..."
            else:
                state = history.current_state
                status_text = f"Redid: {entry.description}"
        elif solution_index < len(solution_moves):
            move_queue.append((solution_moves[solution_index], False))
            solution_index += 1
        else:
            status_text = "Nothing to redo."

    def _start_fresh_scramble() -> None:
        nonlocal state, active_move, active_record, hint_active, auto_play, edit_mode
        nonlocal solution_index, last_scramble_text, last_metrics_text, last_score_text
        nonlocal last_scramble_len, moves_made_count, solve_start_time, status_text
        nonlocal win_summary, confetti
        scramble = generate_scramble(6)
        state = history.reset(scramble.state)
        move_queue.clear()
        active_move = None
        active_record = False
        hint_active = False
        solution_moves.clear()
        solution_index = 0
        auto_play = False
        edit_mode = False
        win_summary = None
        confetti.clear()
        last_scramble_text = format_moves(scramble.moves)
        last_metrics_text = "-"
        last_score_text = "-"
        last_scramble_len = len(scramble.moves)
        moves_made_count = 0
        solve_start_time = time.perf_counter()
        status_text = f"Scrambled (6 QTM): {last_scramble_text}"

    running = True
    while running:
        dt = clock.tick(60) / 1000.0
        guide_phase = (guide_phase + dt * 0.45) % 1.0
        if win_summary is not None:
            yaw += dt * 0.45
            update_confetti(confetti, dt, width, height)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif win_summary is not None:
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if play_again_rect.collidepoint(event.pos):
                        _start_fresh_scramble()
                    elif close_win_rect.collidepoint(event.pos):
                        win_summary = None
                        confetti.clear()
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_SPACE:
                        _start_fresh_scramble()
                    elif event.key in (pygame.K_RETURN, pygame.K_ESCAPE):
                        win_summary = None
                        confetti.clear()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
                if event.button == 1:
                    dragging = True
                    drag_distance = 0.0
                elif edit_mode and event.button == 3:
                    picked = pick_sticker_at_point(last_quads, *event.pos)
                    if picked is not None:
                        cur_idx = COLOURS.index(state[picked])
                        next_col = COLOURS[(cur_idx - 1) % len(COLOURS)]
                        mutable = list(state)
                        mutable[picked] = next_col
                        state = history.record_edit(
                            tuple(mutable), description=f"Paint #{picked} -> {next_col}"
                        )
                        solution_moves.clear()
                        solution_index = 0
                        auto_play = False
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                was_click = drag_distance < 5.0
                dragging = False
                if was_click and edit_mode and active_move is None:
                    picked = pick_sticker_at_point(last_quads, *event.pos)
                    if picked is not None:
                        cur_idx = COLOURS.index(state[picked])
                        next_col = COLOURS[(cur_idx + 1) % len(COLOURS)]
                        mutable = list(state)
                        mutable[picked] = next_col
                        state = history.record_edit(
                            tuple(mutable), description=f"Paint #{picked} -> {next_col}"
                        )
                        solution_moves.clear()
                        solution_index = 0
                        auto_play = False
            elif event.type == pygame.MOUSEMOTION and dragging:
                dx, dy = event.rel
                drag_distance += abs(dx) + abs(dy)
                yaw += dx * 0.008
                pitch = max(-1.35, min(1.35, pitch + dy * 0.008))
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_v:
                    yaw, pitch = -0.62, 0.48
                    cam_anim = None
                elif event.key == pygame.K_o:
                    if solution_index < len(solution_moves):
                        target_yaw, target_pitch = target_camera_angles_for_face(
                            solution_moves[solution_index].face
                        )
                        # Shortest angular path for yaw
                        delta = (target_yaw - yaw + math.pi) % (2.0 * math.pi) - math.pi
                        cam_anim = (yaw, pitch, yaw + delta, target_pitch, 0.0)
                        status_text = "Focusing camera on active step face..."
                elif event.key == pygame.K_c:
                    view_relative_keys = not view_relative_keys
                    mode_name = "View-Relative" if view_relative_keys else "Fixed"
                    status_text = f"Key mode: {mode_name}"
                elif event.key == pygame.K_g:
                    show_guide = not show_guide
                    status_text = f"3D Guide Arrow: {'ON' if show_guide else 'OFF'}"
                elif event.key == pygame.K_e:
                    edit_mode = not edit_mode
                    if edit_mode:
                        auto_play = False
                        status_text = "Paint Mode ON: click stickers on cube to edit."
                    else:
                        status_text = "Paint Mode OFF."
                elif event.key == pygame.K_h:
                    if (
                        active_move is None
                        and solution_index < len(solution_moves)
                    ):
                        hint_active = True
                        hint_pulse = 0.0
                elif event.key == pygame.K_LEFTBRACKET:
                    turn_duration = min(0.65, round(turn_duration + 0.07, 2))
                    status_text = f"Animation speed: {turn_duration:.2f}s/move"
                elif event.key == pygame.K_RIGHTBRACKET:
                    turn_duration = max(0.14, round(turn_duration - 0.07, 2))
                    status_text = f"Animation speed: {turn_duration:.2f}s/move"
                elif event.key in (pygame.K_BACKSPACE, pygame.K_0):
                    state = history.reset()
                    move_queue.clear()
                    active_move = None
                    active_record = False
                    hint_active = False
                    solution_moves.clear()
                    solution_index = 0
                    auto_play = False
                    edit_mode = False
                    win_summary = None
                    confetti.clear()
                    last_scramble_text = "-"
                    last_metrics_text = "-"
                    last_score_text = "-"
                    solve_start_time = None
                    last_scramble_len = 0
                    moves_made_count = 0
                    status_text = "Reset to solved state."
                elif event.key == pygame.K_1:
                    algorithm = "bibfs"
                    status_text = "Algorithm set to Bidirectional BFS (bibfs)."
                elif event.key == pygame.K_2:
                    algorithm = "bfs"
                    status_text = "Algorithm set to Ordinary BFS (bfs)."
                elif event.key == pygame.K_3:
                    algorithm = "idastar"
                    status_text = "Algorithm set to IDA* (idastar)."
                elif event.key == pygame.K_SPACE:
                    _start_fresh_scramble()
                elif event.key == pygame.K_RETURN:
                    if active_move is None and not move_queue:
                        try:
                            validate_state(state)
                            res = _solve_with_algorithm(state, algorithm)
                            if res.solution is not None:
                                solution_moves = list(res.solution)
                                solution_index = 0
                                auto_play = False
                                edit_mode = False
                                sol_str = format_moves(solution_moves) or "(already solved)"
                                last_metrics_text = (
                                    f"{res.algorithm}: {res.solution_length} QTM | "
                                    f"{res.elapsed_seconds:.4f}s | exp={res.expanded_nodes}"
                                )
                                if solve_start_time is None and solution_moves:
                                    solve_start_time = time.perf_counter()
                                    moves_made_count = 0
                                status_text = f"Ready ({len(solution_moves)} steps): Right=Step, P=Play"
                                if not solution_moves:
                                    status_text = "Cube is already solved!"
                            else:
                                status_text = f"{res.status}: {res.message}"
                        except (TypeError, ValueError) as exc:
                            status_text = f"Invalid stickers: {exc}"
                elif event.key in (pygame.K_RIGHT, pygame.K_n):
                    if solution_index < len(solution_moves) and not move_queue:
                        hint_active = False
                        move_queue.append((solution_moves[solution_index], False))
                        solution_index += 1
                elif event.key == pygame.K_LEFT:
                    _trigger_undo()
                elif event.key == pygame.K_z:
                    mods = pygame.key.get_mods()
                    if (mods & pygame.KMOD_CTRL) and (mods & pygame.KMOD_SHIFT):
                        _trigger_redo()
                    else:
                        _trigger_undo()
                elif event.key == pygame.K_y:
                    _trigger_redo()
                elif event.key == pygame.K_p:
                    if solution_index < len(solution_moves):
                        auto_play = not auto_play
                        auto_pause_remaining = 0.0
                        status_text = (
                            "Playing guided solution..."
                            if auto_play
                            else "Guided playback paused."
                        )
                elif event.key in face_key_map:
                    mods = pygame.key.get_mods()
                    cw = not bool(mods & pygame.KMOD_SHIFT)
                    pressed_face = face_key_map[event.key]
                    target_face = (
                        resolve_camera_face(pressed_face, yaw, pitch)
                        if view_relative_keys
                        else pressed_face
                    )
                    chosen_move = Move(target_face, cw)
                    if solve_start_time is None and not edit_mode:
                        solve_start_time = time.perf_counter()
                        moves_made_count = 0
                    if (
                        solution_index < len(solution_moves)
                        and chosen_move == solution_moves[solution_index]
                        and not move_queue
                    ):
                        hint_active = False
                        move_queue.append((chosen_move, False))
                        solution_index += 1
                    else:
                        move_queue.append((chosen_move, True))
                        solution_moves.clear()
                        solution_index = 0
                        auto_play = False

        if cam_anim is not None and not dragging:
            sy, sp, ty, tp, prog = cam_anim
            prog = min(1.0, prog + dt / 0.32)
            ease = 1.0 - (1.0 - prog) ** 3
            yaw = sy + (ty - sy) * ease
            pitch = sp + (tp - sp) * ease
            cam_anim = None if prog >= 1.0 else (sy, sp, ty, tp, prog)
        elif dragging:
            cam_anim = None

        # Advance active 3D turn animation, ghost hint wiggle, or guided playback.
        render_move: Move | None = active_move
        render_progress = move_progress

        if active_move is not None:
            move_progress += dt / turn_duration
            render_move = active_move
            render_progress = min(1.0, move_progress)
            if move_progress >= 1.0:
                if active_record:
                    state = history.apply(active_move)
                else:
                    state = apply_move(state, active_move)
                moves_made_count += 1
                active_move = None
                active_record = False
                move_progress = 0.0
                render_move = None
                render_progress = 0.0
                auto_pause_remaining = 0.35
                if is_solved(state):
                    if auto_play:
                        auto_play = False
                    qualifies_for_win = (
                        solve_start_time is not None
                        and (
                            last_scramble_len > 0
                            or len(solution_moves) > 0
                            or moves_made_count >= 2
                        )
                    )
                    if qualifies_for_win and solve_start_time is not None:
                        elapsed = time.perf_counter() - solve_start_time
                        solve_start_time = None
                        win_summary = build_win_summary(
                            elapsed,
                            moves_used=moves_made_count,
                            scramble_length=last_scramble_len,
                            solution_length=len(solution_moves) or None,
                            scramble=last_scramble_text if last_scramble_text != "-" else "",
                        )
                        confetti = create_confetti(width, height)
                        last_score_text = (
                            f"{win_summary.score} pts ({win_summary.tier}, {win_summary.elapsed_seconds:.2f}s)"
                        )
                        status_text = f"Solved! Score: {win_summary.score} pts ({win_summary.tier})"
                    else:
                        solve_start_time = None
                        if status_text.startswith("Playing"):
                            status_text = "Solved!"
        elif move_queue:
            active_move, active_record = move_queue.pop(0)
            move_progress = 0.0
        elif auto_play and solution_index < len(solution_moves):
            if auto_pause_remaining > 0.0:
                auto_pause_remaining -= dt
            else:
                active_move = solution_moves[solution_index]
                active_record = False
                solution_index += 1
                move_progress = 0.0
        elif hint_active and solution_index < len(solution_moves):
            hint_pulse += dt * 2.2
            if hint_pulse >= 1.0:
                hint_active = False
            else:
                # Smooth back-and-forth 40% turn preview without modifying state.
                render_move = solution_moves[solution_index]
                render_progress = 0.42 * math.sin(hint_pulse * math.pi)

        upcoming_move = (
            solution_moves[solution_index]
            if (show_guide and solution_index < len(solution_moves))
            else None
        )
        highlight_face = (
            upcoming_move.face
            if (upcoming_move is not None and active_move is None)
            else None
        )

        # Draw 3D scene on left, HUD panel on right.
        screen.fill(BG_RGB)
        cube_cx = 310.0
        cube_cy = height / 2.0

        def _draw_guide_arrow(move: Move) -> None:
            arc_2d, tri_2d = build_guide_arrow_2d(
                move,
                yaw=yaw,
                pitch=pitch,
                center_x=cube_cx,
                center_y=cube_cy,
                phase=guide_phase,
            )
            if len(arc_2d) >= 2:
                pygame.draw.lines(screen, GUIDE_SHADOW_RGB, False, arc_2d, 7)
                pygame.draw.lines(screen, GUIDE_RGB, False, arc_2d, 4)
                pygame.draw.polygon(screen, GUIDE_SHADOW_RGB, tri_2d, width=3)
                pygame.draw.polygon(screen, GUIDE_RGB, tri_2d)

        arrow_in_front = (
            upcoming_move is not None
            and active_move is None
            and is_face_facing_camera(upcoming_move.face, yaw, pitch)
        )
        if upcoming_move is not None and active_move is None and not arrow_in_front:
            _draw_guide_arrow(upcoming_move)

        quads = build_scene_quads(
            state,
            yaw=yaw,
            pitch=pitch,
            center_x=cube_cx,
            center_y=cube_cy,
            active_move=render_move,
            move_progress=render_progress,
            highlight_face=highlight_face,
        )
        last_quads = quads
        for quad in quads:
            pygame.draw.polygon(screen, quad.colour, quad.points_2d)
            if quad.highlighted:
                pygame.draw.polygon(screen, GUIDE_RGB, quad.points_2d, width=3)

        # Draw animated 3D guide arrow on top when the target face faces the camera.
        if upcoming_move is not None and active_move is None and arrow_in_front:
            _draw_guide_arrow(upcoming_move)

        # HUD panel
        panel_rect = pygame.Rect(615, 18, 385, height - 36)
        pygame.draw.rect(screen, PANEL_RGB, panel_rect, border_radius=10)
        pygame.draw.rect(screen, (48, 54, 61), panel_rect, width=1, border_radius=10)

        y_cursor = 34
        screen.blit(title_font.render("2x2x2 Guided Cube Solver", True, TEXT_RGB), (635, y_cursor))
        y_cursor += 32

        solved_label = "SOLVED" if is_solved(state) else ("EDITING" if edit_mode else "UNSOLVED")
        solved_col = OK_RGB if is_solved(state) else (WARN_RGB if edit_mode else ACCENT_RGB)
        screen.blit(
            body_font.render(f"State: {solved_label} | Algo: {algorithm}", True, solved_col),
            (635, y_cursor),
        )
        y_cursor += 26

        # Guided Next-Step Callout Box
        guide_rect = pygame.Rect(635, y_cursor, 345, 74)
        pygame.draw.rect(screen, (16, 22, 30), guide_rect, border_radius=8)
        pygame.draw.rect(
            screen,
            GUIDE_RGB if upcoming_move is not None else (48, 54, 61),
            guide_rect,
            width=1,
            border_radius=8,
        )
        if upcoming_move is not None:
            desc = describe_move_in_view(
                upcoming_move, yaw, pitch, view_relative=view_relative_keys
            )
            step_hdr = (
                f"Step {solution_index + 1}/{len(solution_moves)}: "
                f"{desc['notation']} ({desc['face_label']})"
            )
            hint_suffix = (
                ""
                if is_face_facing_camera(upcoming_move.face, yaw, pitch)
                else " [O: Focus]"
            )
            screen.blit(body_font.render(step_hdr[:42], True, GUIDE_RGB), (647, y_cursor + 10))
            screen.blit(
                small_font.render((desc["instruction"] + hint_suffix)[:49], True, TEXT_RGB),
                (647, y_cursor + 38),
            )
        elif solution_moves and solution_index >= len(solution_moves):
            screen.blit(body_font.render("All guided steps complete!", True, OK_RGB), (647, y_cursor + 14))
            screen.blit(small_font.render("Space to scramble again.", True, MUTED_RGB), (647, y_cursor + 40))
        else:
            screen.blit(body_font.render("No active guide", True, MUTED_RGB), (647, y_cursor + 12))
            screen.blit(small_font.render("Scramble (Space) or Paint (E), then Enter", True, MUTED_RGB), (647, y_cursor + 38))
        y_cursor += 86

        timer_line = (
            f"Timer:    {time.perf_counter() - solve_start_time:.2f} s"
            if solve_start_time is not None
            else "Timer:    0.00 s (Space to start)"
        )
        cam_map = camera_face_mapping(yaw, pitch)
        view_line = (
            f"View:     F={FACE_COLOUR_NAMES[cam_map['F']]} "
            f"U={FACE_COLOUR_NAMES[cam_map['U']]} "
            f"R={FACE_COLOUR_NAMES[cam_map['R']]}"
        )
        info_lines = [
            f"Scramble: {last_scramble_text}",
            f"Metrics:  {last_metrics_text}",
            timer_line,
            f"Score:    {last_score_text}",
            f"History:  Undo={history.undo_count} (Z) | Redo={history.redo_count} (Y)",
            view_line,
            f"Speed:    {turn_duration:.2f}s/move ([ / ]) | Arrow: {'ON' if show_guide else 'OFF'} (G)",
            f"Keys:     {'View-Relative' if view_relative_keys else 'Fixed'} (C)",
            "",
            "Controls:",
            "  Mouse Drag   Orbit 3D cube",
            "  E + Click    Paint stickers (unsolved cube)",
            "  U D L R F B  Turn face (+Shift for ')",
            "  Z / Y        Undo / Redo move or edit",
            "  Space / Ent  Scramble / Solve cube",
            "  Right / Left Step forward / Undo step",
            "  P / H / O    Auto-Play / Wiggle / Focus face",
            "  1 / 2 / 3    bibfs / bfs / idastar",
            "  Backspace/V  Reset solved / Reset camera",
        ]
        for line in info_lines:
            col = (
                TEXT_RGB
                if line.startswith(("Controls", "Scramble", "Metrics", "Timer", "Score", "History", "View", "Speed", "Keys"))
                else MUTED_RGB
            )
            screen.blit(small_font.render(line, True, col), (635, y_cursor))
            y_cursor += 19

        # Status bar at bottom of HUD
        screen.blit(
            small_font.render(status_text[:50], True, ACCENT_RGB),
            (635, height - 48),
        )

        # Celebration Win Overlay Window
        if win_summary is not None:
            screen.blit(dim_overlay, (0, 0))
            for particle in confetti:
                pygame.draw.rect(
                    screen,
                    particle.colour,
                    pygame.Rect(
                        int(particle.x), int(particle.y), particle.size, particle.size
                    ),
                )

            border_col = (255, 213, 0) if win_summary.is_new_best else OK_RGB
            pygame.draw.rect(screen, PANEL_RGB, win_card_rect, border_radius=14)
            pygame.draw.rect(screen, border_col, win_card_rect, width=3, border_radius=14)

            cx = win_card_rect.centerx
            top_y = win_card_rect.top + 26
            congrats_surf = win_title_font.render("CONGRATULATIONS!", True, border_col)
            screen.blit(congrats_surf, congrats_surf.get_rect(center=(cx, top_y + 12)))

            sub_text = (
                "NEW PERSONAL BEST! Cube Solved!"
                if win_summary.is_new_best
                else "Cube Solved!"
            )
            sub_surf = body_font.render(sub_text, True, TEXT_RGB)
            screen.blit(sub_surf, sub_surf.get_rect(center=(cx, top_y + 46)))

            score_box = pygame.Rect(win_card_rect.left + 32, top_y + 68, win_card_w - 64, 72)
            pygame.draw.rect(screen, (16, 22, 30), score_box, border_radius=10)
            pygame.draw.rect(screen, border_col, score_box, width=1, border_radius=10)

            score_surf = win_score_font.render(
                f"SCORE: {win_summary.score:,} pts", True, border_col
            )
            screen.blit(score_surf, score_surf.get_rect(center=(cx, score_box.top + 26)))
            tier_surf = small_font.render(
                f"Rank Tier: {win_summary.tier}", True, ACCENT_RGB
            )
            screen.blit(tier_surf, tier_surf.get_rect(center=(cx, score_box.top + 54)))

            stats_lines = [
                f"Solve Time:    {win_summary.elapsed_seconds:.2f} s",
                f"Moves Used:    {win_summary.moves_used} QTM",
                f"Personal Best: {win_summary.best_score:,} pts ({win_summary.best_time_seconds:.2f} s)",
                f"Total Solves:  {win_summary.total_solves}",
            ]
            stat_y = score_box.bottom + 18
            for line in stats_lines:
                s_surf = body_font.render(line, True, TEXT_RGB)
                screen.blit(s_surf, (win_card_rect.left + 48, stat_y))
                stat_y += 24

            pygame.draw.rect(screen, OK_RGB, play_again_rect, border_radius=8)
            pa_surf = small_font.render("Play Again (Space)", True, (10, 14, 20))
            screen.blit(pa_surf, pa_surf.get_rect(center=play_again_rect.center))

            pygame.draw.rect(screen, (48, 54, 61), close_win_rect, border_radius=8)
            cw_surf = small_font.render("Inspect Cube (Esc)", True, TEXT_RGB)
            screen.blit(cw_surf, cw_surf.get_rect(center=close_win_rect.center))

        pygame.display.flip()

    pygame.quit()
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point for launching the Pygame 3D visualizer."""
    parser = argparse.ArgumentParser(
        prog="pocket_cube.visualizer",
        description="Launch the 3D Pygame Pocket Cube visualizer.",
    )
    parser.add_argument(
        "--algorithm",
        choices=("bibfs", "bfs", "idastar"),
        default="bibfs",
        help="Initial solver algorithm (default: bibfs).",
    )
    args = parser.parse_args(argv)
    return run_visualizer(initial_algorithm=args.algorithm)


if __name__ == "__main__":
    raise SystemExit(main())
