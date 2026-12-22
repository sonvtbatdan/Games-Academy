---
name: gsk-blind-playtest-and-soak
chapter: "05_integration_qa_polish"
description: >-
  Executes two complementary pre-optimization reliability gates: (1) a
  fresh-context Blind Newcomer Playtest where an isolated agent plays without
  reading the GDD or source code and reports friction in qa/blind_playtest.json,
  and (2) a 30-60 minute or 100-cycle automated Soak Test that detects Orphan
  Nodes, RAM growth, late-session frame drops, and save/reload corruption.
  Activate after visual/tap QA passes and before Chapter 06 performance
  optimization. Do not use for initial gameplay balance tuning (Chapter 03) or
  micro-profiling shaders (Chapter 06).
---

# Blind Newcomer Playtest & Long-Session Soak Test

## Chapter & Gate Contract

- **Chapter:** `05_integration_qa_polish`
- **Required Inputs:**
  - Feature-complete playable build passing `gsk-safe-asset-binding` and `gsk-offscreen-visual-tap-qa`.
  - Working atomic save/load service (Chapter 02) and deterministic or bot-drivable gameplay loop (Chapter 03).
- **Required Outputs (Exit Gate):**
  - `qa/blind_playtest.json` produced by an isolated fresh-context agent with zero prior access to `docs/GDD.md` or source code, cataloging time-to-first-action, HUD clarity, outcome readability, and triaged `P0`/`P1`/`P2` issues.
  - `qa/soak_report.json` confirming `100+` full game cycles (or `30–60` simulated minutes) with flat RAM slope, `0` leaked Orphan Nodes, no late-session FPS degradation, and 100% save/reload state fidelity.
  - All `P0` and `P1` findings patched and verified with a clean re-run.

## 3-Tier Execution Adapter

Resolve the active runtime environment first:

```bash
python adapters/detect_env.py --capability godot --json
```

- **Tier A (Local Studio Work Suite):** Spawns an isolated fresh-context subagent restricted strictly to rendered screenshots / playable build (no repo file reads) for the Blind Playtest, and runs the local studio `godot_console` binary executing `scripts/godot_headless_harness/perf_probe.gd` plus a 100-cycle soak driver with save/reload roundtrips.
- **Tier B (Standard CLI / Open Toolchain):** Uses a separate clean LLM session (or human tester following the exact `qa/blind_playtest.json` rubric) alongside system `godot --headless` running the 100-cycle soak test and Python leak-slope analyzer.
- **Tier C (Zero-Dependency / Web HTML5 Fallback):** Runs the blind playtest via browser screenshots/recorded session with zero source context, and runs a headless Node/Python simulation soak loop (`100` match cycles + periodic JSON save/reload checksum comparisons) monitoring RSS heap growth.

## Step-by-Step Procedure

### Part A — Fresh-Context Blind Newcomer Playtest

#### 1. Enforce Information Isolation
1. Launch a brand-new subagent (or external tester session) with **strict context isolation**:
   - **Allowed inputs:** Only the playable build (or sequential screenshots + available click/key actions) and the short prompt: *"Play this game as a first-time player for 3–5 minutes without reading any manuals or source code. Report what you think the goal is, every moment you hesitated, and why you won or lost."*
   - **Forbidden inputs:** Never pass `docs/GDD.md`, `docs/SYSTEMS.md`, `scripts/`, `data/*.json`, or developer explanations. Developer knowledge creates the "curse of knowledge" and hides fatal onboarding gaps.

#### 2. Measure the 4 Core Newcomer Signals
Require the isolated tester to record concrete observations into `qa/blind_playtest.json`:
1. **Time-to-First-Action (`ttfa_seconds`):** Seconds from title screen until the player executes their first intentional core-loop move. Target: `<= 15s` (flag `P1` if `> 30s`, `P0` if the player cannot figure out how to start).
2. **Goal & Affordance Clarity:** Can the player accurately state the win condition, loss condition, and primary controls within 30 seconds purely from visuals and HUD cues?
3. **Confusing HUD / Feedback Cues:** Every icon, meter, button, or status badge whose meaning had to be guessed or was misinterpreted.
4. **Outcome Readability:** When a wave, turn, or run ends in victory or defeat, does the player immediately understand *why* it happened and *what to change* on the next attempt?

