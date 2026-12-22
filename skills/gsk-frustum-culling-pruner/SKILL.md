---
name: gsk-frustum-culling-pruner
chapter: "06_optimization_60fps"
description: >-
  Performs automated 3D and 2D offscreen viewport frustum culling using
  scripts/godot_headless_harness/cull_offscreen_3d.gd across all playable board
  sizes, aspect ratios, and camera rigs with conservative safety envelopes
  (WIDE_FRUSTUM_SCALE=1.25, WIDE_FRAME_ZOOM=1.15, AABB_EXPAND=0.15). Protects
  structural pieces (gates, water/lava planes, floors, skirts), prunes unseen
  instances from scene JSONs, remaps editor keys (piece#old -> piece#new),
  safely recycles zero-reference .glb meshes, and downscales distant and
  ORM/Normal textures to 512px while keeping foreground hero albedo at 1024px.
  Activate during Chapter 06 scene geometry optimization. Do not use for open
  free-roam worlds where cameras can visit arbitrary coordinates.
---

# Automated Offscreen Frustum Culling & Distance Texture Pruner

## Chapter & Gate Contract

- **Chapter:** `06_optimization_60fps`
- **Required Inputs:**
  - Verified playable scenes and level/hall JSON layouts from Chapter 05 with fixed, rail, or bounded camera rigs (isometric, diorama, puzzle arena, top-down, side-scrolling).
  - Baseline performance capture (`qa/perf_before.json`) from `scripts/godot_headless_harness/perf_probe.gd`.
- **Required Outputs (Exit Gate):**
  - Read-only visibility plan `qa/cull_plan.json` produced by `scripts/godot_headless_harness/cull_offscreen_3d.gd` covering every camera angle, board size, and aspect ratio (`16:9`, `9:16`, `4:3`).
  - Pruned scene JSONs / `.tscn` layouts with contiguous remapped editor keys (`piece#old -> piece#new`) and zero dangling references.
  - Zero-reference `.glb`/`.gltf` files safely moved to the OS recycle bin (never hard-deleted without backup) and distant/ORM/Normal runtime textures downscaled to `512px` (foreground hero albedo kept at `1024px`).
  - Post-cull offscreen screenshots across all scenes proving `0` visual voids or popped-out borders.

## 3-Tier Execution Adapter

Resolve the Godot engine and image tooling via the environment detector:

```bash
python adapters/detect_env.py --json
```

- **Tier A (Local Studio Work Suite):** Executes `scripts/godot_headless_harness/cull_offscreen_3d.gd` via the studio `godot_console` binary from `adapters/detect_env.py --json`, applies JSON instance pruning and editor-key remapping with Python, moves zero-ref `.glb` files to the OS recycle bin safely, and validates all scenes visually via `offscreen_shots.gd`.
- **Tier B (Standard CLI / Open Toolchain):** Runs system `godot --headless` on `cull_offscreen_3d.gd`, processes `qa/cull_plan.json` with Python + Pillow/ImageMagick for `512px` distant/ORM/Normal runtime texture copies, and stages recycled `.glb` assets into a trash archive before deletion.
- **Tier C (Zero-Dependency / Web HTML5 Fallback):** Evaluates transformed 8-corner AABBs against expanded Three.js/WebGL camera frustum planes in Node/Python using the exact same `WIDE_FRUSTUM_SCALE=1.25`, `WIDE_FRAME_ZOOM=1.15`, and `AABB_EXPAND=0.15` envelopes, outputting an identical `qa/cull_plan.json`.

## Step-by-Step Procedure

### 1. Run the Conservative Frustum Visibility Sweep
1. Never cull against a tight single-viewport frustum; ultra-wide monitors, portrait phones, camera shake, and dynamic board zoom will expose missing walls.
2. Run `cull_offscreen_3d.gd` across every playable scene and aspect ratio (`16:9` = `1.7778`, `9:16` = `0.4615`, `4:3` = `1.3333`) with the built-in conservative margins:
   - `WIDE_FRUSTUM_SCALE = 1.25` (25% wider FOV / ortho half-extents).
   - `WIDE_FRAME_ZOOM = 1.15` (15% zoom-out buffer for camera shake and largest board framing).
   - `AABB_EXPAND = 0.15` (0.15m world-space growth on every mesh bounding box).

```bash
godot --headless --path . \
  --script scripts/godot_headless_harness/cull_offscreen_3d.gd -- \
  --scene=res://scenes/arena_3d.tscn \
  --out=qa/cull_plan.json \
  --aspects=1.7778,0.4615,1.3333 \
  --protected=gate,portal,water,lava,floor,ground,skirt,sky
```

### 2. Protect Structural & Reflection-Critical Pieces (`PROTECTED_PIECES`)
1. Always keep `PROTECTED_PIECES` immune from culling regardless of narrow bounding-box tests:
   - **Gates & Portals:** Frequently animate into frame during win/transition cameras.
   - **Water & Lava Planes:** Large flat meshes whose edges feed planar reflections or shoreline foam.
   - **Floors, Ground & Skirts:** Prevent background void leaks during camera shake or extreme aspect ratios.
   - **Skyboxes & Horizon Rings:** Required for ambient lighting and camera tilts.
2. Extend `--protected=` with any project-specific animated prop prefixes (e.g., `boss_pedestal`, `cinematic_arch`).

### 3. Strip Unseen Instances & Remap Editor Keys Cleanly
1. Parse `qa/cull_plan.json` (which is strictly read-only) with a dry-run diff first, verifying `culled_count`, `protected_count`, and `tris_saved_pct`:

```json
{
  "ok": true,
  "margins": { "WIDE_FRUSTUM_SCALE": 1.25, "WIDE_FRAME_ZOOM": 1.15, "AABB_EXPAND": 0.15 },
  "total_meshes": 148,
  "visible_count": 46,
  "protected_count": 8,
  "culled_count": 94,
  "tris_saved_pct": 71.4,
  "editor_key_remap": { "piece#0": "piece#0", "piece#3": "piece#1", "piece#14": "piece#9" },
  "zero_ref_mesh_resources": ["res://assets/models/far_arch_unused.glb"]
}
```

2. Remove only entries listed in `culled_instances` from your scene layout JSONs (or `.tscn` instanced groups).
3. **Remap editor indices atomically:** If your in-game `F5` layout editor or per-instance override table stores keys like `"piece#14": {"offset": [0, 0.2, 0]}`, apply `editor_key_remap` (`"piece#14" -> "piece#9"`) across every override/metadata JSON in the same pass so live editor state never shifts onto the wrong prop:

```python
# Atomic scene instance prune + editor override key remap
plan = json.loads(Path("qa/cull_plan.json").read_text(encoding="utf-8"))
culled_keys = {item["old_key"] for item in plan["culled_instances"]}
remap = plan["editor_key_remap"]
new_pieces = [p for i, p in enumerate(scene_data["pieces"]) if f"piece#{i}" not in culled_keys]
new_overrides = {remap[k]: v for k, v in overrides.items() if k in remap}
```

### 4. Safely Recycle Zero-Reference `.glb` Assets
1. Inspect `zero_ref_mesh_resources` in `qa/cull_plan.json`, then cross-check the **entire** project with `scripts/orphan_and_dup_scanner.py --json` to confirm no other scene, theme, or dynamic spawner references those `.glb` files.
2. Move verified 0-reference `.glb` files (and their `.import` sidecars) to the OS recycle bin (or a temporary reversible archive outside the project tree). Never run irreversible deletes before visual verification passes.

### 5. Downscale Distant & ORM/Normal Runtime Textures to `512px`
1. **Never touch `art/originals/`.** Operate exclusively on runtime copies inside `assets/`.
2. Apply distance-aware texture budgeting across runtime PBR maps:

| Texture Role | Distance Band | Target Max Edge | Rationale |
|---|---|---|---|
| Hero / Playable Albedo | Foreground | `1024px` | Preserves crisp close-up silhouettes and victory zoom clarity |
| Midground Prop Albedo | Mid | `512–1024px` | Match screen-space texel density without over-sampling |
| Distant Perimeter Albedo | Far / Backdrop | `512px` | `4×` VRAM reduction with imperceptible loss behind focal depth |
| ORM (Occlusion/Rough/Metal) | Mid / Far | `512px` | Smooth roughness/AO channels tolerate half resolution cleanly |
| Normal Map | Mid / Far | `512px` | Micro-surface lighting detail hides lower texel density effectively |

## Verification Gate

```bash
# 1. Confirm pruned scenes load with 0 missing resource errors
godot --headless --path . --quit-after 3

# 2. Capture post-cull visual regression screenshots safely off-screen (secondary monitor or -16000,-16000, always_on_top=false)
godot --path . --position -16000,-16000 --no-focus --audio-driver Dummy \
  --script scripts/godot_headless_harness/offscreen_shots.gd -- \
  --scene=res://scenes/arena_3d.tscn --out=qa/shots/post_cull \
  --viewports=desktop_16x9:1280x720,mobile_9x16:390x844,tablet_4x3:1024x768

# 3. Re-measure draw calls, primitives, and FPS safely off-screen via perf_probe.gd
godot --path . --position -16000,-16000 --no-focus --audio-driver Dummy \
  --script scripts/godot_headless_harness/perf_probe.gd -- \
  --scenes=arena:res://scenes/arena_3d.tscn --out=qa/perf_post_cull.json
```

**PASS Criteria:**
- `cull_plan.json` reports `"ok": true` with `camera_count >= 1` and all `PROTECTED_PIECES` retained.
- 100% of pruned scenes load cleanly (`0` missing `.glb` or broken editor keys).
- Post-cull screenshots across `16:9`, `9:16`, and `4:3` show zero missing walls, floor gaps, or horizon tears.
- Triangle count and draw calls drop measurably (typically `40–85%` fewer unseen background triangles) in `qa/perf_post_cull.json`.

## Safety Guardrails

- **Never cull when `camera_count == 0`:** `cull_offscreen_3d.gd` refuses to cull scenes lacking an explicit `Camera3D`.
- **Never delete `.glb` files solely from a single scene's zero-ref list:** Always intersect across all scenes and global `orphan_and_dup_scanner.py` output.
- **Never downscale `art/originals/`:** Downscale only runtime textures inside `assets/`.

## Lessons

| Date | Failure Mode Observed | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2025-11 | Tight `1.0×` frustum culling removed corner columns that popped into view during camera trauma shake on 21:9 screens. | Always sweep with `WIDE_FRUSTUM_SCALE=1.25`, `WIDE_FRAME_ZOOM=1.15`, and `AABB_EXPAND=0.15` across multiple aspect ratios. | Hardcoded safety margins in `cull_offscreen_3d.gd`. |
| 2025-12 | Stripping unseen pieces shifted array indices, misaligning saved `F5` editor transform overrides (`piece#12` moved `piece#15`). | Generate and apply an explicit `editor_key_remap` (`piece#old -> piece#new`) atomically with instance pruning. | `cull_offscreen_3d.gd` emits `editor_key_remap` in `qa/cull_plan.json`. |
| 2026-01 | Culling pruned a lava plane whose center lay slightly outside a tilted camera frustum, exposing a black void. | Protect structural/plane classes via `PROTECTED_PIECES` (`gate`, `water`, `lava`, `floor`, `skirt`, `sky`). | `DEFAULT_PROTECTED_PIECES` whitelist inside `cull_offscreen_3d.gd`. |
| 2026-02 | Downscaling hero character albedo to `512px` blurred facial details during victory zoom. | Keep foreground hero albedo at `1024px`; downscale only distant props and ORM/Normal maps to `512px`. | Visual inspection of `qa/shots/post_cull/` foreground frames. |
