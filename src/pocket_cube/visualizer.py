"""Interactive 3D Pocket Cube visualizer using Pygame (optional Milestone 9 UI)."""

from __future__ import annotations

import argparse
import math
from collections.abc import Sequence
from dataclasses import dataclass

from pocket_cube.constants import CORNER_POSITIONS, FACE_NORMALS, Vector3
from pocket_cube.geometry import STICKER_SLOTS, dot
from pocket_cube.moves import Move, apply_move
from pocket_cube.notation import format_moves
from pocket_cube.scramble import generate_scramble
from pocket_cube.search import (
    SearchResult,
    bfs_solve,
    bidirectional_bfs_solve,
    ida_star_solve,
)
from pocket_cube.state import CubeState, is_solved, solved_state

FloatVec3 = tuple[float, float, float]

STICKER_RGB: dict[str, tuple[int, int, int]] = {
    "U": (245, 245, 245),  # White
    "D": (255, 213, 0),    # Yellow
    "L": (255, 109, 0),    # Orange
    "R": (213, 0, 0),      # Red
    "F": (0, 168, 67),     # Green
    "B": (0, 81, 186),     # Blue
}

CUBIE_BODY_RGB = (22, 26, 33)
BG_RGB = (15, 19, 26)
PANEL_RGB = (24, 30, 40)
TEXT_RGB = (230, 237, 243)
MUTED_RGB = (139, 148, 158)
ACCENT_RGB = (88, 166, 255)
OK_RGB = (63, 185, 80)


