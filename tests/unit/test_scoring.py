"""Unit tests for time-based solve scoring and scoreboard persistence."""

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


def test_calculate_time_score_decreases_monotonically_with_time() -> None:
    s_fast, tier_fast = calculate_time_score(3.0)
    s_mid, tier_mid = calculate_time_score(18.0)
    s_slow, tier_slow = calculate_time_score(75.0)
    s_very_slow, _ = calculate_time_score(10000.0)

    assert tier_fast == "Grandmaster"
    assert tier_mid == "Skilled"
    assert tier_slow == "Steady"
    assert s_fast > s_mid > s_slow >= s_very_slow == 100


def test_calculate_time_score_rejects_invalid_values() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        calculate_time_score(-1.0)
    with pytest.raises(ValueError, match="finite"):
        calculate_time_score(float("inf"))
    with pytest.raises(TypeError, match="must be a number"):
        calculate_time_score(True)  # type: ignore[arg-type]


def test_record_load_summarize_and_clear_scores(tmp_path: Path) -> None:
    scores_file = tmp_path / "scores.json"
    assert load_scores(scores_file) == []
    assert summarize_scores([])["total_solves"] == 0

    for idx, t in enumerate((14.2, 9.8, 22.5, 11.1, 8.4)):
        record_solve_score(
            t,
            mode="practice" if idx % 2 else "guided",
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
    # Sorted last 5: [8.4, 9.8, 11.1, 14.2, 22.5] -> middle 3 average = (9.8+11.1+14.2)/3 = 11.7
    assert summary["ao5_seconds"] == 11.7

    clear_scores(scores_file)
    assert load_scores(scores_file) == []
