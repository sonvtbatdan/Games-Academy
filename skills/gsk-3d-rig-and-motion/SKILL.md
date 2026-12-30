---
name: gsk-3d-rig-and-motion
chapter: "04_assets_and_audio"
description: >-
  Rigs 3D character, creature, and hard-surface mech meshes and generates or retargets
  skeletal animations (.glb/.fbx) across four archetypes: humanoid, quadruped,
  winged_monster, and rigid robot. Combines AI auto-rigging, BVH text-to-motion and
  keemap retargeting, wiggle_2 secondary physics, Blender MCP joint fine-tuning, and
  mandatory 4-angle X-ray rig and multi-frame animation strip visual verification. Use
  after mesh optimization; do not use for raw 3D generation or texture baking.
---

# 3D Auto-Rigging, Retargeting & Skeletal Animation (`gsk-3d-rig-and-motion`)

## Chapter & Gate Contract

- **Chapter:** `04_assets_and_audio` (3D Rigging & Motion)
- **Required Inputs:**
  - Optimized, manifold, scale-normalized `(1, 1, 1)` mesh `<asset_dir>/export/<asset_id>.glb` facing `+Y` or `-Y` consistently with feet/base at `Z = 0`.
  - Archetype declaration: `humanoid`, `quadruped`, `winged_monster`, or `robot`.
  - Required animation clip list (e.g., `idle`, `walk`, `run`, `attack_01`, `hit`, `death`) with loop flags and target FPS (`30` or `60`).
- **Required Outputs:**
  - Rigged & animated `.glb` (all clips pushed to NLA tracks) at `<asset_dir>/rigged/<asset_id>_animated.glb`.
  - **Mandatory Visual QC Artifacts:**
    - 4-angle X-ray bone overlay `<asset_dir>/rigged/<asset_id>_rig_preview.png` (Front, Back, Left, Right).
    - Multi-frame pose strip `<asset_dir>/rigged/<asset_id>_anim_preview.png` (contact sheet across key poses per clip).
  - Rig QA summary `<asset_dir>/rigged/<asset_id>_rig_qa.json` (bone count, unskinned vertex count, max weights per vertex `<= 4`, clip frame ranges).

## 3-Tier Execution Adapter

Resolve available rigging tools before selecting the execution path:

```bash
python adapters/detect_env.py --capability rig_3d --json
python adapters/detect_env.py --capability blender --json
```

| Tier | Provider / Stack | Archetype Support | When to Select |
|---|---|---|---|
| **Tier A (Studio Local)** | Local `AnyRig` (`UniRig` + `MoMask` / `AnyTop` + `keemap` + `wiggle_2`) + Blender 5.1 MCP | All 4 archetypes (`humanoid`, `quadruped`, `winged_monster`, `robot`), text-to-motion BVH, automated preview rendering | Default for rapid full-skeleton generation and custom motion clips. |
| **Tier B (Open Blender + BVH)** | Blender `Rigify` / metarigs + `keemap` BVH retargeting + `wiggle_2` + CC0/Mixamo-compatible BVH library | All 4 archetypes via metarig templates and scripted bone mapping | Machines without local `AnyRig` weights or when matching existing mocap libraries. |
| **Tier C (Procedural Fallback)** | Engine-side hierarchical transform animation (bobbing, recoil, wheel spin, segmented pivot rotation) | `robot`, props, simple creatures | Zero-DCC environments or ultra-low-spec mobile crowds. |

> **GPU Guard:** Wrap any local neural auto-rigging (`UniRig`) or text-to-motion (`MoMask` / `AnyTop`) inference in `python adapters/vram_guard.py --unload-ollama --run ...` to prevent CUDA OOM against local LLM services (`anyrig.py` also automatically unloads Ollama before heavy GPU inference).

### Tier A `AnyRig` CLI Reference (`detect_env.py --capability rig_3d`)

Resolve `<ANYRIG_PY>` (`config.python`) and `<ANYRIG_CLI>` (`config.entry`) from `python adapters/detect_env.py --capability rig_3d --json`:

