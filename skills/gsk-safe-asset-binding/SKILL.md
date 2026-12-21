---
name: gsk-safe-asset-binding
chapter: "05_integration_qa_polish"
description: >-
  Binds game runtime code to production assets through a single manifest
  (assets/asset_manifest.json) with strict immutability for source originals,
  procedural fallback rendering when textures are absent, JSON cross-reference
  and effect-key validators, and release-gated in-game F5-F9 layout and VFX
  workbenches. Activate when wiring Chapter 04 assets into gameplay scenes,
  auditing data integrity, or adding in-game tuning hotkeys. Do not use for
  asset generation (Chapter 04) or VRAM/mesh compression (Chapter 06).
---

# Safe Asset Binding, Data Contracts & Release-Gated Dev Workbenches

## Chapter & Gate Contract

- **Chapter:** `05_integration_qa_polish`
- **Required Inputs:**
  - Playable greybox build with headless simulation tests passing (Chapter 02/03).
  - Finalized runtime asset copies under `assets/` alongside immutable source masters in `art/originals/` (Chapter 04).
  - Game data definitions under `data/*.json` (items, skills, stages, effects, localization keys).
- **Required Outputs (Exit Gate):**
  - `assets/asset_manifest.json` mapping every logical asset ID to its runtime path, expected dimensions, and fallback metadata.
  - Zero broken `res://` / relative asset paths, zero references to `workplace/` or `art/originals/`, and zero `.resize()`/`.thumbnail()` calls touching source originals.
  - Passing static & data-contract test suite verifying 100% ID cross-references and effect keys (`0` compiler errors or warnings under `gdscript/warnings = error`).
  - Release-gated dev workbench hotkeys (`F5`–`F9`) proven inert when `OS.has_feature("release")` is true.

## 3-Tier Execution Adapter

Resolve the active Godot console binary and environment tools first:

```bash
python adapters/detect_env.py --capability godot --json
```

- **Tier A (Local Studio Work Suite):** Uses the configured studio `godot_console` binary from `adapters/detect_env.py --json` plus local studio asset-manifest builders and multi-agent contract checks to validate manifests, re-import changed textures, and verify strict `warnings = error`.
- **Tier B (Standard CLI / Open Toolchain):** Uses system `godot` / `godot4` on `PATH` together with Python 3.10+ stdlib JSON schema validators and headless GDScript unit test runners (`godot --headless --path . --script tests/check_data_contracts.gd`).
- **Tier C (Zero-Dependency / Web HTML5 Fallback):** Runs pure Python stdlib manifest and JSON reference validators against `assets/asset_manifest.json` and `data/*.json`, and verifies canvas/SVG procedural fallback draw paths in headless Node or browser unit tests without requiring Godot.

## Step-by-Step Procedure

### 1. Enforce the Single-Manifest Asset Boundary
1. Route every texture, sprite sheet, 3D mesh, and audio lookup through one authoritative loader (e.g., `AssetCatalog.tex(id)` / `AssetCatalog.mesh(id)` / `AssetCatalog.sfx(id)`) backed solely by `assets/asset_manifest.json`.
2. Never hardcode raw file paths across gameplay scripts. Store logical IDs in `data/*.json` (such as `"icon_id": "sword_iron"`) and resolve them through the manifest at runtime.
3. Enforce the **Immutable Originals Rule**:
   - Full-resolution source art stays untouched in `art/originals/`.
   - Runtime-sized derivatives are copied into `assets/` before resizing or packing.
   - Temporary staging folders (`workplace/`, `scratch/`, `tmp/`) are strictly forbidden from appearing in code, scenes, or `assets/asset_manifest.json`.

```json
{
  "schema_version": 1,
  "textures": {
    "hero_idle": {
      "path": "res://assets/sprites/hero_idle.png",
      "fallback_color": "#4f8ef7",
      "fallback_shape": "capsule",
      "size_px": [128, 128]
    }
  },
  "audio": {
    "ui_click": { "path": "res://assets/audio/sfx/ui_click.ogg", "bus": "SFX" }
  }
}
```

