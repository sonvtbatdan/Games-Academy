---
name: gsk-live-crucible-studio
chapter: "03_gameplay_and_balance"
description: Designs and scaffolds a standalone two-way JSON-synced Companion Data and Crucible Studio desktop utility that synchronizes game data/ and data_seed/ schemas, edits characters, items, enemies, and cards with live validation, runs instant combat crucible simulations against the real balance formulas, and triggers safe non-destructive art post-processing hooks. Use during Chapter 03 when a game has 20+ entities, items, skills, or cards requiring rapid human-and-AI iteration.
---

# Live Companion Data & Crucible Studio (`gsk-live-crucible-studio`)

## Chapter & Gate Contract

- **Chapter:** `03_gameplay_and_balance` (Gameplay Optimization, Level Generation & Systems Balance).
- **Entry Prerequisites:** Locked JSON schemas in `data/*.json` (`docs/SYSTEMS.md`), deterministic combat formulas (`gsk-headless-sim-core`), and CPI/itemization curves (`gsk-combat-economy-item-balancer`).
- **Exit Gate:** Standalone Companion Studio launches cleanly without browser/localhost exposure (or runs headless CLI validation), performs lossless two-way read/write synchronization between `data/` and `data_seed/` with strict schema validation, previews instant combat crucible outcomes matching the game's headless `SimWorld`, and safely routes art previews/post-processing without ever resizing or mutating `art/originals/`.

## 3-Tier Execution Adapter

Resolve available local UI, engine, and imaging tools before scaffolding the companion studio:

```bash
python adapters/detect_env.py --json
```

| Tier | Detection Result | Companion Studio Execution Strategy |
|---|---|---|
| **Tier A** | `godot: Tier A` + local Python GUI (`pywebview`/Qt/Tk) | Builds a native standalone desktop Companion Studio (zero localhost browser UI) wired directly to `<godot_console> --headless` for exact live Crucible simulations and local cutout/post-process workers for asset previews. |
| **Tier B** | `godot: Tier B` or system Python | Runs the identical Python native desktop editor (`tkinter` / `PySide6` / `pywebview`) or an in-engine Godot Editor/Standalone Tool scene syncing `data/` and invoking `PATH` Godot headless for Crucible runs. |
| **Tier C** | `godot: Tier C` | Provides a pure stdlib Python `tkinter` (or local Node.js CLI/static HTML) JSON editor + pure-Python formula Crucible simulator with zero external GUI or engine dependencies. |

## Step-by-Step Procedure

### 1. Enforce the Two-Way `data/` <-> `data_seed/` Sync Architecture

Games often maintain two closely coupled JSON trees:
- **`data_seed/` (Authoring & Reset Baseline):** Clean, human-annotated canonical definitions shipped inside version control and used to initialize fresh profiles or verify diff baselines.
- **`data/` (Active Runtime & Live Override Layer):** The exact JSON files read by the game at boot (and hot-reloaded in dev mode).

Implement `studio/sync_engine.py` with strict transactional safety:
1. **Schema Validation Before Write:** Validate every edited record against `data/schemas/*.schema.json` (types, min/max bounds, closed effect-key enum, cross-file foreign keys such as `item.skill_id -> skills.json` and `entity.drop_table_id -> loot.json`). Reject invalid edits with exact field-level diagnostics before touching disk.
2. **Atomic Two-Way Sync:** Write via `.tmp` + UTF-8 canonical sorted-key formatting (`indent=2, ensure_ascii=False`) + atomic replace so git diffs remain single-line surgical and partial writes never corrupt `data/`.
3. **Bidirectional Conflict Detection:** Track SHA-256 content hashes of both `data/` and `data_seed/` in `studio/.sync_state.json`. If external edits (e.g., an AI balance script) modify `data/`, prompt or auto-merge cleanly into the Studio view without silently clobbering newer numbers.
4. **Hot-Reload Trigger:** Write a monotonic `data/.reload_nonce` file (or timestamp) that dev builds of the game poll once per second to reload `SimConfig` live without restarting the game window.

