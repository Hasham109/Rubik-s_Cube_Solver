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


@dataclass(frozen=True)
class ScoreRecord:
    """A recorded cube solve scored inversely by solve time."""

    elapsed_seconds: float
    score: int
    tier: str
    source: str
    scramble_length: int
    solution_length: int | None
    scramble: str
    recorded_at: str


def calculate_time_score(
    elapsed_seconds: float,
    reference_seconds: float = 10.0,
) -> tuple[int, str]:
    """Compute a time-based score and skill tier using an inverse time ratio.

    Formula:
        score = max(100, round(10000 * (reference_seconds / (reference_seconds + elapsed_seconds))))

    A user who solves in less time gets a larger ratio and therefore a higher
    score than a user who takes more time.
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
    if isinstance(reference_seconds, bool) or not isinstance(
        reference_seconds, (int, float)
    ):
        raise TypeError("reference_seconds must be a number.")
    if not math.isfinite(reference_seconds) or reference_seconds <= 0:
        raise ValueError("reference_seconds must be positive and finite.")

    time_ratio = float(reference_seconds) / (
        float(reference_seconds) + float(elapsed_seconds)
    )
    score = max(100, round(10000.0 * time_ratio))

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
                source=str(item.get("source", "pygame")),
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
    source: str = "pygame",
    scramble_length: int = 0,
    solution_length: int | None = None,
    scramble: str = "",
    path: Path = DEFAULT_SCORES_PATH,
) -> ScoreRecord:
    """Calculate, persist, and return a new time-based ScoreRecord."""
    if isinstance(scramble_length, bool) or not isinstance(scramble_length, int):
        raise TypeError("scramble_length must be an int.")
    if scramble_length < 0:
        raise ValueError(f"scramble_length must be non-negative, got {scramble_length}.")

    score, tier = calculate_time_score(elapsed_seconds)
    record = ScoreRecord(
        elapsed_seconds=round(float(elapsed_seconds), 3),
        score=score,
        tier=tier,
        source=source,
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
