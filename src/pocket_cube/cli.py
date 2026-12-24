"""Command-line interface for the 2x2x2 Pocket Cube Solver."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from pocket_cube.constants import FACE_ORDER
from pocket_cube.geometry import face_sticker_indices
from pocket_cube.moves import apply_moves
from pocket_cube.notation import describe_solution_steps, format_moves, parse_scramble
from pocket_cube.scoring import DEFAULT_SCORES_PATH, load_scores, summarize_scores
from pocket_cube.scramble import generate_scramble
from pocket_cube.search import (
    SearchResult,
    bfs_solve,
    bidirectional_bfs_solve,
    ida_star_solve,
    verify_solution,
)
from pocket_cube.state import CubeState, solved_state


def format_state_compact(state: CubeState) -> str:
    """Format a 24-sticker state grouped by face for readable CLI output."""
    parts: list[str] = []
    for face in FACE_ORDER:
        stickers = "".join(state[idx] for idx in face_sticker_indices(face))
        parts.append(f"{face}:{stickers}")
    return " ".join(parts)


def _run_solver(
    algorithm: str,
    start_state: CubeState,
    max_nodes: int | None,
    max_seconds: float | None,
    any_orientation: bool = False,
) -> SearchResult:
    if algorithm == "bfs":
        if any_orientation:
            raise ValueError(
                "--any-orientation is supported with Bidirectional BFS ('bibfs')."
            )
        return bfs_solve(start_state, max_nodes=max_nodes, max_seconds=max_seconds)
    if algorithm == "bibfs":
        return bidirectional_bfs_solve(
            start_state,
            max_nodes=max_nodes,
            max_seconds=max_seconds,
            any_orientation=any_orientation,
        )
    if algorithm == "idastar":
        if any_orientation:
            raise ValueError(
                "--any-orientation is supported with Bidirectional BFS ('bibfs')."
            )
        return ida_star_solve(start_state, max_nodes=max_nodes, max_seconds=max_seconds)
    raise ValueError(
        f"Unsupported algorithm {algorithm!r}; expected 'bfs', 'bibfs', or 'idastar'."
    )


def _handle_scramble(args: argparse.Namespace) -> int:
    try:
        scramble = generate_scramble(args.length, seed=args.seed)
    except (TypeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    moves_text = format_moves(scramble.moves) or "(empty)"
    print(f"Seed:     {scramble.seed}")
    print(f"Length:   {len(scramble.moves)} QTM moves")
    print(f"Scramble: {moves_text}")
    print(f"State:    {format_state_compact(scramble.state)}")
    return 0


def _handle_solve(args: argparse.Namespace) -> int:
    try:
        scramble_moves = parse_scramble(args.scramble)
    except (TypeError, ValueError) as exc:
        print(f"Invalid scramble: {exc}", file=sys.stderr)
        return 2

    start_state = apply_moves(solved_state(), scramble_moves)

    any_orientation = bool(getattr(args, "any_orientation", False))
    try:
        result = _run_solver(
            args.algorithm,
            start_state,
            max_nodes=args.max_nodes,
            max_seconds=args.max_seconds,
            any_orientation=any_orientation,
        )
    except (TypeError, ValueError) as exc:
        print(f"Invalid search parameter: {exc}", file=sys.stderr)
        return 2

    normalized = format_moves(scramble_moves) or "(empty)"
    algo_labels = {
        "bibfs": "Bidirectional BFS (bibfs)",
        "bfs": "Ordinary BFS (bfs)",
        "idastar": "Iterative Deepening A* (idastar)",
    }
    algo_label = algo_labels[args.algorithm]

    print(f"Scramble:        {normalized}")
    print(f"Algorithm:       {algo_label}")
    print("Cost metric:     Quarter-Turn Metric (QTM, 12 primitive moves)")
    print(f"Status:          {result.status}")

    verified = False
    if result.solution is not None:
        verified = verify_solution(
            start_state, result.solution, any_orientation=any_orientation
        )
        solution_text = format_moves(result.solution) or "(empty)"
        print(f"Solution:        {solution_text}")
        print(f"Solution length: {result.solution_length} QTM moves")
        print(f"Verified:        {'PASSED' if verified else 'FAILED'}")
        if getattr(args, "guide", False) and result.solution:
            print("Step-by-step guide:")
            for step in describe_solution_steps(result.solution):
                print(
                    f"  {step['step_number']}. {step['notation']} "
                    f"[{step['face_name']} - {step['direction']}]: {step['instruction']}"
                )
    else:
        print(f"Message:         {result.message}")

    print(f"Elapsed time:    {result.elapsed_seconds:.6f} s")
    print(f"Expanded nodes:  {result.expanded_nodes}")
    print(f"Generated nodes: {result.generated_nodes}")
    print(f"Visited states:  {result.visited_states}")
    print(f"Max frontier:    {result.max_frontier_size}")
    if result.forward_visited is not None and result.backward_visited is not None:
        print(
            f"Dir. visited:    forward={result.forward_visited}, "
            f"backward={result.backward_visited}"
        )

    if result.status in ("solved", "already_solved") and verified:
        return 0
    return 1


def _write_benchmark_output(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    suffix = path.suffix.lower()
    if suffix == ".json":
        path.write_text(json.dumps(rows, indent=2), encoding="utf-8")
        return
    if suffix == ".csv":
        if not rows:
            path.write_text("", encoding="utf-8")
            return
        fieldnames = list(rows[0].keys())
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        return
    raise ValueError(f"Unsupported output extension {suffix!r}; use '.csv' or '.json'.")


def _handle_benchmark(args: argparse.Namespace) -> int:
    rows: list[dict[str, object]] = []

    for index, depth in enumerate(args.depths):
        if depth < 0:
            print(f"Invalid depth {depth}: must be non-negative.", file=sys.stderr)
            return 2
        case_seed = args.seed + index
        scramble = generate_scramble(depth, seed=case_seed)
        scramble_text = format_moves(scramble.moves) or "(empty)"

        for algorithm in ("bfs", "bibfs"):
            try:
                result = _run_solver(
                    algorithm,
                    scramble.state,
                    max_nodes=args.max_nodes,
                    max_seconds=args.max_seconds,
                )
            except (TypeError, ValueError) as exc:
                print(f"Invalid search parameter: {exc}", file=sys.stderr)
                return 2

            verified = (
                verify_solution(scramble.state, result.solution)
                if result.solution is not None
                else False
            )
            rows.append(
                {
                    "depth": depth,
                    "seed": case_seed,
                    "scramble": scramble_text,
                    "algorithm": algorithm,
                    "status": result.status,
                    "solution_length": result.solution_length,
                    "elapsed_seconds": round(result.elapsed_seconds, 6),
                    "expanded_nodes": result.expanded_nodes,
                    "generated_nodes": result.generated_nodes,
                    "visited_states": result.visited_states,
                    "verified": verified,
                }
            )

    header = (
        f"{'Depth':>5}  {'Seed':>4}  {'Algo':<5}  {'Status':<14}  "
        f"{'Len':>3}  {'Time (s)':>9}  {'Expanded':>8}  {'Generated':>9}  "
        f"{'Visited':>8}  {'Verified':<8}  Scramble"
    )
    print(header)
    print("-" * len(header))
    for row in rows:
        sol_len = "-" if row["solution_length"] is None else str(row["solution_length"])
        print(
            f"{row['depth']:>5}  {row['seed']:>4}  {row['algorithm']:<5}  "
            f"{row['status']:<14}  {sol_len:>3}  {row['elapsed_seconds']:>9.6f}  "
            f"{row['expanded_nodes']:>8}  {row['generated_nodes']:>9}  "
            f"{row['visited_states']:>8}  {str(row['verified']):<8}  {row['scramble']}"
        )

    print(
        "\nNote: Both algorithms ran on identical starting states under QTM "
        "(12 primitive quarter-turns). Do not compare completed runs with "
        "limit_reached runs as equivalent."
    )

    if args.output:
        try:
            _write_benchmark_output(Path(args.output), rows)
            print(f"Saved benchmark results to {args.output}")
        except ValueError as exc:
            print(f"Error writing output: {exc}", file=sys.stderr)
            return 2

    return 0


def _handle_scores(args: argparse.Namespace) -> int:
    scores_path = Path(args.path)
    records = load_scores(scores_path)
    summary = summarize_scores(records)

    print(f"Score file:   {scores_path}")
    print(f"Total solves: {summary['total_solves']}")
    if summary["total_solves"] == 0:
        print("No solve scores recorded yet. Complete a timed solve in the Web UI!")
        return 0

    print(f"Best time:    {summary['best_time_seconds']:.2f} s")
    print(f"Best score:   {summary['best_score']} pts")
    print(f"Average time: {summary['average_time_seconds']:.2f} s")
    if summary["ao5_seconds"] is not None:
        print(f"Ao5 time:     {summary['ao5_seconds']:.2f} s")

    print("\nRecent solves:")
    for rec in reversed(records[-10:]):
        print(
            f"  {rec.elapsed_seconds:>6.2f} s | {rec.score:>5} pts ({rec.tier:<11}) "
            f"| {rec.mode:<8} | {rec.scramble or '(custom)'}"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Create the top-level CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="pocket_cube.cli",
        description="2x2x2 Pocket Cube Solver (BFS and Bidirectional BFS under QTM).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    scramble_parser = subparsers.add_parser(
        "scramble", help="Generate a deterministic seeded scramble."
    )
    scramble_parser.add_argument(
        "--length", type=int, default=8, help="Number of primitive QTM moves."
    )
    scramble_parser.add_argument(
        "--seed", type=int, default=None, help="Optional PRNG seed for reproducibility."
    )
    scramble_parser.set_defaults(handler=_handle_scramble)

    solve_parser = subparsers.add_parser(
        "solve", help="Solve a scramble sequence under QTM."
    )
    solve_parser.add_argument(
        "--scramble", type=str, required=True, help="Space-separated scramble notation."
    )
    solve_parser.add_argument(
        "--algorithm",
        choices=("bibfs", "bfs", "idastar"),
        default="bibfs",
        help="Search algorithm to use (default: bibfs).",
    )
    solve_parser.add_argument(
        "--max-nodes", type=int, default=None, help="Maximum expanded nodes limit."
    )
    solve_parser.add_argument(
        "--max-seconds", type=float, default=None, help="Maximum search time in seconds."
    )
    solve_parser.add_argument(
        "--guide",
        action="store_true",
        help="Print beginner-friendly step-by-step turn instructions.",
    )
    solve_parser.add_argument(
        "--any-orientation",
        action="store_true",
        help="Solve to any of the 24 valid cube orientations (bibfs only).",
    )
    solve_parser.set_defaults(handler=_handle_solve)

    bench_parser = subparsers.add_parser(
        "benchmark", help="Compare BFS and Bidirectional BFS on identical scrambles."
    )
    bench_parser.add_argument(
        "--depths",
        type=int,
        nargs="+",
        default=[3, 4, 5],
        help="Scramble depths to benchmark (default: 3 4 5).",
    )
    bench_parser.add_argument(
        "--seed", type=int, default=42, help="Base seed for benchmark scrambles."
    )
    bench_parser.add_argument(
        "--max-nodes", type=int, default=None, help="Maximum expanded nodes per run."
    )
    bench_parser.add_argument(
        "--max-seconds",
        type=float,
        default=10.0,
        help="Maximum search time per run in seconds (default: 10.0).",
    )
    bench_parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Optional .csv or .json file path to save results.",
    )
    bench_parser.set_defaults(handler=_handle_benchmark)

    scores_parser = subparsers.add_parser(
        "scores", help="Show saved time-based solve scores and personal bests."
    )
    scores_parser.add_argument(
        "--path",
        type=str,
        default=str(DEFAULT_SCORES_PATH),
        help="Path to the scores JSON file.",
    )
    scores_parser.set_defaults(handler=_handle_scores)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning a process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
