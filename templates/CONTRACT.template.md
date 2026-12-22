# Multi-Agent Parallel Execution Contract (`docs/CONTRACT.md`)

> **Frozen Interface & Strict Disjoint Ownership:** Every active worker MUST write ONLY inside its `Allowed Globs` below. Cross-boundary changes are forbidden during a wave; emit them in `schema_proposals` for the Coordinator to apply cleanly between waves. Verified automatically by `python "$GSK_ACADEMY_ROOT/scripts/wave_gate.py" --target . --wave W<N> [--agent <Agent>]`.

**Contract Revision:** `frozen_api_rev: 1`  
**Active Profile (`profiles.json`):** `<profile_id>`

---

## 1. Unified Folder Tree (Single Canonical Layout)

```text
<GAME_ROOT>/
  project.godot                  # Coordinator-only between waves
  scenes/main.tscn               # Single thin root scene (Coordinator-only)
  scripts/
    sim/                         # Pure deterministic RefCounted simulation (ZERO Node/Audio)
    core/                        # Thin autoload facades, EventBus, DataRegistry, Config
    services/                    # Atomic save (persist=false guard), i18n, ads, telemetry
    view/                        # Gameplay renderers, camera, InputRouter
    view/ui/                     # Code-first UI screens, HUD, modals, UiKit
    vfx/                         # Pooled particles, hit-stop, trauma shake, shader helpers
    audio/                       # Bus controller, pitch-varied SFX/BGM player
  shaders/                       # gl_compatibility canvas_item / spatial shaders
  data/                          # config.json, levels.json, items.json, lexicon.json
    locales/                     # en.json, vi.json, ...
  assets/
    asset_manifest.json          # Single authoritative runtime asset & license ledger
  art/originals/                 # Immutable master art (.gdignore REQUIRED)
  tests/                         # Headless unit, sim, input E2E, data contract suites
  qa/                            # wave_status.json, master_qa_report.json, shots/ (.gdignore)
  docs/                          # CONTRACT.md, BRIEF_FAST_TRACK.md or GDD/SYSTEMS/ART_BIBLE
```

---

## 2. File Ownership Table (Machine-Parsed by `scripts/wave_gate.py`)

> **Parser Contract:** Keep exact column headers `| Agent | Allowed Globs | Forbidden / Shared |` with backtick-wrapped globs separated by commas.

| Agent | Allowed Globs | Forbidden / Shared |
|---|---|---|
| `Agent-Core` | `scripts/core/**`, `scripts/services/**`, `data/*.json`, `data/locales/**` | `project.godot`, `scenes/main.tscn`, `scripts/sim/**`, `scripts/view/**` |
| `Agent-Sim` | `scripts/sim/**`, `tests/sim/**` | `scripts/core/**`, `scripts/view/**`, `scripts/vfx/**`, `project.godot` |
| `Agent-UI` | `scripts/view/**`, `scripts/view/ui/**`, `tests/ui/**` | `scripts/sim/**`, `scripts/core/**`, `data/*.json`, `project.godot` |
| `Agent-VFX-Audio` | `scripts/vfx/**`, `scripts/audio/**`, `shaders/**` | `scripts/sim/**`, `scripts/view/ui/**`, `data/*.json`, `project.godot` |
| `Agent-Art` | `art/originals/**`, `assets/**`, `tools/art/**` | `scripts/**`, `scenes/**`, `project.godot` |
| `Agent-QA` | `tests/**`, `qa/**` | `scripts/**`, `data/**`, `assets/**`, `project.godot` |

---

## 3. Frozen Autoloads (`project.godot` `[autoload]`)

| Autoload Name | Script Path | Responsibility | Test Isolation Rule |
|---|---|---|---|
| `Events` | `res://scripts/core/events.gd` | Typed signal bus (`Sim -> View/UI/VFX/Audio`) | Stateless; zero disk I/O |
| `DataRegistry` | `res://scripts/core/data_registry.gd` | Read-only loader for `data/*.json` & `assets/asset_manifest.json` | Immutable at runtime |
| `SaveService` | `res://scripts/services/save_service.gd` | Atomic tmp+rename persistence & settings | MUST expose `var persist: bool = true` |
| `AudioDirector` | `res://scripts/audio/audio_director.gd` | Bus volume & pitch-varied SFX/BGM playback | Safe no-op under `--audio-driver Dummy` |

---

## 4. Frozen `InputMap` Actions (`project.godot` `[input]`)

Enforce `pointing/emulate_mouse_from_touch=true` and `pointing/emulate_touch_from_mouse=false`. Handle interactive playfield clicks/taps/swipes in `PlayfieldControl._gui_input(event)` (never `_unhandled_input`).

| Action Name | Keyboard | Mouse / Touch | Gamepad | Semantic Command |
|---|---|---|---|---|
| `act_primary` | `Space` / `Enter` | Left Click / Tap | `Joy A` | `Game.cmd("primary", args)` |
| `act_secondary` | `Shift` / `E` | Right Click / Long-Press | `Joy X` | `Game.cmd("secondary", args)` |
| `act_move_up` | `W` / `Up` | Swipe Up / Tap North | `D-Pad Up` | `Game.cmd("move", {"dir": [0, -1]})` |
| `act_move_down` | `S` / `Down` | Swipe Down / Tap South | `D-Pad Down` | `Game.cmd("move", {"dir": [0, 1]})` |
| `act_move_left` | `A` / `Left` | Swipe Left / Tap West | `D-Pad Left` | `Game.cmd("move", {"dir": [-1, 0]})` |
| `act_move_right` | `D` / `Right` | Swipe Right / Tap East | `D-Pad Right` | `Game.cmd("move", {"dir": [1, 0]})` |
| `act_undo` | `Z` / `Backspace` | HUD Undo Button | `Joy B` | `Game.cmd("undo", {})` |
| `ui_pause` | `Escape` / `P` | HUD Pause Button | `Start` | Toggle pause modal |

