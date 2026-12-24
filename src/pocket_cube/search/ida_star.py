"""Iterative Deepening A* (IDA*) solver with admissible heuristics and Pattern Databases."""

from __future__ import annotations

import functools
import time
from collections import deque

from pocket_cube.constants import CORNER_POSITIONS, FACE_NORMALS, Vector3
from pocket_cube.geometry import CORNER_CYCLIC_INDICES, STICKER_INDEX
from pocket_cube.moves import MOVE_ORDER, MOVE_PERMUTATIONS, Move, inverse_move
from pocket_cube.search.result import (
    SearchResult,
    validate_search_limits,
    verify_solution,
)
from pocket_cube.state import CubeState, solved_state
from pocket_cube.validation import validate_reachable_state, validate_state


def _build_corner_sticker_triples() -> tuple[tuple[Vector3, tuple[int, int, int]], ...]:
    """Map each corner position to its 3 sticker indices (x-face, y-face, z-face)."""
    triples: list[tuple[Vector3, tuple[int, int, int]]] = []
    for pos in CORNER_POSITIONS:
        x, y, z = pos
        x_idx = STICKER_INDEX[(pos, FACE_NORMALS["R" if x == 1 else "L"])]
        y_idx = STICKER_INDEX[(pos, FACE_NORMALS["U" if y == 1 else "D"])]
        z_idx = STICKER_INDEX[(pos, FACE_NORMALS["F" if z == 1 else "B"])]
        triples.append((pos, (x_idx, y_idx, z_idx)))
    return tuple(triples)


_CORNER_TRIPLES = _build_corner_sticker_triples()
_SOLVED = solved_state()

_HOME_BY_COLOURS: dict[tuple[str, str, str], Vector3] = {
    tuple(sorted((_SOLVED[i], _SOLVED[j], _SOLVED[k]))): pos  # type: ignore[misc]
    for pos, (i, j, k) in _CORNER_TRIPLES
}

_SOLVED_CORNERS: dict[tuple[str, str, str], int] = {
    (_SOLVED[i0], _SOLVED[i1], _SOLVED[i2]): cid
    for cid, (_, (i0, i1, i2)) in enumerate(CORNER_CYCLIC_INDICES)
}

_SLOT_INDEX_BY_STICKER: dict[int, tuple[int, int]] = {
    sticker_idx: (slot_idx, pos_in_slot)
    for slot_idx, (_, indices) in enumerate(CORNER_CYCLIC_INDICES)
    for pos_in_slot, sticker_idx in enumerate(indices)
}


def _build_corner_move_tables() -> tuple[
    tuple[tuple[tuple[int, int], ...], ...],
    tuple[tuple[tuple[int, int, int], ...], ...],
    tuple[tuple[bool, ...], ...],
]:
    """Derive full transitions, 4-slot active cycles, and move-pruning tables."""
    transitions: list[tuple[tuple[int, int], ...]] = []
    active_cycles: list[tuple[tuple[int, int, int], ...]] = []
    for move in MOVE_ORDER:
        perm = MOVE_PERMUTATIONS[move]
        per_slot: list[tuple[int, int]] = []
        moved: list[tuple[int, int, int]] = []
        for src_slot, (_, (i0, _, _)) in enumerate(CORNER_CYCLIC_INDICES):
            dest_sticker = perm[i0]
            dest_slot, twist_delta = _SLOT_INDEX_BY_STICKER[dest_sticker]
            per_slot.append((dest_slot, twist_delta))
            if dest_slot != src_slot:
                moved.append((src_slot, dest_slot, twist_delta))
        transitions.append(tuple(per_slot))
        active_cycles.append(tuple(moved))

    # Prune immediate inverses and redundant commuting opposite-face orderings.
    commuting_pairs = {("D", "U"), ("R", "L"), ("B", "F")}
    allowed_after: list[tuple[bool, ...]] = []
    for prev_move in MOVE_ORDER:
        row: list[bool] = []
        for next_move in MOVE_ORDER:
            if next_move == inverse_move(prev_move):
                row.append(False)
            elif (prev_move.face, next_move.face) in commuting_pairs:
                row.append(False)
            else:
                row.append(True)
        allowed_after.append(tuple(row))

    return tuple(transitions), tuple(active_cycles), tuple(allowed_after)


_CORNER_MOVE_TRANSITIONS, _ACTIVE_CYCLES, _ALLOWED_AFTER = _build_corner_move_tables()


