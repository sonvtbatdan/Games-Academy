---
name: gsk-runtime-60fps-and-binary-strip
chapter: "06_optimization_60fps"
description: >-
  Locks sustained >= 60 FPS (< 16.6ms frame time, p99 stutter-free) using
  scripts/godot_headless_harness/perf_probe.gd and shrinks exported .apk, .aab,
  .ipa, and .exe binaries by 30-50%. Eliminates idle _process() and
  queue_redraw() loops, sets idle SubViewports to UPDATE_DISABLED/UPDATE_ONCE,
  preloads next stages asynchronously via ResourceLoader.load_threaded_request,
  shares and pre-compiles static ShaderMaterials at the menu, implements
  hysteresis auto-degrading quality tiers (MSAA -> ambient particles -> extra
  lights), and builds stripped SCons Godot export templates (disable_3d=yes for
  2D, unused XR/physics removal, optimize=size, LTO, symbol stripping, Android
  ABI splitting and R8). Activate as the final Chapter 06 performance and
  footprint gate before Chapter 07 security hardening. Do not use for texture
  compression or 3D mesh packing (see sibling Chapter 06 skills).
---

# Runtime 60 FPS Lock & Minimal Binary Export Stripper

## Chapter & Gate Contract

- **Chapter:** `06_optimization_60fps`
- **Required Inputs:**
  - Geometrically pruned, VRAM-compressed, and orphan-free project from `gsk-frustum-culling-pruner`, `gsk-orphan-vram-and-audio-diet`, and (for 3D) `gsk-3d-reuse-lod-and-gltf-pack`.
  - Baseline performance JSON (`qa/perf_before.json`) and default export binary size measurement.
- **Required Outputs (Exit Gate):**
  - `qa/perf_after.json` from `scripts/godot_headless_harness/perf_probe.gd` passing `fps_avg >= 60.0`, `frame_ms_p99 <= 16.6`, `orphans_after_free == 0`, and `subviewports_always == 0` on idle/static views across Menu, Idle, Peak VFX, and Scene Switch scenarios.
  - Zero first-cast shader compilation hitches (all static `ShaderMaterial`s shared and warmed at Menu).
  - Working hysteresis dynamic-quality controller verified to step down cleanly under artificial frame spikes and recover without oscillation.
  - Custom stripped export build (`.apk`/`.aab`/`.ipa`/`.exe`) measuring **30–50% smaller** than stock Godot export templates, verified by booting and smoke-testing the real exported binary.

## 3-Tier Execution Adapter

Resolve available engine and build tools first:

```bash
python adapters/detect_env.py --json
```

- **Tier A (Local Studio Work Suite):** Runs `scripts/godot_headless_harness/perf_probe.gd` via the configured studio `godot_console` binary, compares `perf_before.json` vs `perf_after.json`, and builds custom stripped SCons Godot export templates + Android `.aab` (R8 + ABI split) / desktop `.exe` locally.
- **Tier B (Standard CLI / Open Toolchain):** Runs `godot` on `PATH` for `perf_probe.gd`, compiles custom export templates with `scons` + `custom.py` (or GitHub Actions CI runners for cross-platform templates), and runs `strip` / `r8` / `upx` (note: avoid UPX on Windows Store/antivirus-sensitive builds; prefer SCons module stripping + LTO).
- **Tier C (Zero-Dependency / Web HTML5 Fallback):** Applies runtime loop hygiene (`requestAnimationFrame` dirty-flag rendering, pre-warmed WebGL programs, async asset preloading, dynamic resolution/particle scaling) and strips Web builds via Rollup/esbuild tree-shaking, Brotli/Gzip `.wasm` compression, and `disable_3d=yes` Godot Web templates.

## Step-by-Step Procedure

### 1. Profile First & Eliminate Idle CPU/GPU Waste
1. Run `perf_probe.gd` across all core states before touching runtime loops:

```bash
# Safe off-screen placement (secondary monitor or -16000,-16000, always_on_top=false)
godot --path . --position -16000,-16000 --no-focus --audio-driver Dummy \
  --script scripts/godot_headless_harness/perf_probe.gd -- \
  --scenes=menu:res://scenes/menu.tscn,idle:res://scenes/main.tscn,peak:res://scenes/vfx_test.tscn \
  --warmup=20 --samples=180 --min-fps=60 --max-p99-ms=16.6 --max-orphans=0 \
  --out=qa/perf_before.json
```

2. **Kill idle `_process()` and `queue_redraw()` loops:**
   - Call `set_process(false)` and `set_physics_process(false)` on inactive enemies, hidden panels, static props, and paused overlays; re-enable only on signal/visibility enter.
   - Never call `queue_redraw()` unconditionally inside `_process()`; trigger `queue_redraw()` strictly when visual state (`hp`, `hover`, `anim_frame`) actually changes.
