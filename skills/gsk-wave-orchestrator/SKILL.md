---
name: gsk-wave-orchestrator
chapter: "00_orchestration"
description: >-
  Coordinates multi-agent parallel game production across 5 structured waves
  with Strict Disjoint File Ownership, pipelined long-I/O asset generation,
  blocking inter-wave verification gates, watchdog timeouts, and mtime-based
  interruption recovery. Trigger when decomposing a multi-file milestone or
  spawning 2+ concurrent subagents on a game repository. Do not use for
  single-file edits, read-only research, or one-turn prototyping.
---

# Multi-Agent Wave Orchestrator (`gsk-wave-orchestrator`)

## Chapter & Gate Contract

- **Chapter:** `00_orchestration`
- **Required Inputs:**
  - `docs/ROADMAP.md` (milestone breakdown and task dependencies)
  - `templates/CONTRACT.template.md` (source template for per-project ownership contract)
  - Environment probe output from `python adapters/detect_env.py --json`
- **Verified Outputs:**
  - `docs/CONTRACT.md` (locked per-wave agent roster, disjoint write globs, frozen cross-system APIs)
  - `qa/wave_status.json` (machine-readable wave state, agent exit records, `out_of_scope` diff checks, and mtime checkpoints)
- **Exit Gate:**
  - Zero overlapping write globs between any two active agents in the same wave
  - `out_of_scope == []` verified via `git status --porcelain` after every agent completion
  - Blocking inter-wave verification gate passes with exit code `0` before Wave `N+1` launches

## 3-Tier Execution Adapter

Resolve orchestration capabilities via `python adapters/detect_env.py --json` before dispatching waves:

- **Tier A (Local Studio Work Suite):** Full parallel wave execution combining multi-agent coding lanes with background local GPU/worker pipelines (`image_gen`, `cutout`, `mesh_3d`, `rig_3d`, `sfx`, `bgm`) serialized through `python adapters/vram_guard.py`. Heavy I/O asset waves run concurrently with CPU-only code waves.
- **Tier B (Open CLI / MCP / Cloud APIs):** Parallel subagent code waves using installed CLI/MCP servers (`godot`, `blender`, `gltf_opt`, cloud image/3D APIs). Rate-limited cloud API calls are grouped into a single dedicated I/O worker lane to prevent HTTP 429 bursts.
- **Tier C (Zero-Dependency Procedural / CC0 Fallback):** Sequential or dual-lane execution using stdlib Python procedural scripts (`scripts/pixel_forge.py`, `scripts/dsp_ogg_synth.py`) and local `git` diff enforcement when external runtimes or multi-agent harnesses are unavailable.

## Step-by-Step Procedure

### 1. Freeze the Cross-System Interface & Write `docs/CONTRACT.md`

Before launching any parallel wave, copy `templates/CONTRACT.template.md` to `docs/CONTRACT.md` and lock three non-negotiable surfaces:

1. **Command Bus (`UI -> Sim`):** Exact function signatures and argument schemas (e.g., `Game.cmd(action: String, args: Dictionary) -> Dictionary`).
2. **Event Bus (`Sim -> UI`):** Exact signal/event names and payload keys (e.g., `Events.state_changed`, `Events.combat_event`, `Events.run_ended`).
3. **File Ownership Matrix:** Every active agent receives an explicit list of **Exclusive Write Paths** and **Read-Only Dependencies**.

**Disjoint Ownership Law:**
- If `Agent-A` writes `scripts/sim/**` and `Agent-B` writes `scripts/ui/**`, neither may touch `data/*.json` or `scripts/core/events.gd` during the active wave.
- If an agent discovers a needed change outside its ownership globs, it MUST NOT edit the file; it appends a structured `schema_proposal` to its completion report for the Coordinator to apply cleanly between waves.
- Never allow two concurrent agents to edit scene files (`.tscn`), project manifests (`project.godot`), or shared registries simultaneously. Prefer code-first UI/scene assembly so agents write isolated script modules.

