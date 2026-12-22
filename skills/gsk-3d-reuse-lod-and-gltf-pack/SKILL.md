---
name: gsk-3d-reuse-lod-and-gltf-pack
chapter: "06_optimization_60fps"
description: >-
  Reduces 3D draw calls, vertex load, and .glb/.gltf binary size by 60-85%
  through multi-purpose 3D model reuse (shared ~15k-vert rigs with UV/palette
  swaps across themes, modular environment kits, and MultiMeshInstance3D
  instancing), automated LOD1/LOD2 generation, and @gltf-transform/cli
  optimization (weld, prune, dedup, meshopt or draco geometry compression, and
  webp or ktx2 texture encoding). Activate when a 3D game exceeds draw-call,
  triangle, or download-size budgets. Do not use for purely 2D games or
  viewport frustum culling (see gsk-frustum-culling-pruner).
---

# 3D Model Reuse, MultiMesh Instancing, LODs & glTF Packing

## Chapter & Gate Contract

- **Chapter:** `06_optimization_60fps`
- **Required Inputs:**
  - Retopologized, rigged, and textured 3D runtime assets (`.glb`/`.gltf`) under `assets/models/` (Chapter 04), with source `.blend`/high-poly masters preserved untouched in `art/originals/3d/`.
  - Frustum-pruned 3D scenes (`gsk-frustum-culling-pruner`) and baseline `qa/perf_before.json` draw-call and `.glb` size measurements.
- **Required Outputs (Exit Gate):**
  - Modular prop kits and shared character rigs (`<= 15k` verts per hero rig, `<= 4–6k` tris per modular prop) reused across variants via material/UV/palette swaps rather than duplicating geometry.
  - Repeated static environment meshes (`>= 5` identical instances: tiles, pillars, torches, foliage, debris) batched into `MultiMeshInstance3D` (pulling mobile draw calls `<= 100`).
  - `LOD1` (`~50%` tris) and `LOD2` (`~20–25%` tris) mesh tiers configured via Godot visibility ranges / auto-LOD or explicit LOD nodes for mid/far props.
  - All runtime `.glb` files packed via `@gltf-transform/cli` achieving `60–85%` total `.glb` file-size reduction with `0` animation or skeleton regressions.

## 3-Tier Execution Adapter

Resolve `gltf-transform`, `node`, `blender`, and `godot` availability first:

```bash
python adapters/detect_env.py --json
```

- **Tier A (Local Studio Work Suite):** Combines local `blender` CLI (batch LOD1/LOD2 decimation & shared-skeleton retargeting), `gltf-transform` / `npx @gltf-transform/cli` (`weld`, `prune`, `dedup`, `meshopt`/`draco`, `webp`/`ktx2`), and the studio `godot_console` binary to verify draw calls and visual parity.
- **Tier B (Standard CLI / Open Toolchain):** Runs global `gltf-transform` or `npx --yes @gltf-transform/cli` on `PATH` together with Blender CLI or Godot's built-in Mesh LOD generator (`meshes/generate_lods=true`) and `perf_probe.gd`.
- **Tier C (Zero-Dependency / Web HTML5 Fallback):** Uses Godot's built-in `.glb` import LOD generation + `MultiMeshInstance3D` batching (or Three.js `InstancedMesh` + `LOD` + `meshoptimizer` JS decoder) without external Node/Blender installs.

## Step-by-Step Procedure

### 1. Maximize 3D Asset Reuse Before Compressing Bytes
1. **Shared Hero/Enemy Rigs (`~15k`-vert budget):**
   - Instead of shipping 8 separate rigged `.glb` meshes for 8 enemy tiers or skins, share **1 canonical rigged skeleton + base mesh** (`<= 15,000` vertices) and swap albedo/ORM textures, UV palette strips, or a lightweight `ShaderMaterial` tint/emissive uniform per variant.
   - Attach modular gear (helmets, weapons, shields) via `BoneAttachment3D` sockets so 1 base rig + 6 small props (`<= 1.5k` tris each) yield dozens of distinct characters at a fraction of the download and VRAM cost.
2. **Modular Environment Kits:**
   - Build halls, ruins, and arenas from a compact kit (1 wall segment, 1 corner pillar, 1 arch, 2 floor tiles, 2 rubble clusters) rotated in `90°` increments and tinted with vertex color / shader variation.