---

## 5. Frozen Audio Buses (`default_bus_layout.tres`)

| Bus | Parent | Default dB | Purpose & Mastering Target |
|---|---|---|---|
| `Master` | — | `0.0` | Hard Limiter at `-1.0 dBTP` |
| `BGM` | `Master` | `-6.0` | Looping music (`-16 LUFS` integrated) |
| `SFX` | `Master` | `-2.0` | Gameplay impacts & pitch-varied foley (`-14 LUFS`) |
| `UI` | `Master` | `-4.0` | Crisp clicks, hover ticks, modal chimes |
| `Voice` | `Master` | `-1.0` | Dialogue / callouts with optional BGM ducking |

---

## 6. Frozen `assets/asset_manifest.json` ID Table

Every script references ONLY logical IDs via `AssetCatalog` — zero raw `res://assets/...` paths scattered in gameplay code.

| Logical ID | Kind | Runtime Path | Fallback (`color` / `shape`) | `blocked_regions` |
|---|---|---|---|---|
| `hero_idle` | `texture` | `res://assets/sprites/hero_idle.png` | `#4f8ef7` / `capsule` | `[]` |
| `ui_btn_normal` | `ui_9slice` | `res://assets/ui/btn_normal.png` | `#2b3348` / `rect` | `[]` |
| `icon_pause` | `icon` | `res://assets/ui/icons/pause.png` | `#ffffff` / `icon` | `[]` |
| `sfx_hit` | `audio` | `res://assets/audio/sfx/hit.ogg` | silent procedural synth | `[]` |
| `bgm_main` | `audio` | `res://assets/audio/bgm/main.ogg` | silent procedural loop | `[]` |

---

## 7. Frozen `data/*.json` Schemas

| File | Required Top-Level Keys | Foreign-Key Validation |
|---|---|---|
| `data/config.json` | `schema_version`, `tick_dt`, `balance` | Checked by `check_data_contracts.gd` |
| `data/levels.json` | `schema_version`, `levels[]` (`id`, `seed`, `par_moves`, `grid`/`waves`) | Every asset/enemy ID resolves |
| `data/items.json` | `schema_version`, `items[]` (`id`, `icon_id`, `effect_key`, `value`) | `icon_id` in manifest; `effect_key` in `EFFECT_REGISTRY` |
| `data/lexicon.json` | `case_sensitive`, `approved_terms[]`, `forbidden_terms[]` | Checked by `i18n_lexicon_linter.py` |
| `data/locales/en.json` | Hierarchical keys (`ui.*`, `hud.*`, `msg.*`) | Base parity for all `data/locales/*.json` |

---

## 8. Frozen Cross-System API & Mock Snapshot JSON (Early Wave 2 + Wave 3 Parallelism)

- **Commands (`UI -> Sim`):** `Game.cmd(action_name: String, args: Dictionary) -> Dictionary` returning `{"ok": bool, "error": String, "events": Array, "snapshot": Dictionary}`
- **Signals (`Sim -> View/UI/VFX/Audio`):** `Events.state_changed(snapshot)`, `Events.gameplay_event(event_dict)`, `Events.run_ended(summary_dict)`

**Canonical Mock Snapshot JSON** — `Agent-UI` and `Agent-VFX-Audio` build & test Wave 3 immediately against this frozen contract while `Agent-Sim` implements Wave 2 in parallel:

```json
{
  "schema_version": 1,
  "phase": "playing",
  "seed": 1337,
  "tick": 42,
  "level_id": "lvl_01",
  "score": 1250,
  "moves_left": 11,
  "hp": 80,
  "hp_max": 100,
  "currency": 240,
  "entities": [
    {"id": "hero", "kind": "player", "pos": [2, 3], "facing": [1, 0], "state": "idle", "asset_id": "hero_idle"}
  ],
  "hud_badges": [
    {"key": "ui.hud.score", "value": 1250},
    {"key": "ui.hud.moves", "value": 11}
  ],
  "last_events": [
    {"type": "hit", "target": "enemy_01", "amount": 25, "sfx_id": "sfx_hit", "vfx_id": "vfx_spark"}
  ]
}
```

---

## 9. Wave Schedule & Blocking Gates

| Wave | Concurrent Agents | Blocking Gate Before Next Wave |
|---|---|---|
| **Wave 1: Foundation** | `Agent-Core` (autoloads, schemas, mock snapshot), `Agent-Art` (background batch specs) | `wave_gate.py --target . --wave W1` + `check_scripts.gd` + `check_data_contracts.gd` PASS |
| **Wave 2 + 3 (Early Parallel)** | `Agent-Sim` (real sim + tests) **concurrent with** `Agent-UI` & `Agent-VFX-Audio` (against Mock Snapshot) | `wave_gate.py --target . --wave W2` + deterministic replay + UI mock layout smoke PASS |
| **Wave 3B: Live Wiring** | Coordinator wires `Sim <-> View/UI/VFX/Audio` in `scenes/main.tscn` & `scripts/core/` | `qa_pipeline.py --target . --levels L0,L1,L2` (offscreen visual/tap/pointer E2E) PASS |
| **Wave 4: Balance & Hardening** | `Agent-QA` (soak + blind playtest), opt/security lanes | `qa_pipeline.py --target . --levels L0,L1,L2,L3` (`>= 60 FPS`, `0` orphans, `0` Critical/High sec) PASS |
| **Wave 5: Release** | I18n/Compliance + Packaging | `qa_pipeline.py --target . --levels L0,L1,L2,L3,L4` (`export_smoke_verify.py` + `build_hygiene_audit.py`) PASS |
