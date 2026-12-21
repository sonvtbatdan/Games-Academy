---
name: gsk-engine-scaffold
chapter: "02_core_framework"
description: Scaffolds a warning-clean, headless-testable game project architecture for Godot 4.8 (GL Compatibility, strict GDScript warnings as errors, preload-based modules, single root scene, .gdignore hygiene), Web HTML5/Three.js static bundles, or optional Unity bridge setups. Use when starting Chapter 02 after GDD and SYSTEMS.md are locked, or when hardening an existing game repository against broken editor caches and slow scene merges.
---

# Engine Architecture Scaffold (`gsk-engine-scaffold`)

## Chapter & Gate Contract

- **Chapter:** `02_core_framework` (Architecture & Vertical Slice).
- **Entry Prerequisites:** Locked `docs/GDD.md`, `docs/SYSTEMS.md`, `docs/CONTRACT.md`, and initial `data/*.json` schemas from Chapter 01.
- **Exit Gate:** Project boots cleanly in headless and windowed modes with zero parse errors, zero GDScript warnings (strict mode), clean separation of `scripts/sim/` vs `scripts/view/`, `.gdignore` placed on all non-runtime folders, and `scripts/godot_headless_harness/check_scripts.gd` returning `{"ok": true}`.
- **Golden Rule:** Prefer code-constructed scenes and `const Module = preload(...)` over sprawling `.tscn` trees and global `class_name` chains so parallel agents never corrupt `.godot/global_script_class_cache.cfg`.

## 3-Tier Execution Adapter

Resolve the available runtime before scaffolding by running:

```bash
python adapters/detect_env.py --capability godot --json
```

| Tier | Detection Result | Scaffold Target & Execution Strategy |
|---|---|---|
| **Tier A** | `provider: "work_suite_godot"` | Uses the configured local Godot 4.8+ console & GUI binaries (`console`, `gui` fields from `detect_env.py`) for headless verification and native desktop/mobile export. |
| **Tier B** | `provider: "path_godot"` | Uses system `PATH` `godot` / `godot4` binary. If targeting Unity optionally, invokes installed `unity-cli` / Unity Batchmode via an equivalent headless compile check. |
| **Tier C** | `provider: "web_html5_fallback"` | Scaffolds a zero-build or Vite-free static Web HTML5 + Canvas2D / Three.js ES-module bundle verified via `node --check` or browser smoke test when no native engine binary is installed. |

## Step-by-Step Procedure

### 1. Choose the Target Engine Stack

