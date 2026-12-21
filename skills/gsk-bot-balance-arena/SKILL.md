---
name: gsk-bot-balance-arena
chapter: "03_gameplay_and_balance"
description: Builds and runs an autonomous headless playtest bot arena featuring four distinct strategic archetypes (random, safe, greedy, optimal) executing 24 to 1,000+ seeded runs via Godot headless or Node.js to measure win rates, survival curves, deadlocks, and dominant strategies, outputting structured CSV telemetry and docs/BALANCE_REPORT.md. Use during Chapter 03 before locking difficulty curves or tuning numbers by gut feeling.
---

# Headless Bot Playtest Arena (`gsk-bot-balance-arena`)

## Chapter & Gate Contract

- **Chapter:** `03_gameplay_and_balance` (Gameplay Optimization, Level Generation & Systems Balance).
- **Entry Prerequisites:** Deterministic headless `SimWorld` (`gsk-headless-sim-core`) running `>= 100x` realtime and measurable target ranges in `docs/BALANCE_LEDGER.md`.
- **Exit Gate:** Autonomous bot suite completes `>= 24` fast smoke runs (per edit) and `>= 1,000` full statistical runs (per milestone) across all 4 archetypes (`random`, `safe`, `greedy`, `optimal`) with `0` crashes, `0` infinite loops/deadlocks, verified skill stratification (`optimal > greedy/safe > random`), and a fresh machine-generated `docs/BALANCE_REPORT.md`.

## 3-Tier Execution Adapter

Resolve the headless execution engine first:

```bash
python adapters/detect_env.py --capability godot --json
```

