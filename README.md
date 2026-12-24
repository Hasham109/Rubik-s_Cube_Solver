# Pocket Cube Solver (2×2×2)

An educational Python Data Structures and Algorithms (DSA) project that models a **2×2×2 Pocket Cube** from 3D integer geometry and solves scrambles using **Breadth-First Search (BFS)** and **Bidirectional BFS** under the **Quarter-Turn Metric (QTM)**.

The runtime solver uses **only the Python standard library** (`pytest` is used as a development dependency for testing).

---

## Features

- **Exact 3D Geometry Model:** 8 corner positions `(±1, ±1, ±1)` and 6 face normals deterministically generate 24 unique sticker slots.
- **Physical Reachability Validation:** Checks not only 4-of-each-colour counts, but also valid 8 corner pieces, cyclic chirality, and the 2×2×2 corner-twist invariant ($\sum \text{twist} \equiv 0 \pmod 3$).
- **Geometry-Derived Move Engine:** All 12 primitive quarter-turn permutations (`U, U', D, D', L, L', R, R', F, F', B, B'`) are generated via exact integer vector rotations—no unexplained hand-typed sticker tables.
- **QTM Notation, Human Step Guide & Seeded Scrambles:** Parses `R`, `R'`, expands half-turns (`U2` → `U U`), translates solutions into plain-English turn steps, and generates reproducible scrambles with `random.Random(seed)`.
- **BFS, Bidirectional BFS & IDA\* Pattern Database Solvers:**
  - Ordinary BFS (`collections.deque`) as the correctness baseline.
  - Bidirectional BFS (supporting optional 24-orientation goals for physical cubes without fixed centers) as the primary solver.
  - IDA\* with Pattern Database heuristics (corner orientations + 3-corner/4-corner PDBs) for low-memory optimal search.
  - Configurable `max_nodes` and `max_seconds` safety limits, with replay verification for every returned solution.
- **Time-Based Solve Scoring & Local Web UI:** Paint your real cube's stickers, verify physical solvability, follow step-by-step guided turns with a live solve timer, and track your time-based score, tier, Personal Best, and Ao5 on a persistent local scoreboard.

---

## Installation & Setup

Requires **Python 3.10+**.

```powershell
# 1. Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

# 2. Install the package in editable mode with dev dependencies
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

On macOS / Linux, activate with `source .venv/bin/activate`.

### Running Tests

```powershell
pytest -v
```

---

## CLI Usage

Run commands from the repository root using `python -m pocket_cube.cli`:

### 1. Generate a deterministic scramble

```powershell
python -m pocket_cube.cli scramble --length 8 --seed 42
```

### 2. Solve a scramble

Default solver (`bibfs` — Bidirectional BFS):

```powershell
python -m pocket_cube.cli solve --scramble "R U F' L D'" --algorithm bibfs
```

Baseline solver (`bfs` — Ordinary BFS):

```powershell
python -m pocket_cube.cli solve --scramble "R U F' L D'" --algorithm bfs
```

With resource limits:

```powershell
python -m pocket_cube.cli solve --scramble "R U F' L D'" --algorithm bibfs --max-nodes 50000 --max-seconds 5.0
```

Optional Milestone 9 extension (`idastar` — Iterative Deepening A\* with Pattern Database heuristic):

```powershell
python -m pocket_cube.cli solve --scramble "R U F' L D'" --algorithm idastar --guide
```

View your saved time-based solve scores:

```powershell
python -m pocket_cube.cli scores
```

### 3. Benchmark BFS vs. Bidirectional BFS

```powershell
python -m pocket_cube.cli benchmark --depths 3 4 5 --seed 42
```

Export results to JSON or CSV:

```powershell
python -m pocket_cube.cli benchmark --depths 3 4 5 --seed 42 --output benchmarks/results.json
```

### 4. Launch the Local Web UI

```powershell
python -m pocket_cube.web --port 8000
```

Then open `http://127.0.0.1:8000` in your browser for the interactive unfolded 2×2×2 cube net, live moves, solver metrics, animated solution playback, and benchmark table.

### 5. Launch the 3D Pygame Desktop Visualizer (Optional)

```powershell
python -m pip install -e ".[ui]"
python -m pocket_cube.visualizer
```

Drag the mouse to orbit the 3D cube, press `U/D/L/R/F/B` (`Shift` for `'`) to turn faces with smooth 3D animation, `Space` to scramble, `Enter` to solve, and `Right`/`P` for step-by-step or auto playback.

---

## Python API Example

