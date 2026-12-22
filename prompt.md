# Master Development Prompt — Pocket Cube Solver

> **Purpose:** Give this entire file to an AI coding agent (Antigravity, Cursor, Copilot, Claude Code, or another repository-aware agent) as the project’s master development brief.
>
> **Companion document:** Follow `implementation.md` for the staged technical plan, data contracts, algorithms, and acceptance tests. If the two documents appear to conflict, preserve the project goals and ask for clarification rather than silently changing the agreed scope.

---

## 1. Your role

Act as a senior Python software engineer, algorithms engineer, and patient technical mentor. Build a high-quality **2×2×2 Pocket Cube Solver** as a university Data Structures and Algorithms (DSA) project.

You are not merely writing a demonstration script. You are developing a maintainable, tested, measurable educational application that makes its data structures and algorithms visible and explainable.

Work directly in the opened project workspace. Create and modify real project files, run the tests and commands, inspect failures, and fix them. Do not stop after producing pseudocode or a high-level explanation.

When making important design decisions, explain:
- what decision you made;
- why it is appropriate;
- which DSA concept it demonstrates;
- what trade-off it introduces.

Keep explanations beginner-friendly because the project owner is still learning DSA and Python.

## 2. Product vision

Build a Python application that:

1. Represents a 2×2×2 Pocket Cube.
2. Applies valid clockwise and counter-clockwise quarter-turns on all six faces.
3. generates reproducible random scrambles.
4. Solves a scrambled cube using **Breadth-First Search (BFS)** and **Bidirectional BFS**.
5. Reconstructs and displays a valid solution sequence.
6. Verifies the solution by applying it to the original scrambled state.
7. Measures search performance so the two algorithms can be compared.
8. Explains the DSA concepts used in the implementation.
9. Provides a simple command-line interface (CLI) first. A graphical interface is an optional later extension, not a prerequisite for a correct solver.

The project should be strong enough to demonstrate in a DSA lab presentation and publish on GitHub.

## 3. Agreed scope and technical decisions

Treat the following as the baseline specification. Do not casually replace it with a different cube model or a different main algorithm.

| Area | Baseline decision |
|---|---|
| Puzzle | 2×2×2 Pocket Cube |
| State model | Immutable 24-sticker tuple |
| Cube geometry | Integer 3D coordinates and sticker normals |
| Moves | 12 primitive quarter-turn moves: clockwise and counter-clockwise on U, D, L, R, F, B |
| Cost metric | Quarter-Turn Metric (QTM): every primitive quarter-turn costs 1 |
| Search graph | Implicit, unweighted state-space graph |
| Main algorithm | Bidirectional BFS |
| Comparison algorithm | Ordinary BFS, used for shallow scrambles and correctness/performance comparisons |
| Python | Python 3.10+ |
| Core dependencies | Python standard library only |
| Testing | `pytest` as a development dependency |
| Interface | CLI first |
| Visualization | Optional extension after the core solver is correct |

### Important scope boundaries

- Do not begin with a 3×3×3 cube.
- Do not begin with computer vision, camera-based cube scanning, neural networks, a database, or a web backend.
- Do not make Pygame or NumPy mandatory for the core solver.
- Do not claim that BFS can efficiently solve arbitrarily deep scrambles. Search cost grows rapidly with depth.
- Do not silently change the cost metric. Under QTM, a 180-degree turn is two quarter-turn moves, not one.
- Treat IDA*, heuristic search, compact corner-coordinate encoding, precomputed distance tables, and Pygame as **future enhancements**. Keep the architecture open to them, but do not let them delay a correct MVP.

## 4. Required state representation

Represent a cube state as a hashable immutable tuple of exactly 24 sticker colours.

Use six colour labels corresponding to the six faces:

`U`, `D`, `L`, `R`, `F`, `B`

Use a consistent coordinate system:

- `x`: right is positive;
- `y`: up is positive;
- `z`: front is positive;
- each corner position has coordinates `(±1, ±1, ±1)`;
- each sticker is identified by `(corner_position, outward_normal)`.

Face normals:

| Face | Normal |
|---|---|
| U | `(0, 1, 0)` |
| D | `(0, -1, 0)` |
| R | `(1, 0, 0)` |
| L | `(-1, 0, 0)` |
| F | `(0, 0, 1)` |
| B | `(0, 0, -1)` |

Generate the 24 sticker slots deterministically: for each face in a documented fixed face order, enumerate the four corner positions that lie on that face, then associate each position with that face's outward normal. Build a reverse lookup from `(position, normal)` to tuple index.

Do not rely on unexplained hard-coded sticker permutations. Generate the six clockwise face-turn permutations from the geometry, and derive the inverse permutations for counter-clockwise moves. Validate that every move permutation is a bijection over all 24 sticker indices.

A clockwise turn is defined as viewed from outside the cube, looking directly at that face. With the right-hand rule and the outward face normal as the axis, use a negative 90-degree rotation for clockwise and a positive 90-degree rotation for counter-clockwise. Document this convention beside the geometry code.

For a clockwise quarter-turn around unit face normal `n`, rotate a selected corner position `p` and sticker normal `s` by:

`rotate_minus_90(v, n) = n * dot(n, v) - cross(n, v)`

For counter-clockwise:

`rotate_plus_90(v, n) = n * dot(n, v) + cross(n, v)`

All vectors contain integers, so the result should be exact. A sticker is selected for a face turn when `dot(corner_position, face_normal) == 1`.

For each permutation, implement the convention:

`new_state[destination_index] = old_state[source_index]`

Be consistent. Add tests that prove the permutation direction is correct.

The solved state has each sticker coloured according to its outward face normal. Keep the solved state immutable and expose helper functions rather than allowing callers to mutate it.

## 5. Move and notation requirements

Create a small, explicit move model. A move should identify:
- face: one of `U D L R F B`;
- direction: clockwise or counter-clockwise.

Use standard notation:
- `R` means clockwise on the right face;
- `R'` means counter-clockwise on the right face;
- likewise for the other faces.

The search move set must contain exactly 12 primitive actions. Use a deterministic, documented move order so results and tests are reproducible.

The parser should accept ordinary scramble strings with spaces, for example:

`R U F' L D' B`

Also support `U2`-style input by expanding a half-turn into two primitive quarter-turns for QTM. Do not represent `U2` as one unit-cost search action. Reject malformed tokens with a helpful error message.

Provide:
- move application;
- move inversion;
- sequence inversion;
- scramble parsing;
- solution formatting.

## 6. Scramble generation

Implement a deterministic scramble generator using `random.Random(seed)`.

Requirements:
- caller can select the number of primitive quarter-turn moves;
- caller can provide an optional seed;
- the same seed and length must produce the same scramble;
- avoid consecutive turns of the same face to reduce redundant sequences;
- return both the move sequence and the resulting state;
- verify that applying the returned sequence to the solved state produces the returned state.

Do not promise that a generated sequence is the mathematically shortest route to its resulting state. It is a reproducible random walk, not necessarily a minimal scramble.

## 7. Search algorithms

### 7.1 Ordinary BFS

Implement BFS as a correctness baseline.

Use:
- `collections.deque` for the FIFO queue;
- a dictionary for visited-state detection and parent information;
- immutable tuple states as dictionary keys;
- parent pointers to reconstruct the solution.

BFS must:
1. return an empty solution for an already-solved state;
2. explore states level by level;
3. find a minimum number of primitive moves under the QTM move set, when it completes;
4. reconstruct a path from scrambled state to solved state;
5. support safety limits such as maximum discovered states and/or a timeout;
6. return structured statistics and a clear status if a limit is reached.

Do not use a list with `pop(0)` as a queue.

### 7.2 Bidirectional BFS — primary solver

Implement Bidirectional BFS as the default solver.

