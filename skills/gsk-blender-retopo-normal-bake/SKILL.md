---
name: gsk-blender-retopo-normal-bake
chapter: "04_assets_and_audio"
description: >-
  Cleans, decimates, UV-unwraps, bakes high-to-low normal/AO maps, builds COL_
  collision hulls, and exports glTF 2.0 game assets from dense 300k-1.4M triangle AI
  meshes using Blender 5.1 MCP or headless bpy. Explicitly avoids brittle QRemeshify
  failures on marching-cubes inputs and enforces mobile/desktop triangle budgets. Use
  after raw 3D generation and before rigging or engine import; do not use for
  skeletal animation (see gsk-3d-rig-and-motion).
---

# Blender Retopology, Normal Baking & glTF Export (`gsk-blender-retopo-normal-bake`)

## Chapter & Gate Contract

- **Chapter:** `04_assets_and_audio` (3D Mesh Optimization & Baking)
- **Required Inputs:**
  - Raw high-poly mesh (`300k–1.4M` tris) at `<asset_dir>/raw/<asset_id>_raw.glb` (or `.obj`/`.fbx`) plus its `.license.json`.
  - Target triangle budget category (`hero_pillar_6k`, `small_prop_4k`, or `modular_kit`) and target texture size (`1024` or `2048`).
- **Required Outputs:**
  - Untouched raw backup `<asset_dir>/work/<asset_id>_raw_backup.blend`.
  - Game-ready optimized `.glb` at `<asset_dir>/export/<asset_id>.glb` meeting triangle budget, `(1, 1, 1)` applied scale, ground-snapped pivot (`Z = 0`), clean UVs, baked tangent-space Normal + AO maps, and `COL_` collision mesh(es).
  - Optimization metrics JSON `<asset_dir>/export/<asset_id>_retopo_report.json` (before/after tris, UV coverage, texture sizes, collision hull count).

## 3-Tier Execution Adapter

Resolve Blender and glTF optimization tools before starting:

```bash
python adapters/detect_env.py --capability blender --json
python adapters/detect_env.py --capability gltf_opt --json
```

| Tier | Provider / Tooling | Capabilities | When to Select |
|---|---|---|---|
| **Tier A (Studio Local)** | Blender 5.1 (configured via `adapters/work_suite.local.json`) + Blender MCP (`execute_blender_code`, `look`) + `pymeshlab` | Interactive visual inspection, automated Cycles GPU normal/AO baking, scripted collision hulls | Default for all production 3D assets requiring high-poly detail preservation. |
| **Tier B (Standard Open CLI)** | `blender --background --python ...` on PATH + `npx --yes @gltf-transform/cli` | Headless scripted Planar+Collapse decimation, Smart UV unwrap, Cycles CPU/GPU bake, glTF texture/mesh compression | CI pipelines, remote runners, or contributors without local MCP setup. |
| **Tier C (Minimal Fallback)** | Headless `bpy` Collapse Decimate + vertex color / flat emission materials (or CC0 pre-optimized assets) | Zero extra plugins; guarantees strict triangle budgets without external bakers | Rapid greybox milestones or machines without Cycles GPU acceleration. |

## Step-by-Step Procedure

1. **Backup Raw Geometry First (Non-Negotiable):**
   - Import `<asset_id>_raw.glb` into a fresh Blender scene and immediately save `<asset_dir>/work/<asset_id>_raw_backup.blend` before running any modifier or cleanup script.
   - Duplicate the high-poly object as `<asset_id>_HIGH` (kept hidden from final export) and work destructively only on `<asset_id>_LOW`.

2. **Inspect Raw Mesh Topology & Strip Debris:**
   - Log exact triangle count, dimensions (meters), loose island count, and non-manifold edge count.
   - Delete disconnected floating micro-fragments (`< 1%` bounding volume) and run `Mesh -> Clean Up -> Merge by Distance` (`0.0001m`) plus `Delete Loose`.

3. **Decimate to Budget — Avoid the `QRemeshify` Pitfall:**
   - **CRITICAL WARNING (`QRemeshify` Pitfall):** Do **NOT** run `QRemeshify` on raw `300k–1.4M` AI marching-cubes meshes. In production testing, `QRemeshify` frequently aborts with `remeshAndField failed` on degenerate micro-triangles or hangs past `> 600s` timeouts without producing output.
   - Use the **production-proven decimation pipeline** instead:
     - **Option 1 (`pymeshlab`):** Run `meshing_decimation_quadric_edge_collapse` (with `preservenormal=True`, `preservetopology=True`, `planarquadric=True`) directly to target face count.
     - **Option 2 (Native Blender `bpy`):** Stack `Decimate (Planar, angle_limit=3°)` to flatten coplanar marching-cubes facets, followed by `Decimate (Collapse)` tuned iteratively to hit exact budgets:
       - **Hero pillars / characters:** `<= 6,000 tris`
       - **Small props / pickups:** `<= 4,000 tris`
       - **Full mobile scene total budget:** `<= 300,000 tris` across all active geometry
   - Apply smooth shading (`shade_auto_smooth` / weighted normals) and recalculate outside normals (`normals_make_consistent(inside=False)`).

