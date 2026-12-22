# Pocket Cube Solver — Implementation Plan

## 1. Project summary

**Project:** Pocket Cube Solver (2×2×2)

**Language:** Python 3.10+

**Primary DSA demonstration:** state-space search using BFS and Bidirectional BFS.

The application starts with a solved 2×2×2 Pocket Cube, applies a scramble, and searches for a shortest sequence of primitive quarter-turn moves that restores the solved state.

The purpose is both practical and educational: demonstrate how immutable states, permutations, graphs, queues, hash tables, parent pointers, path reconstruction, and complexity analysis work together in a real problem.

### MVP deliverables

1. A correct 24-sticker cube representation.
2. A geometry-generated move engine for the six faces.
3. Scramble notation and seeded scramble generation.
4. Ordinary BFS as a baseline.
5. Bidirectional BFS as the main solver.
6. Solution replay and verification.
7. Search statistics and an algorithm comparison benchmark.
8. A CLI and clear GitHub documentation.
9. Automated unit and integration tests.

A graphical interface, IDA*, heuristic search, compact corner encoding, and precomputed databases are later extensions.

---

## 2. Key design decisions

| Decision | Choice | Reason |
|---|---|---|
| Puzzle size | 2×2×2 | Small enough for a student project while still having a meaningful state space |
| State | Immutable tuple of 24 sticker labels | Hashable, easy to compare, and usable as a dictionary/set key |
| Move model | Permutations of sticker indices | A move is a deterministic rearrangement |
| Move generation | Integer 3D geometry | Avoids unexplained manually typed permutations |
| Search graph | Implicit graph | Neighbours are generated when needed instead of storing the whole graph |
| Baseline search | BFS | Demonstrates queue-based shortest-path search in an unweighted graph |
| Main search | Bidirectional BFS | Searches from both ends and can reduce the explored depth |
| Move cost | QTM | Each clockwise or counter-clockwise quarter turn costs 1 |
| Interface | CLI | Keeps the first version focused on DSA correctness |
| Dependencies | Standard library at runtime | Keeps installation simple and portable |

### 2.1 Important distinction: valid state versus any 24-colour tuple

The basic validator can confirm that a state has 24 stickers and four stickers of each colour. That does **not** prove that every arbitrary arrangement is physically reachable.

For the MVP, create states only by applying legal moves to the solved state. Clearly state that the basic validator checks structural consistency and colour counts, not every physical cube legality constraint.

### 2.2 Search feasibility

The cube's state space grows rapidly. Ordinary BFS can consume large amounts of time and memory for deeper scrambles. Bidirectional BFS is the main baseline because, in an unweighted graph, it can greatly reduce the explored depth.

Neither BFS nor Bidirectional BFS should be presented as a practical solution for every possible scramble length. Add configurable limits and show a clear status when a search stops because of a limit.

---

## 3. Development environment

### 3.1 Recommended tools

- Python 3.10 or newer
- VS Code or another Python IDE
- Git and GitHub
- `pytest` for tests
- A virtual environment

The runtime solver should use only the Python standard library. Do not add NumPy or Pygame to the required dependencies.

### 3.2 Initial setup

From the project root:

```bash
python -m venv .venv
```

Activate it:

**Windows PowerShell**
```powershell
.venv\Scripts\Activate.ps1
```

**Windows Command Prompt**
```cmd
.venv\Scripts\activate.bat
```

**macOS / Linux**
```bash
source .venv/bin/activate
```

After `pyproject.toml` is created:

```bash
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Run tests:

```bash
pytest
```

Run tests with more detail:

```bash
pytest -v
```

---

## 4. Suggested repository structure

```text
pocket-cube-solver/
├── README.md
├── prompt.md
├── implementation.md
├── pyproject.toml
├── src/
│   └── pocket_cube/
│       ├── __init__.py
│       ├── constants.py
│       ├── geometry.py
│       ├── state.py
│       ├── moves.py
│       ├── notation.py
│       ├── scramble.py
│       ├── validation.py
│       ├── cli.py
│       └── search/
│           ├── __init__.py
│           ├── result.py
│           ├── bfs.py
│           └── bidirectional_bfs.py
├── benchmarks/
│   └── .gitkeep
└── tests/
    ├── unit/
    │   ├── test_geometry.py
    │   ├── test_moves.py
    │   ├── test_state.py
    │   ├── test_notation.py
    │   └── test_scramble.py
    └── integration/
        └── test_solvers.py