- **Primary (2D, 2.5D, Lightweight 3D, Desktop Companion, Mobile):** Godot 4.8+ with `GL Compatibility` (`gl_compatibility`). It guarantees broad GPU/WebGL/low-end Android support, avoids Vulkan pipeline stalls on laptops, and runs identically in `--headless` CI mode.
- **Zero-Install Web / Instant Playable:** Static HTML5 + ES Modules (`index.html`, `src/sim/`, `src/view/`, `data/*.json`) with Three.js (3D) or Canvas2D (2D). Keep `src/sim/` pure JavaScript with zero DOM references so Node.js can run headless unit and bot tests.
- **Optional Unity Bridge:** Only select Unity when third-party SDKs (specific console/VR middleware) mandate it. Mirror the exact same folder contract (`Assets/Scripts/Sim/` as pure C# `.asmdef` with zero `UnityEngine` reference, `Assets/Scripts/View/` for MonoBehaviours, and `StreamingAssets/data/*.json`).

### 2. Establish the Canonical Directory Layout

Create a flat, agent-friendly directory tree with strict ownership boundaries:

```text
<project_root>/
  project.godot                 # Godot 4.8 config (strict warnings, GL Compatibility)
  scenes/
    main.tscn                   # Single thin root scene mounting scripts/app/main.gd
  scripts/
    sim/                        # Pure RefCounted simulation (ZERO Node/SceneTree/Audio)
    data/                       # Schema loaders & JSON cross-reference validators
    services/                   # Atomic save, locale, audio bus, window bridge
    view/                       # Renderers, camera, VFX, input routing, code-first HUD
    app/                        # Thin bootstrapper connecting sim <-> view
  data/                         # Single source of truth JSON (all balance numbers)
  assets/                       # Runtime-optimized art, shaders, fonts, audio only
  art/originals/                # Immutable master art (.gdignore REQUIRED)
  workplace/                    # Scratch tools, raw renders, captures (.gdignore REQUIRED)
  tests/                        # Headless unit, soak, and smoke harnesses
  docs/                         # GDD.md, SYSTEMS.md, CONTRACT.md, BALANCE_LEDGER.md
```

### 3. Enforce `.gdignore` Asset Hygiene

Immediately write empty `.gdignore` marker files inside every non-runtime directory:
- `workplace/.gdignore`
- `art/originals/.gdignore`
- `tools/.gdignore` (if raw generation scripts or temporary textures live there)
- `qa/.gdignore` (screenshot captures and diff reports)

This stops Godot from importing multi-gigabyte master PNGs, `.blend` files, or test captures into `.godot/imported/` and prevents accidental inclusion in `.pck` exports.

### 4. Configure `project.godot` Strict Warnings & Renderer

Configure `project.godot` to treat GDScript warnings as hard compile errors—except `unused_signal` (which event buses emit dynamically across decoupled modules):

```ini
[application]
config/name="ProjectTitle"
run/main_scene="res://scenes/main.tscn"
config/features=PackedStringArray("4.8", "GL Compatibility")

[rendering]
renderer/rendering_method="gl_compatibility"
renderer/rendering_method.mobile="gl_compatibility"

[debug]
gdscript/warnings/enable=true
gdscript/warnings/untyped_declaration=2
gdscript/warnings/inferred_declaration=1
gdscript/warnings/unused_variable=2
gdscript/warnings/unused_local_constant=2
gdscript/warnings/unused_private_class_variable=2
gdscript/warnings/unused_parameter=1
gdscript/warnings/unused_signal=0
gdscript/warnings/shadowed_variable=2
gdscript/warnings/shadowed_variable_base_class=2
gdscript/warnings/unreachable_code=2
gdscript/warnings/unreachable_pattern=2
gdscript/warnings/return_value_discarded=2
gdscript/warnings/integer_division=2
gdscript/warnings/narrowing_conversion=2
gdscript/warnings/unsafe_property_access=1
gdscript/warnings/unsafe_method_access=1
```

### 5. Use `preload` Constants Instead of Global `class_name` Chains

In headless multi-agent workflows, newly created scripts with `class_name Foo` are invisible to other scripts until the Godot GUI editor opens and regenerates `.godot/global_script_class_cache.cfg`. Eliminate this failure mode permanently:
- Load internal modules via explicit constants: `const SimWorld = preload("res://scripts/sim/sim_world.gd")`.
- Keep `scenes/main.tscn` minimal (one root `Node` or `Control` attaching `scripts/app/main.gd`). Build sub-trees procedurally in code so merge conflicts in `.tscn` text never occur.
- Restrict `Autoload` singletons to at most 2–3 ultra-thin infrastructure facades (e.g., `DataRegistry`, `EventBus`), never mutable game state.

### 6. Wire the Tier C Web HTML5/Three.js Static Scaffold (When Applicable)

If `detect_env.py` returns Tier C or Web is the primary target:
- Create `index.html` using native `<script type="module" src="./src/app/main.js">` (no bundler required for dev; optional esbuild/Vite minify only at Chapter 10).
- Mirror `src/sim/`, `src/view/`, `data/*.json`, and `tests/run_tests.mjs`.
- Enforce strict mode (`"use strict"`), zero `window`/`document` calls inside `src/sim/`, and deterministic `JSON` state serialization.

## Verification Gate

Run the shared headless script verifier against the scaffolded project:

```bash
# Resolve console path via detect_env.py first, then run:
<godot_console> --headless --path <project_root> --script <academy_root>/scripts/godot_headless_harness/check_scripts.gd
```

Expected passing output:
- Exit code `0`.
- Stdout JSON reports `"ok": true`, `"failed_count": 0`, `"missing_roots": []`, and `"checked_count" >= 1`.
- Confirm `.gdignore` exists in `workplace/` and `art/originals/`.
- Confirm `grep` across `scripts/sim/` returns zero hits for `extends Node`, `get_tree()`, or `AudioStreamPlayer`.
- For Tier C Web projects, run `node --check src/app/main.js` and `node tests/run_tests.mjs` with exit code `0`.

## Lessons

| Pitfall / Failure Mode | Root Cause | Concrete Guardrail |
|---|---|---|
| `Identifier "Foo" not declared in the current scope` in `--headless` runs | Agent added `class_name Foo` without opening the Godot GUI to rebuild `global_script_class_cache.cfg`. | Always import sibling modules via `const Foo = preload("res://scripts/...")`. |
| Godot headless process hangs forever after running a verification script | `SceneTree` script returned from `_init()` without calling `quit(code)`. | Every headless `SceneTree` harness MUST end every branch with `quit(0)` or `quit(1)` (see `scripts/godot_headless_harness/check_scripts.gd`). |
| Multi-agent `.tscn` merge corruption and broken `ExtResource` IDs | Two agents edited the same scene file or added UI nodes in the visual editor. | Keep a single thin `scenes/main.tscn` and construct gameplay/UI hierarchies in code. |
| Silent `integer_division` bugs breaking combat/economy formulas | `5 / 2` evaluates to `2` in GDScript without warning unless strict mode is active. | Enable `gdscript/warnings/integer_division=2` and explicit float casts (`5.0 / 2.0`). |
| `.pck` export bloats to hundreds of megabytes | Raw 4K concept art in `art/originals/` or QA screenshots in `workplace/` were auto-imported. | Drop `.gdignore` into `art/originals/`, `workplace/`, and `qa/` on Day 0. |
| Event bus signals trigger fatal compile errors under strict warnings | `unused_signal=2` fails when signals are emitted dynamically or subscribed externally. | Explicitly set `gdscript/warnings/unused_signal=0` while keeping all other warnings at `2`. |
