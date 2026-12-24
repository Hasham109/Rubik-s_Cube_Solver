"""Integration tests for Pocket Cube search algorithms."""

from __future__ import annotations

import pytest

from pocket_cube.moves import MOVE_ORDER, Move, apply_moves, inverse_move
from pocket_cube.notation import parse_scramble
from pocket_cube.scramble import generate_scramble
from pocket_cube.search import (
    SearchResult,
    bfs_solve,
    bidirectional_bfs_solve,
    corner_manhattan_heuristic,
    ida_star_solve,
    verify_solution,
)
from pocket_cube.state import is_solved_any_orientation, solved_orientations, solved_state


def test_bfs_already_solved() -> None:
    start = solved_state()
    result = bfs_solve(start)
    assert isinstance(result, SearchResult)
    assert result.algorithm == "bfs"
    assert result.status == "already_solved"
    assert result.solution == ()
    assert result.solution_length == 0
    assert result.expanded_nodes == 0
    assert result.visited_states == 1


def test_bfs_solves_all_one_move_scrambles() -> None:
    for move in MOVE_ORDER:
        start = apply_moves(solved_state(), (move,))
        result = bfs_solve(start)
        assert result.status == "solved"
        assert result.solution == (inverse_move(move),)
        assert result.solution_length == 1
        assert verify_solution(start, result.solution)


def test_bfs_solves_shallow_scrambles_and_does_not_mutate_input() -> None:
    for scramble_str in ("R U", "R U F'", "U2 R", "R U' F L'"):
        moves = parse_scramble(scramble_str)
        start = apply_moves(solved_state(), moves)
        snapshot = tuple(start)

        result = bfs_solve(start)
        assert result.status == "solved"
        assert result.solution is not None
        assert result.solution_length == len(result.solution)
        assert result.solution_length <= len(moves)
        assert verify_solution(start, result.solution)
        assert start == snapshot


def test_bfs_solves_seeded_scramble() -> None:
    scramble = generate_scramble(4, seed=42)
    result = bfs_solve(scramble.state)
    assert result.status == "solved"
    assert result.solution is not None
    assert result.solution_length <= 4
    assert verify_solution(scramble.state, result.solution)


def test_bfs_respects_max_nodes_limit() -> None:
    scramble = generate_scramble(4, seed=42)
    result = bfs_solve(scramble.state, max_nodes=2)
    assert result.status == "limit_reached"
    assert result.solution is None
    assert result.solution_length is None
    assert result.expanded_nodes == 2
    assert "Node expansion limit" in result.message


def test_bfs_respects_max_seconds_limit() -> None:
    scramble = generate_scramble(5, seed=7)
    result = bfs_solve(scramble.state, max_seconds=1e-9)
    assert result.status == "limit_reached"
    assert result.solution is None
    assert "Time limit" in result.message


def test_bfs_rejects_invalid_limits() -> None:
    start = solved_state()
    with pytest.raises(ValueError, match="max_nodes must be positive"):
        bfs_solve(start, max_nodes=0)
    with pytest.raises(ValueError, match="max_seconds must be positive"):
        bfs_solve(start, max_seconds=-1.0)


def test_bibfs_already_solved() -> None:
    start = solved_state()
    result = bidirectional_bfs_solve(start)
    assert result.algorithm == "bidirectional_bfs"
    assert result.status == "already_solved"
    assert result.solution == ()
    assert result.solution_length == 0
    assert result.forward_visited == 1
    assert result.backward_visited == 1


def test_bibfs_solves_all_one_move_scrambles() -> None:
    for move in MOVE_ORDER:
        start = apply_moves(solved_state(), (move,))
        result = bidirectional_bfs_solve(start)
        assert result.status == "solved"
        assert result.solution == (inverse_move(move),)
        assert result.solution_length == 1
        assert verify_solution(start, result.solution)


@pytest.mark.parametrize(
    "scramble_str",
    [
        "R U",
        "R U F'",
        "U2 R",
        "R U' F L'",
        "F R' U2 D",
    ],
)
def test_bfs_and_bibfs_agree_on_optimal_length(scramble_str: str) -> None:
    moves = parse_scramble(scramble_str)
    start = apply_moves(solved_state(), moves)
    snapshot = tuple(start)

    bfs_result = bfs_solve(start)
    bibfs_result = bidirectional_bfs_solve(start)

    assert bfs_result.status == "solved"
    assert bibfs_result.status == "solved"
    assert bfs_result.solution is not None
    assert bibfs_result.solution is not None
    assert bfs_result.solution_length == bibfs_result.solution_length
    assert verify_solution(start, bfs_result.solution)
    assert verify_solution(start, bibfs_result.solution)
    assert start == snapshot