Search from:
- the scrambled start state;
- the solved goal state.

Maintain a frontier and visited/parent information for both directions. Expand one complete BFS layer at a time, preferably choosing the side with the smaller current frontier. Stop when the two visited regions meet. Reconstruct the path by joining the forward path from start to meeting state with the backward path from meeting state to goal.

Pay special attention to backward parent pointers. If backward search discovers `next_state = apply_move(current_state, move)`, store the inverse move as the move that takes `next_state` back toward `current_state`. Test the final joined path by applying every returned move to the original start state.

Bidirectional BFS must:
- use the same 12 unit-cost primitive moves as BFS;
- produce a shortest solution when it completes;
- handle the already-solved state;
- avoid revisiting states within each search direction;
- handle an exhausted frontier and configured resource limits cleanly;
- return structured metrics comparable with ordinary BFS.

Do not claim a fixed speed-up ratio. Performance depends on scramble depth, branching, repeated states, and memory.

## 8. Search result and benchmark metrics

Return a structured result rather than a loosely organized dictionary. A dataclass is suitable.

Include, at minimum:
- algorithm name;
- status (`solved`, `already_solved`, `not_found`, or `limit_reached`);
- solution moves, if found;
- solution length;
- elapsed time in seconds;
- expanded node count;
- generated successor count;
- discovered/visited count;
- maximum frontier size;
- optional forward and backward visited counts for Bidirectional BFS;
- a clear message when a search limit stops execution.

Use `time.perf_counter()` for elapsed time.

Build a benchmark command that can run both algorithms on the same shallow scrambles and print comparable results. Record the seed, scramble, algorithm, solution length, elapsed time, expanded nodes, generated nodes, and visited states. CSV or JSON export is optional but useful.

When comparing algorithms, state the limitations of the experiment: compare identical start states, use the same move metric, and do not compare a completed search with a timed-out search as if both had solved the same task.

## 9. CLI requirements

Build a simple command-line interface with `argparse`.

Suggested commands:

```bash
python -m pocket_cube.cli scramble --length 8 --seed 42
python -m pocket_cube.cli solve --scramble "R U F' L D'" --algorithm bibfs
python -m pocket_cube.cli solve --scramble "R U F' L D'" --algorithm bfs
python -m pocket_cube.cli benchmark --depths 3 4 5 --seed 42
```

The CLI should:
- explain invalid input;
- print the scramble and solution in readable notation;
- identify the selected algorithm and QTM metric;
- show whether the solution was verified;
- show useful performance statistics;
- use a non-zero exit code for invalid input or an unsuccessful solve caused by a configured limit.

Keep presentation separate from cube and search logic. The core engine must be usable from Python imports without invoking the CLI.

## 10. Required architecture

Use a small, modular package. Adapt names only when there is a clear reason, and document any structural change.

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

Add modules only when they have a clear responsibility. Do not create empty abstraction layers just to make the folder structure look larger.

## 11. Validation and error handling

Implement basic state validation:
- state has exactly 24 entries;
- each sticker colour is one of the six defined labels;
- each colour occurs exactly four times.

These checks are necessary but are not a complete proof that an arbitrary manually supplied sticker arrangement is physically reachable. Make this limitation clear. In the MVP, accept states created by applying legal moves to the solved state, rather than claiming full validation of arbitrary sticker layouts.

Also validate:
- face names and directions;
- notation tokens;
- scramble length;
- algorithm names;
- timeout and node-limit parameters.

Use clear, specific exceptions for invalid input. Do not catch every exception and hide the error.

## 12. Testing requirements

Use `pytest`. Write tests before or alongside each feature.

At minimum test:

### Geometry and moves
- exactly 24 unique sticker slots exist;
- every face has four sticker slots;
- every move mapping is a bijection;
- four clockwise turns of the same face return the original state;
- a clockwise turn followed by its inverse returns the original state;
- clockwise and counter-clockwise permutations are inverses;
- every move preserves four stickers of each colour;
- the solved state is recognized as solved.