### 2. Schedule the 5-Wave Production Pipeline

Organize milestones into 5 waves with hard inter-wave gates and asynchronous I/O pipelining:

| Wave | Concurrent Lanes (Disjoint Paths) | Pipelined Background I/O | Blocking Gate Before Next Wave |
|---|---|---|---|
| **Wave 1: Foundation** | `Agent-Data` (`data/*.json`), `Agent-Core` (`scripts/core/**`), `Agent-Docs` (`docs/**`) | Kick off non-blocking batch asset specs (`art/originals/`) if `ART_BIBLE.md` is locked | JSON schema validation + static script check (`0` warnings/errors) |
| **Wave 2: Simulation** | `Agent-Sim` (`scripts/sim/**`), `Agent-Levels` (`tools/levelgen/**`, `data/levels*.json`) | Run cutout/defringe/audio synthesis into `assets/` | Headless determinism test (`seed_a == seed_b`) + solver validity `100%` |
| **Wave 3: Presentation** | `Agent-UI` (`scripts/ui/**`), `Agent-VFX` (`scripts/vfx/**`, `shaders/**`), `Agent-Audio` (`scripts/audio/**`) | Generate 3D retopo/LOD or sprite sheets under `vram_guard.py` | Offscreen smoke + tap QA (`persist = false`) + visual screenshot check |
| **Wave 4: Hardening** | `Agent-Balance` (`tools/balance/**`), `Agent-Opt` (`tools/opt/**`), `Agent-Sec` (`docs/audit/**`, `tests/pentest/**`) | Capture gameplay footage for trailers/store assets | Bot parity within target band + `>= 60 FPS` probe + `0` Critical/High security findings |
| **Wave 5: Release** | `Agent-I18n` (`data/locales/**`), `Agent-Pkg` (`export/**`, `docs/store/**`) | Upload release artifacts / marketing bundles | Real exported binary launches & passes smoke test (`LastWriteTime` newer than source) |

### 3. Enforce Anti-Hang Watchdog Timers & Non-Blocking Commands

Parallel multi-agent runs fail silently when a subagent stalls or a headless engine process hangs on exit. Enforce these rules on every wave:

1. **Command Timeouts:** Every non-daemon shell command MUST set an explicit timeout (`60–120s` for builds/tests; `300s` max for heavy GPU inference).
2. **Engine Exit Discipline:** Every headless Godot `SceneTree` script MUST invoke `quit(exit_code)` on both success and failure paths, and launch with `--headless --audio-driver Dummy`.
3. **Daemon Stream Isolation:** Background servers or viewers MUST detach `stdout`/`stderr` (`DEVNULL`) so the orchestrator never blocks waiting for pipe EOF.
4. **Watchdog Cadence:** Whenever waiting on background subagents or tasks, arm a `180–300s` watchdog timer (`TimerCondition: any`). On watchdog wake, inspect active agent state; if an agent has produced no file mtime change or status message across two intervals, terminate it cleanly and re-dispatch its remaining slice.
5. **Explicit Completion Handshake:** Every subagent prompt MUST specify the exact target paths it owns, forbidden out-of-scope edits, and an explicit completion report schema containing `files_written`, `checks_run`, `schema_proposals`, and `blockers`.

### 4. Inter-Wave Scope Audit & Resume-by-Mtime Recovery

Between Wave `N` and Wave `N+1`, run the Coordinator audit before merging proposals:

```json
{
  "wave": 2,
  "started_utc": "2026-01-01T00:00:00Z",
  "agents": [
    {
      "role": "Agent-Sim",
      "owned_globs": ["scripts/sim/**", "tests/test_sim*.gd"],
      "status": "completed",
      "out_of_scope": [],
      "gate_exit_code": 0
    }
  ],
  "resume_checkpoint_mtime": 1767225600.0
}
```