3. **`MultiMeshInstance3D` Batching:**
   - Convert any static mesh repeated `>= 5` times in a scene into a single `MultiMeshInstance3D` (`use_custom_data = true` or `use_colors = true` for per-instance variation). This collapses `50–200` separate draw calls into **1 draw call** while keeping frustum visibility clean via chunked regions (`16m × 16m` clusters):

```gdscript
# Collapse repeated static props into 1 GPU instanced draw call
static func build_prop_multimesh(mesh: Mesh, transforms: Array[Transform3D], tints: Array[Color]) -> MultiMeshInstance3D:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = not tints.is_empty()
	mm.mesh = mesh
	mm.instance_count = transforms.size()
	for i in range(transforms.size()):
		mm.set_instance_transform(i, transforms[i])
		if i < tints.size():
			mm.set_instance_color(i, tints[i])
	var node := MultiMeshInstance3D.new()
	node.multimesh = mm
	return node
```

### 2. Generate Clean `LOD1` & `LOD2` Tiers
1. **Godot Auto-LOD (fast default for static props):** Verify `.glb.import` has `meshes/generate_lods=true` and `meshes/create_shadow_meshes=true`, then tune `mesh_lod_threshold` on `Viewport` (`1.0–2.0` desktop, `2.0–4.0` mobile) so distant props step down smoothly.
2. **Explicit `LOD1` / `LOD2` Decimation (for hero props & WebGL/Three.js):**
   - Wire `visibility_range_begin` / `visibility_range_end` with `visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF` (or hysteresis margin `1.0m`) to prevent LOD popping.

| LOD Tier | Camera Distance | Triangle Ratio | Material & Texture Budget |
|---|---|---|---|
| `LOD0` | `0–12m` | `100%` (`4k–6k` prop / `<= 15k` vert rig) | Full PBR (`1024px` hero albedo + `512px` ORM/Normal) |
| `LOD1` | `12–28m` | `45–55%` (UV-seam-preserving decimate) | Shared PBR (`512px` albedo + `512px` ORM/Normal) |
| `LOD2` | `> 28m` | `20–25%` (silhouette-only shell) | Lightweight albedo + scalar roughness (no normal map) |

### 3. Pack `.glb` Files with `@gltf-transform/cli` (`60–85%` Size Reduction)
1. **Always write packed output to `assets/models/` from immutable source exports in `art/originals/3d/`** (never re-compress an already lossy-packed `.glb` repeatedly).
2. Run the deterministic optimization pipeline (`dedup` -> `prune` -> `weld` -> `meshopt` or `draco` -> `webp` or `ktx2`):

```bash
# Static & Skinned glTF/GLB optimization (Meshopt is fast to decode and preserves skinning/morphs cleanly)
npx --yes @gltf-transform/cli optimize art/originals/3d/pillar_kit.glb assets/models/pillar_kit.glb \
  --compress meshopt \
  --texture-compress webp \
  --texture-size 1024 \
  --weld 0.0001 \
  --simplify false

# Optional: Step-by-step pipeline with KTX2 (UASTC/ETC1S) for GPU-ready mobile/WebGL VRAM savings
npx --yes @gltf-transform/cli dedup in.glb tmp_1.glb
npx --yes @gltf-transform/cli prune tmp_1.glb tmp_2.glb
npx --yes @gltf-transform/cli weld tmp_2.glb tmp_3.glb
npx --yes @gltf-transform/cli meshopt tmp_3.glb tmp_4.glb --level medium
npx --yes @gltf-transform/cli etc1s tmp_4.glb assets/models/out_ktx2.glb
```

