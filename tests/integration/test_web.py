"""Integration tests for the Pocket Cube Web UI API."""

from __future__ import annotations

from http import HTTPStatus

from pocket_cube.web import NET_INDICES, handle_api_post


def test_web_api_scramble_apply_and_solve() -> None:
    status, scramble_data = handle_api_post("/api/scramble", {"length": 4, "seed": 42})
    assert status == HTTPStatus.OK
    assert len(scramble_data["state"]) == 24
    assert scramble_data["seed"] == 42

    status, solve_data = handle_api_post(
        "/api/solve",
        {"state": scramble_data["state"], "algorithm": "bibfs"},
    )
    assert status == HTTPStatus.OK
    assert solve_data["status"] == "solved"
    assert solve_data["verified"] is True
    assert solve_data["solution_length"] <= 4

    # Re-apply the returned solution to verify it reaches solved
    status, apply_data = handle_api_post(
        "/api/apply",
        {"state": scramble_data["state"], "moves": solve_data["solution"]},
    )
    assert status == HTTPStatus.OK
    assert apply_data["is_solved"] is True


def test_web_api_benchmark_and_error_handling() -> None:
    status, bench_data = handle_api_post(
        "/api/benchmark", {"depths": [2, 3], "seed": 42}
    )
    assert status == HTTPStatus.OK
    assert len(bench_data["rows"]) == 6  # 2 depths x 3 algorithms
    assert all(row["verified"] is True for row in bench_data["rows"])

    bad_status, bad_data = handle_api_post(
        "/api/apply", {"state": None, "moves": "X2"}
    )
    assert bad_status == HTTPStatus.BAD_REQUEST
    assert "error" in bad_data


def test_net_indices_cover_all_24_stickers() -> None:
    all_indices = [idx for face_indices in NET_INDICES.values() for idx in face_indices]
    assert len(all_indices) == 24
    assert set(all_indices) == set(range(24))