```python
from pocket_cube import apply_moves, format_moves, parse_scramble, solved_state
from pocket_cube.search import bfs_solve, bidirectional_bfs_solve, verify_solution

scramble_moves = parse_scramble("R U F' L'")
start = apply_moves(solved_state(), scramble_moves)

result = bidirectional_bfs_solve(start)
print(result.status, format_moves(result.solution or ()))
assert result.solution is not None
assert verify_solution(start, result.solution)
```

---

## Architecture

```text
pocket-cube-solver/
├── README.md
├── pyproject.toml
├── benchmarks/                  # Optional exported benchmark results
├── src/pocket_cube/
│   ├── constants.py             # Face order, normals, 8 corner coordinates
│   ├── geometry.py              # 24 sticker slots, integer dot/cross & ±90° rotations
│   ├── state.py                 # Immutable CubeState tuple, solved_state(), is_solved()
│   ├── validation.py            # Structural & colour-count state validation
│   ├── moves.py                 # Move dataclass, 12 permutations, apply/invert helpers
│   ├── notation.py              # QTM parser (R, R', U2 -> U U) and formatter
│   ├── scramble.py              # Deterministic seeded scramble generator
│   ├── cli.py                   # argparse CLI (scramble, solve, benchmark)
│   └── search/
│       ├── result.py            # SearchResult dataclass, limit checks, replay verifier
│       ├── bfs.py               # Ordinary FIFO BFS baseline
│       └── bidirectional_bfs.py # Bidirectional BFS with smaller-frontier expansion
└── tests/
    ├── unit/                    # Geometry, state, moves, notation, scramble tests
    └── integration/             # Solver optimality, limits, and CLI tests
```

---

## DSA Concepts Demonstrated

| DSA Concept | Where It Appears | Role in Project |
|---|---|---|
| **Immutable Tuple** | `CubeState` (`tuple[str, ...]`) | Hashable state representation safe for `dict` keys |
| **Array Indexing & Permutations** | `STICKER_SLOTS`, `MOVE_PERMUTATIONS` | Maps 3D geometry turns to $O(24)$ index rearrangements |
| **Implicit Graph** | `bfs.py`, `bidirectional_bfs.py` | Neighbours are generated on demand via `apply_move()` instead of storing all states upfront |
| **FIFO Queue** | `collections.deque` | Explores states strictly level-by-level for shortest unweighted paths |
| **Hash Table** | `parent`, `forward_parent`, `backward_next` | $O(1)$ average-case duplicate detection and parent tracking |
| **Parent Pointers** | `_reconstruct_path()` | Reconstructs the move sequence from start to goal without storing paths in the queue |
| **Bidirectional Search** | `bidirectional_bfs_solve()` | Searches from both start and solved states, meeting in the middle |
| **Invariant Testing** | `tests/unit/test_moves.py` | Proves bijections, 4-turn identity, and inverse cancellation |

---

## Cost Metric & Complexity

- **Quarter-Turn Metric (QTM):** Every primitive move (`U, U', D, D', L, L', R, R', F, F', B, B'`) has unit cost `1`. Half-turns like `U2` expand to two quarter-turns (`U U`) of cost `2`.
- **Ordinary BFS:** Explores up to $O(b^d)$ states in time and memory, where $b$ is the effective branching factor and $d$ is the optimal solution depth.
- **Bidirectional BFS:** Searches from both ends to roughly depth $d/2$, giving an idealized growth intuition of $O(b^{d/2})$ when frontiers meet near the middle. Actual speedup varies with scramble depth, repeated states, and Python object overhead.

---

## Benchmark Methodology & Limitations

- **Fair Comparison:** Both algorithms run on the **exact same starting states**, under the **same 12-move QTM model**, and with identical `max_nodes` / `max_seconds` limits. Every returned solution is verified by replay. Do not compare a completed run against a `limit_reached` run as if both solved the problem.
- **State Validation Scope:** `validate_state()` verifies that a state is a 24-element tuple with four stickers of each valid colour. This is a necessary structural check, **not** a proof that an arbitrary hand-entered sticker layout is physically reachable on a real 2×2×2 cube. For the MVP, create states by applying legal moves to `solved_state()`.
- **Scalability:** Because BFS/Bi-BFS store visited states in memory, arbitrarily deep scrambles (e.g., God's number up to 14 QTM moves) can exhaust memory or hit time limits.

---

## Extensions (Milestone 9)

- **Implemented:** **IDA\* Search** (`src/pocket_cube/search/ida_star.py`) with `corner_manhattan_heuristic()` (admissible 3D corner Manhattan distance lower bound) and $O(d)$ stack memory.
- **Future ideas:**
  - **Compact Corner Encoding** (corner permutation + orientation integers instead of 24-string tuples).
  - **Pattern Databases** (precomputed heuristic lookup tables).
  - **Interactive Visualization** (e.g. Pygame 3D/2D cube playback).
