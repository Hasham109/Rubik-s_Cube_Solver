"""Unit tests for time-ratio solve scoring and scoreboard persistence."""

from __future__ import annotations

from pathlib import Path

import pytest

from pocket_cube.scoring import (
    calculate_time_score,
    clear_scores,
    load_scores,
    record_solve_score,
    summarize_scores,
)


def test_less_solve_time_yields_strictly_higher_score() -> None:
    fast_score, fast_tier = calculate_time_score(4.0)
    medium_score, medium_tier = calculate_time_score(15.0)
    slow_score, slow_tier = calculate_time_score(45.0)
    very_slow_score, _ = calculate_time_score(5000.0)

    assert fast_tier == "Grandmaster"
    assert medium_tier == "Skilled"
    assert slow_tier == "Learner"
    assert fast_score > medium_score > slow_score >= very_slow_score == 100


def test_calculate_time_score_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        calculate_time_score(-2.0)
    with pytest.raises(ValueError, match="finite"):
        calculate_time_score(float("nan"))
    with pytest.raises(TypeError, match="must be a number"):
        calculate_time_score(False)  # type: ignore[arg-type]


def test_record_load_summarize_and_clear_scores(tmp_path: Path) -> None:
    scores_file = tmp_path / "scores.json"
    assert load_scores(scores_file) == []
    assert summarize_scores([])["total_solves"] == 0

    for idx, t in enumerate((14.2, 9.8, 22.5, 11.1, 8.4)):
        record_solve_score(
            t,
            source="cli" if idx % 2 else "pygame",
            scramble_length=6,
            solution_length=6,
            scramble="R U F' L D' B",
            path=scores_file,
        )

    loaded = load_scores(scores_file)
    assert len(loaded) == 5
    summary = summarize_scores(loaded)
    assert summary["total_solves"] == 5
    assert summary["best_time_seconds"] == 8.4
    assert summary["best_score"] == calculate_time_score(8.4)[0]
    assert summary["ao5_seconds"] == 11.7

    clear_scores(scores_file)
    assert load_scores(scores_file) == []
