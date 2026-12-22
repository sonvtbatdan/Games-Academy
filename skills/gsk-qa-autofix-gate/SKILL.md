---
name: gsk-qa-autofix-gate
chapter: "05_integration_qa_polish"
description: >-
  Runs the closed-loop L0-L4 QA pipeline (qa_pipeline.py, soak, safe offscreen
  tap/visual/overflow/stderr checks, export smoke) and routes failures through a
  max 3-round auto-fix loop.
---

# Closed-Loop QA & Auto-Fix Gate (`gsk-qa-autofix-gate`)

## Chapter & Gate Contract

- **Chapter:** `05_integration_qa_polish` (Skill #41 — Gateway QA & Post-Production Closure)
- **Required Inputs:**
  - Runnable game workspace following the Unified Folder Tree (`docs/CONTRACT.md`)
  - Resolved `<ACADEMY_ROOT>` (`$GSK_ACADEMY_ROOT`, `.gsk_root`, or `~/.agents/skills/.gsk_academy_root`)
  - Save/profile autoloads honoring `persist = false` so QA never mutates user save slots
- **Verified Outputs:**
  - `qa/master_qa_report.json` produced by `scripts/qa_pipeline.py` aggregating L0 -> L4 pass/fail telemetry, stderr captures, layout/overflow/overlap findings, and routed fix history
  - `qa/autofix_log.json` tracking up to 3 remediation rounds with exact owner-agent assignments and verified re-test status
- **Exit Gate:**
  - `python "$GSK_ACADEMY_ROOT/scripts/qa_pipeline.py" --target . --levels L0,L1,L2` (or `L0,L1,L2,L3,L4` pre-ship) exits `0` with `"ok": true`
  - Zero unhandled `stderr` engine errors, zero text overflows, zero overlapping interactive buttons, zero orphan node leaks, and (at L4) real exported binary smoke PASS

## 3-Tier Execution Adapter

Resolve `<ACADEMY_ROOT>` and inspect host runtime capabilities before running QA layers:

```bash
python "$GSK_ACADEMY_ROOT/adapters/detect_env.py" --json
```

- **Tier A (Local Studio Work Suite):** Runs `scripts/qa_pipeline.py` driving the studio `godot_console` binary across L0–L4 (`check_scripts.gd`, `check_data_contracts.gd`, `soak_runner.gd`, safe off-screen `offscreen_shots.gd`, `perf_probe.gd`, and `export_smoke_verify.py`), followed by multimodal visual inspection of captured PNGs and parallel owner-agent auto-fix dispatch.
- **Tier B (Standard CLI / Open Toolchain):** Runs the exact same `qa_pipeline.py` orchestrator using system `godot`/`godot4` on `PATH` (or `xvfb-run` on headless Linux CI) plus Python stdlib static/hygiene auditors and cross-platform timeout-wrapped exports.
- **Tier C (Zero-Dependency / Web HTML5 Fallback):** Runs L0 static/contract/hygiene Python auditors (`ui_and_actor_asset_audit.py`, `i18n_lexicon_linter.py`, `build_hygiene_audit.py`), Node/Python headless simulation + soak checks (L1), headless Chromium/Playwright dual-viewport layout/click checks (L2), and static bundle smoke verification (L4) without requiring Godot.

## Step-by-Step Procedure

### 1. Execute the Layered L0 -> L4 QA Pipeline

Use `scripts/qa_pipeline.py` as the single master command so every check writes structured diagnostics into `qa/master_qa_report.json`:

| Layer | Scope | Executed Tools / Harnesses | Target Milestone |
|---|---|---|---|
| **L0: Static & Contracts** | Parse errors, strict warnings, JSON/manifest foreign keys, asset/pointer hygiene, i18n keys | `check_scripts.gd`, `check_data_contracts.gd`, `ui_and_actor_asset_audit.py`, `i18n_lexicon_linter.py` | Every Wave & PR |
| **L1: Sim & Soak** | Deterministic seed replay (`seed_a == seed_b`), 100-cycle soak test, orphan count `== 0`, save/reload parity | `tests/sim/*`, `scripts/godot_headless_harness/soak_runner.gd` | Wave 2+ & Ch.05 |
| **L2: Safe Off-Screen Visual & Input** | Dual-aspect `16:9` (`1280x720`) + `9:16` (`390x844`) capture, real `root.push_input()` taps/clicks/swipes, **text overflow/clipping**, **button overlap**, `pointer_eating_containers`, **stderr capture** | `scripts/godot_headless_harness/offscreen_shots.gd` + `tests/test_e2e_input.gd` | Fast-Track & Ch.05 |
| **L3: Perf & Blind UX** | Sustained `>= 60 FPS`, `p99 <= 16.6ms`, `subviewports_always == 0`, fresh-context blind playtest (`ttfa <= 15s`) | `scripts/godot_headless_harness/perf_probe.gd`, `qa/blind_playtest.json` | Ch.05 -> Ch.06 Gate |
| **L4: Real Export Smoke** | Cross-platform timeout-wrapped release export, `LastWriteTime` freshness, real binary boot smoke, secret/regional hygiene | `scripts/export_smoke_verify.py`, `scripts/build_hygiene_audit.py` | Pre-Ship Release |

```bash
# Run L0 -> L2 during Fast-Track / Ch.05 integration
python "$GSK_ACADEMY_ROOT/scripts/qa_pipeline.py" --target . --levels L0,L1,L2

# Run full L0 -> L4 pre-release closure (includes real export smoke)
python "$GSK_ACADEMY_ROOT/scripts/qa_pipeline.py" --target . --levels L0,L1,L2,L3,L4 --max-fix-rounds 3
```

### 2. Enforce Safe Off-Screen Window Placement & Zero-Disruption Rules

Whenever L2 or L3 launches a GPU-rendered window (never `--headless` for screenshots), **NEVER** allow a window to pop up on the user's primary monitor or steal focus:

1. Route the window to a **secondary monitor** (`--screen <non_primary>`) when available, OR place it at **safe off-screen coordinates `--position -16000,-16000`** when only one display exists (avoiding small positive X offsets that can land on wide multi-monitor setups).
2. Force `always_on_top = false` on all windows/popups, launch with `--no-focus --audio-driver Dummy`, and guarantee `persist = false` across all save autoloads.
3. Capture both `stdout` and `stderr` during every run; treat any unhandled `SCRIPT ERROR`, `ERROR:`, or `RID leaked` line in `stderr` as an automatic L2 failure.
4. Keep GPU test windows open only for the exact capture frames (a few seconds), always invoke `quit(exit_code)` on every branch, and terminate ONLY the specific spawned PID if a timeout fires (never kill the user's Godot Editor).

### 3. Run the 3-Round Closed-Loop Auto-Fix Router

When `qa/master_qa_report.json` returns `"ok": false`, do **NOT** patch files blindly in one monolithic pass. Execute a strict **maximum 3-round auto-fix loop**:

1. **Triage & Map Failing File -> Owning Agent (`docs/CONTRACT.md`):**

| Failure Signature in `qa/master_qa_report.json` | Routed Owner Agent | Allowed Fix Globs |
|---|---|---|
| Sim assertion, desync, soak state mismatch, `NaN` | `Agent-Sim` | `scripts/sim/**`, `tests/sim/**` |
| Text overflow, button overlap, `0x0` control, `pointer_eating_containers`, failed tap/swipe | `Agent-UI` | `scripts/view/**`, `scripts/view/ui/**`, `tests/ui/**` |
| Shader compile error, stuck hit-stop `time_scale`, audio bus clip, particle leak | `Agent-VFX-Audio` | `scripts/vfx/**`, `scripts/audio/**`, `shaders/**` |
| Broken JSON foreign key, missing `asset_manifest.json` ID, `i18n` placeholder mismatch | `Agent-Core` | `scripts/core/**`, `scripts/services/**`, `data/**` |
| Missing sprite/UI 9-slice texture, halo fringe, unrigged actor, oversized texture | `Agent-Art` | `assets/**`, `tools/art/**` |
| Export hygiene / secret / `LastWriteTime` / preset filter issue | Coordinator | `export_presets.cfg`, build scripts |

2. **Dispatch Disjoint Fix Workers (Round `R` in `1..3`):**
   - If failing components belong to disjoint owners (e.g., `Agent-Sim` + `Agent-UI`), dispatch them **in parallel** with exact failure excerpts from `qa/master_qa_report.json`.
   - Enforce `wave_gate.py` after each fix round to guarantee no worker touched out-of-scope files.
3. **Re-Verify Failed Layer + Full Regression:**
   - Re-run `python "$GSK_ACADEMY_ROOT/scripts/qa_pipeline.py" --target . --levels L0,L1,L2` (or full `L0,L1,L2,L3,L4`).
   - Visually inspect updated screenshots in `qa/shots/` for any L2 visual/layout fix.
   - Log each round into `qa/autofix_log.json` (`round`, `failures_in`, `agents_dispatched`, `failures_out`).
4. **Hard Stop Escalation Rule (Never Infinite-Loop):**
   - If `"ok": true` is reached in Round `<= 3`, close the gate cleanly.
   - If any `P0`/`P1` failure remains after **Round 3**, STOP immediately, preserve `qa/master_qa_report.json` + `qa/autofix_log.json`, and escalate a concise blocker report to the Coordinator/User detailing the exact unresolved root cause and reproduction command.

## Verification Gate

```bash
# 1. Execute closed-loop QA pipeline up to target level (L0,L1,L2 for slice; L0,L1,L2,L3,L4 for release)
python "$GSK_ACADEMY_ROOT/scripts/qa_pipeline.py" --target . --levels L0,L1,L2

# 2. Assert master_qa_report.json passed with 0 unresolved failures
python -c "import json,pathlib,sys; r=json.loads(pathlib.Path('qa/master_qa_report.json').read_text(encoding='utf-8')); ok=(r.get('ok') is True); print('MASTER_QA_PASS:', ok, 'FAILURES:', len(r.get('failures',[]))); sys.exit(0 if ok else 1)"
```

**Pass Criteria:**
- `qa/master_qa_report.json` exists and reports `"ok": true`.
- `stderr_error_count == 0`, `text_overflow_controls == []`, `overlapping_buttons == []`, `pointer_eating_containers == []`, and `orphan_nodes_end == 0` (at L1+).
- At L4, `export_smoke_verify.py` verifies real exported binary existence (`size > 0`), `LastWriteTime` newer than source, and clean launch smoke.
- Auto-fix loop completed within `<= 3` rounds with zero out-of-scope edits (`wave_gate.py` PASS).

## Lessons

| Date | Failure Mode Observed | Prevention Rule | Enforced By |
|---|---|---|---|
| 2026-01 | QA scripts printed `PASS` while Godot emitted fatal `SCRIPT ERROR` lines on `stderr` during button clicks. | Capture `stderr` on every harness run and fail `master_qa_report.json` whenever `stderr_error_count > 0`. | `qa_pipeline.py` stderr parser |
| 2026-02 | Positive off-screen X offsets placed a test window onto a user's right-hand ultrawide monitor and interrupted active work. | Route GPU test windows to a secondary monitor or `--position -16000,-16000` with `always_on_top=false`, `--no-focus`, and `--audio-driver Dummy`. | Safe Off-Screen Window Rule in `qa_pipeline.py` / `offscreen_shots.gd` |
| 2026-03 | Unbounded AI auto-fix loops burned 12 turns oscillating between two UI bugs without escalating a missing design requirement. | Cap automated remediation strictly at **3 rounds**, route each bug to its `CONTRACT.md` owner agent, and escalate cleanly after Round 3. | `qa/autofix_log.json` 3-round ceiling |
| 2026-04 | Overlapping mobile footer buttons and truncated labels slipped past basic `size > 0` checks. | Explicitly audit bounding-box button overlaps and `Label`/`Button` text overflow on both `1280x720` and `390x844` in L2. | Upgraded `offscreen_shots.gd` + `qa_pipeline.py` |
