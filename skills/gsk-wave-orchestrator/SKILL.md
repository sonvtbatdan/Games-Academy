---
name: gsk-wave-orchestrator
chapter: "00_orchestration"
description: >-
  Coordinates multi-agent parallel game waves with Strict Disjoint Ownership,
  early Wave 2+3 parallelism via Mock Snapshot JSON, cross-AI dispatch
  blueprints, and wave_gate.py enforcement.
---

# Multi-Agent Wave Orchestrator (`gsk-wave-orchestrator`)

## Chapter & Gate Contract

- **Chapter:** `00_orchestration`
- **Required Inputs:**
  - `docs/BRIEF_FAST_TRACK.md` (Fast-Track) OR `docs/ROADMAP.md` + `docs/SYSTEMS.md` (Full)
  - `$GSK_ACADEMY_ROOT/templates/CONTRACT.template.md` (source template for per-project ownership contract)
  - Environment probe output from `python "$GSK_ACADEMY_ROOT/adapters/detect_env.py" --json`
- **Verified Outputs:**
  - `docs/CONTRACT.md` locking Unified Folder Tree, `| Agent | Allowed Globs | Forbidden / Shared |` ownership table, Autoloads, `InputMap`, Audio Buses, `assets/asset_manifest.json` IDs, `data/*.json` schemas, and **Mock Snapshot JSON**
  - `qa/wave_status.json` emitted by `scripts/wave_gate.py` proving `out_of_scope == []` and blocking gate pass
- **Exit Gate:**
  - Zero overlapping write globs between any two active agents in the same wave
  - `python "$GSK_ACADEMY_ROOT/scripts/wave_gate.py" --target . --wave W<N>` exits `0` before Wave `N+1` starts

## 3-Tier Execution Adapter

Resolve `<ACADEMY_ROOT>` (`$GSK_ACADEMY_ROOT` -> `.gsk_root` -> `~/.agents/skills/.gsk_academy_root`) and probe capabilities first:

```bash
python "$GSK_ACADEMY_ROOT/adapters/detect_env.py" --json
```

- **Tier A (Local Studio Work Suite):** Full parallel wave execution combining multi-agent coding lanes with background local GPU/worker pipelines (`image_gen`, `cutout`, `mesh_3d`, `rig_3d`, `sfx`, `bgm`) serialized through `python "$GSK_ACADEMY_ROOT/adapters/vram_guard.py"`. Heavy I/O asset waves run concurrently with CPU-only code waves.
- **Tier B (Open CLI / MCP / Cloud APIs):** Parallel subagent code waves using installed CLI/MCP servers (`godot`, `blender`, `gltf-transform`, cloud APIs). Rate-limited cloud API calls are grouped into a single dedicated I/O lane (`Agent-Art`) to prevent HTTP 429 bursts.
- **Tier C (Zero-Dependency Procedural / CC0 Fallback):** Sequential or dual-lane execution using stdlib Python procedural scripts (`scripts/pixel_forge.py`, `scripts/dsp_ogg_synth.py`) and automated `wave_gate.py` git-diff scope audits when multi-agent tooling is unavailable.

## Step-by-Step Procedure

### 1. Freeze `docs/CONTRACT.md` & the Unified Folder Tree

Copy `$GSK_ACADEMY_ROOT/templates/CONTRACT.template.md` to `docs/CONTRACT.md` before spawning any parallel lane. Lock these **single canonical directories** (no competing `scripts/ui/` vs `scripts/view/ui/`):

- `scripts/sim/` — pure deterministic `RefCounted` simulation (`ZERO` `Node`/`SceneTree`/`Audio`)
- `scripts/core/` — thin autoloads (`Events`, `DataRegistry`, `Config`)
- `scripts/services/` — atomic save (`persist = false` guard), i18n, ads, telemetry
- `scripts/view/` — scene renderers, camera, `InputRouter`
- `scripts/view/ui/` — code-first UI screens, HUD, modals, `UiKit`
- `scripts/vfx/` — pooled particles, hit-stop, trauma shake, shader wrappers
- `scripts/audio/` — audio bus director (`Master/BGM/SFX/UI/Voice`), pitch-varied SFX/BGM

**Disjoint Ownership Law (Parsed by `wave_gate.py`):**
- Maintain the exact Markdown table header `| Agent | Allowed Globs | Forbidden / Shared |` in `docs/CONTRACT.md`.
- Never let two concurrent workers edit `project.godot`, `scenes/main.tscn`, or the same glob.
- If a worker needs a change outside its allowed globs, it MUST emit a `schema_proposals` entry in its report and NEVER edit the file directly.

### 2. Unlock Early Wave 2 + Wave 3 Parallelism via Mock Snapshot JSON