**Resume-by-Mtime Recovery Protocol:**
- If a wave aborts mid-flight (quota cap, crash, or timeout), DO NOT wipe completed files or re-run finished agents.
- Scan each agent's `owned_globs`: any target file that exists, has `size > 0`, passes syntax/schema validation, and has `mtime >= wave_started_utc` is marked `DONE`.
- Re-dispatch ONLY the missing or invalid files in a recovery micro-wave, then re-run the wave's blocking gate.

### 5. Apply Between-Wave Coordinator Merges

Only the Coordinator modifies shared registries (`project.godot`, `manifest.json`, `scripts/core/events.gd`, `data/effects.json`) during the brief pause between waves:
1. Collect every `schema_proposal` array emitted by Wave `N` subagents.
2. De-duplicate and apply accepted additions in a single atomic commit.
3. Update `docs/CONTRACT.md` with Wave `N+1` ownership rows and bump `frozen_api_rev`.
4. Run the Wave `N` blocking gate one final time after merging proposals so Wave `N+1` agents inherit a 100% green baseline.

**Mandatory Subagent Completion Report Fields:**
- `owned_files_written`: exact list of created/modified paths inside the agent's write globs.
- `verification_commands`: exact commands run and observed exit codes.
- `schema_proposals`: requested additions to shared files outside the agent's write boundary (never edited directly).
- `blockers`: any missing prerequisite or failing upstream gate.

## Verification Gate

Run all three checks at the end of every wave before advancing:

```bash
# 1. Verify environment adapter returns ok=true across all 16 capabilities
python -c "import json,subprocess; r=json.loads(subprocess.check_output(['python','adapters/detect_env.py','--json'],text=True)); assert r['ok'] and len(r['capabilities'])==16; print('ENV_OK')"

# 2. Verify disjoint ownership: compare modified files against CONTRACT.md allowlist
git status --porcelain

# 3. Verify wave status ledger has zero out_of_scope entries and all gates passed
python -c "import json,sys; d=json.load(open('qa/wave_status.json')); bad=[a['role'] for a in d.get('agents',[]) if a.get('out_of_scope') or a.get('gate_exit_code',1)!=0]; print('PASS' if not bad else f'FAIL:{bad}'); sys.exit(1 if bad else 0)"
```

**Pass Criteria:**
- `docs/CONTRACT.md` exists with explicit ownership table and frozen cross-system API section.
- Every agent in `qa/wave_status.json` reports `out_of_scope == []` and `gate_exit_code == 0`.
- Blocking gate command for Wave `N` exits `0` before Wave `N+1` starts.

## Lessons

| Mistake | Rule | Enforced By |
|---|---|---|
| Two parallel agents edit the same `.tscn` or `project.godot` file and silently overwrite each other's nodes | Enforce Strict Disjoint File Ownership; assemble UI/scenes via code-first scripts and reserve shared config edits for the Coordinator between waves | `docs/CONTRACT.md` + inter-wave `git status` audit |
| Launching Wave 3 UI integration while Wave 2 simulation APIs are still unstable causes cascading rework | Freeze cross-system `Game.cmd()` and `Events` signatures before dispatching parallel lanes and enforce a blocking inter-wave test gate | `qa/wave_status.json` `gate_exit_code == 0` check |
| Waiting passively for a stalled subagent or headless Godot script that forgot `quit()` hangs the entire session | Arm `180–300s` watchdog timers on every wait turn, set explicit command timeouts, and require `quit()` in every headless script | Orchestrator watchdog schedule + headless runner template |
| Re-running an entire interrupted wave wastes minutes of compute and risks clobbering valid outputs | Resume strictly by checking file existence, `size > 0`, validation pass, and `mtime >= wave_started_utc` | Resume-by-mtime recovery protocol in `qa/wave_status.json` |
| Running heavy GPU asset workers concurrently with another GPU job triggers CUDA OOM crashes mid-wave | Route all local GPU workloads through a single VRAM-serialized lane wrapped by `adapters/vram_guard.py` | `gsk-vram-scheduler` mutex lock |