def encode_corners(state: CubeState) -> tuple[tuple[int, ...], tuple[int, ...]] | None:
    """Encode a CubeState into (piece_at_slot[0..7], twist_at_slot[0..7]), or None if invalid."""
    pieces = [0] * 8
    twists = [0] * 8
    seen = 0
    for slot_idx, (_, (i0, i1, i2)) in enumerate(CORNER_CYCLIC_INDICES):
        c0, c1, c2 = state[i0], state[i1], state[i2]
        if c0 in ("U", "D"):
            twist = 0
            canon = (c0, c1, c2)
        elif c1 in ("U", "D"):
            twist = 1
            canon = (c1, c2, c0)
        elif c2 in ("U", "D"):
            twist = 2
            canon = (c2, c0, c1)
        else:
            return None
        piece_id = _SOLVED_CORNERS.get(canon)
        if piece_id is None or (seen & (1 << piece_id)):
            return None
        seen |= 1 << piece_id
        pieces[slot_idx] = piece_id
        twists[slot_idx] = twist
    return tuple(pieces), tuple(twists)


def _build_orientation_pdb() -> bytes:
    """Build exact QTM distance table for all 3^7 = 2,187 corner orientation states."""
    table = bytearray([255]) * (3**7)
    start = (0, 0, 0, 0, 0, 0, 0, 0)

    def _idx(twists: tuple[int, ...]) -> int:
        return (
            ((((((twists[0] * 3 + twists[1]) * 3 + twists[2]) * 3 + twists[3]) * 3 + twists[4]) * 3 + twists[5]) * 3)
            + twists[6]
        )

    table[0] = 0
    queue: deque[tuple[tuple[int, ...], int]] = deque([(start, 0)])
    while queue:
        twists, dist = queue.popleft()
        next_dist = dist + 1
        for trans in _CORNER_MOVE_TRANSITIONS:
            nxt = [0] * 8
            for src_slot in range(8):
                dst_slot, delta = trans[src_slot]
                nxt[dst_slot] = (twists[src_slot] + delta) % 3
            nxt_t = tuple(nxt)
            code = _idx(nxt_t)
            if table[code] == 255:
                table[code] = next_dist
                queue.append((nxt_t, next_dist))
    return bytes(table)


def _build_three_corner_pdb(target_pieces: tuple[int, int, int]) -> bytes:
    """Build exact QTM distance table for 3 tracked corner pieces (9,072 states)."""
    p0, p1, p2 = target_pieces
    table = bytearray([255]) * (512 * 27)
    start = (p0, 0, p1, 0, p2, 0)
    start_idx = ((p0 * 8 + p1) * 8 + p2) * 27
    table[start_idx] = 0
    queue: deque[tuple[tuple[int, int, int, int, int, int], int]] = deque([(start, 0)])
    while queue:
        (s0, t0, s1, t1, s2, t2), dist = queue.popleft()
        next_dist = dist + 1
        for trans in _CORNER_MOVE_TRANSITIONS:
            ns0, d0 = trans[s0]
            ns1, d1 = trans[s1]
            ns2, d2 = trans[s2]
            nt0 = (t0 + d0) % 3
            nt1 = (t1 + d1) % 3
            nt2 = (t2 + d2) % 3
            code = ((ns0 * 8 + ns1) * 8 + ns2) * 27 + (nt0 * 9 + nt1 * 3 + nt2)
            if table[code] == 255:
                table[code] = next_dist
                queue.append(((ns0, nt0, ns1, nt1, ns2, nt2), next_dist))
    return bytes(table)


def _build_four_corner_pos_pdb(target_pieces: tuple[int, int, int, int]) -> bytes:
    """Build exact QTM distance table for positions of 4 corner pieces (1,680 states)."""
    p0, p1, p2, p3 = target_pieces
    table = bytearray([255]) * 4096
    start = (p0, p1, p2, p3)
    table[((p0 * 8 + p1) * 8 + p2) * 8 + p3] = 0
    queue: deque[tuple[tuple[int, int, int, int], int]] = deque([(start, 0)])
    while queue:
        (s0, s1, s2, s3), dist = queue.popleft()
        next_dist = dist + 1
        for trans in _CORNER_MOVE_TRANSITIONS:
            ns0 = trans[s0][0]
            ns1 = trans[s1][0]
            ns2 = trans[s2][0]
            ns3 = trans[s3][0]
            code = ((ns0 * 8 + ns1) * 8 + ns2) * 8 + ns3
            if table[code] == 255:
                table[code] = next_dist
                queue.append(((ns0, ns1, ns2, ns3), next_dist))
    return bytes(table)