Traditional pipelines serialize Wave 3 (`Agent-UI`, `Agent-VFX-Audio`) behind Wave 2 (`Agent-Sim`), doubling wall-clock build time. Eliminate that bottleneck:

1. In Wave 1, `Agent-Core` freezes `Game.cmd()`, `Events` signals, and a canonical **Mock Snapshot JSON** (`data/mock_snapshot.json` + section 8 of `docs/CONTRACT.md`).
2. As soon as Wave 1 passes `wave_gate.py --target . --wave W1`, dispatch **Wave 2 and Wave 3 simultaneously**:
   - `Agent-Sim` (`scripts/sim/**`, `tests/sim/**`): builds real deterministic simulation + unit/replay tests.
   - `Agent-UI` (`scripts/view/**`, `scripts/view/ui/**`, `tests/ui/**`): builds code-first HUD/screens/InputRouter driven by `data/mock_snapshot.json` and verifies dual-aspect `16:9`/`9:16` layouts immediately.
   - `Agent-VFX-Audio` (`scripts/vfx/**`, `scripts/audio/**`, `shaders/**`): builds 7-layer feel hooks, pooled VFX, and pitch-varied audio triggered by mock `last_events`.
   - `Agent-Art` (`art/originals/**`, `assets/**`, `tools/art/**`): produces background art/audio sheets in parallel under `vram_guard.py`.
3. In **Wave 3B (5-Minute Live Wiring)**, the Coordinator swaps `mock_snapshot` for live `Sim` bindings inside `scenes/main.tscn` / `scripts/core/` and runs `qa_pipeline.py --target . --levels L0,L1,L2`.

| Wave | Concurrent Lanes (Disjoint Paths) | Pipelined Background I/O | Blocking Gate Before Next Wave |
|---|---|---|---|
| **Wave 1: Foundation** | `Agent-Core` (`scripts/core/**`, `scripts/services/**`, `data/*.json`) | Kick off `Agent-Art` batch specs (`art/originals/**`) | `wave_gate.py --target . --wave W1` + `check_scripts.gd` PASS |
| **Wave 2+3: Parallel Build** | `Agent-Sim` (`scripts/sim/**`) + `Agent-UI` (`scripts/view/**`, `scripts/view/ui/**`) + `Agent-VFX-Audio` (`scripts/vfx/**`, `scripts/audio/**`, `shaders/**`) | Cutout/defringe/audio synth into `assets/**` | `wave_gate.py --target . --wave W2` + deterministic sim + UI mock smoke PASS |
| **Wave 3B: Live Wiring** | Coordinator wires `Sim <-> View/UI/VFX/Audio` | 3D retopo/LOD or sprite sheets under `vram_guard.py` | `qa_pipeline.py --target . --levels L0,L1,L2` (offscreen visual/tap/pointer E2E) PASS |
| **Wave 4: Hardening** | `Agent-QA` (`tests/**`, `qa/**`), opt & security lanes | Capture gameplay footage for trailers | `qa_pipeline.py --target . --levels L0,L1,L2,L3` (`>= 60 FPS`, `0` orphans, `0` Crit/High sec) |
| **Wave 5: Release** | I18n/Compliance + Packaging lanes | Marketing bundles / store kit | `qa_pipeline.py --target . --levels L0,L1,L2,L3,L4` (`export_smoke_verify.py` + `build_hygiene_audit.py`) |

### 3. Cross-AI Parallel Dispatch Blueprint

Use this exact dispatch pattern across Antigravity, Claude Code, and OpenAI Codex:

| Platform | How to Spawn Parallel Lanes | Watchdog & Synchronization |
|---|---|---|
| **Antigravity** | Call `invoke_subagent` for each lane in one parallel turn | Arm `schedule(DurationSeconds=240, TimerCondition="any")`; workers report via `send_message` |
| **Claude Code** | Invoke multiple `Agent` tool calls in a single turn | Wait for batch completion; immediately run `wave_gate.py` |
| **OpenAI Codex** | Launch parallel task threads or git worktrees per role | Merge disjoint patches cleanly; verify with `wave_gate.py` |
| **Fallback** | Execute one role slice at a time in one context | Run `wave_gate.py --agent <Role>` after every slice |

**Concise Worker Brief Template (Keep Under 25 Lines, Max 1–2 Skills):**

```text
Role: <Agent-Sim | Agent-UI | Agent-VFX-Audio | Agent-Art | Agent-QA>
Active Skills (read ONLY these): <1-2 skill paths under $GSK_ACADEMY_ROOT/skills/>
Allowed Write Globs: <exact globs copied from docs/CONTRACT.md>
Forbidden Paths: NEVER edit project.godot, scenes/main.tscn, or any path outside Allowed Write Globs.
Read-Only Inputs: docs/CONTRACT.md, data/config.json, data/mock_snapshot.json
Task: <3-5 concrete deliverables>
Self-Check Command: <exact headless check command with timeout>
Report: Return the mandatory JSON completion report (no prose walls).
```

