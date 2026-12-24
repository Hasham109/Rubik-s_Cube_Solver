"""Bidirectional Breadth-First Search (Bi-BFS) solver under QTM."""

from __future__ import annotations

import time
from collections import deque

from pocket_cube.moves import MOVE_ORDER, Move, apply_move, inverse_move
from pocket_cube.search.result import (
    SearchResult,
    validate_search_limits,
    verify_solution,
)
from pocket_cube.state import (
    CubeState,
    is_solved_any_orientation,
    solved_orientations,
    solved_state,
)
from pocket_cube.validation import validate_reachable_state, validate_state


def _reconstruct_joined_path(
    forward_parent: dict[CubeState, tuple[CubeState, Move] | None],
    backward_next: dict[CubeState, tuple[CubeState, Move] | None],
    meeting_state: CubeState,
) -> tuple[Move, ...]:
    """Join the forward path (start -> meeting) and backward path (meeting -> goal)."""
    forward_moves: list[Move] = []
    current = meeting_state
    while True:
        entry = forward_parent[current]
        if entry is None:
            break
        prev_state, move = entry
        forward_moves.append(move)
        current = prev_state
    forward_moves.reverse()

    backward_moves: list[Move] = []
    current = meeting_state
    while True:
        entry = backward_next[current]
        if entry is None:
            break
        next_state, move = entry
        backward_moves.append(move)
        current = next_state

    return tuple(forward_moves + backward_moves)


def bidirectional_bfs_solve(
    start_state: CubeState,
    max_nodes: int | None = None,
    max_seconds: float | None = None,
    any_orientation: bool = False,
) -> SearchResult:
    """Solve a 2x2x2 cube state using Bidirectional BFS.

    Expands one complete BFS layer at a time from whichever frontier is smaller
    (forward from ``start_state`` or backward from solved goal state(s)) and stops
    at the first intersection, guaranteeing a shortest QTM solution.

    When ``any_orientation`` is True, any of the 24 whole-cube solved orientations
    is accepted as the goal (useful for physical 2x2x2 cubes without fixed centers).
    """
    if any_orientation:
        validate_reachable_state(start_state)
    else:
        validate_state(start_state)
    validate_search_limits(max_nodes, max_seconds)

    start_time = time.perf_counter()
    goals = solved_orientations() if any_orientation else (solved_state(),)
    already_solved = (
        is_solved_any_orientation(start_state)
        if any_orientation
        else start_state == goals[0]
    )

    if already_solved:
        return SearchResult(
            algorithm="bidirectional_bfs",
            status="already_solved",
            solution=(),
            solution_length=0,
            elapsed_seconds=time.perf_counter() - start_time,
            expanded_nodes=0,
            generated_nodes=0,
            visited_states=1,
            max_frontier_size=0,
            forward_visited=1,
            backward_visited=len(goals),
            message="Cube is already in the solved state.",
        )

    forward_frontier: deque[CubeState] = deque([start_state])
    backward_frontier: deque[CubeState] = deque(goals)
    forward_parent: dict[CubeState, tuple[CubeState, Move] | None] = {start_state: None}
    backward_next: dict[CubeState, tuple[CubeState, Move] | None] = {
        goal_state: None for goal_state in goals
    }

    expanded_nodes = 0
    generated_nodes = 0
    max_frontier_size = 1 + len(goals)

    def _limit_result(message: str, elapsed: float) -> SearchResult:
        return SearchResult(
            algorithm="bidirectional_bfs",
            status="limit_reached",
            solution=None,
            solution_length=None,
            elapsed_seconds=elapsed,
            expanded_nodes=expanded_nodes,
            generated_nodes=generated_nodes,
            visited_states=len(forward_parent) + len(backward_next),
            max_frontier_size=max_frontier_size,
            forward_visited=len(forward_parent),
            backward_visited=len(backward_next),
            message=message,
        )

    while forward_frontier and backward_frontier:
        expand_forward = len(forward_frontier) <= len(backward_frontier)
        active_frontier = forward_frontier if expand_forward else backward_frontier
        layer_size = len(active_frontier)

        for _ in range(layer_size):
            elapsed = time.perf_counter() - start_time
            if max_seconds is not None and elapsed >= max_seconds:
                return _limit_result(f"Time limit of {max_seconds}s reached.", elapsed)

            if max_nodes is not None and expanded_nodes >= max_nodes:
                return _limit_result(
                    f"Node expansion limit of {max_nodes} reached.", elapsed
                )

            current = active_frontier.popleft()
            expanded_nodes += 1

            for move in MOVE_ORDER:
                neighbour = apply_move(current, move)
                generated_nodes += 1

                if expand_forward:
                    if neighbour in forward_parent:
                        continue
                    forward_parent[neighbour] = (current, move)
                    if neighbour in backward_next:
                        solution = _reconstruct_joined_path(
                            forward_parent, backward_next, neighbour
                        )
                        if not verify_solution(
                            start_state, solution, any_orientation=any_orientation
                        ):
                            raise RuntimeError(
                                "Bidirectional BFS reconstructed an invalid solution."
                            )
                        return SearchResult(
                            algorithm="bidirectional_bfs",
                            status="solved",
                            solution=solution,
                            solution_length=len(solution),
                            elapsed_seconds=time.perf_counter() - start_time,
                            expanded_nodes=expanded_nodes,
                            generated_nodes=generated_nodes,
                            # Disjoint until meeting_state, which is in both maps.
                            visited_states=len(forward_parent) + len(backward_next) - 1,
                            max_frontier_size=max_frontier_size,
                            forward_visited=len(forward_parent),
                            backward_visited=len(backward_next),
                        )
                    forward_frontier.append(neighbour)
                else:
                    if neighbour in backward_next:
                        continue
                    # Store inverse move so following backward_next moves toward goal.
                    backward_next[neighbour] = (current, inverse_move(move))
                    if neighbour in forward_parent:
                        solution = _reconstruct_joined_path(
                            forward_parent, backward_next, neighbour
                        )
                        if not verify_solution(
                            start_state, solution, any_orientation=any_orientation
                        ):
                            raise RuntimeError(
                                "Bidirectional BFS reconstructed an invalid solution."
                            )
                        return SearchResult(
                            algorithm="bidirectional_bfs",
                            status="solved",
                            solution=solution,
                            solution_length=len(solution),
                            elapsed_seconds=time.perf_counter() - start_time,
                            expanded_nodes=expanded_nodes,
                            generated_nodes=generated_nodes,
                            visited_states=len(forward_parent) + len(backward_next) - 1,
                            max_frontier_size=max_frontier_size,
                            forward_visited=len(forward_parent),
                            backward_visited=len(backward_next),
                        )
                    backward_frontier.append(neighbour)

                total_frontier = len(forward_frontier) + len(backward_frontier)
                if total_frontier > max_frontier_size:
                    max_frontier_size = total_frontier

    return SearchResult(
        algorithm="bidirectional_bfs",
        status="not_found",
        solution=None,
        solution_length=None,
        elapsed_seconds=time.perf_counter() - start_time,
        expanded_nodes=expanded_nodes,
        generated_nodes=generated_nodes,
        visited_states=len(forward_parent) + len(backward_next),
        max_frontier_size=max_frontier_size,
        forward_visited=len(forward_parent),
        backward_visited=len(backward_next),
        message="Search frontier exhausted without reaching solved state.",
    )