Canonical sync state manifest (`studio/.sync_state.json`):

```json
{
  "schema_version": 1,
  "last_sync_utc": "2026-01-01T00:00:00Z",
  "files": {
    "entities.json": { "data_sha256": "a1b2...", "seed_sha256": "a1b2...", "status": "in_sync" },
    "items.json":    { "data_sha256": "c3d4...", "seed_sha256": "c3d4...", "status": "in_sync" },
    "skills.json":   { "data_sha256": "e5f6...", "seed_sha256": "e5f6...", "status": "in_sync" }
  }
}
```

### 2. Build Modular Entity, Item, Enemy & Card Editors

Organize the Companion Studio into clean domain tabs sharing one unified undo/redo command stack:

| Studio Tab | Editable `data/*.json` Scope | Live Inline Guardrails |
|---|---|---|
| **Characters / Classes** | `entities.json` (`type == "hero"`) | Computes real-time EHP, sheet DPS, and class CPI delta |
| **Items / Affixes / Sets** | `items.json`, `sets.json` | Flags power-budget overshoot (`> 10%`), previews `+0..+15` curve |
| **Enemies / Bosses** | `entities.json` (`type == "enemy"`) | Validates `on_hp_threshold` phases & `drop_table_id` foreign keys |
| **Cards / Skills** | `skills.json`, `cards.json` | Validates closed `effect_key` enum & i18n text keys (no raw prose) |

Keep all form inputs `spellcheck="false"`, support keyboard search (`Ctrl+K`) by ID/tag, and highlight out-of-budget stats in real time.

### 3. Wire the Instant Combat Crucible Preview

The signature feature of a Crucible Studio is testing a stat or item tweak in `< 1` second without manually playing 15 minutes to reach a boss:
- **Loadout Sandbox:** Pick any Character + Equipped Items + Upgrade Level + Active Buffs vs any Enemy/Boss + Wave Tier + Seed Count (`N = 100` quick preview or `N = 1,000` confirmation).
- **Exact Engine Parity:** Invoke the game's actual headless combat crucible script (`<godot_console> --headless --audio-driver Dummy --path <project_root> --script tools/balance/crucible_cli.gd -- --spec <tmp_spec.json>`) so the Studio NEVER drifts from real `SimWorld` formulas.
- **Instant Visual Breakdown:** Display win rate, mean/p10/p90 TTK, EHP, damage breakdown by skill/proc hook (`on_hit`, `on_crit`, `on_kill`), and a side-by-side **Before vs After** delta badge comparing the unsaved draft against the committed baseline.

Crucible CLI input/output JSON contract:

```json
// Input: tmp_spec.json
{ "attacker_id": "vanguard", "loadout": ["iron_blade+7", "aegis_ring+5"], "defender_id": "boss_01", "runs": 100, "seed_start": 42, "override_data_dir": "workplace/studio_draft_data" }

// Output: stdout JSON line from crucible_cli.gd
{ "ok": true, "runs": 100, "win_rate": 0.74, "mean_ttk": 15.8, "mean_ehp": 2180.0, "damage_by_hook": { "base": 62.1, "on_hit": 18.4, "on_crit": 12.0, "on_hp_threshold": 7.5 } }
```

### 4. Attach Safe, Non-Destructive Art Post-Processing Hooks

When an entity, item, or card links to visual assets, provide one-click preview and non-destructive runtime-export hooks while strictly protecting originals:
- **Read-Only Originals:** `art/originals/` is strictly read-only. Never invoke `.resize()`, `.thumbnail()`, or in-place overwrites on files under `art/originals/`.
- **Copy-Then-Process Pipeline:** Copy the chosen original into a staging buffer, run background cutout/defringe (`detect_env.py --capability cutout`), palette quantization or card-frame compositing, and write the optimized game-ready asset exclusively to `assets/` while updating `data/asset_manifest.json`.
- **Safe Process Cleanup:** Run child workers hidden (`CREATE_NO_WINDOW` on Windows) and terminate the entire child process tree cleanly on Studio close.