### 1B. Mandatory Greybox-to-Production UI Skin & Animated Actor Upgrade Gate
Never leave Chapter 02 greybox primitives in the Chapter 05 production build:
1. **UI 9-Slice Texture Binding (`StyleBoxTexture`):** Every primary UI factory (`make_button`, `make_panel`, `make_hud`, `make_modal`, `make_pill`) MUST bind real 9-slice textures (`StyleBoxTexture` with explicit `texture_margin_left/right/top/bottom`) from `assets/ui/` across `normal`, `hover`, `pressed`, and `disabled` states, and attach crisp icons from `assets/ui/icons/` to action/navigation buttons and HUD badges (replacing raw Unicode text symbols like `★` or `←`). Keep `StyleBoxFlat` **strictly** inside the `if tex == null:` fallback branch!
2. **Animated Character Binding:** Bind playable characters and major actors to either a real rigged 3D `.glb` (`Skeleton3D` + `AnimationPlayer` with `>= 4` clips, directly in 3D or inside a transparent `SubViewport`) OR a multi-frame sprite-sheet atlas (`>= 4` clips, `>= 16` drawn frames). Never ship a single static PNG merely scaled/squashed in code.
3. **Run the Automated Asset & Pointer Auditor:** Run `python scripts/ui_and_actor_asset_audit.py --root . --json` and require `"ok": true` (`0` errors) before advancing to QA.

### 2. Preserve Code-Drawn Procedural Fallbacks
1. When an asset entry is missing, fails to load, or is omitted during rapid prototyping, the loader must log a single non-fatal warning in debug builds and return a deterministic procedural placeholder (`ImageTexture` checkerboard/silhouette or `_draw()` vector primitive).
2. Keep fallback geometry aligned to the exact logical bounds (`size_px` or hitbox `Rect2`) so gameplay physics, UI hitboxes, and automated tests never crash or shift coordinates if a single art file is swapped out.

```gdscript
# Deterministic procedural fallback when a manifest texture is absent
static func make_fallback_texture(size_px: Vector2i, tint: Color) -> ImageTexture:
	var w := maxi(8, size_px.x)
	var h := maxi(8, size_px.y)
	var img := Image.create(w, h, false, Image.FORMAT_RGBA8)
	img.fill(tint)
	var border := tint.darkened(0.45)
	for x in range(w):
		img.set_pixel(x, 0, border)
		img.set_pixel(x, h - 1, border)
	for y in range(h):
		img.set_pixel(0, y, border)
		img.set_pixel(w - 1, y, border)
	return ImageTexture.create_from_image(img)
```

### 3. Build Data-Contract & Static Cross-Reference Validators
1. Write a headless validator script (`tests/check_data_contracts.gd` or `tests/check_data_contracts.py`) that loads every `data/*.json` and `assets/asset_manifest.json` and checks:
   - **Manifest integrity:** Every path in `asset_manifest.json` exists on disk, has byte size `> 0`, and does not point to `art/originals/` or `workplace/`.
   - **Foreign-key integrity:** Every `icon_id`, `sprite_id`, `sfx_id`, `vfx_id`, `enemy_id`, `item_id`, and `level_id` referenced in gameplay JSON exists in its owning table.
   - **Effect-key registry:** Every status effect, stat modifier, or trigger verb in data JSON matches an explicit constant in the simulation engine's `EFFECT_REGISTRY` (catching typos like `"poisno"` or `"crit_chnace"` before playtesting).
   - **Static script hygiene:** Parse all `.gd` files under strict warning settings (`gdscript/warnings/untyped_declaration`, `unused_variable`, `shadowed_variable` treated as errors where configured).

| Validation Layer | Source Checked | Failure Condition |
|---|---|---|
| Manifest Paths | `assets/asset_manifest.json` | Missing file, `0` bytes, or path under `art/originals/` / `workplace/` |
| Foreign Keys | `data/items.json`, `data/levels.json`, `data/enemies.json` | Unresolved `sprite_id`, `sfx_id`, `vfx_id`, or `drop_table_id` |
| Effect Keys | `data/skills.json`, `data/buffs.json` | Any effect verb absent from `EFFECT_REGISTRY` constant set |
| Fallback Parity | Unit test requesting `"__missing_test_key__"` | Crash, `null` return, or wrong fallback pixel bounds |
| Dev Hotkey Gate | `dev_keys()` with simulated release feature | Any `F5`–`F9` workbench overlay opening under release flags |