3. **Engine Compatibility Rule (`meshopt` vs `draco`):**
   - For **Godot 4.x**, verify your exact Godot build's glTF importer supports `EXT_meshopt_compression` / `KHR_draco_mesh_compression` before bulk conversion. If targeting Godot's built-in importer without Draco/Meshopt decoder extensions, run `dedup`, `prune`, `weld`, `quantize`, and `webp` (plus Godot's `.import` VRAM compression via `gsk-orphan-vram-and-audio-diet`) — this still cuts `.glb` size `50–75%` with 100% native engine compatibility.
   - For **Three.js / WebGL**, `meshopt` + `ktx2` (or `draco` + `webp`) gives the smallest network transfer (`65–85%` reduction) and fastest runtime GPU upload.
4. **Preserve Skinned Animation Integrity:** Never run aggressive `--simplify` on rigged character meshes with facial/hand weights; apply `dedup`, `prune`, `resample` (animation keyframe optimization), and `webp` texture compression instead.

## Verification Gate

```bash
# 1. Compare total .glb bytes before (art/originals/3d) vs after (assets/models)
python -c "import pathlib, json; orig=sum(p.stat().st_size for p in pathlib.Path('art/originals/3d').rglob('*.glb')) if pathlib.Path('art/originals/3d').exists() else 0; opt=sum(p.stat().st_size for p in pathlib.Path('assets/models').rglob('*.glb')) if pathlib.Path('assets/models').exists() else 0; pct=round((1-opt/orig)*100,1) if orig else 0; print(json.dumps({'orig_mb': round(orig/1048576,2), 'packed_mb': round(opt/1048576,2), 'saved_pct': pct}))"

# 2. Re-import packed .glb files and verify 0 importer errors + draw calls <= mobile cap (100) safely off-screen (secondary monitor or -16000,-16000, always_on_top=false)
godot --headless --path . --import --quit
godot --path . --position -16000,-16000 --no-focus --audio-driver Dummy \
  --script scripts/godot_headless_harness/perf_probe.gd -- \
  --scenes=arena:res://scenes/arena_3d.tscn --max-draw-calls=100 --out=qa/perf_after_3d_pack.json

# 3. Capture visual verification shots safely off-screen to confirm intact rigging, UVs, and LOD silhouettes
godot --path . --position -16000,-16000 --no-focus --audio-driver Dummy \
  --script scripts/godot_headless_harness/offscreen_shots.gd -- \
  --scene=res://scenes/arena_3d.tscn --out=qa/shots/after_3d_pack
```

**PASS Criteria:**
- Total runtime `.glb` footprint reduced by `60–85%` relative to raw DCC exports (or documented native-importer equivalent).
- `draw_calls_max <= 100` on mobile-targeted 3D scenes via `MultiMeshInstance3D` batching and shared materials.
- 100% of packed `.glb` files import cleanly with `0` missing textures, inverted normals, or broken bone weights.
- Visual screenshots confirm zero UV stretching, broken skinning, or harsh LOD popping.

## Safety Guardrails

- **Never overwrite raw DCC exports in `art/originals/3d/`:** Keep uncompressed `.blend`/`.glb` masters read-only so you can re-pack cleanly without generational loss.
- **Test skinned animations after packing:** Always play `Idle`, `Walk`, and `Attack` clips on packed character `.glb`s; aggressive `weld` tolerances can merge adjacent eyelid/finger vertices if `--weld` is too loose (keep `<= 0.0001`).

## Lessons

| Date | Failure Mode Observed | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2025-11 | Shipping 12 distinct rigged character `.glb`s ballooned mobile bundle size by 140 MB. | Reuse 1 shared `~15k`-vert rig + UV/palette/texture swaps and socketed props. | Asset manifest & `.glb` size budget check in Chapter 06 gate. |
| 2025-12 | Placing 90 identical dungeon pillars as separate `MeshInstance3D` nodes caused 180+ draw calls and 38 FPS on mobile. | Batch repeated static props (`>= 5` instances) into `MultiMeshInstance3D`. | `perf_probe.gd --max-draw-calls=100` enforces draw-call ceiling. |
| 2026-01 | Running `--simplify` on a rigged character corrupted shoulder skin weights and tore elbows during attack clips. | Disable `--simplify` on skinned rigs; use `dedup`, `prune`, `resample`, and `webp`/`ktx2` texture compression instead. | Offscreen animation frame check via `offscreen_shots.gd`. |
| 2026-02 | Packing with `KHR_draco_mesh_compression` failed silently on a stock Godot build lacking a Draco extension. | Verify target engine extension support before bulk packing; fall back to `dedup + prune + weld + webp` + Godot VRAM import. | `godot --headless --import --quit` + `perf_probe.gd` load gate. |