4. **UV Unwrap & High-to-Low Normal/AO Baking:**
   - Unwrap `<asset_id>_LOW` cleanly (`Smart UV Project`, `angle_limit=66°`, `island_margin=0.02` at `2048x2048` or `0.03` at `1024x1024` to prevent mipmap seam bleeding; verify zero overlapping islands).
   - Switch render engine to `CYCLES`, select `<asset_id>_HIGH` then active `<asset_id>_LOW`, enable `Selected to Active`, and tune `cage_extrusion` (`~0.02 * bbox_diagonal`) and `max_ray_distance` (`~0.04 * bbox_diagonal`).
   - Bake **Tangent-Space Normal Map** (`bake_type='NORMAL'`, `Color Space = Non-Color`, 16-bit PNG intermediate, `margin=16px`) and **Ambient Occlusion Map** (`bake_type='AO'`, 64–128 samples).
   - If the raw AI mesh carried diffuse textures, also bake `DIFFUSE` (`use_pass_direct=False`, `use_pass_indirect=False`, `use_pass_color=True`) onto the new clean UV layout so original color fidelity transfers losslessly to the low-poly mesh.
   - Pack metallic-roughness-AO textures into glTF-standard `ORM` channels (`R = AO`, `G = Roughness`, `B = Metallic`) where supported.

5. **Normalize Transforms, Pivot & Modular Grid Alignment:**
   - Move `<asset_id>_LOW` so its X/Y bounding-box center sits at `(0, 0)` and its minimum Z vertex sits exactly on the ground plane (`Z = 0.0`).
   - Set real-world metric scale (e.g., human character `~1.75m` tall, standard tile `2.0m x 2.0m`) and run `bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)` so final `scale == (1.0, 1.0, 1.0)` and `rotation == (0.0, 0.0, 0.0)`.
   - For architectural sets, slice and snap into **modular multi-use kit pieces** (wall straight, corner, pillar, arch, floor tile) aligned to `0.5m` or `1.0m` grid increments sharing a single trim material to maximize instancing/batching.

6. **Generate `COL_` Collision Hulls:**
   - Create dedicated simplified collision meshes named `COL_<asset_id>` (or Godot `-colonly` suffix when targeting direct Godot scene import):
     - Use primitive boxes/cylinders for walls, crates, and pillars (`<= 24 tris`).
     - Use convex hull decimation (`<= 64 tris`) for irregular rocks/statues.
   - Never ship the visual render mesh as a trimesh collider for dynamic objects.

7. **Export glTF 2.0 (`.glb`) & Shader Compatibility Audit:**
   - **glTF Shader Rule:** Procedural Blender shader graphs (such as procedural Noise/Musgrave/Principled Volume fire, smoke, water ripples, or complex Math chains) **do NOT export to glTF 2.0** and silently turn black or pink in engines. Replace procedural fire/energy shaders with flat `Principled BSDF` + `Emission` color/texture channels, and implement animated fire/glow via engine-native VFX particles or shaders.
   - Export only `<asset_id>_LOW` + `COL_*` children (`export_format='GLB'`, `export_yup=True`, `export_apply=True`, `export_tangents=True`, `export_texcoords=True`, `export_normals=True`).
   - Optionally run `gltf-transform optimize` (or `resize`/`webp`/`ktx2` in Chapter 06) while verifying visual parity.

### Reference Headless `bpy` Cleanup, Pivot & Bake Driver

Run via `blender --background --python retopo_bake.py -- <raw.glb> <out.glb> <target_tris>`:

```python
import bpy, math
from mathutils import Vector

def normalize_and_ground(obj, target_height_m: float | None = None):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bbox = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    min_x, max_x = min(v.x for v in bbox), max(v.x for v in bbox)
    min_y, max_y = min(v.y for v in bbox), max(v.y for v in bbox)
    min_z, max_z = min(v.z for v in bbox), max(v.z for v in bbox)
    if target_height_m and (max_z - min_z) > 1e-4:
        s = target_height_m / (max_z - min_z)
        obj.scale = (s, s, s)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        bbox = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
        min_x, max_x = min(v.x for v in bbox), max(v.x for v in bbox)
        min_y, max_y = min(v.y for v in bbox), max(v.y for v in bbox)
        min_z = min(v.z for v in bbox)
    # Shift mesh vertices so origin sits centered in X/Y at ground Z=0
    shift = Vector((-(min_x + max_x) * 0.5, -(min_y + max_y) * 0.5, -min_z))
    for v in obj.data.vertices:
        v.co += shift
    obj.data.update()
    obj.location = (0.0, 0.0, 0.0)

def decimate_safe_no_qremeshify(obj, target_tris: int):
    # Planar pass removes coplanar marching-cubes micro-facets cleanly
    p = obj.modifiers.new("PlanarClean", "DECIMATE")
    p.decimate_type = "DISSOLVE"
    p.angle_limit = math.radians(3.0)
    bpy.ops.object.modifier_apply(modifier=p.name)
    # Collapse pass brings polycount strictly within game budget
    cur_tris = sum(max(1, len(poly.vertices) - 2) for poly in obj.data.polygons)
    if cur_tris > target_tris:
        c = obj.modifiers.new("BudgetCollapse", "DECIMATE")
        c.decimate_type = "COLLAPSE"
        c.ratio = max(0.002, min(1.0, target_tris / float(cur_tris)))
        c.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=c.name)
```

### Triangle & Texture Budget Quick Reference

| Asset Class | Max Triangles | Texture Budget | Collision Type |
|---|---|---|---|
| Hero Character / Pillar | `<= 6,000` | `2048` (Albedo + Normal + ORM) | Capsule / `COL_` convex (`<= 64` tris) |
| Small Prop / Pickup | `<= 4,000` | `1024` (or shared trim atlas) | `COL_` box/cylinder (`<= 24` tris) |
| Modular Wall / Floor Tile | `<= 2,500` | Shared `2048` trim sheet | `COL_` primitive box (`12` tris) |
| Full Mobile Scene (Active) | `<= 300,000` | Combined VRAM `<= 256 MB` | Instanced static colliders |

## Verification Gate

Run a headless Blender inspection pass on `<asset_dir>/export/<asset_id>.glb` and confirm every criterion passes:

| Check | Pass Condition | Failure Remediation |
|---|---|---|
| Raw backup preserved | `<asset_id>_raw_backup.blend` exists and is untouched | Abort until raw backup is saved |
| Triangle budget | Pillar/char `<= 6,000 tris`; small prop `<= 4,000 tris`; full mobile scene `<= 300,000 tris` | Tighten `pymeshlab` / Collapse ratio; split hero props |
| Applied transforms | `scale == (1.0, 1.0, 1.0)` and `rotation == (0.0, 0.0, 0.0)` within `1e-4` | Run `transform_apply(rotation=True, scale=True)` |
| Ground pivot | `abs(min_z) <= 0.005m` and X/Y centered (except intentional wall pivots) | Translate mesh data vertices and re-export |
| UV & Baked maps | Single clean UV map (`0` missing UVs); Normal map uses `Non-Color`; zero black bake rays | Increase `cage_extrusion` or use explicit bake cage |
| Collision hull | At least one `COL_*` (or `-colonly`) node with `<= 64 tris` present | Generate convex hull or box collider |
| glTF Material audit | Only `Principled BSDF` PBR inputs + `Emission`; zero procedural volumetric/fire nodes | Bake textures or swap to engine VFX |

## Safety & Compliance Boundaries

- **Never run `QRemeshify` blindly in unattended scripts:** It stalls pipelines on dense AI marching-cubes outputs; default to `pymeshlab` or Blender `Planar + Collapse` decimation.
- **Never delete or overwrite `_raw.glb` / `_raw_backup.blend`:** Always keep source geometry intact for re-baking at higher resolutions later.
- **Never bake with `sRGB` on Normal maps:** Tangent-space normal maps MUST be authored and exported in linear `Non-Color` space or lighting seams will invert across UV islands.

## Lessons

| Date | Failure Mode Encountered | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2025-11 | `QRemeshify` crashed with `remeshAndField failed` or timed out (`> 600s`) on `800k+` AI meshes | Ban `QRemeshify` on raw marching-cubes inputs; use `pymeshlab` quadric collapse or Blender `Planar + Collapse` | Pipeline script defaults in Step 3 |
| 2025-12 | Procedural Blender torch-fire shaders exported as opaque black blobs in glTF 2.0 | Replace procedural fire/energy shaders with flat `Emission` textures and engine-native particle VFX | Pre-export material node audit in Step 7 |
| 2026-01 | Unapplied negative or non-uniform object scale (`0.01, 0.01, 0.01`) broke physics colliders and normal shading | Enforce `scale == (1, 1, 1)` and ground pivot `Z = 0` before export | Verification Gate transform assertion |
| 2026-02 | Mobile scene exceeded `450k` tris because 12 unique pillars were exported instead of 1 modular kit | Cap pillars/characters `<= 6k`, small props `<= 4k`, scene `<= 300k`, and reuse modular kit pieces | Per-asset & scene budget gate |