### 4. Wire Release-Gated In-Game Dev Workbenches (`F5`–`F9`)
1. Expose fast iteration overlays directly inside debug builds so designers and AI agents can inspect layout, camera framing, and VFX parameters live and serialize tuned values straight back to `data/*.json`:
   - `F5`: Layout / anchor & hitbox bounds overlay + live node offset nudger.
   - `F6`: Camera framing, zoom bounds & safe-area margin visualizer (`16:9` / `9:16`).
   - `F7`: Live VFX & Game Feel sandbox (`VfxTestScreen` trigger bar + parameter sliders).
   - `F8`: Balance / state inspector (spawn wave, grant currency, inspect active modifiers).
   - `F9`: Hot-reload `data/*.json` and `assets/asset_manifest.json` without restarting.
2. Guard **every** input listener, overlay instantiation, and JSON writer behind a single helper function:

```gdscript
static func dev_keys() -> bool:
	return not OS.has_feature("release") and (OS.is_debug_build() or OS.has_feature("editor"))
```

3. Never bypass `dev_keys()` with ad-hoc booleans, and strip dev workbench scenes from export presets in Chapter 06/07.

## Verification Gate

Run all checks after wiring assets or modifying `data/*.json`:

```bash
# 1. Confirm zero forbidden references to art/originals/ or workplace/ and zero resize calls on originals
python -c "import pathlib, re, sys; root=pathlib.Path('.'); bad=[]; [bad.append(str(p)) for p in root.rglob('*') if p.suffix in {'.gd','.tscn','.tres','.json','.js','.ts'} and '.git' not in p.parts and re.search(r'(workplace/|art/originals/)', p.read_text(encoding='utf-8', errors='ignore'))]; print('FORBIDDEN_REFS:', bad); sys.exit(1 if bad else 0)"

# 2. Enforce UI 9-slice skinning, animated 3D/2D hero assets, and zero pointer traps
python scripts/ui_and_actor_asset_audit.py --root . --json

# 3. Validate manifest paths, JSON foreign keys, and GDScript compile cleanliness (Godot Tier A/B)
godot --headless --path . --script tests/check_data_contracts.gd
```

**PASS Criteria:**
- `FORBIDDEN_REFS: []` (zero references to `workplace/` or `art/originals/` in runtime code/scenes/manifests).
- `ui_and_actor_asset_audit.py` returns `"ok": true` (`StyleBoxTexture` bound, `>= 4` UI textures, `>= 4` icons, rigged 3D `.glb` or multi-frame atlas verified, `0` `_unhandled_input` pointer traps).
- 100% of manifest entries resolve to real files with size `> 0` bytes.
- 100% of JSON ID cross-references and effect keys validate with `0` unresolved keys.
- Procedural fallback unit test passes when a synthetic missing key is requested.
- `dev_keys()` evaluates to `false` under simulated release feature flags (`F5`–`F9` produce zero state change).

## Safety Guardrails

- **Never mutate `art/originals/`:** Any resizing, quantization, or atlas packing must operate exclusively on copies inside `assets/`.
- **Never delete user save files** while testing hot-reload or workbench exports; keep workbench outputs scoped to `data/` or `qa/`.
- **Always call `quit(0)`** at the end of headless Godot `SceneTree` verification scripts so CI and agent pipelines never hang.

## Lessons

| Date | Failure Mode Observed | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2025-11 | Raw texture paths scattered across 30+ scripts broke silently after an art folder reorganization. | Route 100% of runtime asset lookups through `assets/asset_manifest.json` using logical IDs. | `check_data_contracts.gd` rejects missing manifest keys and raw asset paths. |
| 2025-12 | A cleanup script accidentally ran `.resize()` on master art inside `art/originals/`, permanently degrading print/store quality. | Treat `art/originals/` as read-only; copy to `assets/` first before any downscale or format conversion. | Pre-gate grep check fails if runtime scripts or pipelines reference `art/originals/` for writes. |
| 2026-01 | Typo in a skill JSON effect key (`"bleed_dmg"` vs `"bleed_damage"`) caused zero damage in combat for 2 weeks. | Validate every effect verb and item/stage foreign key against `EFFECT_REGISTRY` in headless CI. | Automated JSON cross-reference test runs before every playtest wave. |
| 2026-02 | Debug cheat hotkey `F8` leaked into a store release candidate, allowing players to spawn infinite gold. | Gate all `F5`–`F9` workbench hooks behind `dev_keys()` (`!OS.has_feature("release")`). | Release feature-flag unit check + export preset filter audit. |
