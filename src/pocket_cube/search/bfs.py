"""Ordinary Breadth-First Search (BFS) baseline solver under QTM."""

from __future__ import annotations

import time
from collections import deque

from pocket_cube.moves import MOVE_ORDER, Move, apply_move
from pocket_cube.search.result import (
    SearchResult,
    validate_search_limits,
    verify_solution,
)
from pocket_cube.state import CubeState, solved_state
from pocket_cube.validation import validate_state


def _reconstruct_path(
    parent: dict[CubeState, tuple[CubeState, Move] | None],
    goal_state: CubeState,
) -> tuple[Move, ...]:
    """Walk parent pointers from goal_state back to start and reverse."""
    moves: list[Move] = []
    current = goal_state
    while True:
        entry = parent[current]
        if entry is None:
            break
        prev_state, move = entry
        moves.append(move)
        current = prev_state
    moves.reverse()
    return tuple(moves)


def bfs_solve(
    start_state: CubeState,
    max_nodes: int | None = None,
    max_seconds: float | None = None,
) -> SearchResult:
    """Solve a 2x2x2 cube state using ordinary FIFO Breadth-First Search.

    Returns a shortest QTM move sequence when the search completes without
    hitting ``max_nodes`` or ``max_seconds``.
    """
    validate_state(start_state)
    validate_search_limits(max_nodes, max_seconds)

    start_time = time.perf_counter()
    goal = solved_state()

    if start_state == goal:
        return SearchResult(
            algorithm="bfs",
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

    frontier: deque[CubeState] = deque([start_state])
    parent: dict[CubeState, tuple[CubeState, Move] | None] = {start_state: None}
    expanded_nodes = 0
    generated_nodes = 0
    max_frontier_size = 1

    while frontier:
        elapsed = time.perf_counter() - start_time
        if max_seconds is not None and elapsed >= max_seconds:
            return SearchResult(
                algorithm="bfs",
                status="limit_reached",
                solution=None,
                solution_length=None,
                elapsed_seconds=elapsed,
                expanded_nodes=expanded_nodes,
                generated_nodes=generated_nodes,
                visited_states=len(parent),
                max_frontier_size=max_frontier_size,
                message=f"Time limit of {max_seconds}s reached.",
            )

        if max_nodes is not None and expanded_nodes >= max_nodes:
            return SearchResult(
                algorithm="bfs",
                status="limit_reached",
                solution=None,
                solution_length=None,
                elapsed_seconds=elapsed,
                expanded_nodes=expanded_nodes,
                generated_nodes=generated_nodes,
                visited_states=len(parent),
                max_frontier_size=max_frontier_size,
                message=f"Node expansion limit of {max_nodes} reached.",
            )

        current = frontier.popleft()
        expanded_nodes += 1

        for move in MOVE_ORDER:
            neighbour = apply_move(current, move)
            generated_nodes += 1

            if neighbour not in parent:
                parent[neighbour] = (current, move)
                if neighbour == goal:
                    solution = _reconstruct_path(parent, goal)
                    if not verify_solution(start_state, solution, goal):
                        raise RuntimeError("BFS reconstructed an invalid solution.")
                    return SearchResult(
                        algorithm="bfs",
                        status="solved",
                        solution=solution,
                        solution_length=len(solution),
                        elapsed_seconds=time.perf_counter() - start_time,
                        expanded_nodes=expanded_nodes,
                        generated_nodes=generated_nodes,
                        visited_states=len(parent),
                        max_frontier_size=max_frontier_size,
                    )
                frontier.append(neighbour)
                if len(frontier) > max_frontier_size:
                    max_frontier_size = len(frontier)

    return SearchResult(
        algorithm="bfs",
        status="not_found",
        solution=None,
        solution_length=None,
        elapsed_seconds=time.perf_counter() - start_time,
        expanded_nodes=expanded_nodes,
        generated_nodes=generated_nodes,
        visited_states=len(parent),
        max_frontier_size=max_frontier_size,
        message="Search frontier exhausted without reaching solved state.",
    )
