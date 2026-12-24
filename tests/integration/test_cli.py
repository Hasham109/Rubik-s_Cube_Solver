"""Integration tests for the Pocket Cube CLI."""

from __future__ import annotations

import json
from pathlib import Path

from pocket_cube.cli import main
from pocket_cube.scoring import record_solve_score


def test_cli_scramble_command(capsys: object) -> None:
    exit_code = main(["scramble", "--length", "6", "--seed", "42"])
    assert exit_code == 0
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    assert "Seed:     42" in captured.out
    assert "Length:   6 QTM moves" in captured.out
    assert "State:" in captured.out


def test_cli_solve_bibfs_and_bfs(capsys: object) -> None:
    for algo in ("bibfs", "bfs", "idastar"):
        exit_code = main(
            ["solve", "--scramble", "R U F'", "--algorithm", algo]
        )
        assert exit_code == 0
        captured = capsys.readouterr()  # type: ignore[attr-defined]
        assert "Status:          solved" in captured.out
        assert "Verified:        PASSED" in captured.out
        assert "Solution length: 3 QTM moves" in captured.out


def test_cli_solve_invalid_scramble_returns_nonzero(capsys: object) -> None:
    exit_code = main(["solve", "--scramble", "R X U"])
    assert exit_code == 2
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    assert "Invalid scramble" in captured.err


def test_cli_solve_limit_reached_returns_nonzero(capsys: object) -> None:
    exit_code = main(
        ["solve", "--scramble", "R U F' L", "--algorithm", "bfs", "--max-nodes", "1"]
    )
    assert exit_code == 1
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    assert "Status:          limit_reached" in captured.out


def test_cli_benchmark_writes_json_and_csv(tmp_path: Path, capsys: object) -> None:
    json_path = tmp_path / "bench.json"
    exit_code = main(
        [
            "benchmark",
            "--depths",
            "2",
            "3",
            "--seed",
            "42",
            "--output",
            str(json_path),
        ]
    )
    assert exit_code == 0
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    assert "bfs" in captured.out
    assert "bibfs" in captured.out

    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert len(data) == 4  # 2 depths x 2 algorithms
    assert all(row["verified"] is True for row in data)

    csv_path = tmp_path / "bench.csv"
    exit_code_csv = main(
        ["benchmark", "--depths", "2", "--seed", "42", "--output", str(csv_path)]
    )
    assert exit_code_csv == 0
    assert csv_path.exists()
    assert "algorithm" in csv_path.read_text(encoding="utf-8")


def test_cli_solve_with_guide_and_any_orientation(capsys: object) -> None:
    exit_code = main(
        [
            "solve",
            "--scramble",
            "R U2 F'",
            "--algorithm",
            "bibfs",
            "--guide",
            "--any-orientation",
        ]
    )
    assert exit_code == 0
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    assert "Step-by-step guide:" in captured.out
    assert "Verified:        PASSED" in captured.out


def test_cli_scores_command(tmp_path: Path, capsys: object) -> None:
    scores_file = tmp_path / "scores.json"
    record_solve_score(
        9.25,
        mode="guided",
        scramble_length=5,
        solution_length=5,
        scramble="R U F' L D'",
        path=scores_file,
    )
    exit_code = main(["scores", "--path", str(scores_file)])
    assert exit_code == 0
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    assert "Total solves: 1" in captured.out
    assert "Best time:    9.25 s" in captured.out
    assert "Speedcuber" in captured.out
