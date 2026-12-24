"""Structured search result model and shared verification helpers."""

from __future__ import annotations

from dataclasses import dataclass

from pocket_cube.moves import Move, apply_moves
from pocket_cube.state import CubeState, is_solved_any_orientation, solved_state


@dataclass(frozen=True)
class SearchResult:
    """Structured outcome and performance metrics from a cube search."""

    algorithm: str
    status: str
    solution: tuple[Move, ...] | None
    solution_length: int | None
    elapsed_seconds: float
    expanded_nodes: int
    generated_nodes: int
    visited_states: int
    max_frontier_size: int
    forward_visited: int | None = None
    backward_visited: int | None = None
    message: str = ""


def validate_search_limits(
    max_nodes: int | None,
    max_seconds: float | None,
) -> None:
    """Validate optional resource-limit arguments for search algorithms."""
    if max_nodes is not None:
        if isinstance(max_nodes, bool) or not isinstance(max_nodes, int):
            raise TypeError(
                f"max_nodes must be an int or None, got {type(max_nodes).__name__}."
            )
        if max_nodes <= 0:
            raise ValueError(f"max_nodes must be positive, got {max_nodes}.")

    if max_seconds is not None:
        if isinstance(max_seconds, bool) or not isinstance(max_seconds, (int, float)):
            raise TypeError(
                f"max_seconds must be a float or None, got {type(max_seconds).__name__}."
            )
        if max_seconds <= 0:
            raise ValueError(f"max_seconds must be positive, got {max_seconds}.")


def verify_solution(
    start_state: CubeState,
    solution: tuple[Move, ...],
    goal_state: CubeState | None = None,
    any_orientation: bool = False,
) -> bool:
    """Replay a solution sequence from start_state and check if it reaches a solved goal."""
    final_state = apply_moves(start_state, solution)
    if any_orientation:
        return is_solved_any_orientation(final_state)
    target = solved_state() if goal_state is None else goal_state
    return final_state == target