```

The layout is intentionally small. Add a module only when it has a clear responsibility.

---

## 5. Data model and cube geometry

This is the most important correctness milestone. Search algorithms are only meaningful if the move engine is correct.

### 5.1 Coordinate system

Represent the eight corner positions using coordinates:

\[
(x,y,z), \quad x,y,z \in \{-1,+1\}
\]

Use:

- positive `x`: right;
- negative `x`: left;
- positive `y`: up;
- negative `y`: down;
- positive `z`: front;
- negative `z`: back.

Face normals:

| Face | Normal |
|---|---|
| U | `(0, 1, 0)` |
| D | `(0, -1, 0)` |
| R | `(1, 0, 0)` |
| L | `(-1, 0, 0)` |
| F | `(0, 0, 1)` |
| B | `(0, 0, -1)` |

A corner has three stickers. Each sticker can be identified by:

`(corner_position, sticker_normal)`

For example, the U sticker on the upper-front-right corner is identified by:

`((1, 1, 1), (0, 1, 0))`

There are eight corner positions and three stickers per corner:

\[
8 \times 3 = 24 \text{ stickers}
\]

### 5.2 Deterministic sticker indexing

In `constants.py` and `geometry.py`:

1. Define one fixed face order, for example `("U", "D", "L", "R", "F", "B")`.
2. Define all eight corner coordinates.
3. For each face, select the four corner positions whose dot product with that face's normal is `1`.
4. Create a sticker slot `(position, face_normal)` for each selected position.
5. Store the resulting ordered 24-slot tuple.
6. Build a dictionary mapping each slot to its integer index.

The order does not need to mimic a human net diagram, but it must be deterministic, documented, and used consistently throughout the project.

Useful constants:

```python
FACE_ORDER
FACE_NORMALS
CORNER_POSITIONS
STICKER_SLOTS
STICKER_INDEX
STICKER_COUNT = 24
COLOURS = ("U", "D", "L", "R", "F", "B")
```

### 5.3 Solved state

In the solved state, a sticker's colour is the face represented by its outward normal.

For example:
- a sticker with normal `(0, 1, 0)` has colour `U`;
- a sticker with normal `(0, 0, 1)` has colour `F`.

Store the solved state as an immutable tuple of 24 labels. Never expose a mutable list as the canonical state.

Recommended public functions:

```python
def solved_state() -> CubeState:
    ...

def is_solved(state: CubeState) -> bool:
    ...

def validate_state(state: CubeState) -> None:
    ...
```

A `CubeState` type alias can be:

```python
CubeState = tuple[str, ...]
```

### 5.4 Generating a face-turn permutation

A face turn rotates the four corner cubies on that face. Select a sticker slot when:

\[
p \cdot n = 1
\]

where:
- `p` is the corner position;
- `n` is the outward normal of the turned face.

For a clockwise turn, as viewed from outside the cube, rotate the selected position and sticker normal by negative 90 degrees around `n`.

For a counter-clockwise turn, use positive 90 degrees.

Because the coordinates and normals are integer axis-aligned vectors, exact integer formulas can be used instead of floating-point trigonometry.

For a vector `v` and unit axis vector `n`:

\[
R_{-90}(v) = n(n \cdot v) - (n \times v)
\]

\[
R_{+90}(v) = n(n \cdot v) + (n \times v)
\]

Here `×` is the cross product and `·` is the dot product.

For each selected source slot `(p, s)`:
1. rotate `p`;
2. rotate `s`;
3. look up the destination slot `(rotated_p, rotated_s)`;
4. record the source-to-destination mapping.

Keep unselected slots fixed.

Use one clearly documented permutation convention:

`new_state[destination_index] = old_state[source_index]`

This convention is important. A source/destination mix-up can produce move functions that look plausible but are incorrect.

Generate six clockwise permutations. Derive each counter-clockwise permutation as the inverse of its clockwise permutation, or generate it independently and test that both are inverses.

### 5.5 Move application

Use an immutable state and a move permutation:

```python
def apply_permutation(
    state: CubeState,
    permutation: tuple[int, ...],
) -> CubeState:
    result = [""] * STICKER_COUNT

    for source_index, destination_index in enumerate(permutation):
        result[destination_index] = state[source_index]

    return tuple(result)
