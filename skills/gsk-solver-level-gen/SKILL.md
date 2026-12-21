---
name: gsk-solver-level-gen
chapter: "03_gameplay_and_balance"
description: Generates mathematically guaranteed-solvable puzzle, tactical, and grid levels using backwards construction, exact solvers (MILP via scipy, 0-1 BFS for zero-cost free moves, Abelian multiset search, minimal-resource optimality proofs), mechanic-necessity ablation, Lures First red-herring decoys, never-stuck slack with live HINT from any reachable state, and parallel chunked JSON output (data/levels/chunk_NNN.json). Use during Chapter 03 for any puzzle, bridge, logic, routing, or tactical stage-based game.
---

# Solver-Verified Level Generation & Pacing (`gsk-solver-level-gen`)

## Chapter & Gate Contract

- **Chapter:** `03_gameplay_and_balance` (Gameplay Optimization, Level Generation & Systems Balance).
- **Entry Prerequisites:** Headless simulation rules (`gsk-headless-sim-core`), initial difficulty ladder in `docs/BALANCE_LEDGER.md`, and mechanic introduction schedule in `docs/GDD.md`.
- **Exit Gate:** 100% of generated levels stored across `data/levels/chunk_NNN.json` pass exact solver verification (exact `par`, minimal-resource proof, zero unsolvable seeds), pass mechanic-necessity ablation for every mechanic introduced in the level, include calibrated **"Lures First"** red-herring decoys on mid/late stages without altering optimal all-star `par`, and support live `HINT` computation from arbitrary mid-play states in `< 50ms`.

## 3-Tier Execution Adapter

Resolve available Python scientific solvers and engine test runners:

```bash
python adapters/detect_env.py --json
```

| Tier | Detection Result | Level Generation & Verification Strategy |
|---|---|---|
| **Tier A** | `godot: Tier A` + `python_libs.scipy: true` | Runs multi-core Python generator (`multiprocessing` + `scipy.optimize.milp` / exact C-speed BFS/A*) writing `data/levels/chunk_NNN.json`, then validates 100% of chunks inside Godot `--headless` against the real `SimWorld`. |
| **Tier B** | `godot: Tier B` or `scipy: true` | Runs the same Python solver pipeline via system Python/Godot CLI (or pure NumPy/BFS when `scipy` is absent). |
| **Tier C** | `python_libs.scipy: false` | Uses pure-Python stdlib exact search (0-1 BFS via `collections.deque`, Abelian multiset dynamic programming, bounded IDA*) with zero third-party packages; verifies via Node.js or Python sim mirror. |

## Step-by-Step Procedure

### 1. Select the Exact Mathematical Solver for Your Mechanic Family

Never ship levels validated only by heuristics or random walks. Match the puzzle structure to an exact solver:

| Puzzle / Mechanic Class | Exact Solver Method | Guarantees Provided |
|---|---|---|
| **Resource / Flow / Balance / Grid Allocation** | **MILP** (`scipy.optimize.milp` with integer decision vars) | Proves exact minimal resource budget (`min_budget`), feasibility, and unique/bounded optima. |
| **Grid / Graph Movement with Free vs Costed Steps** | **0-1 BFS** (`collections.deque`: push `0`-cost free moves to front, `1`-cost moves to back) | Computes exact shortest `par` in `O(V + E)` when tiles include teleporters, ice slides, or free switches. |
| **Order-Independent / Commutative Action Puzzles** | **Abelian Multiset Search** (canonical sorted action-count vector state key) | Collapses `N!` permutation blowup into polynomial state space for exact minimal move count. |
| **Sandpile / Cascade / Rewriting / Crossing Puzzles** | **Backwards Construction + Forward Exact BFS** | Constructs guaranteed-reachable goal states backwards, then runs forward BFS to verify true minimal `par` (catching unintended shortcuts). |

### 2. Run Mechanic-Necessity Ablation (Zero Ornamental Mechanics)

A level that contains a teleporter, switch, key, or hazard which the optimal solution completely ignores teaches bad mental models and bloats level clutter. For every generated candidate level:
1. Solve the full level to obtain baseline `par_full` and optimal state trajectory `path_full`.
2. For each mechanic feature `M` present on the board (e.g., locked gate, bounce pad, fragile tile, color switch), run an ablation check:
   - Remove or neutralize `M` (or verify whether `path_full` exercises `M`) and re-solve to obtain `par_ablated`.
   - **Accept** only if removing `M` either makes the level strictly easier (`par_ablated < par_full`), strictly harder/unsolvable, or changes the optimal route so `M` is genuinely exercised by the player.
   - **Reject** candidates where `M` is unused decoration.

Reference 0-1 BFS core for mixed free (`cost = 0`) and paid (`cost = 1`) moves:

```python
from collections import deque

def solve_01_bfs(start_state, is_goal, neighbors_fn):
    dist = {start_state: 0}
    parent = {start_state: None}
    q = deque([start_state])
    while q:
        state = q.popleft()
        d = dist[state]
        if is_goal(state):
            return d, reconstruct_path(parent, state)
        for nxt, action, cost in neighbors_fn(state):  # cost in (0, 1)
            nd = d + cost
            if nd < dist.get(nxt, 10**9):
                dist[nxt] = nd
                parent[nxt] = (state, action)
                if cost == 0:
                    q.appendleft(nxt)
                else:
                    q.append(nxt)
    return None, []
```

### 3. Inject "Lures First" Red-Herring Decoys (Without Shifting Optimal Par)