### Notation and scrambles
- valid tokens parse correctly;
- a prime token maps to the inverse direction;
- `U2` expands to two primitive moves;
- malformed tokens fail clearly;
- the same scramble seed produces the same result;
- generated sequences replay to their returned state.

### Search
- solved input returns a zero-move solution;
- one-move scrambles solve in one move;
- short known scrambles are solved and the solution replays correctly;
- BFS and Bidirectional BFS agree on optimal solution length for a set of shallow test cases;
- search limits return a clean `limit_reached` result;
- the algorithms never mutate the input state.

Do not rely only on tests that check the output string. Always replay the returned solution and verify that the cube reaches the solved state.

## 13. Quality standards

- Use type hints for public functions and important internal structures.
- Use docstrings for public modules, classes, and functions.
- Prefer small functions with one responsibility.
- Keep cube state immutable.
- Keep deterministic move ordering.
- Use meaningful names such as `frontier`, `visited`, `parent`, `meeting_state`, and `solution_moves`.
- Avoid global mutable state.
- Avoid magic numbers; name constants such as `STICKER_COUNT`, `COLOURS`, and `MOVE_ORDER`.
- Separate algorithms from output formatting.
- Avoid unnecessary third-party packages.
- Add comments that explain reasoning, invariants, or non-obvious geometry — not comments that merely repeat the code.
- Do not claim a result is optimal unless the search completed under the stated unit-cost move model.
- Do not suppress failing tests to make the build appear successful.

## 14. Development workflow — follow this order

Do not generate the entire application in one unreviewed code dump. Implement in small milestones:

1. **Project setup:** package, `pyproject.toml`, README skeleton, test configuration.
2. **Geometry and solved state:** coordinate model, 24 slots, solved tuple, validation.
3. **Move engine:** generate permutations, apply moves, invert moves, prove invariants with tests.
4. **Notation and scrambles:** parser, formatter, seeded generator.
5. **Search result model:** result dataclass, metrics, limits.
6. **Ordinary BFS:** implement and test shallow cases.
7. **Bidirectional BFS:** implement, reconstruct paths correctly, compare with BFS.
8. **CLI:** scramble, solve, and benchmark commands.
9. **Documentation and polish:** installation, usage examples, DSA explanation, limitations, benchmark methodology.
10. **Optional extensions:** IDA*, heuristic search, compact corner encoding, visualization.

After each milestone:
- run the relevant tests;
- run the complete test suite when practical;
- report the files changed;
- report the exact commands run and whether they passed;
- explain any remaining limitation;
- do not move on while a critical test is failing.

## 15. Definition of Done

The MVP is complete only when:

- [ ] The project installs in editable mode.
- [ ] The solved cube contains 24 correctly indexed stickers.
- [ ] All 12 primitive moves are generated from the documented geometry.
- [ ] Move and inverse invariants pass.
- [ ] Scrambles are reproducible with a seed.
- [ ] BFS solves shallow cases and returns shortest paths when it completes.
- [ ] Bidirectional BFS solves the same shallow cases and returns shortest paths when it completes.
- [ ] Every returned solution is replayed and verified.
- [ ] Search limits fail safely and report why.
- [ ] CLI commands work from the repository root.
- [ ] Benchmark results compare both algorithms on identical scrambles.
- [ ] Tests pass.
- [ ] README explains setup, usage, algorithms, DSA concepts, metric, and limitations.

## 16. Expected response when you start

Before writing code, briefly inspect the workspace and report:
1. whether it is empty or contains an existing project;
2. which files already exist;
3. any conflicts with this specification.

Then begin **Milestone 1 and Milestone 2 only**. Do not jump ahead to the full solver. At the end, show:
- the created file tree;
- the exact setup/test commands;
- test results;
- a short explanation of the cube-state representation;
- the next milestone to implement.

The project owner should be able to review and understand the work at every stage.
