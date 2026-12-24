"""Local Web UI server for the 2x2x2 Pocket Cube Solver (stdlib only)."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from pocket_cube.constants import FACE_NORMALS, STICKER_COUNT, Vector3
from pocket_cube.geometry import STICKER_INDEX
from pocket_cube.moves import apply_moves
from pocket_cube.notation import describe_solution_steps, format_moves, parse_scramble
from pocket_cube.scoring import (
    DEFAULT_SCORES_PATH,
    clear_scores,
    load_scores,
    record_solve_score,
    summarize_scores,
)
from pocket_cube.scramble import generate_scramble
from pocket_cube.search import (
    SearchResult,
    bfs_solve,
    bidirectional_bfs_solve,
    ida_star_solve,
    verify_solution,
)
from pocket_cube.state import (
    CubeState,
    is_solved,
    is_solved_any_orientation,
    solved_orientations,
    solved_state,
)
from pocket_cube.validation import analyze_state, validate_reachable_state, validate_state

STATIC_DIR = Path(__file__).resolve().parent / "static"

# 2x2 sticker positions for each face in standard unfolded net reading order
# (top-left, top-right, bottom-left, bottom-right) as viewed from outside.
_NET_POSITIONS: dict[str, tuple[Vector3, Vector3, Vector3, Vector3]] = {
    "U": ((-1, 1, -1), (1, 1, -1), (-1, 1, 1), (1, 1, 1)),
    "L": ((-1, 1, -1), (-1, 1, 1), (-1, -1, -1), (-1, -1, 1)),
    "F": ((-1, 1, 1), (1, 1, 1), (-1, -1, 1), (1, -1, 1)),
    "R": ((1, 1, 1), (1, 1, -1), (1, -1, 1), (1, -1, -1)),
    "B": ((1, 1, -1), (-1, 1, -1), (1, -1, -1), (-1, -1, -1)),
    "D": ((-1, -1, 1), (1, -1, 1), (-1, -1, -1), (1, -1, -1)),
}

NET_INDICES: dict[str, list[int]] = {
    face: [STICKER_INDEX[(pos, FACE_NORMALS[face])] for pos in positions]
    for face, positions in _NET_POSITIONS.items()
}


def _parse_raw_tuple(raw_state: Any) -> CubeState:
    if raw_state is None:
        return solved_state()
    if not isinstance(raw_state, list) or len(raw_state) != STICKER_COUNT:
        raise ValueError(f"state must be a list of {STICKER_COUNT} sticker colour strings.")
    return tuple(str(item) for item in raw_state)


def _parse_state(raw_state: Any) -> CubeState:
    state = _parse_raw_tuple(raw_state)
    validate_state(state)
    return state


def _analysis_dict(state: CubeState, any_orientation: bool = False) -> dict[str, Any]:
    targets = solved_orientations() if any_orientation else None
    analysis = analyze_state(state, reference_targets=targets)
    return asdict(analysis)


def _run_algorithm(
    algorithm: str,
    state: CubeState,
    max_nodes: int | None = None,
    max_seconds: float | None = 10.0,
    any_orientation: bool = False,
) -> SearchResult:
    if algorithm == "bibfs":
        return bidirectional_bfs_solve(
            state,
            max_nodes=max_nodes,
            max_seconds=max_seconds,
            any_orientation=any_orientation,
        )
    if algorithm == "bfs":
        if any_orientation:
            raise ValueError(
                "Any-orientation solving is supported with Bidirectional BFS ('bibfs')."
            )
        return bfs_solve(state, max_nodes=max_nodes, max_seconds=max_seconds)
    if algorithm == "idastar":
        if any_orientation:
            raise ValueError(
                "Any-orientation solving is supported with Bidirectional BFS ('bibfs')."
            )
        return ida_star_solve(state, max_nodes=max_nodes, max_seconds=max_seconds)
    raise ValueError(
        f"Unsupported algorithm {algorithm!r}; expected 'bibfs', 'bfs', or 'idastar'."
    )


def handle_api_get(
    path: str, scores_path: Path = DEFAULT_SCORES_PATH
) -> tuple[HTTPStatus, dict[str, Any]]:
    """Pure GET dispatcher for JSON API endpoints."""
    if path == "/api/layout":
        state = solved_state()
        return HTTPStatus.OK, {
            "net_indices": NET_INDICES,
            "solved_state": list(state),
            "is_solved": True,
            "analysis": _analysis_dict(state),
        }

    if path == "/api/scores":
        records = load_scores(scores_path)
        return HTTPStatus.OK, {
            "records": [asdict(r) for r in reversed(records)],
            "summary": summarize_scores(records),
        }

    return HTTPStatus.NOT_FOUND, {"error": f"Unknown API endpoint: {path}"}


def handle_api_post(
    path: str,
    payload: dict[str, Any],
    scores_path: Path = DEFAULT_SCORES_PATH,
) -> tuple[HTTPStatus, dict[str, Any]]:
    """Pure POST dispatcher for JSON API endpoints."""
    try:
        if path == "/api/analyze":
            state = _parse_raw_tuple(payload.get("state"))
            any_orientation = bool(payload.get("any_orientation", False))
            solved_flag = (
                is_solved_any_orientation(state) if any_orientation else is_solved(state)
            )
            return HTTPStatus.OK, {
                "state": list(state),
                "is_solved": solved_flag,
                "analysis": _analysis_dict(state, any_orientation=any_orientation),
            }

        if path == "/api/scramble":
            length = int(payload.get("length", 8))
            raw_seed = payload.get("seed")
            seed = None if raw_seed in (None, "") else int(raw_seed)
            scramble = generate_scramble(length, seed=seed)
            return HTTPStatus.OK, {
                "seed": scramble.seed,
                "scramble": format_moves(scramble.moves),
                "moves": [str(m) for m in scramble.moves],
                "state": list(scramble.state),
                "is_solved": is_solved(scramble.state),
                "analysis": _analysis_dict(scramble.state),
            }

        if path == "/api/apply":
            state = _parse_state(payload.get("state"))
            moves_text = str(payload.get("moves", ""))
            moves = parse_scramble(moves_text)
            next_state = apply_moves(state, moves)
            any_orientation = bool(payload.get("any_orientation", False))
            solved_flag = (
                is_solved_any_orientation(next_state)
                if any_orientation
                else is_solved(next_state)
            )
            return HTTPStatus.OK, {
                "applied": format_moves(moves),
                "moves": [str(m) for m in moves],
                "state": list(next_state),
                "is_solved": solved_flag,
                "analysis": _analysis_dict(next_state, any_orientation=any_orientation),
            }

        if path == "/api/solve":
            state = _parse_state(payload.get("state"))
            validate_reachable_state(state)
            algorithm = str(payload.get("algorithm", "bibfs"))
            any_orientation = bool(payload.get("any_orientation", False))
            raw_nodes = payload.get("max_nodes")
            max_nodes = None if raw_nodes in (None, "") else int(raw_nodes)
            raw_seconds = payload.get("max_seconds", 10.0)
            max_seconds = None if raw_seconds in (None, "") else float(raw_seconds)

            result = _run_algorithm(
                algorithm,
                state,
                max_nodes=max_nodes,
                max_seconds=max_seconds,
                any_orientation=any_orientation,
            )
            verified = (
                verify_solution(
                    state, result.solution, any_orientation=any_orientation
                )
                if result.solution is not None
                else False
            )
            steps = (
                describe_solution_steps(result.solution)
                if result.solution is not None
                else []
            )
            return HTTPStatus.OK, {
                "algorithm": result.algorithm,
                "status": result.status,
                "solution": (
                    format_moves(result.solution) if result.solution is not None else None
                ),
                "solution_moves": (
                    [str(m) for m in result.solution]
                    if result.solution is not None
                    else None
                ),
                "steps": steps,
                "solution_length": result.solution_length,
                "verified": verified,
                "elapsed_seconds": result.elapsed_seconds,
                "expanded_nodes": result.expanded_nodes,
                "generated_nodes": result.generated_nodes,
                "visited_states": result.visited_states,
                "max_frontier_size": result.max_frontier_size,
                "forward_visited": result.forward_visited,
                "backward_visited": result.backward_visited,
                "message": result.message,
            }

        if path == "/api/scores":
            elapsed_seconds = float(payload["elapsed_seconds"])
            mode = str(payload.get("mode", "guided"))
            scramble_length = int(payload.get("scramble_length", 0))
            raw_sol_len = payload.get("solution_length")
            solution_length = None if raw_sol_len is None else int(raw_sol_len)
            scramble = str(payload.get("scramble", ""))
            record = record_solve_score(
                elapsed_seconds,
                mode=mode,
                scramble_length=scramble_length,
                solution_length=solution_length,
                scramble=scramble,
                path=scores_path,
            )
            records = load_scores(scores_path)
            return HTTPStatus.OK, {
                "record": asdict(record),
                "records": [asdict(r) for r in reversed(records)],
                "summary": summarize_scores(records),
            }

        if path == "/api/scores/clear":
            clear_scores(scores_path)
            return HTTPStatus.OK, {
                "records": [],
                "summary": summarize_scores([]),
            }

        if path == "/api/benchmark":
            raw_depths = payload.get("depths", [3, 4, 5])
            depths = [int(d) for d in raw_depths]
            seed = int(payload.get("seed", 42))
            raw_seconds = payload.get("max_seconds", 10.0)
            max_seconds = None if raw_seconds in (None, "") else float(raw_seconds)

            rows: list[dict[str, Any]] = []
            for idx, depth in enumerate(depths):
                if depth < 0:
                    raise ValueError(f"Depth must be non-negative, got {depth}.")
                case_seed = seed + idx
                scramble = generate_scramble(depth, seed=case_seed)
                scramble_text = format_moves(scramble.moves) or "(empty)"
                for algo in ("bfs", "bibfs", "idastar"):
                    res = _run_algorithm(algo, scramble.state, max_seconds=max_seconds)
                    verified = (
                        verify_solution(scramble.state, res.solution)
                        if res.solution is not None
                        else False
                    )
                    rows.append(
                        {
                            "depth": depth,
                            "seed": case_seed,
                            "scramble": scramble_text,
                            "algorithm": algo,
                            "status": res.status,
                            "solution_length": res.solution_length,
                            "elapsed_seconds": round(res.elapsed_seconds, 6),
                            "expanded_nodes": res.expanded_nodes,
                            "generated_nodes": res.generated_nodes,
                            "visited_states": res.visited_states,
                            "verified": verified,
                        }
                    )
            return HTTPStatus.OK, {"rows": rows}

        return HTTPStatus.NOT_FOUND, {"error": f"Unknown API endpoint: {path}"}
    except (KeyError, TypeError, ValueError) as exc:
        return HTTPStatus.BAD_REQUEST, {"error": str(exc)}


class PocketCubeRequestHandler(BaseHTTPRequestHandler):
    """HTTP handler serving the local Pocket Cube Web UI and JSON API."""

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, status: HTTPStatus, data: dict[str, Any]) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/" or self.path == "/index.html":
            index_file = STATIC_DIR / "index.html"
            if not index_file.exists():
                self.send_error(HTTPStatus.NOT_FOUND, "index.html not found")
                return
            content = index_file.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        status, data = handle_api_get(self.path)
        self._send_json(status, data)

    def do_POST(self) -> None:  # noqa: N802
        length_header = self.headers.get("Content-Length", "0")
        try:
            content_length = int(length_header)
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Content-Length"})
            return

        raw_body = self.rfile.read(content_length) if content_length > 0 else b"{}"
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Invalid JSON: {exc}"})
            return

        if not isinstance(payload, dict):
            self._send_json(
                HTTPStatus.BAD_REQUEST, {"error": "JSON body must be an object."}
            )
            return

        status, response = handle_api_post(self.path, payload)
        self._send_json(status, response)


def create_server(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    """Create a configured ThreadingHTTPServer for the Pocket Cube Web UI."""
    return ThreadingHTTPServer((host, port), PocketCubeRequestHandler)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point to launch the local Pocket Cube Web UI server."""
    parser = argparse.ArgumentParser(
        prog="pocket_cube.web",
        description="Run the local Pocket Cube Solver Web UI.",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")
    args = parser.parse_args(argv)

    server = create_server(host=args.host, port=args.port)
    actual_port = server.server_address[1]
    print(f"Pocket Cube Web UI running at http://{args.host}:{actual_port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