@functools.cache
def _get_pdbs() -> tuple[bytes, bytes, bytes, bytes, bytes, bytes]:
    """Lazily build and cache immutable PDB lookup tables (~60 ms one-time cost)."""
    return (
        _build_orientation_pdb(),
        _build_three_corner_pdb((0, 1, 2)),
        _build_three_corner_pdb((3, 4, 5)),
        _build_three_corner_pdb((6, 7, 0)),
        _build_four_corner_pos_pdb((0, 1, 2, 3)),
        _build_four_corner_pos_pdb((4, 5, 6, 7)),
    )


def corner_manhattan_heuristic(state: CubeState) -> int:
    """Admissible QTM lower bound based on 3D corner Manhattan distances.

    Each quarter-turn moves 4 corners and changes at most 1 coordinate (+1 <-> -1)
    per moved corner, reducing the sum of 3D corner Manhattan distances by at most 4.
    Therefore ceil(total_manhattan / 4) never overestimates the optimal QTM cost.
    """
    total_manhattan = 0
    for pos, (i, j, k) in _CORNER_TRIPLES:
        signature = tuple(sorted((state[i], state[j], state[k])))
        home = _HOME_BY_COLOURS.get(signature)  # type: ignore[arg-type]
        if home is None:
            return 0
        total_manhattan += (
            (pos[0] != home[0]) + (pos[1] != home[1]) + (pos[2] != home[2])
        )
    return (total_manhattan + 3) // 4