Straight corridors with a single legal path feel robotic; blind dead-ends feel unfair. Use the **"Lures First"** decoy algorithm for intermediate and advanced chapters:
1. Lock the verified optimal all-star path `path_full` with length `par_all_stars`.
2. Add tempting shortcut branches (e.g., a visually direct route to the exit that skips 1 optional star/collectible, or an early greedy pickup that starves a later key) **before** filling decorative empty cells.
3. Re-run the exact solver twice after each decoy mutation:
   - **All-Star Check:** Assert `solve_all_stars(board).par == par_all_stars` (decoy NEVER accidentally shortens or breaks the true 3-star solution).
   - **Lure Quality Check:** Confirm a shorter `0/1/2-star` greedy route exists (`par_greedy < par_all_stars`) or a plausible wrong turn costs `>= 2` wasted moves, creating genuine "aha!" moments without unfairness.
4. Roll back any decoy mutation that violates either invariant.

### 4. Guarantee Never-Stuck Slack & Live `HINT` From Current State

- **Never-Stuck Slack:** Where a game grants finite moves/energy (`budget = par + slack`), verify that starting mistakes within onboarding chapters leave recovery room or trigger an immediate non-punitive soft-lock detector (`is_dead_end(current_state) == true` -> prompt free Undo).
- **Live `HINT` Engine:** Do NOT store only a static hardcoded solution from turn 0 (which breaks the instant a player takes one off-script move). Run the lightweight exact solver (0-1 BFS / bounded A*) from the **current live state** inside `scripts/sim/hint_solver.gd`:
  - If solvable from current state: highlight the exact next optimal move.
  - If current state is a mathematical dead-end: instruct `UNDO` back to the newest ancestor in `command_history` that remains solvable!

### 5. Pace Difficulty Waves & Output Parallel Chunked JSON

Structure progression in rhythmic waves rather than a monotonous linear ramp—for example a 6-stage cadence `Normal, Normal, Hard, Normal, Normal, Peak/Mega-Hard` (`N N H N N V`) with recovery breathers after every spike.

Scale generation cleanly to `500–10,000` levels using parallel worker processes and chunked storage:
- Split output into `data/levels/chunk_000.json`, `chunk_001.json`, ... (`50–100` levels per chunk) plus a lightweight `data/levels/index.json` manifest (level ID -> chunk file, chapter, `par`, difficulty band, mechanics bitmask).
- Store each level compactly with `id`, `seed`, `par`, `min_resources`, `mechanics`, `decoy_count`, `solution_sample` (for fast regression replay), and board payload.
- Chunking avoids loading a 20 MB monolithic JSON on mobile startup and keeps git diffs surgical when regenerating a single chapter.

Canonical chunked level schema (`data/levels/chunk_000.json`):

```json
{
  "chunk_id": 0,
  "schema_version": 1,
  "levels": [
    {
      "id": "ch01_lv001",
      "seed": 41001,
      "difficulty_band": "N",
      "par": 7,
      "min_resources": 3,
      "slack": 2,
      "mechanics": ["bridge", "switch"],
      "decoy_count": 1,
      "par_greedy_lure": 5,
      "solution_sample": ["R", "R", "U", "ACT", "L", "U", "U"],
      "board": { "w": 6, "h": 6, "tiles": [] }
    }
  ]
}
```

## Verification Gate

Run the cross-verification suite inside the real game simulation:

```bash
# 1. Generate or verify chunks in Python
python tools/generate_levels.py --verify-only --dir data/levels

# 2. Replay 100% of stored solutions inside headless Godot SimWorld
<godot_console> --headless --audio-driver Dummy --path <project_root> --script tests/verify_levels.gd
```

Mandatory pass criteria:
1. **100% Solvability & Exact Par:** Every level in `data/levels/chunk_*.json` replays its `solution_sample` cleanly inside `SimWorld` in exactly `par` moves/cost with `victory == true`.
2. **Ablation Integrity:** `0` levels contain unused/dead mechanics (`ablation_pass_rate == 100%`).
3. **Decoy Invariant:** Every decoy-tagged level maintains unchanged `par_all_stars` and verified lure branch.
4. **Live Hint Latency:** Running `hint_solver` across 100 random mid-play states (including deliberate dead-ends) resolves in `< 50ms` p99 and either reaches victory or correctly advises `UNDO`.
5. **Chunk Index Consistency:** `data/levels/index.json` matches actual chunk counts with `0` duplicate IDs or missing files.

## Lessons

| Pitfall / Failure Mode | Root Cause | Concrete Guardrail |
|---|---|---|
| Generated puzzle has a trivial 2-move cheese shortcut bypassing the intended 10-move solution | Backwards construction guaranteed *a* solution existed, not that it was optimal. | Always run a forward exact solver (0-1 BFS / MILP) after construction to lock true minimal `par`. |
| `HINT` button breaks or suggests illegal moves once the player wanders off the pre-baked path | Hint system indexed into a static turn-0 solution array. | Compute live `HINT` from the current `SimWorld` state; if unsolvable, backtrack `command_history` and recommend `UNDO`. |
| Levels with 0-cost teleporters or sliding tiles miscalculate `par` under plain BFS | Plain BFS assumes every edge has weight `1`, treating free moves as cost `1`. | Use 0-1 BFS (`deque.appendleft` for 0-cost edges, `deque.append` for 1-cost edges). |
| Adding red-herring branches accidentally makes the 3-star path shorter or unsolvable | Decoys were stamped procedurally without re-solving. | Apply **"Lures First"** with transactional re-solve: commit each decoy only if `par_all_stars` is strictly preserved. |
| Single `data/levels.json` with 5,000 stages causes 2-second mobile startup freeze | Engine parsed a massive monolithic JSON file at boot. | Partition into `data/levels/chunk_NNN.json` (50–100 stages each) loaded on demand via `index.json`. |
| Solver spends hours exploring symmetric permutations of commutative actions | State hash encoded action history order instead of remaining resource counts. | Canonicalize state keys via Abelian multiset vectors whenever action order is commutative. |