```

The exact implementation may vary, but it must follow the documented mapping convention.

Applying one move returns a new tuple. It must not mutate the original state.

---

## 6. Move model and notation

### 6.1 Primitive move set

The solver uses 12 primitive actions:

`U, U', D, D', L, L', R, R', F, F', B, B'`

Every primitive action costs one QTM unit.

A simple representation is:

```python
@dataclass(frozen=True)
class Move:
    face: str
    clockwise: bool
```

Use a fixed move order in one constant, for example:

```python
MOVE_ORDER = (
    Move("U", True), Move("U", False),
    Move("D", True), Move("D", False),
    Move("L", True), Move("L", False),
    Move("R", True), Move("R", False),
    Move("F", True), Move("F", False),
    Move("B", True), Move("B", False),
)
```

Keep this order stable so benchmarks and unit tests remain reproducible.

### 6.2 Inverse moves

The inverse of a clockwise move is the counter-clockwise move on the same face, and vice versa.

```python
def inverse_move(move: Move) -> Move:
    ...
```

For a sequence, reverse the order and invert every move:

\[
(A,B,C)^{-1} = (C^{-1},B^{-1},A^{-1})
\]

### 6.3 Scramble parser

Support:
- `R`
- `R'`
- `U2` (expanded to `U, U`)
- sequences separated by whitespace.

Under QTM, `U2` is two primitive moves. The parser should normalize it rather than add a one-cost half-turn action to the search graph.

Examples:

```text
"R U F' L D'"
"U2 R F2"
```

Reject invalid tokens with an informative message that identifies the bad token.

---

## 7. Scramble generation

Use the standard `random` module with an isolated seeded generator:

```python
rng = random.Random(seed)
```

The generator should:
1. choose a face and direction for each requested primitive move;
2. avoid choosing the same face as the immediately previous move;
3. use the fixed set of 12 primitive moves;
4. apply the chosen sequence to the solved state;
5. return the sequence and final state.

Suggested contract:

```python
@dataclass(frozen=True)
class Scramble:
    moves: tuple[Move, ...]
    state: CubeState
    seed: int | None
```

```python
def generate_scramble(length: int, seed: int | None = None) -> Scramble:
    ...
```

A seeded generator should return the same sequence every time for the same Python version and implementation.

A random scramble sequence is not guaranteed to be a shortest solution in reverse. Avoid describing its requested move count as the distance from the scrambled state to solved.

---

## 8. Search implementation

### 8.1 Implicit graph

Each valid cube state is a graph vertex. Each primitive quarter-turn creates an edge to a neighbouring state.

The graph is not stored as a large adjacency list. Instead, when a state is expanded, generate its neighbours by applying the 12 primitive moves.

This is an **implicit state-space graph**.

Important DSA concepts:

- vertex: a cube state;
- edge: one legal quarter-turn;
- neighbour generation: apply a move;
- visited set/map: avoid repeated exploration;
- frontier: states waiting to be expanded;
- parent pointer: remember how a state was reached.

### 8.2 Ordinary BFS

Use:

```python
from collections import deque
```

Core outline:

```python
queue = deque([start])
parent = {start: None}

while queue:
    current = queue.popleft()

    if current == goal:
        return reconstruct_path(parent, current)

    for move in MOVE_ORDER:
        neighbour = apply_move(current, move)

        if neighbour not in parent:
            parent[neighbour] = (current, move)
            queue.append(neighbour)
```

This is an outline, not a substitute for the required result model, metrics, timeouts, and node limits.

Because every primitive move has equal cost, BFS returns a minimum-move solution when it completes.

### 8.3 Path reconstruction for BFS

Store each discovered state's parent and the move used to reach it.

For example:

`parent[child] = (parent_state, move_from_parent_to_child)`

Starting at the goal:
1. follow parent pointers back to the start;
2. collect the stored moves;
3. reverse the collected list.

Verify the result by replaying it from the original start state.

### 8.4 Bidirectional BFS

Use two searches:

- forward search begins at the scrambled state;
- backward search begins at the solved state.

Maintain separate:
- frontiers;
- visited/parent dictionaries;
- expanded counters;
- generated counters.

Expand a complete BFS layer at a time. A practical strategy is to expand the side with the smaller current frontier, which can reduce work in unbalanced searches.

When a newly discovered state is already present in the opposite visited map, the searches have met.

#### Forward parent information

For a forward-discovered state:

`forward_parent[child] = (parent_state, move_parent_to_child)`

This allows reconstruction from the meeting state back to the start, followed by reversal.