```bash
# 1. Health check (GPU VRAM, Blender 5.1, UniRig / MoMask / AnyTop weights)
"<ANYRIG_PY>" "<ANYRIG_CLI>" doctor

# 2. Full Pipeline by Archetype (auto-exports *_rig_preview.png & *_anim_preview.png)
# Winged / deformed monster (hooved legs, wings, tail):
"<ANYRIG_PY>" "<ANYRIG_CLI>" pipeline --input "<mesh.glb>" --output "<out_anim.glb>" --archetype winged_monster --clips idle,walk,run,fly --wiggle

# Quadruped (4-legged / hooved):
"<ANYRIG_PY>" "<ANYRIG_CLI>" pipeline --input "<mesh.glb>" --output "<out_anim.glb>" --archetype quadruped --clips idle,walk,gallop --wiggle

# Robot / Mech (100% rigid bone parenting, zero mesh stretching; add --split-loose if merged mesh):
"<ANYRIG_PY>" "<ANYRIG_CLI>" pipeline --input "<mesh.glb>" --output "<out_anim.glb>" --archetype robot --split-loose --clips idle,walk,turret_scan,recoil

# Humanoid (UniRig + MoMask text-to-motion from English prompt):
"<ANYRIG_PY>" "<ANYRIG_CLI>" pipeline --input "<mesh.glb>" --output "<out_anim.glb>" --archetype humanoid --prompt "a person walks forward and swings a sword"

# 3. Retarget an existing BVH mocap clip onto any rigged skeleton:
"<ANYRIG_PY>" "<ANYRIG_CLI>" animate --input "<rigged.glb>" --bvh "<clip.bvh>" --output "<out_anim.glb>" --clip-name "Walk"
```

## Step-by-Step Procedure

1. **Select Archetype & Preprocess Mesh:**
   - Verify clean mesh scale `(1, 1, 1)`, centered X/Y, ground pivot `Z = 0`, and zero loose debris.
   - Branch strictly by archetype before placing bones:
     - **`humanoid`**: Confirm symmetric A-pose or T-pose with clear arm-to-torso clearance (`>= 15°` armpit gap) so automatic skinning does not fuse inner arms to ribs.
     - **`quadruped`**: Align spine along the forward axis with all four paws resting on `Z = 0`; ensure distinct neck, spine, pelvis, tail, and hock joints.
     - **`winged_monster`**: Separate wing membranes/feathers, hooved legs, horns, and tail segments cleanly; keep wings spread semi-open (`~45°`) in rest pose so shoulder and membrane weights do not bleed into the torso.
     - **`robot`**: **MANDATORY `--split-loose` preprocessing** to split disconnected mechanical armor plates, joints, pistons, and limbs into independent rigid sub-objects before binding.

2. **Generate Skeleton & Skinning Weights:**
   - **Organic Archetypes (`humanoid`, `quadruped`, `winged_monster`):**
     - Run Tier A neural auto-rig (`vram_guard.py --unload-ollama --run <anyrig_cmd> --archetype <type>`) or Tier B Blender `Rigify` metarig fit + `Automatic Weights` (`ARMATURE_AUTO`).
     - Normalize vertex groups and clamp bone influences to **max 4 weights per vertex** (`bpy.ops.object.vertex_group_limit_total(limit=4)`) for WebGL/mobile GPU skinning compatibility.
   - **Hard-Surface Archetype (`robot`):**
     - **ZERO smooth skinning deformation:** Bind every rigid component with **`100%` rigid bone parenting** (`parent_type='BONE'` or single-bone vertex group weight `= 1.0`, `0` blended neighbors) so armor plates, gun barrels, and mech legs rotate strictly around mechanical pivot pins with zero mesh stretching or rubbery bending.

3. **Author, Generate & Retarget Motion Clips:**
   - **`humanoid`**: Generate text-to-motion BVH clips (e.g., `MoMask` / `AnyTop`) or load clean CC0 BVH animations; retarget onto the target armature using **`keemap`** bone-mapping JSON profiles (matching Hips, Spine, Chest, Neck, Head, UpperArm, Forearm, Hand, Thigh, Shin, Foot). Normalize root hip height and lock foot ground contact.
   - **`quadruped`**: Author or retarget 4-legged `idle`, `walk`, and `gallop` cycles with synchronized diagonal/rotary footfall phasing; attach **`wiggle_2`** secondary spring dynamics to tail and ear bone chains and bake to keyframes before export.
   - **`winged_monster`**: Animate primary locomotion (wing flap cycle, hooved stride, hover/dive) and attach **`wiggle_2`** spring physics to wingtips, tails, tongues, or chains; bake all `wiggle_2` constraints into standard Euler/Quaternion keyframes (engines do not evaluate Blender addons at runtime).
   - **`robot`**: Keyframe crisp mechanical ease curves (stepped/snappy acceleration, slight hydraulic overshoot, zero torso squash-and-stretch).

4. **Interactive Blender MCP Joint Fine-Tuning:**
   - Use Blender MCP (`execute_blender_code` + `look`) or headless diagnostic renders to inspect shoulder collapses, knee/elbow pole targets, and hip twist artifacts.
   - Adjust bone head/tail coordinates in Edit Mode, fix bone roll (`Recalculate Roll -> Global +Y / Active Bone`), repaint rogue weights (e.g., chin weighted to chest), and re-test extreme poses (`arm raise 120°`, `deep squat`, `wing full up/down`).