```json
{
  "tester_context": "blind_isolated_no_gdd_no_code",
  "ttfa_seconds": 9.4,
  "first_30s_goal_understood": true,
  "outcome_readability_score_1_to_5": 4,
  "findings": [
    {
      "id": "BP-01",
      "severity": "P1",
      "screen": "hud_combat",
      "observation": "Shield icon looks identical to armor upgrade button; tapped 3 times expecting action.",
      "suggested_fix": "Remove button bezel from passive HUD stat and add tooltip."
    }
  ]
}
```

#### 3. Triage & Close the Loop
- **P0 (Blocker):** Softlock, impossible-to-find Start/Play action, unreadable win/loss state, or game-breaking confusion. Fix immediately and re-test with a fresh blind session.
- **P1 (Friction):** Ambiguous icons, missing feedback on invalid moves, hidden core mechanic. Fix before Chapter 06.
- **P2 (Polish):** Minor copy or pacing suggestions; batch into backlog or polish pass.

### Part B — Long-Session Soak & Leak Test (`30–60 min` / `100+ Cycles`)

#### 1. Configure a 100-Cycle Automated Driver
1. Drive the real game loop through **at least 100 complete lifecycles** (`Main Menu -> Start Run -> Play/Combat/VFX Burst -> Save Mid-Run -> Reload Save -> Finish Win/Loss -> Retry -> Return to Menu`), either accelerated in headless mode (`Engine.time_scale` / stepped simulation) or sustained over `30–60` minutes of wall-clock play.
2. Use an isolated temporary save path (never the user's real profile directory) so mid-run save/reload integrity is genuinely exercised without side effects.

#### 2. Sample Leak & Drift Telemetry Every 10 Cycles
At cycles `10, 20, ..., 100`, sample and append to `qa/soak_report.json`:
- `orphan_nodes`: `Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)` (must stay `0` after returning to Menu and waiting 4 frames).
- `static_mem_mb`: `Performance.get_monitor(Performance.MEMORY_STATIC)` / `1048576.0` (compare cycle 20 warmup baseline vs cycle 100; steady linear climb indicates leaked `RefCounted` cycles, cached textures, or unfreed `Tween`/`Timer` closures).
- `object_count`: `Performance.get_monitor(Performance.OBJECT_COUNT)` (must plateau after warmup).
- `frame_ms_p99`: Measured via `scripts/godot_headless_harness/perf_probe.gd` at cycle 10 vs cycle 100 to catch late-session frame drops from accumulating particles, signals, or array bloat.
- `save_reload_parity`: Hash canonical game state before mid-run save and immediately after reloading from disk; require `100%` exact state match (`0` lost inventory, `0` duplicated entities, `0` NaN/null fields).

```json
{
  "cycles_completed": 100,
  "simulated_minutes": 45.0,
  "orphan_nodes_end": 0,
  "mem_baseline_c20_mb": 42.1,
  "mem_final_c100_mb": 43.4,
  "mem_growth_pct": 3.09,
  "p99_early_ms": 9.8,
  "p99_late_ms": 10.2,
  "save_reload_checks": 20,
  "save_reload_mismatches": 0,
  "samples": [
    { "cycle": 10, "orphans": 0, "static_mem_mb": 41.2, "object_count": 3120 },
    { "cycle": 20, "orphans": 0, "static_mem_mb": 42.1, "object_count": 3154 },
    { "cycle": 100, "orphans": 0, "static_mem_mb": 43.4, "object_count": 3161 }
  ]
}
```

#### 3. Diagnose Common Leak Signatures
- **Orphan Nodes climbing per cycle:** Nodes created with `.new()` and removed via `remove_child()` instead of `queue_free()`, or orphaned popup dialogs.
- **RAM climbing while Orphan Nodes == 0:** Cyclic `RefCounted` references (parent holds child ref, child holds parent ref without `WeakRef`), unbounded undo/combat history arrays, or dynamically created `ImageTexture`/`ShaderMaterial` objects never evicted.
- **Late-session FPS drop:** Unbounded `Array` growth in `_process()`, lingering `GPUParticles2D`/`3D` nodes with `one_shot = true` never freed, or duplicate signal connections accumulating on retry.

| Telemetry Signal | Healthy Plateau | Leak / Regression Trigger | First Place to Inspect |
|---|---|---|---|
| `orphan_nodes_end` | `0` | `>= 1` after menu return | `remove_child()` calls missing `queue_free()` |
| `mem_growth_pct` (C20 -> C100) | `<= 15%` | Monotonic climb every 10 cycles | Cyclic `RefCounted`, unbounded history arrays, unpooled textures |
| `p99_late_ms / p99_early_ms` | `<= 1.10×` | Steady upward drift | Duplicate `connect()` on retry, unfreed particles/timers |
| `save_reload_mismatches` | `0` | Any state hash diff | Transient node timers not serialized into save state |

## Verification Gate

```bash
# 1. Run baseline vs post-soak perf/orphan probe safely off-screen (secondary monitor or -16000,-16000, always_on_top=false)
godot --path . --position -16000,-16000 --no-focus --audio-driver Dummy \
  --script scripts/godot_headless_harness/perf_probe.gd -- \
  --scenes=menu:res://scenes/menu.tscn,play:res://scenes/main.tscn \
  --warmup=20 --samples=120 --max-orphans=0 --out=qa/soak_perf_check.json

# 2. Verify blind playtest has zero unresolved P0/P1 findings and soak report shows zero leaks
python -c "import json, pathlib, sys; bp=json.loads(pathlib.Path('qa/blind_playtest.json').read_text(encoding='utf-8')); sk=json.loads(pathlib.Path('qa/soak_report.json').read_text(encoding='utf-8')); p01=[f for f in bp.get('findings',[]) if f.get('severity') in ('P0','P1') and not f.get('resolved')]; ok=(len(p01)==0 and sk.get('cycles_completed',0)>=100 and sk.get('orphan_nodes_end',1)==0 and sk.get('save_reload_mismatches',1)==0 and sk.get('mem_growth_pct',999)<=15.0); print('GATE_PASS:', ok, 'UNRESOLVED_P0_P1:', len(p01)); sys.exit(0 if ok else 1)"
```

**PASS Criteria:**
- `qa/blind_playtest.json` completed by an isolated tester with `0` unresolved `P0`/`P1` findings and `ttfa_seconds <= 15`.
- `qa/soak_report.json` completes `>= 100` cycles with `orphan_nodes_end == 0`, post-warmup RAM growth `<= 15%` (flat plateau), `0` save/reload state mismatches, and late-session p99 frame time within `10%` of early-session baseline.

## Safety Guardrails

- **Never leak GDD or source code into the blind playtest prompt:** Even a one-sentence hint invalidates newcomer discoverability testing.
- **Always bound headless soak runs with a hard timeout** and guarantee `quit(0)` on completion so hung loops cannot stall CI.
- **Isolate soak save files** inside a temporary directory (`user://soak_tmp/` or system temp) and clean them up afterward.

## Lessons

| Date | Failure Mode Observed | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2025-10 | Developers passed all internal playtests, yet 80% of first-time testers missed the secondary action button because its icon lacked a label. | Run an isolated fresh-context Blind Newcomer Playtest before polish lock. | `qa/blind_playtest.json` required at Chapter 05 gate with `0` unresolved P0/P1. |
| 2025-12 | `Retry` reconnected a `turn_ended` signal on an autoload every run, causing exponential lag after 40 matches. | Run 100-cycle soak testing comparing cycle-10 vs cycle-100 frame times and object counts. | `soak_report.json` enforces flat memory/p99 trend across `>= 100` cycles. |
| 2026-01 | `remove_child(card)` detached UI nodes without freeing them, leaking 1,200 Orphan Nodes over 30 minutes. | Require `OBJECT_ORPHAN_NODE_COUNT == 0` after returning to Menu in `perf_probe.gd`. | `perf_probe.gd --max-orphans=0` fails the gate on any non-zero orphan leak. |
| 2026-02 | Saving mid-combat dropped active status-effect durations upon reload because timers were stored only on SceneTree nodes. | Exercise mid-run save -> reload -> canonical state hash parity inside the soak loop. | `save_reload_mismatches == 0` gate check in `qa/soak_report.json`. |