#### Backward next-step information

Suppose backward search is currently at `current`, and it discovers:

`child = apply_move(current, move)`

To travel from `child` toward the goal, use the inverse move. Store:

`backward_next[child] = (current, inverse_move(move))`

This distinction is essential. A backward-search edge must be stored in the direction needed for the final solution, not merely in the direction in which the backward frontier explored it.

#### Join the paths

1. Walk from the meeting state through `forward_parent` to the start.
2. Reverse those collected forward moves.
3. Begin at the meeting state and follow `backward_next` until the goal.
4. Concatenate the two move sequences.
5. Replay the complete sequence from the original scramble.
6. Accept it as solved only if the final state equals the solved state.

The search should expand complete layers and stop at the first valid frontier intersection under the standard unweighted bidirectional BFS procedure. Test optimality against ordinary BFS for many shallow states.

### 8.5 Complexity discussion

Let:
- `b` be the effective branching factor;
- `d` be the solution depth.

A conventional BFS has worst-case time and memory growth on the order of:

\[
O(b^d)
\]

Bidirectional BFS can reduce the explored depth from approximately `d` to approximately `d/2` on each side, giving an idealized search-growth intuition around:

\[
O(b^{d/2})
\]

This is an explanatory approximation, not a guaranteed runtime or exact bound for every cube state. The effective branching factor is affected by repeated states and inverse moves, while memory remains a major constraint.

### 8.6 Search safety limits

Both algorithms should accept limits such as:
- `max_nodes`;
- `max_seconds`.

Use `time.perf_counter()` to measure elapsed time.

Check limits during search and return a structured `limit_reached` result. Do not crash, hang indefinitely, or return a partial path as if it were a complete solution.

---

## 9. Search result structure

Use a dataclass such as:

```python
@dataclass
class SearchResult:
    algorithm: str
    status: str
    solution: tuple[Move, ...] | None
    solution_length: int | None
    elapsed_seconds: float
    expanded_nodes: int
    generated_nodes: int
    visited_states: int
    max_frontier_size: int
    forward_visited: int | None = None
    backward_visited: int | None = None
    message: str = ""
```

Possible statuses:
- `solved`
- `already_solved`
- `not_found`
- `limit_reached`

Use the same metric definitions for both algorithms wherever possible. Document any metric whose meaning differs between implementations.

---

## 10. CLI design

Use `argparse` and keep CLI code thin. It should call functions from the core package rather than contain cube or search logic.

### 10.1 Generate a scramble

```bash
python -m pocket_cube.cli scramble --length 8 --seed 42
```

Expected output should show:
- seed;
- scramble sequence;
- resulting state in a readable representation or compact debug form.

### 10.2 Solve a scramble

```bash
python -m pocket_cube.cli solve --scramble "R U F' L D'" --algorithm bibfs
```

The command should show:
- normalized scramble;
- selected algorithm;
- QTM cost model;
- solution sequence;
- solution length;
- verification result;
- elapsed time and search metrics.

Also support:

```bash
python -m pocket_cube.cli solve --scramble "R U F' L D'" --algorithm bfs
```

### 10.3 Benchmark both algorithms

```bash
python -m pocket_cube.cli benchmark --depths 3 4 5 --seed 42
```

Generate a set of fixed scrambles and run both algorithms against exactly the same starting states. Print a table with:
- scramble;
- algorithm;
- status;
- solution length;
- elapsed seconds;
- expanded nodes;
- generated nodes;
- visited states.

Optional improvement: write results to CSV or JSON in `benchmarks/`.

Do not benchmark only one randomly selected case and present it as proof that one algorithm is always faster.

---

## 11. Testing strategy

Testing should be layered. A solver that returns a plausible-looking move string is not necessarily correct.

### 11.1 Geometry tests

- There are exactly 24 unique sticker slots.
- Every face has exactly four sticker slots.
- Every slot maps to exactly one index.
- Each generated move permutation contains all indices from `0` through `23` exactly once.
- Rotated source slots always exist in the reverse index.

### 11.2 Move tests

For every face:

- clockwise four times returns the original state;
- clockwise then counter-clockwise returns the original state;
- counter-clockwise then clockwise returns the original state;
- clockwise and counter-clockwise permutations are inverses;
- every move preserves the count of four stickers per colour;
- the source state remains unchanged.

### 11.3 Notation tests