5. **Generate Mandatory Visual Inspection Renders:**
   - **4-Angle X-Ray Rig Preview (`*_rig_preview.png`):** Enable `armature.show_in_front = True` (`X-Ray` bone overlay) with `display_type = 'OCTAHEDRAL'` or `'STICK'`, render orthographic Front, Back, Left, and Right views, and stitch into a 2x2 or 1x4 comparison sheet.
   - **Multi-Frame Animation Pose Strip (`*_anim_preview.png`):** Sample frames at `0%`, `25%`, `50%`, `75%`, and `100%` of each exported clip from an angled 3/4 camera and stitch into a horizontal pose strip.
   - **Physically inspect BOTH PNGs** before marking the rig complete—never rely solely on zero-error script exit codes.

6. **Bake NLA Actions & Export glTF 2.0 (Blender 5.x Safe):**
   - Bake all constraints (`IK`, `Copy Rotation`, `wiggle_2`) with `visual_keying=True, clear_constraints=True, bake_types={'POSE'}`.
   - **Blender 5.x Slotted-Action Rule:** When scripting animations procedurally in Blender 5.0+, create one `Action` per clip (`arm.animation_data.action = bpy.data.actions.new(name=clip)`), insert bone keyframes via `pose_bone.keyframe_insert(...)`, immediately push the action to a named NLA track (`track = arm.animation_data.nla_tracks.new(); track.name = clip; track.strips.new(clip, 1, action)`), and clear `arm.animation_data.action = None` before starting the next clip. Avoid Blender 4.1-removed `mesh.use_auto_smooth` and verify `Principled BSDF` socket names safely.
   - Export `.glb` (`export_animations=True`, `export_nla_strips=True`, `export_skins=True`, `export_yup=True`), then verify the exported `.glb` binary JSON chunk contains `skins >= 1` and all expected animation clip names (`python scripts/ui_and_actor_asset_audit.py --root . --json`).

7. **Hybrid 2D/3D Mobile Hero Integration Pattern (`GL Compatibility` Safe):**
   - Even in 2D/2.5D top-down mobile puzzle or tactics games, you can render a real-time rigged 3D hero (`Skeleton3D` + `AnimationPlayer` `.glb`) at `100+ FPS` using a single transparent `SubViewport` (`size = Vector2i(256, 256)`, `transparent_bg = true`, `own_world_3d = true`, `UPDATE_ALWAYS`):
     - Set `Environment.background_mode = Environment.BG_CLEAR_COLOR` (never `BG_SKY`, which draws an opaque sky box over `transparent_bg`!) with warm ambient light (`AMBIENT_SOURCE_COLOR`) + key/rim `DirectionalLight3D`.
     - Rotate the 3D hero smoothly in Y-yaw to match movement direction (`0°`, `+90°`, `180°`, `-90°`) and cross-fade `AnimationPlayer` clips (`idle`, `run_dash`, `special`, `jump`, `hit`, `victory`).
     - Optionally also render a 32-frame 2D sprite-sheet atlas (`assets/atlases/<hero>_atlas.png` + `.json`) from the same rigged Blender scene for animated 2D HUD/title mascots!

### Archetype Configuration Matrix

| Archetype | Preprocessing | Skinning Rule | Primary Motion Source | Secondary Physics |
|---|---|---|---|---|
| `humanoid` | Clean A/T-pose, `>= 15°` arm clearance | Smooth weights, `limit_total(4)` | Text-to-motion BVH + `keemap` | Optional cloak/hair `wiggle_2` (baked) |
| `quadruped` | 4 paws on `Z = 0`, forward spine align | Smooth weights, `limit_total(4)` | 4-leg `idle`/`walk`/`gallop` cycles | Tail & ear chains via `wiggle_2` (baked) |
| `winged_monster` | Wings spread `~45°`, hooved stance | Smooth weights, clean wing-torso split | Flap/hover/stride cycles | Wingtips, tail, horns via `wiggle_2` (baked) |
| `robot` | **Mandatory `--split-loose`** parts | **`100%` rigid single-bone parenting (`1.0`)** | Crisp mechanical stepped curves | None (rigid pistons/turrets only) |

### Reference Visual QC Render & Rigidity Audit (`bpy`)

Run this snippet before marking any rig complete to generate the 4-angle X-ray overlay and verify weight constraints:

```python
import bpy, json

def audit_rig_weights(mesh_obj, archetype: str) -> dict:
    unskinned = 0
    over_four = 0
    non_rigid = 0
    for v in mesh_obj.data.vertices:
        nonzero = [g.weight for g in v.groups if g.weight > 1e-4]
        if not nonzero:
            unskinned += 1
        if len(nonzero) > 4:
            over_four += 1
        if archetype == "robot" and not (len(nonzero) == 1 and abs(nonzero[0] - 1.0) < 1e-3):
            non_rigid += 1
    return {
        "archetype": archetype,
        "vertices": len(mesh_obj.data.vertices),
        "unskinned": unskinned,
        "over_4_weights": over_four,
        "non_rigid_robot_verts": non_rigid,
        "pass": (unskinned == 0 and over_four == 0 and non_rigid == 0),
    }

def enable_xray_overlay(armature_obj):
    armature_obj.show_in_front = True
    armature_obj.data.display_type = "OCTAHEDRAL"
    # Render Front (0°), Right (90°), Back (180°), Left (270°) into *_rig_preview.png
    # Then sample 0%, 25%, 50%, 75%, 100% keyframes per clip into *_anim_preview.png
```

### Mandatory `keemap` BVH Retargeting Checklist

- Confirm source BVH and target armature share the same forward axis before binding `keemap` bone pairs.
- Map `Hips` with both rotation and location (scaled by target-to-source hip height ratio); map all child limb bones (`Spine`, `Chest`, `UpperArm`, `Forearm`, `Thigh`, `Shin`) with rotation only to prevent limb stretching.
- Inspect the rendered `*_anim_preview.png` contact sheet at `25%` and `75%` stride frames to catch inverted elbows, crossed ankles, or floating root offsets immediately.

## Verification Gate

Rigging & animation passes ONLY when both quantitative metrics AND visual inspection pass:

| Check | Pass Condition | Failure Remediation |
|---|---|---|
| Skeleton integrity | Zero unskinned vertices; max `<= 4` bone weights/vertex; bone count within target (`<= 65` mobile, `<= 120` PC) | Run `vertex_group_limit_total(4)` and merge leaf nubs |
| Robot rigidity (if `robot`) | `100%` of vertices have exactly 1 bone weight `== 1.0` (`--split-loose` applied); zero stretched edges | Re-run `--split-loose` and hard-parent parts to bones |
| Baked constraints | `0` unbaked `wiggle_2` or Blender-only constraints remaining on exported armature | Re-run `nla.bake(visual_keying=True, clear_constraints=True)` |
| 4-angle X-ray preview | `*_rig_preview.png` exists, visually inspected: joints centered inside limb volumes, symmetric L/R | Fine-tune joint positions via Blender MCP & re-render |
| Multi-frame pose strip | `*_anim_preview.png` exists, visually inspected: no inverted knees, no floor clipping, no mesh tearing | Fix `keemap` bone-roll axis or weight paint & re-bake |
| Engine import sanity | `.glb` imports into Godot/Three.js with all expected animation names playable | Verify NLA strip naming and mute states before export |

## Safety & Compliance Boundaries

- **Never skip visual inspection of `*_rig_preview.png` and `*_anim_preview.png`:** Automatic weight heat-solvers routinely bind jaw vertices to shoulders or invert knees silently while returning exit code `0`.
- **Never apply organic smooth weights to `robot` meshes:** Rubber-bending metal plates ruin silhouette readability; enforce `--split-loose` and 100% rigid single-bone binding.
- **Never export unbaked `wiggle_2` or `keemap` constraints:** Runtime engines ignore Blender addon constraints; always bake to keyframes before glTF export.

## Lessons

| Date | Failure Mode Encountered | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2025-11 | Hard-surface mech knees bent like rubber tubes after automatic heat skinning | Always run `--split-loose` and enforce `100%` rigid single-bone parenting for `robot` archetype | Vertex-weight unity assertion in Verification Gate |
| 2025-12 | `keemap` BVH retargeting twisted forearms 180° due to mismatched rest-pose bone roll | Standardize rest-pose bone roll and inspect 5-frame pose strips before final export | Mandatory `*_anim_preview.png` visual gate |
| 2026-01 | `wiggle_2` tail and wing physics vanished inside Godot after `.glb` export | Bake all `wiggle_2` springs with `visual_keying=True, clear_constraints=True` into NLA strips | Pre-export constraint count `== 0` check |
| 2026-02 | Mobile WebGL shader crashed on characters exceeding 4 bone weights per vertex | Always run `vertex_group_limit_total(limit=4)` and normalize weights prior to glTF export | Automated weight-count audit in QA JSON |