@pytest.mark.parametrize("seed", [1, 7, 42])
def test_bfs_and_bibfs_agree_on_seeded_depth_4_scrambles(seed: int) -> None:
    scramble = generate_scramble(4, seed=seed)
    bfs_result = bfs_solve(scramble.state)
    bibfs_result = bidirectional_bfs_solve(scramble.state)

    assert bfs_result.status == "solved"
    assert bibfs_result.status == "solved"
    assert bfs_result.solution is not None
    assert bibfs_result.solution is not None
    assert bfs_result.solution_length == bibfs_result.solution_length
    assert verify_solution(scramble.state, bibfs_result.solution)
    assert bibfs_result.forward_visited is not None
    assert bibfs_result.backward_visited is not None


def test_bibfs_solves_deeper_seeded_scramble() -> None:
    scramble = generate_scramble(8, seed=42)
    result = bidirectional_bfs_solve(scramble.state, max_seconds=10.0)
    assert result.status == "solved"
    assert result.solution is not None
    assert result.solution_length <= 8
    assert verify_solution(scramble.state, result.solution)


def test_bibfs_respects_max_nodes_and_max_seconds() -> None:
    scramble = generate_scramble(6, seed=42)
    node_limited = bidirectional_bfs_solve(scramble.state, max_nodes=2)
    assert node_limited.status == "limit_reached"
    assert node_limited.solution is None
    assert node_limited.expanded_nodes == 2
    assert "Node expansion limit" in node_limited.message

    time_limited = bidirectional_bfs_solve(scramble.state, max_seconds=1e-9)
    assert time_limited.status == "limit_reached"
    assert time_limited.solution is None
    assert "Time limit" in time_limited.message


def test_bibfs_rejects_invalid_limits() -> None:
    start = solved_state()
    with pytest.raises(ValueError, match="max_nodes must be positive"):
        bidirectional_bfs_solve(start, max_nodes=0)
    with pytest.raises(ValueError, match="max_seconds must be positive"):
        bidirectional_bfs_solve(start, max_seconds=0.0)


def test_ida_star_already_solved_and_heuristic() -> None:
    start = solved_state()
    assert corner_manhattan_heuristic(start) == 0
    result = ida_star_solve(start)
    assert result.algorithm == "ida_star"
    assert result.status == "already_solved"
    assert result.solution == ()
    assert result.solution_length == 0


def test_ida_star_solves_all_one_move_scrambles() -> None:
    for move in MOVE_ORDER:
        start = apply_moves(solved_state(), (move,))
        result = ida_star_solve(start)
        assert result.status == "solved"
        assert result.solution == (inverse_move(move),)
        assert result.solution_length == 1
        assert verify_solution(start, result.solution)


@pytest.mark.parametrize("seed", [1, 7, 42])
def test_ida_star_agrees_with_bfs_and_bibfs_on_depth_4(seed: int) -> None:
    scramble = generate_scramble(4, seed=seed)
    bfs_result = bfs_solve(scramble.state)
    ida_result = ida_star_solve(scramble.state)

    assert bfs_result.status == "solved"
    assert ida_result.status == "solved"
    assert ida_result.solution is not None
    assert ida_result.solution_length == bfs_result.solution_length
    assert corner_manhattan_heuristic(scramble.state) <= ida_result.solution_length
    assert verify_solution(scramble.state, ida_result.solution)


def test_ida_star_respects_limits() -> None:
    scramble = generate_scramble(6, seed=42)
    node_limited = ida_star_solve(scramble.state, max_nodes=2)
    assert node_limited.status == "limit_reached"
    assert node_limited.solution is None

    time_limited = ida_star_solve(scramble.state, max_seconds=1e-9)
    assert time_limited.status == "limit_reached"
    assert time_limited.solution is None


def test_bibfs_any_orientation_solves_rotated_solved_state_in_zero_moves() -> None:
    rotated_goal = solved_orientations()[5]
    result = bidirectional_bfs_solve(rotated_goal, any_orientation=True)
    assert result.status == "already_solved"
    assert result.solution == ()
    assert result.solution_length == 0


def test_bibfs_any_orientation_and_ida_star_solve_deep_scramble() -> None:
    scramble = generate_scramble(12, seed=42)
    bibfs_any = bidirectional_bfs_solve(
        scramble.state, any_orientation=True, max_seconds=5.0
    )
    assert bibfs_any.status == "solved"
    assert bibfs_any.solution is not None
    assert verify_solution(scramble.state, bibfs_any.solution, any_orientation=True)
    assert is_solved_any_orientation(apply_moves(scramble.state, bibfs_any.solution))

    ida_res = ida_star_solve(scramble.state, max_seconds=5.0)
    assert ida_res.status == "solved"
    assert ida_res.solution is not None
    assert verify_solution(scramble.state, ida_res.solution)