- ordinary clockwise tokens parse;
- prime tokens parse;
- half-turn tokens expand to two quarter turns;
- empty input is handled deliberately;
- malformed faces and suffixes raise clear errors;
- formatting and parsing are consistent for supported notation.

### 11.4 Scramble tests

- same seed and length give the same sequence;
- different seeds can produce different sequences;
- requested primitive sequence length is respected;
- no consecutive same-face turns are generated;
- replaying the sequence gives the returned state;
- zero-length scramble returns the solved state.

### 11.5 Solver tests

- solved state returns an empty solution;
- one-move scramble solves in one move;
- a scramble followed by its inverse solves;
- solution replay reaches the solved state;
- input state remains unchanged;
- BFS and Bidirectional BFS produce equal optimal lengths for shallow test cases;
- resource limits return `limit_reached`;
- no path is marked successful unless replay verification passes.

Use deterministic test cases. Do not depend on random seeds without fixing them.

---

## 12. Implementation milestones

Complete these milestones in sequence. Keep each milestone small enough to test and review.

### Milestone 1 — Project skeleton

**Build**
- repository structure;
- `pyproject.toml`;
- package initialization;
- pytest configuration;
- README skeleton.

**Acceptance**
- editable installation works;
- Python can import `pocket_cube`;
- pytest discovers a simple passing test.

### Milestone 2 — Geometry and state

**Build**
- coordinate constants;
- face normals;
- corner positions;
- deterministic sticker slots;
- solved-state constructor;
- basic state validation.

**Acceptance**
- exactly 24 slots;
- four stickers per face;
- each face has four slots;
- solved state has four of each colour;
- unit tests pass.

### Milestone 3 — Move engine

**Build**
- dot and cross product helpers;
- integer ±90-degree rotation;
- six face permutations;
- six inverse permutations;
- move application and inversion.

**Acceptance**
- all move permutations are bijections;
- inverse and four-turn tests pass;
- colour counts are preserved;
- original states are not mutated.

Do not start BFS until this milestone is stable.

### Milestone 4 — Notation and scrambles

**Build**
- move notation;
- parser;
- sequence inversion;
- formatter;
- seeded scramble generation.

**Acceptance**
- parsing tests pass;
- same seed reproduces the same scramble;
- scramble replay matches the returned state.

### Milestone 5 — Search result and BFS

**Build**
- `SearchResult` dataclass;
- path reconstruction;
- ordinary BFS;
- elapsed time and counters;
- time and node limits.

**Acceptance**
- solved, one-move, and shallow scrambles pass;
- returned paths replay correctly;
- limits return clear statuses.

### Milestone 6 — Bidirectional BFS

**Build**
- forward and backward frontier management;
- level-by-level expansion;
- correct backward next-step pointers;
- meeting-state detection;
- path joining;
- metrics.

**Acceptance**
- solution replay passes;
- shallow solution lengths match BFS;
- already-solved and limit cases pass;
- tests cover meetings found from either expansion side.

### Milestone 7 — CLI and benchmarks

**Build**
- `scramble`;
- `solve`;
- `benchmark`;
- readable reporting.

**Acceptance**
- documented commands work from the repository root;
- CLI reports verification;
- both algorithms run on identical benchmark states.

### Milestone 8 — Documentation and presentation

**Build**
- installation steps;
- usage examples;
- architecture explanation;
- DSA concept mapping;
- complexity discussion;
- benchmark methodology;
- limitations and future work.

**Acceptance**
- a new student can clone, install, test, scramble, solve, and benchmark using README instructions.

### Milestone 9 — Optional extensions

Only start after all MVP acceptance tests pass.

Possible extensions:
1. IDA* search.
2. Admissible heuristics and heuristic comparison.
3. Compact corner-permutation/orientation representation.
4. Precomputed move tables or distance tables.
5. Pygame cube visualization.
6. Animated solution playback.
7. Solution explanation by face-turn sequence.

Keep each extension in a separate branch or clearly separated module so the original BFS and Bidirectional BFS remain available for comparison.

---

## 13. DSA concepts demonstrated

