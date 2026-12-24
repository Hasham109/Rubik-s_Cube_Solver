"""Time-based solve scoring and local scoreboard persistence."""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_SCORES_PATH = Path("benchmarks/scores.json")
VALID_SOLVE_MODES = ("guided", "practice")


@dataclass(frozen=True)
class ScoreRecord:
    """A recorded user cube solve with time-based score and tier."""

    elapsed_seconds: float
    score: int
    tier: str
    mode: str
    scramble_length: int
    solution_length: int | None
    scramble: str
    recorded_at: str


def calculate_time_score(elapsed_seconds: float) -> tuple[int, str]:
    """Compute a time-based solve score (100..10000) and skill tier.

    Faster solve times yield higher scores via:
        score = max(100, round(10000 / (1 + elapsed_seconds / 10)))
    """
    if isinstance(elapsed_seconds, bool) or not isinstance(
        elapsed_seconds, (int, float)
    ):
        raise TypeError(
            f"elapsed_seconds must be a number, got {type(elapsed_seconds).__name__}."
        )
    if not math.isfinite(elapsed_seconds) or elapsed_seconds < 0:
        raise ValueError(
            f"elapsed_seconds must be finite and non-negative, got {elapsed_seconds}."
        )

    score = max(100, round(10000.0 / (1.0 + float(elapsed_seconds) / 10.0)))

    if elapsed_seconds <= 5.0:
        tier = "Grandmaster"
    elif elapsed_seconds <= 12.0:
        tier = "Speedcuber"
    elif elapsed_seconds <= 25.0:
        tier = "Skilled"
    elif elapsed_seconds <= 60.0:
        tier = "Learner"
    else:
        tier = "Steady"

    return score, tier


def load_scores(path: Path = DEFAULT_SCORES_PATH) -> list[ScoreRecord]:
    """Load saved solve score records from a JSON file."""
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        return []
    records: list[ScoreRecord] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        records.append(
            ScoreRecord(
                elapsed_seconds=float(item["elapsed_seconds"]),
                score=int(item["score"]),
                tier=str(item["tier"]),
                mode=str(item.get("mode", "guided")),
                scramble_length=int(item.get("scramble_length", 0)),
                solution_length=(
                    None
                    if item.get("solution_length") is None
                    else int(item["solution_length"])
                ),
                scramble=str(item.get("scramble", "")),
                recorded_at=str(item.get("recorded_at", "")),
            )
        )
    return records


def record_solve_score(
    elapsed_seconds: float,
    *,
    mode: str = "guided",
    scramble_length: int = 0,
    solution_length: int | None = None,
    scramble: str = "",
    path: Path = DEFAULT_SCORES_PATH,
) -> ScoreRecord:
    """Calculate, persist, and return a new time-based solve ScoreRecord."""
    if mode not in VALID_SOLVE_MODES:
        raise ValueError(
            f"Unsupported solve mode {mode!r}; expected one of {VALID_SOLVE_MODES}."
        )
    if isinstance(scramble_length, bool) or not isinstance(scramble_length, int):
        raise TypeError("scramble_length must be an int.")
    if scramble_length < 0:
        raise ValueError(f"scramble_length must be non-negative, got {scramble_length}.")

    score, tier = calculate_time_score(elapsed_seconds)
    record = ScoreRecord(
        elapsed_seconds=round(float(elapsed_seconds), 3),
        score=score,
        tier=tier,
        mode=mode,
        scramble_length=scramble_length,
        solution_length=solution_length,
        scramble=scramble,
        recorded_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )

    records = load_scores(path)
    records.append(record)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps([asdict(r) for r in records], indent=2),
        encoding="utf-8",
    )
    return record


def summarize_scores(records: Sequence[ScoreRecord]) -> dict[str, Any]:
    """Compute scoreboard summary statistics (best time, best score, mean, Ao5)."""
    if not records:
        return {
            "total_solves": 0,
            "best_time_seconds": None,
            "best_score": None,
            "average_time_seconds": None,
            "ao5_seconds": None,
        }

    times = [r.elapsed_seconds for r in records]
    ao5: float | None = None
    if len(times) >= 5:
        last_five = sorted(times[-5:])
        ao5 = round(sum(last_five[1:4]) / 3.0, 3)

    return {
        "total_solves": len(records),
        "best_time_seconds": round(min(times), 3),
        "best_score": max(r.score for r in records),
        "average_time_seconds": round(sum(times) / len(times), 3),
        "ao5_seconds": ao5,
    }


def clear_scores(path: Path = DEFAULT_SCORES_PATH) -> None:
    """Remove persisted score records if the file exists."""
    if path.exists():
        path.unlink()