### 5. Support Headless CLI Parity for AI Agents

Expose every Studio operation (validate, sync `data/` <-> `data_seed/`, run crucible diff, export card/item preview) as a CLI subcommand (`python studio/cli.py validate|sync|crucible`) so both human designers (via GUI) and automated AI balance agents share the exact same contract.

Reference atomic canonical writer (`studio/sync_engine.py`):

```python
import hashlib, json, os
from pathlib import Path

def write_canonical_json(target: Path, payload: dict) -> str:
    text = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, target)
    return digest

def bump_reload_nonce(data_dir: Path) -> None:
    nonce_path = data_dir / ".reload_nonce"
    prev = int(nonce_path.read_text(encoding="utf-8").strip()) if nonce_path.exists() else 0
    nonce_path.write_text(str(prev + 1), encoding="utf-8")
```

## Verification Gate

Verify two-way sync, schema enforcement, and live crucible parity end-to-end:

```bash
# 1. Validate all JSON schemas and cross-references
python studio/cli.py validate --data data/ --seed data_seed/

# 2. Verify two-way sync round-trip (edit -> sync -> verify identical SHA-256 -> restore)
python studio/cli.py self-test-sync

# 3. Run instant Crucible simulation against real headless SimWorld
python studio/cli.py crucible --attacker warden --defender boss_01 --runs 100 --seed 42
```

Mandatory pass criteria:
1. **Live Round-Trip Sync:** Modifying 1 stat in the Studio writes valid canonical JSON to `data/`, syncs cleanly with `data_seed/` when promoted, and is reflected immediately when the game reloads `SimConfig`.
2. **Invalid Schema Rejection:** Attempting to save an unknown `effect_key`, negative HP, or dangling `drop_table_id` is blocked with a clear error and leaves `data/` untouched.
3. **Crucible Parity:** Running the same `(attacker, defender, seed)` in the Studio Crucible and in `tests/run_sim_tests.gd` produces identical `TTK`, `EHP`, and outcome.
4. **Originals Immutability:** SHA-256 hashes of all files in `art/originals/` remain 100% unchanged before and after running Studio art export hooks.

## Lessons

| Pitfall / Failure Mode | Root Cause | Concrete Guardrail |
|---|---|---|
| Studio combat preview says a build wins 90% of fights, but in-game it loses 70% | Studio re-implemented simplified Python combat math that drifted from `scripts/sim/`. | Always execute the Crucible preview via the game's real headless `SimWorld` CLI (`crucible_cli.gd`). |
| Saving one edited item in the Studio creates a 4,000-line noisy git diff | JSON serializer scrambled key order or changed indentation/Unicode escaping. | Enforce canonical UTF-8 JSON (`sort_keys=True, indent=2, ensure_ascii=False`) on every write. |
| Designer edits `data/` in Studio, then a seed reset silently wipes their work | `data/` and `data_seed/` had no two-way hash tracking or explicit promote/pull workflow. | Track SHA-256 hashes in `.sync_state.json` and require explicit conflict-checked sync between `data/` and `data_seed/`. |
| Previewing or exporting a card icon permanently downscales the master painting | Art hook resized the file in `art/originals/` in place. | Enforce read-only access on `art/originals/`; always copy to a staging copy before resizing/exporting into `assets/`. |
| Studio opens a localhost web server that fails on locked ports or leaks browser tabs | Built Studio as a web app opening `http://127.0.0.1:8080` in the user's default browser. | Ship as a standalone native desktop window (`pywebview`/Qt/Tk/Godot) with zero localhost ports. |
| Broken foreign key (`skill_id: "firebal"`) crashes the game 20 minutes into play | Studio only checked JSON syntax, not cross-file ID references. | Run full cross-file foreign-key and closed-enum validation before committing any Studio save. |