| DSA concept | Where it appears | What to explain in the presentation |
|---|---|---|
| Immutable tuple | Cube state | Why immutable/hashable states are safe dictionary keys |
| Arrays / indexing | Sticker slots and permutations | How a move rearranges indexed sticker values |
| Permutations | Face-turn engine | How a move maps every source index to a destination index |
| Graphs | State-space model | States are vertices and moves are edges |
| Implicit graph | Neighbour generation | Why the graph is generated during search instead of stored |
| Queue | BFS frontier | Why FIFO order explores states by increasing depth |
| Hash table | Parent/visited dictionaries | Fast average-case state lookup |
| Set/dictionary membership | Duplicate detection | Why a previously discovered state is not added again |
| Parent pointers | Search history | How the solution path is reconstructed |
| Bidirectional search | Main solver | Why searching from both ends can reduce explored depth |
| Complexity analysis | Benchmark and report | Time and memory growth as scramble depth increases |
| Testing invariants | Move engine | How mathematical properties catch implementation errors |

Also explain the difference between theoretical complexity and measured performance. Timing depends on hardware, Python version, state representation, and implementation details.

---

## 14. Benchmark methodology

A fair comparison must control the inputs.

1. Generate a fixed list of scrambles from known seeds.
2. Convert each scramble to a starting cube state once.
3. Give the exact same starting state to BFS and Bidirectional BFS.
4. Use the same 12 QTM primitive moves for both.
5. Use identical resource limits.
6. Record the status, solution length, elapsed time, expanded nodes, generated nodes, and visited states.
7. Verify every returned solution.
8. Report timeouts and memory limits rather than omitting them.

Recommended first experiment:
- scramble depths: 2, 3, 4, 5, and 6;
- multiple seeds per depth;
- repeat measurements if time is noisy;
- report means or medians and preserve individual results.

Do not make unsupported claims such as “Bidirectional BFS is always 100 times faster.” Report what the actual measurements show.

---

## 15. Risks and mitigations

| Risk | Why it matters | Mitigation |
|---|---|---|
| Incorrect move direction | Search may solve the wrong state transition system | Define clockwise from outside and test inverse/four-turn properties |
| Incorrect permutation indexing | States may be corrupted silently | Document source-to-destination mapping and test bijections |
| Incorrect backward path | Bidirectional BFS may output an invalid sequence | Store inverse moves in backward pointers and replay every result |
| Search memory use | BFS frontiers and visited maps grow quickly | Use Bidirectional BFS, node/time limits, and shallow benchmarks |
| Inconsistent move costs | Optimality claims become misleading | Keep all search actions as unit-cost quarter turns |
| Invalid hand-entered states | Colour counts alone do not guarantee physical reachability | MVP accepts states generated by legal moves; document validator limits |
| Overengineering | Optional features can delay the core DSA work | Finish the CLI solver and tests before adding graphics or IDA* |

---

## 16. Final acceptance checklist

### Core engine
- [ ] 24 sticker slots are generated deterministically.
- [ ] Solved state contains four stickers of each face colour.
- [ ] All 12 primitive moves are generated.
- [ ] Every permutation is a bijection.
- [ ] Move/inverse and four-turn invariants pass.
- [ ] Input states are not mutated.

### Scramble
- [ ] Parser handles standard quarter-turn notation.
- [ ] `2` suffix expands into two primitive turns.
- [ ] Seeded scrambles are reproducible.
- [ ] Scramble replay is verified.

### Search
- [ ] BFS uses a FIFO queue.
- [ ] Both solvers use hashable states and duplicate detection.
- [ ] Parent pointers reconstruct paths.
- [ ] Bidirectional BFS uses correct backward pointers.
- [ ] Both solvers find shortest QTM solutions when they complete.
- [ ] Limits return an explicit status.
- [ ] Every solution is replayed and verified.

### Application
- [ ] CLI scramble command works.
- [ ] CLI solve command works with both algorithms.
- [ ] Benchmark command uses identical inputs for both solvers.
- [ ] README is complete.
- [ ] Tests pass.

---

## 17. Suggested project demonstration

A clear 5–7 minute demonstration can follow this sequence:

1. Show the solved Pocket Cube state and explain the 24-sticker model.
2. Generate a seeded scramble and show that the same seed is reproducible.
3. Explain one face turn as a permutation of sticker indices.
4. Run ordinary BFS on a shallow scramble and explain the queue and visited dictionary.
5. Run Bidirectional BFS on the same scramble and explain the two frontiers.
6. Show the reconstructed solution and replay verification.
7. Compare expanded states and elapsed time, then explain why measured results vary.
8. Close with complexity, current limitations, and possible IDA*/visualization extensions.

The strongest presentation is not the one with the most features. It is the one where the state model, search algorithms, correctness tests, and measured results are all understandable and defensible.