**Mandatory Worker Completion Report JSON:**

```json
{
  "agent": "Agent-UI",
  "wave": 2,
  "status": "completed",
  "owned_files_written": ["scripts/view/ui/hud_main.gd", "scripts/view/input_router.gd"],
  "checks_run": [{"cmd": "check_scripts.gd", "exit_code": 0}],
  "schema_proposals": [
    {"target_file": "scripts/core/events.gd", "proposal": "Add signal combo_broken(count: int)"}
  ],
  "blockers": []
}
```

### 4. Enforce Watchdogs, `wave_gate.py`, & Resume-by-Mtime Recovery

1. **Command Timeouts & Headless Exit:** Every non-daemon command MUST have an explicit timeout (`60–120s`, `300s` max for GPU). Every headless Godot `SceneTree` script MUST call `quit(code)` on all branches and run with `--headless --audio-driver Dummy`.
2. **Run `wave_gate.py` After Every Wave:** Never rely on manual `git status` eyeballing:

```bash
python "$GSK_ACADEMY_ROOT/scripts/wave_gate.py" --target . --wave W2
```

3. **Coordinator Between-Wave Merge:** Collect `schema_proposals` from all completed workers, apply accepted shared updates (`project.godot`, `scripts/core/events.gd`, `data/*.json`) in one atomic Coordinator step, bump `frozen_api_rev` in `docs/CONTRACT.md`, and re-verify the gate before launching the next wave.
4. **Resume-by-Mtime Recovery:** If a wave aborts mid-flight (timeout/quota), inspect each lane's owned targets: any valid file with `size > 0` and `mtime >= wave_started_utc` is marked `DONE`; re-dispatch ONLY missing or failing files.

## Verification Gate

Run at the end of every Wave before advancing:

```bash
# 1. Verify environment adapter is healthy
python "$GSK_ACADEMY_ROOT/adapters/detect_env.py" --json

# 2. Enforce disjoint ownership against docs/CONTRACT.md + run Wave blocking checks
python "$GSK_ACADEMY_ROOT/scripts/wave_gate.py" --target . --wave W2

# 3. Verify qa/wave_status.json records zero out-of-scope edits and gate exit code 0
python -c "import json,sys; d=json.load(open('qa/wave_status.json',encoding='utf-8')); bad=[a for a in d.get('agents',[]) if a.get('out_of_scope') or a.get('gate_exit_code',0)!=0]; assert d.get('ok', False) and not bad, f'Wave gate failed: {bad}'; print('WAVE_GATE_PASS')"
```

**Pass Criteria:**
- `docs/CONTRACT.md` uses the Unified Folder Tree, `| Agent | Allowed Globs | Forbidden / Shared |` table, and frozen Mock Snapshot JSON.
- `wave_gate.py` exits `0` with `"ok": true` and `out_of_scope == []`.
- All workers submitted valid completion JSON and every accepted `schema_proposal` passed post-merge regression.

## Lessons

| Mistake | Rule | Enforced By |
|---|---|---|
| `CONTRACT.template.md` said `scripts/ui/**` while `gsk-responsive-ui-shell` used `scripts/view/ui/**`, causing ownership collisions | Standardize all skills and contracts on the single Unified Folder Tree (`scripts/view/ui/`, `scripts/vfx/`, `scripts/audio/`, `scripts/sim/`, `scripts/core/`, `scripts/services/`) | `docs/CONTRACT.md` + `wave_gate.py` |
| Serializing Wave 3 UI/VFX behind Wave 2 Sim wasted half the build time waiting on simulation logic | Freeze a canonical Mock Snapshot JSON in Wave 1 so `Agent-Sim`, `Agent-UI`, and `Agent-VFX-Audio` execute concurrently | Section 8 Mock Snapshot + Early Wave 2+3 rule |
| Two parallel agents edited `project.godot` or `.tscn` and silently clobbered each other | Keep shared manifests/scenes Coordinator-only between waves; workers emit `schema_proposals` instead | `wave_gate.py` automated glob audit |
| Waiting passively for a stalled subagent or headless script without `quit()` hung the whole pipeline | Arm `180–300s` watchdogs, enforce command timeouts, and require explicit `quit(exit_code)` in every headless script | Watchdog discipline + `check_scripts.gd` |
| Giving every parallel worker 6+ skills bloated prompts and slowed execution | Cap each parallel worker brief at `1–2` skills and `< 25` lines | Cross-AI Dispatch Blueprint |