| Tier | Detection Result | Bot Arena Execution Strategy |
|---|---|---|
| **Tier A** | `provider: "work_suite_godot"` | Launches parallel shards of `<godot_console> --headless --audio-driver Dummy --path <project_root> --script tools/balance/run_arena.gd` aggregated by `tools/balance/report.py` into `docs/BALANCE_REPORT.md`. |
| **Tier B** | `provider: "path_godot"` | Runs the identical headless GDScript arena via system `PATH` Godot (or Unity headless batch / C# `dotnet` runner). |
| **Tier C** | `provider: "web_html5_fallback"` | Runs `node tools/balance/run_arena.mjs --seeds 1000 --workers auto` directly against pure ES-module `src/sim/` and generates the same `docs/BALANCE_REPORT.md`. |

## Step-by-Step Procedure

### 1. Define the 4 Canonical Playtest Bot Archetypes

Implement a clean `BotPolicy` interface (`choose_action(snapshot, legal_actions, bot_rng) -> Dictionary`) in `tools/balance/bots.gd` (or `.mjs`) covering four distinct player profiles:

1. **`random` (Baseline / Fuzz & Crash Hunter):** Picks uniformly among all legal actions using its own isolated `bot_rng` (never touching `SimWorld` RNG). Exposes crashes, soft-locks, and overly forgiving games where button-mashing still wins.
2. **`safe` (Cautious / Defensive Average Player):** Prioritizes healing, shields, resource reserves, low-variance upgrades, and avoiding lethal thresholds. Represents a conservative newcomer.
3. **`greedy` (Short-Term Maximizer / Exploiter):** Always picks the highest immediate DPS, gold gain, or score delta without saving for future hazards or long-term synergies. Exposes glass-cannon exploits and economy snowballing.
4. **`optimal` (Lookahead / Heuristic Master):** Evaluates a 1–3 ply lookahead score or domain-weighted utility function combining survivability, tempo, synergy scaling, and win proximity. Establishes the realistic upper skill ceiling.

### 2. Design the Headless Arena Runner (`tools/balance/run_arena.gd`)

Build a CLI-configurable harness that accepts:
- `--bot=all|random|safe|greedy|optimal`
- `--runs=24` (fast iteration) or `--runs=1000` (full milestone validation)
- `--seed-start=10000` (deterministic contiguous seed range for before/after A/B diffing!)
- `--max-ticks=18000` (hard deadlock timeout guard; any run exceeding `max_ticks` without terminal victory/defeat is flagged as `DEADLOCK`)
- `--out=workplace/balance/runs.jsonl` (never touches player saves; forces `persist = false`)

Run shards in parallel across CPU cores via a thin Python orchestrator (`tools/balance/run_parallel.py`) so `1,000` full campaigns complete in seconds rather than minutes.

### 3. Record Rich Per-Run Telemetry (JSONL / CSV)

Emit one compact JSON line per completed run:

```json
{
  "seed": 10042,
  "bot": "safe",
  "class_or_build": "warden",
  "outcome": "victory",
  "survival_weeks": 12,
  "ticks": 7420,
  "final_gold": 480,
  "peak_gold": 1320,
  "damage_dealt": 48200,
  "damage_taken": 14100,
  "action_counts": {"attack": 310, "guard": 145, "upgrade": 24, "heal": 38},
  "cause_of_death": "",
  "deadlock": false
}
```

Always log `action_counts` and `cause_of_death`—they instantly reveal dominant strategies (e.g., 92% of winning actions were one single spam button) and unfair difficulty spikes (e.g., 80% of all deaths happen on Boss 3).

### 4. Generate `docs/BALANCE_REPORT.md` Automatically

Write `tools/balance/report.py` (stdlib-only Python) to ingest `runs.jsonl` and emit a structured Markdown report containing:
- **Archetype Win-Rate & Survival Matrix:** Win %, median/p10/p90 survival week/stage, mean run length, and deadlock count per bot.
- **Skill Stratification Verdict:** Automatically flags `FAIL` if `win_rate(random) > 25%` (game plays itself) or `win_rate(optimal) <= win_rate(greedy)` (strategy doesn't matter).
- **Dominant Strategy Detector:** Computes Shannon entropy / top-action share across winning runs; flags any single non-basic action or build representing `> 60%` of optimal wins.
- **Death Funnel & Choke-Point Histogram:** Top 5 stages/weeks/enemies responsible for player defeats so designers pinpoint exact spikes.
- **Before vs After Delta Table:** Diffs current metrics against the previous baseline snapshot whenever `data/*.json` changes.

Required `docs/BALANCE_REPORT.md` summary layout emitted by `report.py`:

```markdown
# Automated Bot Balance Report
- Config SHA-256: `9f4c...` | Seeds: `10000..10999` (`N=1000` per bot) | Deadlocks: `0`

| Bot Archetype | Win Rate | Median Survival | P10 / P90 | Top Action Share | Verdict |
|---|---:|---:|---|---:|---|
| `random` | `6.4%` | Week 3 | W1 / W5 | `24.8%` | PASS (`<= 25%`) |
| `safe` | `58.2%` | Week 10 | W6 / W12 | `37.1%` | PASS |
| `greedy` | `49.7%` | Week 9 | W4 / W12 | `44.5%` | PASS |
| `optimal` | `88.9%` | Week 12 | W10 / W12 | `31.2%` | PASS (`<= 60%` share) |

## Top Defeat Choke Points
1. `week_07_boss` — `34.1%` of all defeats (recommended check: `data/entities.json -> boss_02.aoe_mult`)
2. `week_04_elite` — `19.6%` of all defeats
```

### 5. Close the Quantitative Tuning Loop

Never guess balance adjustments:
1. Run `24`-seed fast check after editing `data/balance.json`.
2. Inspect `docs/BALANCE_REPORT.md` against target milestones in `docs/BALANCE_LEDGER.md`.
3. Adjust **only** JSON knobs in `data/*.json` (never hardcode exceptions in `scripts/sim/`).
4. Re-run with the **exact same `--seed-start`** to isolate true tuning impact from RNG noise.
5. Lock the chapter only after the full `1,000`-seed sweep passes all target bands.

```bash
# Fast 24-seed inner loop (< 3 seconds)
<godot_console> --headless --audio-driver Dummy --path <project_root> \
  --script tools/balance/run_arena.gd -- --bot=all --runs=24 --seed-start=10000 --no-persist
```

## Verification Gate

Execute the fast smoke run followed by the full arena sweep and report builder:

```bash
python tools/balance/run_parallel.py --runs 1000 --seed-start 10000 --bots all
python tools/balance/report.py --input workplace/balance/runs.jsonl --out docs/BALANCE_REPORT.md
```

Mandatory pass criteria:
1. **Zero Crashes & Deadlocks:** `crash_count == 0` and `deadlock_count == 0` across all `1,000+` runs.
2. **Determinism Check:** Re-running `--runs 24 --seed-start 10000` twice produces identical aggregate win rates and survival medians to 4 decimal places.
3. **Healthy Skill Separation:** `optimal` meaningfully outperforms `safe`/`greedy`, which meaningfully outperform `random`, matching the phase bands in `docs/BALANCE_LEDGER.md`.
4. **No Trivial Dominant Strategy:** No single build, item, or cheese action accounts for `> 60%` of optimal victories unless explicitly intended as a core verb.
5. **Report Generated:** `docs/BALANCE_REPORT.md` exists, is non-empty, and includes timestamp, commit/config hash, and pass/fail verdicts.

## Lessons

| Pitfall / Failure Mode | Root Cause | Concrete Guardrail |
|---|---|---|
| Comparing two balance patches produces contradictory noisy numbers | Each run used wall-clock random seeds (`randomize()`), adding huge Monte Carlo variance. | Always fix `--seed-start` identically across A/B balance iterations (Common Random Numbers). |
| Bot arena hangs indefinitely on 1 out of 500 runs | Edge-case state loop (e.g., infinite heal stalemate or unresolvable turn) had no step cap. | Enforce a strict `--max-ticks` ceiling and log any breach as a P0 `DEADLOCK` with its exact `seed`. |
| Bot's random choices corrupt the simulation's internal RNG stream | Bot called `sim.rng` instead of its own `bot_rng`. | Keep `bot_rng` completely separate from `SimWorld` RNG streams. |
| "Optimal" bot loses to "Greedy" bot, hiding real balance flaws | Optimal heuristic over-valued defensive hoarding or ignored core win conditions. | Audit `action_counts` and inspect 3 replay logs of `greedy` beating `optimal` before blaming game rules. |
| Balance tuning works for early levels but breaks late game silently | Only ran 10 short runs instead of full-campaign sweeps. | Use `24` runs for rapid local edits and mandate `1,000+` full-campaign runs for every milestone gate. |
| Headless runner takes 15 minutes sequentially on 1 CPU thread | Launched 1,000 runs inside a single Godot process. | Shard seed ranges across `os.cpu_count()` parallel headless workers and merge JSONL outputs. |