def _tangents_for_normal(normal: Vector3) -> tuple[FloatVec3, FloatVec3]:
    """Return two orthonormal tangent vectors perpendicular to an axis-aligned normal."""
    nx, ny, nz = normal
    if nx != 0:
        return (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    if ny != 0:
        return (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)
    return (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)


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


def build_scene_quads(
    state: CubeState,
    yaw: float,
    pitch: float,
    center_x: float,
    center_y: float,
    active_move: Move | None = None,
    move_progress: float = 0.0,
) -> list[RenderQuad]:
    """Build and depth-sort all 3D cubie faces and sticker quads for one frame."""
    turn_axis: Vector3 | None = None
    turn_angle = 0.0
    if active_move is not None:
        turn_axis = FACE_NORMALS[active_move.face]
        target_angle = -math.pi / 2.0 if active_move.clockwise else math.pi / 2.0
        turn_angle = target_angle * move_progress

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
        quads.append(RenderQuad(points_2d=pts_2d, colour=colour, avg_z=avg_z))

    # Painter's algorithm: draw farthest (smallest z) first.
    quads.sort(key=lambda q: q.avg_z)
    return quads


_OPPOSITE_FACE: dict[str, str] = {
    "U": "D",
    "D": "U",
    "L": "R",
    "R": "L",
    "F": "B",
    "B": "F",
}


def resolve_camera_face(key_face: str, yaw: float, pitch: float) -> str:
    """Map a user-pressed face (U/D/L/R/F/B) to the cube face matching the camera view.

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

    mapping = {
        "F": front,
        "B": back,
        "R": right,
        "L": left,
        "U": up,
        "D": down,
    }
    return mapping[key_face]


def _solve_with_algorithm(state: CubeState, algorithm: str) -> SearchResult:
    if algorithm == "bfs":
        return bfs_solve(state, max_seconds=10.0)
    if algorithm == "idastar":
        return ida_star_solve(state, max_seconds=10.0)
    return bidirectional_bfs_solve(state, max_seconds=10.0)


def run_visualizer(initial_algorithm: str = "bibfs") -> int:
    """Launch the interactive Pygame 3D Pocket Cube visualizer window."""
    try:
        import pygame
    except ImportError as exc:
        raise ImportError(
            "Pygame is required for the 3D desktop visualizer. "
            "Install it with: pip install 'pygame>=2.5'"
        ) from exc

    pygame.init()
    width, height = 980, 640
    screen = pygame.display.set_mode((width, height))
    pygame.display.set_caption("Pocket Cube Solver (2x2x2) — 3D Visualizer")
    clock = pygame.time.Clock()
    title_font = pygame.font.SysFont("segoeui,arial,sans-serif", 22, bold=True)
    body_font = pygame.font.SysFont("consolas,monospace", 16)
    small_font = pygame.font.SysFont("segoeui,arial,sans-serif", 15)

    state = solved_state()
    algorithm = initial_algorithm
    yaw = -0.62
    pitch = 0.48
    dragging = False

    move_queue: list[Move] = []
    active_move: Move | None = None
    move_progress = 0.0
    turn_duration = 0.22  # seconds per animated quarter-turn

    solution_moves: list[Move] = []
    solution_index = 0
    auto_play = False
    view_relative_keys = True
    status_text = "Solved. Drag mouse to orbit; press Space to scramble."
    last_scramble_text = "-"
    last_metrics_text = "-"

    face_key_map = {
        pygame.K_u: "U",
        pygame.K_d: "D",
        pygame.K_l: "L",
        pygame.K_r: "R",
        pygame.K_f: "F",
        pygame.K_b: "B",
    }

    running = True
    while running:
        dt = clock.tick(60) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                dragging = True
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                dragging = False
            elif event.type == pygame.MOUSEMOTION and dragging:
                dx, dy = event.rel
                yaw += dx * 0.008
                pitch = max(-1.35, min(1.35, pitch + dy * 0.008))
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_v:
                    yaw, pitch = -0.62, 0.48
                elif event.key == pygame.K_c:
                    view_relative_keys = not view_relative_keys
                    mode_name = "View-Relative" if view_relative_keys else "Fixed"
                    status_text = f"Key mode: {mode_name}"
                elif event.key in (pygame.K_BACKSPACE, pygame.K_0):
                    state = solved_state()
                    move_queue.clear()
                    active_move = None
                    solution_moves.clear()
                    solution_index = 0
                    auto_play = False
                    last_scramble_text = "-"
                    last_metrics_text = "-"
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
                    scramble = generate_scramble(6)
                    state = scramble.state
                    move_queue.clear()
                    active_move = None
                    solution_moves.clear()
                    solution_index = 0
                    auto_play = False
                    last_scramble_text = format_moves(scramble.moves)
                    last_metrics_text = "-"
                    status_text = f"Scrambled (6 QTM): {last_scramble_text}"
                elif event.key == pygame.K_RETURN:
                    if active_move is None and not move_queue:
                        res = _solve_with_algorithm(state, algorithm)
                        if res.solution is not None:
                            solution_moves = list(res.solution)
                            solution_index = 0
                            auto_play = False
                            sol_str = format_moves(solution_moves) or "(already solved)"
                            last_metrics_text = (
                                f"{res.algorithm}: {res.solution_length} QTM | "
                                f"{res.elapsed_seconds:.4f}s | "
                                f"expanded={res.expanded_nodes}"
                            )
                            status_text = f"Solution: {sol_str} (Right=Step, P=Play)"
                        else:
                            status_text = f"{res.status}: {res.message}"
                elif event.key in (pygame.K_RIGHT, pygame.K_n):
                    if solution_index < len(solution_moves):
                        move_queue.append(solution_moves[solution_index])
                        solution_index += 1
                elif event.key == pygame.K_p:
                    if solution_index < len(solution_moves):
                        auto_play = not auto_play
                        status_text = (
                            "Playing solution..." if auto_play else "Playback paused."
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
                    move_queue.append(Move(target_face, cw))
                    solution_moves.clear()
                    solution_index = 0
                    auto_play = False

        # Advance active 3D turn animation or dequeue next move.
        if active_move is not None:
            move_progress += dt / turn_duration
            if move_progress >= 1.0:
                state = apply_move(state, active_move)
                active_move = None
                move_progress = 0.0
                if is_solved(state) and auto_play:
                    auto_play = False
                    status_text = "Solved!"
        elif move_queue:
            active_move = move_queue.pop(0)
            move_progress = 0.0
        elif auto_play and solution_index < len(solution_moves):
            active_move = solution_moves[solution_index]
            solution_index += 1
            move_progress = 0.0

        # Draw 3D scene on left, HUD panel on right.
        screen.fill(BG_RGB)
        cube_cx = 310.0
        cube_cy = height / 2.0
        quads = build_scene_quads(
            state,
            yaw=yaw,
            pitch=pitch,
            center_x=cube_cx,
            center_y=cube_cy,
            active_move=active_move,
            move_progress=move_progress,
        )
        for quad in quads:
            pygame.draw.polygon(screen, quad.colour, quad.points_2d)

        # HUD panel
        panel_rect = pygame.Rect(610, 20, 350, height - 40)
        pygame.draw.rect(screen, PANEL_RGB, panel_rect, border_radius=10)
        pygame.draw.rect(screen, (48, 54, 61), panel_rect, width=1, border_radius=10)

        y_cursor = 40
        screen.blit(title_font.render("2x2x2 Pocket Cube", True, TEXT_RGB), (630, y_cursor))
        y_cursor += 34

        solved_label = "SOLVED" if is_solved(state) else "SCRAMBLED"
        solved_col = OK_RGB if is_solved(state) else ACCENT_RGB
        screen.blit(
            body_font.render(f"State: {solved_label} | Algo: {algorithm}", True, solved_col),
            (630, y_cursor),
        )
        y_cursor += 28

        info_lines = [
            f"Scramble: {last_scramble_text}",
            f"Metrics:  {last_metrics_text}",
            f"Step:     {solution_index}/{len(solution_moves)}",
            f"Keys:     {'View-Relative' if view_relative_keys else 'Fixed'} (C to toggle)",
            "",
            "Controls:",
            "  Mouse Drag   Orbit 3D cube",
            "  U D L R F B  Clockwise turn",
            "  Shift + Key  Counter-CW turn (')",
            "  Space        Random 6-move scramble",
            "  Enter        Solve cube",
            "  Right / N    Step next move",
            "  P            Play / Pause solution",
            "  1 / 2 / 3    bibfs / bfs / idastar",
            "  Backspace    Reset to solved",
            "  V            Reset camera angle",
        ]
        for line in info_lines:
            col = TEXT_RGB if line.startswith(("Controls", "Scramble", "Metrics", "Step", "Keys")) else MUTED_RGB
            screen.blit(small_font.render(line, True, col), (630, y_cursor))
            y_cursor += 22

        # Status bar at bottom of HUD
        screen.blit(
            small_font.render(status_text[:44], True, ACCENT_RGB),
            (630, height - 56),
        )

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
