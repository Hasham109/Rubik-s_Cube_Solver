"""Integration tests for the Pocket Cube Web UI API."""

from __future__ import annotations

from http import HTTPStatus
from pathlib import Path

from pocket_cube.geometry import CORNER_CYCLIC_INDICES
from pocket_cube.state import solved_state
from pocket_cube.web import NET_INDICES, handle_api_get, handle_api_post


def test_web_api_scramble_apply_and_solve() -> None:
    status, scramble_data = handle_api_post("/api/scramble", {"length": 4, "seed": 42})
    assert status == HTTPStatus.OK
    assert len(scramble_data["state"]) == 24
    assert scramble_data["seed"] == 42
    assert scramble_data["analysis"]["is_physically_solvable"] is True

    status, solve_data = handle_api_post(
        "/api/solve",
        {"state": scramble_data["state"], "algorithm": "bibfs"},
    )
    assert status == HTTPStatus.OK
    assert solve_data["status"] == "solved"
    assert solve_data["verified"] is True
    assert solve_data["solution_length"] <= 4
    assert len(solve_data["steps"]) >= 1

    # Re-apply the returned solution to verify it reaches solved
    status, apply_data = handle_api_post(
        "/api/apply",
        {"state": scramble_data["state"], "moves": solve_data["solution"]},
    )
    assert status == HTTPStatus.OK
    assert apply_data["is_solved"] is True


def test_web_api_analyze_catches_twisted_corner_and_solve_rejects_it() -> None:
    twisted = list(solved_state())
    _, (i0, i1, i2) = CORNER_CYCLIC_INDICES[0]
    twisted[i0], twisted[i1], twisted[i2] = twisted[i1], twisted[i2], twisted[i0]

    status, analyze_data = handle_api_post("/api/analyze", {"state": twisted})
    assert status == HTTPStatus.OK
    assert analyze_data["analysis"]["is_structurally_valid"] is True
    assert analyze_data["analysis"]["is_physically_solvable"] is False
    assert "corner twist sum" in analyze_data["analysis"]["error_message"]

    bad_solve_status, bad_solve_data = handle_api_post(
        "/api/solve", {"state": twisted, "algorithm": "bibfs"}
    )
    assert bad_solve_status == HTTPStatus.BAD_REQUEST
    assert "corner twist sum" in bad_solve_data["error"]


def test_web_api_scores_lifecycle(tmp_path: Path) -> None:
    scores_file = tmp_path / "scores.json"
    get_status, empty_data = handle_api_get("/api/scores", scores_path=scores_file)
    assert get_status == HTTPStatus.OK
    assert empty_data["summary"]["total_solves"] == 0

    post_status, saved = handle_api_post(
        "/api/scores",
        {
            "elapsed_seconds": 8.5,
            "mode": "guided",
            "scramble_length": 6,
            "solution_length": 5,
            "scramble": "R U F' L D' B",
        },
        scores_path=scores_file,
    )
    assert post_status == HTTPStatus.OK
    assert saved["record"]["tier"] == "Speedcuber"
    assert saved["summary"]["total_solves"] == 1
    assert saved["summary"]["best_time_seconds"] == 8.5

    clear_status, cleared = handle_api_post(
        "/api/scores/clear", {}, scores_path=scores_file
    )
    assert clear_status == HTTPStatus.OK
    assert cleared["summary"]["total_solves"] == 0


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