class _LimitReached(Exception):
    """Internal control-flow signal when IDA* hits a node or time limit."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def ida_star_solve(
    start_state: CubeState,
    max_nodes: int | None = None,
    max_seconds: float | None = None,
) -> SearchResult:
    """Solve a 2x2x2 cube state using Iterative Deepening A* (IDA*) under QTM.

    Uses an admissible Pattern Database lower bound (corner orientations, three
    3-corner permutation/orientation tables, and two 4-corner position tables)
    with in-place 4-corner move updates so stack memory stays O(d).
    """
    validate_state(start_state)
    validate_search_limits(max_nodes, max_seconds)

    start_time = time.perf_counter()
    goal = solved_state()

    if start_state == goal:
        return SearchResult(
            algorithm="ida_star",
            status="already_solved",
            solution=(),
            solution_length=0,
            elapsed_seconds=time.perf_counter() - start_time,
            expanded_nodes=0,
            generated_nodes=0,
            visited_states=1,
            max_frontier_size=0,
            message="Cube is already in the solved state.",
        )

    validate_reachable_state(start_state)
    encoded = encode_corners(start_state)
    assert encoded is not None
    start_pieces, start_twists = encoded

    orient_pdb, pdb3_a, pdb3_b, pdb3_c, pdb4_a, pdb4_b = _get_pdbs()

    # In-place mutable arrays updated only on the 4 affected corners per move.
    pieces = list(start_pieces)
    twists = list(start_twists)
    pos_of = [0] * 8
    twist_of = [0] * 8
    for slot_idx in range(8):
        pid = pieces[slot_idx]
        pos_of[pid] = slot_idx
        twist_of[pid] = twists[slot_idx]

    def _heuristic() -> int:
        o_idx = (
            (
                (
                    (
                        ((twists[0] * 3 + twists[1]) * 3 + twists[2]) * 3
                        + twists[3]
                    )
                    * 3
                    + twists[4]
                )
                * 3
                + twists[5]
            )
            * 3
            + twists[6]
        )
        h = orient_pdb[o_idx]
        ha = pdb3_a[
            ((pos_of[0] * 8 + pos_of[1]) * 8 + pos_of[2]) * 27
            + (twist_of[0] * 9 + twist_of[1] * 3 + twist_of[2])
        ]
        if ha > h:
            h = ha
        hb = pdb3_b[
            ((pos_of[3] * 8 + pos_of[4]) * 8 + pos_of[5]) * 27
            + (twist_of[3] * 9 + twist_of[4] * 3 + twist_of[5])
        ]
        if hb > h:
            h = hb
        hc = pdb3_c[
            ((pos_of[6] * 8 + pos_of[7]) * 8 + pos_of[0]) * 27
            + (twist_of[6] * 9 + twist_of[7] * 3 + twist_of[0])
        ]
        if hc > h:
            h = hc
        hd = pdb4_a[((pos_of[0] * 8 + pos_of[1]) * 8 + pos_of[2]) * 8 + pos_of[3]]
        if hd > h:
            h = hd
        he = pdb4_b[((pos_of[4] * 8 + pos_of[5]) * 8 + pos_of[6]) * 8 + pos_of[7]]
        if he > h:
            h = he
        return h

    expanded_nodes = 0
    generated_nodes = 0
    max_depth_seen = 0
    path_indices: list[int] = []
    bound = _heuristic()

    def _dfs(g: int, current_bound: int) -> int | None:
        nonlocal expanded_nodes, generated_nodes, max_depth_seen

        if g > max_depth_seen:
            max_depth_seen = g

        if (expanded_nodes & 63) == 0:
            elapsed = time.perf_counter() - start_time
            if max_seconds is not None and elapsed >= max_seconds:
                raise _LimitReached(f"Time limit of {max_seconds}s reached.")
        if max_nodes is not None and expanded_nodes >= max_nodes:
            raise _LimitReached(f"Node expansion limit of {max_nodes} reached.")

        h = _heuristic()
        f = g + h
        if f > current_bound:
            return f

        if h == 0:
            return -1

        expanded_nodes += 1
        min_exceeded: int | None = None
        last_idx = path_indices[-1] if path_indices else -1
        second_last_idx = path_indices[-2] if len(path_indices) >= 2 else -1
        allowed_row = _ALLOWED_AFTER[last_idx] if last_idx >= 0 else None

        for move_idx in range(12):
            if allowed_row is not None and not allowed_row[move_idx]:
                continue
            if move_idx == last_idx == second_last_idx:
                continue

            (s0, d0, td0), (s1, d1, td1), (s2, d2, td2), (s3, d3, td3) = _ACTIVE_CYCLES[
                move_idx
            ]
            # Save the 4 affected slots before mutating in place.
            p0, t0 = pieces[s0], twists[s0]
            p1, t1 = pieces[s1], twists[s1]
            p2, t2 = pieces[s2], twists[s2]
            p3, t3 = pieces[s3], twists[s3]

            nt0 = (t0 + td0) % 3
            nt1 = (t1 + td1) % 3
            nt2 = (t2 + td2) % 3
            nt3 = (t3 + td3) % 3

            pieces[d0], twists[d0] = p0, nt0
            pieces[d1], twists[d1] = p1, nt1
            pieces[d2], twists[d2] = p2, nt2
            pieces[d3], twists[d3] = p3, nt3

            pos_of[p0], twist_of[p0] = d0, nt0
            pos_of[p1], twist_of[p1] = d1, nt1
            pos_of[p2], twist_of[p2] = d2, nt2
            pos_of[p3], twist_of[p3] = d3, nt3

            generated_nodes += 1
            path_indices.append(move_idx)

            result_bound = _dfs(g + 1, current_bound)
            if result_bound == -1:
                return -1
            if result_bound is not None:
                if min_exceeded is None or result_bound < min_exceeded:
                    min_exceeded = result_bound

            path_indices.pop()

            # Restore the 4 slots in place.
            pieces[s0], twists[s0] = p0, t0
            pieces[s1], twists[s1] = p1, t1
            pieces[s2], twists[s2] = p2, t2
            pieces[s3], twists[s3] = p3, t3

            pos_of[p0], twist_of[p0] = s0, t0
            pos_of[p1], twist_of[p1] = s1, t1
            pos_of[p2], twist_of[p2] = s2, t2
            pos_of[p3], twist_of[p3] = s3, t3

        return min_exceeded

    try:
        while True:
            outcome = _dfs(0, bound)
            if outcome == -1:
                solution = tuple(MOVE_ORDER[idx] for idx in path_indices)
                if not verify_solution(start_state, solution, goal):
                    raise RuntimeError("IDA* reconstructed an invalid solution.")
                return SearchResult(
                    algorithm="ida_star",
                    status="solved",
                    solution=solution,
                    solution_length=len(solution),
                    elapsed_seconds=time.perf_counter() - start_time,
                    expanded_nodes=expanded_nodes,
                    generated_nodes=generated_nodes,
                    visited_states=expanded_nodes,
                    max_frontier_size=max_depth_seen,
                )
            if outcome is None:
                return SearchResult(
                    algorithm="ida_star",
                    status="not_found",
                    solution=None,
                    solution_length=None,
                    elapsed_seconds=time.perf_counter() - start_time,
                    expanded_nodes=expanded_nodes,
                    generated_nodes=generated_nodes,
                    visited_states=expanded_nodes,
                    max_frontier_size=max_depth_seen,
                    message="IDA* exhausted search bounds without finding a solution.",
                )
            bound = outcome
    except _LimitReached as exc:
        return SearchResult(
            algorithm="ida_star",
            status="limit_reached",
            solution=None,
            solution_length=None,
            elapsed_seconds=time.perf_counter() - start_time,
            expanded_nodes=expanded_nodes,
            generated_nodes=generated_nodes,
            visited_states=expanded_nodes,
            max_frontier_size=max_depth_seen,
            message=exc.message,
        )