3. **Freeze idle `SubViewport`s:**
   - Audit `node_stats.subviewports_always` in `perf_probe.gd`. Set character portraits, minimaps, card renders, and turntable previews to `SubViewport.UPDATE_ONCE` when refreshed or `SubViewport.UPDATE_DISABLED` when idle—never leave them burning GPU fill-rate on `UPDATE_ALWAYS`.

### 2. Eliminate Stutters: Async Preloading & Menu Shader Warmup
1. **Asynchronous Next-Stage Preloading:**
   - Start loading the next level/scene in the background during idle/victory screens via `ResourceLoader.load_threaded_request(next_scene_path)`. Poll `ResourceLoader.load_threaded_get_status()` on transition and retrieve with `load_threaded_get()` to eliminate synchronous disk/parse freezes.
2. **Share & Pre-Compile Static `ShaderMaterial`s at Menu:**
   - Never call `ShaderMaterial.new()` per projectile or per enemy spawn. Store one shared `ShaderMaterial` resource per effect (using `instance uniform` or small object pools for per-entity overrides).
   - At the Title/Menu screen, render an off-camera `1×1` quad (or `alpha = 0.01` warmup node for 2 frames) for every combat shader and `GPUParticles` process material so GLES3/WebGL pipelines compile **before** the player presses Play—eradicating first-hit stutter.

### 3. Add Hysteresis Dynamic Quality Scaling
Prevent oscillation (flapping between High and Medium every second) by requiring sustained threshold crossings before stepping down or up:

```gdscript
# Hysteresis auto-degrading quality tiers: 3 (Ultra) -> 2 (No MSAA) -> 1 (Reduced Ambient) -> 0 (No Extra Lights)
const DOWNGRADE_MS := 17.5
const UPGRADE_MS := 12.5
const DOWNGRADE_HOLD_SEC := 2.0
const UPGRADE_HOLD_SEC := 8.0

var quality_tier: int = 3
var _slow_timer: float = 0.0
var _fast_timer: float = 0.0

func update_quality(frame_ms: float, delta: float) -> void:
	if frame_ms > DOWNGRADE_MS and quality_tier > 0:
		_slow_timer += delta
		_fast_timer = 0.0
		if _slow_timer >= DOWNGRADE_HOLD_SEC:
			_slow_timer = 0.0
			_apply_tier(quality_tier - 1)
	elif frame_ms < UPGRADE_MS and quality_tier < 3:
		_fast_timer += delta
		_slow_timer = 0.0
		if _fast_timer >= UPGRADE_HOLD_SEC:
			_fast_timer = 0.0
			_apply_tier(quality_tier + 1)
	else:
		_slow_timer = maxf(0.0, _slow_timer - delta * 0.5)
		_fast_timer = maxf(0.0, _fast_timer - delta * 0.5)
```

Degradation order (least noticeable to player first):
- **Tier 3 -> 2:** Disable MSAA (`Viewport.MSAA_DISABLED`).
- **Tier 2 -> 1:** Halve/disable non-gameplay ambient particles (dust motes, background embers).
- **Tier 1 -> 0:** Disable secondary dynamic point lights and decorative shadow casters while keeping gameplay silhouettes and hit feedback intact.

### 4. Strip Export Binaries by `30–50%` (Custom SCons Templates & Mobile Packaging)
1. **Export Filter Hygiene:** In `export_presets.cfg`, exclude `art/originals/*`, `docs/*`, `qa/*`, `tests/*`, `tools/*`, `*.md`, `*.blend`, and dev workbench scenes so only runtime assets enter `.pck`.
2. **Custom SCons Godot Export Template (`custom.py`):**
   - Create a minimal `custom.py` tailored to your game's actual feature set (e.g., 2D game strips the entire 3D/XR/Navigation3D stack):

```python
# custom.py — Minimal release template (typically cuts binary size 30-50%)
optimize = "size"
lto = "full"
debug_symbols = "no"
deprecated = "no"
disable_3d = "yes"                 # Keep "no" for 3D games!
disable_advanced_gui = "no"        # Set "yes" if using no GraphEdit/CodeEdit/Tree
module_openxr_enabled = "no"
module_webxr_enabled = "no"
module_mobile_vr_enabled = "no"
module_physics_3d_enabled = "no"   # Keep "yes" if 3D physics is used
module_godot_physics_3d_enabled = "no"
module_jolt_physics_enabled = "no"
module_navigation_3d_enabled = "no"
module_gridmap_enabled = "no"
module_csg_enabled = "no"
module_gltf_enabled = "no"         # Keep "yes" if loading runtime .glb
module_camera_enabled = "no"
module_theora_enabled = "no"       # Keep "yes" only if playing .ogv video
```

