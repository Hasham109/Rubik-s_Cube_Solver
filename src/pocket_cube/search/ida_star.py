"""Iterative Deepening A* (IDA*) solver with an admissible 3D corner heuristic."""

from __future__ import annotations

import time

from pocket_cube.constants import CORNER_POSITIONS, FACE_NORMALS, Vector3
from pocket_cube.geometry import STICKER_INDEX
from pocket_cube.moves import MOVE_ORDER, Move, apply_move, inverse_move
from pocket_cube.search.result import (
    SearchResult,
    validate_search_limits,
    verify_solution,
)
from pocket_cube.state import CubeState, solved_state
from pocket_cube.validation import validate_state


def _build_corner_sticker_triples() -> tuple[tuple[Vector3, tuple[int, int, int]], ...]:
    """Map each corner position to its 3 sticker indices (x-face, y-face, z-face)."""
    triples: list[tuple[Vector3, tuple[int, int, int]]] = []
    for pos in CORNER_POSITIONS:
        x, y, z = pos
        x_idx = STICKER_INDEX[(pos, FACE_NORMALS["R" if x == 1 else "L"])]
        y_idx = STICKER_INDEX[(pos, FACE_NORMALS["U" if y == 1 else "D"])]
        z_idx = STICKER_INDEX[(pos, FACE_NORMALS["F" if z == 1 else "B"])]
        triples.append((pos, (x_idx, y_idx, z_idx)))
    return tuple(triples)


_CORNER_TRIPLES = _build_corner_sticker_triples()

# Maps a sorted 3-colour corner signature to its solved home position (x, y, z).
_HOME_BY_COLOURS: dict[tuple[str, str, str], Vector3] = {
    tuple(sorted((solved_state()[i], solved_state()[j], solved_state()[k]))): pos  # type: ignore[misc]
    for pos, (i, j, k) in _CORNER_TRIPLES
}


def corner_manhattan_heuristic(state: CubeState) -> int:
    """Admissible QTM lower bound based on 3D corner Manhattan distances.

    Each quarter-turn moves 4 corners and changes at most 1 coordinate (+1 <-> -1)
    per moved corner, reducing the sum of 3D corner Manhattan distances by at most 4.
    Therefore ceil(total_manhattan / 4) never overestimates the optimal QTM cost.
    """
    total_manhattan = 0
    for pos, (i, j, k) in _CORNER_TRIPLES:
        signature = tuple(sorted((state[i], state[j], state[k])))
        home = _HOME_BY_COLOURS.get(signature)  # type: ignore[arg-type]
        if home is None:
            # Fallback if a non-standard sticker tuple is passed.
            return 0
        total_manhattan += (
            (pos[0] != home[0]) + (pos[1] != home[1]) + (pos[2] != home[2])
        )
    return (total_manhattan + 3) // 4


class _LimitReached(Exception):
    """Internal control-flow signal when IDA* hits a node or time limit."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def ida_star_solve(
    start_state: CubeState,
    max_nodes: int | None = None,
    max_seconds: float | None = None,
) -> SearchResult:
    """Solve a 2x2x2 cube state using Iterative Deepening A* (IDA*) under QTM.

    Uses ``corner_manhattan_heuristic`` as an admissible lower bound and prunes
    immediate inverse moves and 3-in-a-row identical quarter-turns.
    """
    validate_state(start_state)
    validate_search_limits(max_nodes, max_seconds)

    start_time = time.perf_counter()
    goal = solved_state()

    if start_state == goal:
        return SearchResult(
            algorithm="ida_star",
            status="already_solved",
            solution=(),
            solution_length=0,
            elapsed_seconds=time.perf_counter() - start_time,
            expanded_nodes=0,
            generated_nodes=0,
            visited_states=1,
            max_frontier_size=0,
            message="Cube is already in the solved state.",
        )

    expanded_nodes = 0
    generated_nodes = 0
    max_depth_seen = 0
    path: list[Move] = []
    bound = corner_manhattan_heuristic(start_state)

    def _dfs(state: CubeState, g: int, current_bound: int) -> int | None:
        nonlocal expanded_nodes, generated_nodes, max_depth_seen

        if g > max_depth_seen:
            max_depth_seen = g

        elapsed = time.perf_counter() - start_time
        if max_seconds is not None and elapsed >= max_seconds:
            raise _LimitReached(f"Time limit of {max_seconds}s reached.")
        if max_nodes is not None and expanded_nodes >= max_nodes:
            raise _LimitReached(f"Node expansion limit of {max_nodes} reached.")

        f = g + corner_manhattan_heuristic(state)
        if f > current_bound:
            return f

        if state == goal:
            return -1  # Found signal

        expanded_nodes += 1
        min_exceeded: int | None = None
        last_move = path[-1] if path else None
        second_last_move = path[-2] if len(path) >= 2 else None

        for move in MOVE_ORDER:
            # Prune immediate inverse (e.g. R followed by R')
            if last_move is not None and move == inverse_move(last_move):
                continue
            # Prune 3 identical quarter-turns in a row (equivalent to 1 inverse turn)
            if (
                last_move is not None
                and second_last_move is not None
                and move == last_move == second_last_move
            ):
                continue

            neighbour = apply_move(state, move)
            generated_nodes += 1
            path.append(move)

            result_bound = _dfs(neighbour, g + 1, current_bound)
            if result_bound == -1:
                return -1
            if result_bound is not None:
                if min_exceeded is None or result_bound < min_exceeded:
                    min_exceeded = result_bound

            path.pop()

        return min_exceeded

    try:
        while True:
            outcome = _dfs(start_state, 0, bound)
            if outcome == -1:
                solution = tuple(path)
                if not verify_solution(start_state, solution, goal):
                    raise RuntimeError("IDA* reconstructed an invalid solution.")
                return SearchResult(
                    algorithm="ida_star",
                    status="solved",
                    solution=solution,
                    solution_length=len(solution),
                    elapsed_seconds=time.perf_counter() - start_time,
                    expanded_nodes=expanded_nodes,
                    generated_nodes=generated_nodes,
                    visited_states=expanded_nodes,
                    max_frontier_size=max_depth_seen,
                )
            if outcome is None:
                return SearchResult(
                    algorithm="ida_star",
                    status="not_found",
                    solution=None,
                    solution_length=None,
                    elapsed_seconds=time.perf_counter() - start_time,
                    expanded_nodes=expanded_nodes,
                    generated_nodes=generated_nodes,
                    visited_states=expanded_nodes,
                    max_frontier_size=max_depth_seen,
                    message="IDA* exhausted search bounds without finding a solution.",
                )
            bound = outcome
    except _LimitReached as exc:
        return SearchResult(
            algorithm="ida_star",
            status="limit_reached",
            solution=None,
            solution_length=None,
            elapsed_seconds=time.perf_counter() - start_time,
            expanded_nodes=expanded_nodes,
            generated_nodes=generated_nodes,
            visited_states=expanded_nodes,
            max_frontier_size=max_depth_seen,
            message=exc.message,
        )