3. Compile and strip symbols for each target platform:

```bash
# Desktop Windows/Linux minimal release template
scons platform=windows target=template_release arch=x86_64 profile=custom.py -j8
# Android arm64-v8a release template
scons platform=android target=template_release arch=arm64 profile=custom.py -j8
```

4. **Android ABI Splitting & R8 Shrinking:**
   - Export Google Play **`.aab`** (Android App Bundle) with `arm64-v8a` (and `armeabi-v7a` only if required) so Play Store delivers only the device's exact ABI instead of shipping fat universal binaries.
   - Enable Gradle `minifyEnabled true` and `shrinkResources true` (R8) in custom Android build templates to strip unused Java/Kotlin ad/SDK classes.
5. **macOS / iOS / Linux Symbol Stripping:** Verify `debug_symbols=no` and run `strip -s` on Linux/Windows MinGW binaries (while archiving separate `.dSYM` / `.pdb` crash symbols outside the distribution bundle).

## Verification Gate

```bash
# 1. Verify sustained >= 60 FPS, p99 <= 16.6ms, and 0 orphan leaks safely off-screen (secondary monitor or -16000,-16000, always_on_top=false)
godot --path . --position -16000,-16000 --no-focus --audio-driver Dummy \
  --script scripts/godot_headless_harness/perf_probe.gd -- \
  --scenes=menu:res://scenes/menu.tscn,idle:res://scenes/main.tscn,peak:res://scenes/vfx_test.tscn \
  --warmup=20 --samples=180 --min-fps=60 --max-p99-ms=16.6 --max-orphans=0 \
  --out=qa/perf_after.json

# 2. Verify perf_after.json passed all thresholds AND exported binary shrank >= 30%
python -c "import json, pathlib, sys; p=json.loads(pathlib.Path('qa/perf_after.json').read_text(encoding='utf-8')); print('PERF_OK:', p['ok'], 'SCENARIOS:', [(s['label'], s['fps_avg'], s['frame_ms_p99'], s['orphans_after_free']) for s in p['scenarios']]); sys.exit(0 if p['ok'] else 1)"
```

**PASS Criteria:**
- `qa/perf_after.json` reports `"ok": true` with `fps_avg >= 60.0`, `frame_ms_p99 <= 16.6`, and `orphans_after_free == 0` across every profiled scenario.
- `node_stats.subviewports_always == 0` for static/idle scenes, and idle `_process()` node counts minimized.
- First combat impact exhibits zero shader-compile stutter (`frame_ms_max` within budget).
- Exported `.apk`/`.aab`/`.ipa`/`.exe` exists, has size `> 0`, boots and passes smoke flow cleanly, and achieves `30–50%` binary size reduction compared to the unstripped stock export.

## Safety Guardrails

- **Never strip a module your game actually calls:** Always smoke-test the **exact exported binary** built with `custom.py` across every screen (including audio, video, save/load, and 3D/physics if enabled) — missing modules fail at runtime, not always at export time.
- **Avoid UPX on commercial Windows releases:** UPX frequently triggers false-positive antivirus warnings; rely on SCons `optimize=size`, `lto=full`, and unused module removal instead.
- **Keep crash symbol archives offline:** Strip symbols from shipping binaries, but retain symbol maps per release tag for post-launch crash triage.

## Lessons

| Date | Failure Mode Observed | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2025-10 | Three idle character-portrait `SubViewport`s left on `UPDATE_ALWAYS` consumed 42% of mobile GPU frame time even on static menus. | Set non-animated `SubViewport`s to `UPDATE_ONCE` or `UPDATE_DISABLED`. | `perf_probe.gd` reports `subviewports_always` in `node_stats`. |
| 2025-11 | First fireball cast froze gameplay for `240ms` on Android while GLES compiled the dissolve + glow shaders mid-fight. | Share static `ShaderMaterial` instances and pre-warm all combat shaders during the Menu screen. | `perf_probe.gd` `frame_ms_p99 <= 16.6` and `frame_ms_max` checks on peak VFX scene. |
| 2025-12 | Dynamic quality scaler oscillated between MSAA on and off every 0.5 seconds when frame time hovered near `16.6ms`. | Enforce asymmetric hysteresis timers (`2s` hold to downgrade `> 17.5ms`, `8s` hold to upgrade `< 12.5ms`). | Unit test feeds oscillating `16.5–17.8ms` samples and asserts zero flapping. |
| 2026-01 | Stock universal Android APK weighed 78 MB for a 2D pixel game because unused 3D, XR, and 4 ABIs were bundled. | Build a `disable_3d=yes`, `optimize=size`, `lto=full` SCons template and ship ABI-split `.aab` with R8. | Export size audit compares stock vs stripped release binary (`>= 30%` reduction). |
