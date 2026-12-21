---
name: gsk-sprite-stacking-3d
chapter: "04_assets_and_audio"
description: >-
  Builds fake-3D 360-degree rotatable voxel slice strips from 1x4 single-asset or 4x4
  batch orthographic model sheets (TOP, SIDE, FRONT, BACK). Integrates
  scripts/views_align_4x4.py for valley slicing, orthographic dimension parity, and
  >= 4 texel thin-blade thickening; visual-hull slicing (--round, --bevel, --normals,
  --emissive); hinged multi-part articulated depth-buffered sub-stacks; symmetric
  rotation pivot (w - 1) * 0.5 preventing 0.5px wobble; 35-degree 2D icon auto-baking;
  and 0% idle GPU SubViewport turntables with a single outer silhouette outline shader.
  Use for sprite-stacked 2.5D/3D props, weapons, and units; do not use for rigged glTF.
---

# Sprite-Stacking Fake-3D Pipeline (Orthographic Sheets to Voxel Slices)

Turn flat 2D orthographic concept art into crisp, rotatable 360° fake-3D voxel stacks
that obey pixel-art readability while keeping runtime cost near zero. Pack 4 props per
`4x4` orthographic sheet, align views mathematically with `scripts/views_align_4x4.py`,
slice visual hulls with optional bevels/normals/emissive maps, articulate hinged limbs
without clipping, auto-bake matching 35° 2D inventory icons, and render stationary
turntables at `0%` idle GPU load.

## Chapter & Gate Contract

- **Chapter:** `04_assets_and_audio` (2.5D / Fake-3D Sprite-Stacking Stage).
- **Required Inputs:**
  - Clean cutout orthographic sheets (`1x4` single prop OR `4x4` batch of 4 props) with columns strictly ordered `[TOP, SIDE, FRONT, BACK]`.
  - Target voxel grid size (`target_size`, typically `32`, `48`, or `64`) and slice count from `data/asset_manifest.json`.
- **Required Outputs:**
  - Aligned `1x4` strips + `alignment_report.json` under `work/aligned_views/`.
  - Horizontal voxel slice strips (`assets/stacks/<id>_stack.png`, optional `*_n.png` normals and `*_e.png` emissive strips) where `sheet.width == cell_w * slice_count`.
  - Auto-baked 2D inventory icons rendered from the 3D stack at `35°` (`assets/icons/<id>_icon.png`).
  - 8-angle inspection contact sheet (`work/qa/<id>_check.png`) verifying zero hollow chips or pivot wobble.
- **Exit Gate:** `python scripts/views_align_4x4.py --self-test` exits `0`; alignment report proves `Height(SIDE) == Height(FRONT) == Height(BACK)` and `Width(TOP) == Width(FRONT)`; `sheet.width % slice_count == 0`; and `*_check.png` passes visual inspection at all 8 yaw angles (`0°, 45°, ..., 315°`).

## 3-Tier Execution Adapter

Probe local sprite-stacking capability before slicing:

```bash
python adapters/detect_env.py --capability sprite_stacking --json
python scripts/views_align_4x4.py --self-test
```

- **Tier A (`tier == "A"`, Local Studio Sprite-Stacking Kit + `scripts/views_align_4x4.py`):**
  - Read `dir` from `detect_env.py` output.
  - Step 1: Align and thicken views via `python scripts/views_align_4x4.py --input work/cutout/weapons_4x4.png --output-dir work/aligned_views/weapons --target-size 64 --min-thickness 4 --json`.
  - Step 2: Run the local kit's visual-hull slicer (`--round`, `--bevel`, `--normals`, `--emissive`) and multi-part `articulate` compositor on each aligned `item_XX_1x4.png`.
- **Tier B (`tier == "B"`, Blender Orthographic Voxel Slicer / MagicaVoxel CLI + `scripts/views_align_4x4.py`):**
  - Align `1x4` / `4x4` sheets with `scripts/views_align_4x4.py`, reconstruct voxel volume in Blender/MagicaVoxel, and export horizontal Z-slice strips plus 35° orthographic icon renders.
- **Tier C (`tier == "C"`, Built-in `scripts/views_align_4x4.py` + Pure-Python Visual-Hull Intersector):**
  - Runs 100% offline with zero external binaries: `views_align_4x4.py` handles valley slicing, parity equalization, and blade thickening, feeding directly into a pure-Python 3-axis visual-hull voxelizer (`voxel(x, y, z) = top[x, y] & front[x, z] & side[y, z]`) that writes standard horizontal slice strips.

## Step-by-Step Procedure

### 1. Generate & Align `1x4` or Batch `4x4` Orthographic Sheets

- Generate 4 related props on a single `4x4` sheet (4 rows × 4 columns: `TOP, SIDE, FRONT, BACK` per row) via `gsk-batch-image-sheets`, then clean via `gsk-cutout-defringe-watermark`.
- Always run `scripts/views_align_4x4.py` **before** voxel slicing:
  ```bash
  python scripts/views_align_4x4.py \
    --input work/cutout/props_4x4.png \
    --output-dir work/aligned_views/props \
    --layout auto \
    --target-size 64 \
    --min-thickness 4 \
    --json
  ```
- What `views_align_4x4.py` guarantees automatically:
  1. **Valley Slicing:** Finds zero/minimum alpha density troughs between rows and view columns instead of blind quartering that chops protruding hilts or wings.
  2. **Orthographic Dimension Parity:** Equalizes `Height(SIDE) == Height(FRONT) == Height(BACK)` and `Width(TOP) == Width(FRONT)` so visual-hull intersection never slices off heads, handles, or bases.
  3. **Thin-Blade Thickening (`--min-thickness 4`):** Preserves 1px–2px sword blades, spear shafts, and cape rims during downsampling and dilates narrow foreground runs to `>= 4` texels so thin geometry never dissolves into empty air during 3-view intersection.

### 2. Visual-Hull Slicing & Surface Flags

Intersect the aligned `TOP`, `SIDE`, `FRONT`, and `BACK` views into `Z` horizontal slices (bottom-to-top) and select sculpting flags per material class:

| Slicer Flag | Visual Effect | Best Asset Class |
|---|---|---|
| `--round` | Smooths sharp 90° box corners into cylindrical cross-sections | Potions, barrels, pillars, tree trunks, organic limbs |
| `--bevel` | Chamfers outer silhouette voxels by 1 step for crisp specular catches | Chests, stone altars, plate armor, sci-fi crates |
| `--normals` | Emits companion `*_n.png` slice strip encoding per-voxel surface normals | Lit 2.5D worlds using dynamic 2D point lights |
| `--emissive` | Emits companion `*_e.png` slice strip preserving glowing runes/cores | Magic staves, enchanted blades, demonic eyes, lanterns |

### 3. Hinged Multi-Part Articulation (`articulate`)

For characters or mechanisms with moving limbs (swinging sword arm, flapping wings, rotating turret):
1. Slice the torso, head, weapon arm, and cape as separate aligned sub-stacks with shared world voxel scale.
2. Composite articulated frames through a **depth-buffered multi-part slicer** (`articulate`) that transforms each child stack around its joint pivot, sorts overlapping voxels by rotated camera-space depth (`z_cam`) per layer, and writes unified animation strips without sorting pops or Z-fighting.

### 4. Symmetric Rotation Pivot & 35° Inventory Icon Auto-Baking

- **Eliminate 0.5px Rotation Wobble:** On any even-width voxel grid (e.g., `64x64`), pixel centers sit at `0, 1, ..., w - 1`, so the true geometric center is:
  $$\text{pivot} = (w - 1) \times 0.5$$
  Using `w * 0.5` (`32.0` instead of `31.5`) introduces a visible `0.5px` horizontal/vertical jitter every 90° turn. Lock both slicer alignment (`views_align_4x4.py` reports exact `rotation_pivot`) and runtime renderer rotation to `(w - 1) * 0.5`.
- **Auto-Bake 2D Inventory Icons at `35°`:** Instead of commissioning separate 2D inventory art that drifts off-model from the 3D prop, render every finished stack orthographically at `yaw = 35°`, `pitch = 35°` directly to `assets/icons/<id>_icon.png` (and pass through `pixel_forge.py` for matching 1px outline). Inventory icons stay 100% faithful to in-world equipment automatically.

### 5. `0%` Idle GPU `SubViewport` Turntable & Single Outer Outline

- Render the stack inside a dedicated `SubViewport` (nearest filtering, transparent background) whose `render_target_update_mode` defaults to `SubViewport.UPDATE_DISABLED`.
- Trigger `subviewport.render_target_update_mode = SubViewport.UPDATE_ONCE` **only** when `yaw`, `pitch`, animation frame, or equipment changes — yielding `0%` idle GPU cost for stationary props, trophies, and idle inspection turntables:
  ```gdscript
  func set_turntable_yaw(new_yaw_rad: float) -> void:
      if is_equal_approx(new_yaw_rad, _yaw_rad):
          return
      _yaw_rad = new_yaw_rad
      # Symmetric pixel-center pivot (w - 1) * 0.5 prevents 0.5px rotation wobble
      var pivot := Vector2((slice_size - 1) * 0.5, (slice_size - 1) * 0.5)
      for i in range(slice_count):
          var spr: Sprite2D = _slice_sprites[i]
          spr.offset = -pivot + Vector2(slice_size * 0.5, slice_size * 0.5)
          spr.rotation = _yaw_rad
          spr.position = Vector2(viewport_center.x, viewport_center.y - i * slice_step_px)
      _subviewport.render_target_update_mode = SubViewport.UPDATE_ONCE
  ```
- Apply a **single outer silhouette outline shader** (`#120E16`, 4-neighbor alpha check) to the final composed `SubViewportTexture` rather than outlining individual slices. Per-slice outlines stack vertically into ugly horizontal zebra stripes:
  ```glsl
  shader_type canvas_item;
  uniform vec4 outline_color : source_color = vec4(0.071, 0.055, 0.086, 1.0); // #120E16
  void fragment() {
      vec4 base = texture(TEXTURE, UV);
      if (base.a > 0.5) {
          COLOR = base;
      } else {
          vec2 px = TEXTURE_PIXEL_SIZE;
          float n = max(
              max(texture(TEXTURE, UV + vec2(px.x, 0.0)).a, texture(TEXTURE, UV - vec2(px.x, 0.0)).a),
              max(texture(TEXTURE, UV + vec2(0.0, px.y)).a, texture(TEXTURE, UV - vec2(0.0, px.y)).a)
          );
          COLOR = n > 0.5 ? outline_color : vec4(0.0);
      }
  }
  ```

## Verification Gate

Run both the alignment self-test and slice-strip integrity checks:

```bash
python scripts/views_align_4x4.py --self-test
python -c "import json, pathlib; from PIL import Image; stacks = list(pathlib.Path('assets/stacks').glob('*_stack.png')); [(_ for _ in ()).throw(AssertionError(f'Width not divisible by height in {s}')) for s in stacks for im in [Image.open(s)] if im.size[0] % im.size[1] != 0]; print(json.dumps({'gate': 'PASS', 'stacks_verified': len(stacks)}))"
```

- [ ] `python scripts/views_align_4x4.py --self-test` exits `0` with `height_side_front_back_equal: true` and `width_top_front_equal: true`.
- [ ] Every slice strip satisfies `sheet.width % cell_size == 0` (exact integer slice count, zero cropped end slice).
- [ ] All thin blades/handles measure `>= 4` texels across aligned views with zero broken tips in `*_check.png`.
- [ ] 8-angle inspection strip (`*_check.png`) rotates smoothly around `(w - 1) * 0.5` with zero 0.5px wobble.
- [ ] Stationary `SubViewport` turntables confirm `UPDATE_DISABLED` at rest and single clean outer silhouette outline.

## Lessons

| Date | Failure Mode Encountered | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2026-01 | Raw AI 4-view sheets drew `SIDE` 12% taller than `FRONT`, chopping off helmets during hull slicing. | Run `views_align_4x4.py` to enforce exact `Height(SIDE)==Height(FRONT)==Height(BACK)` parity. | Alignment JSON asserts `height_side_front_back_equal == true`. |
| 2026-02 | 1px-wide sword blades vanished completely under `NEAREST` downsampling and 3-view intersection. | Use coverage-preserving downsampling and thicken narrow runs to `>= 4` texels (`--min-thickness 4`). | `views_align_4x4.py` verifies `min_run_after >= 4`. |
| 2026-03 | Rotating 64x64 stacks around `32.0` caused a distracting 0.5px wobble every 90 degrees. | Always rotate voxel slices around symmetric pixel-center pivot `(w - 1) * 0.5` (`31.5`). | Both aligner and runtime turntable read `(w - 1) * 0.5`. |
| 2026-04 | Drawing 1px outlines on every voxel slice created muddy dark horizontal banding across the model. | Composite all slices un-outlined into a `SubViewport`, then apply one outer outline shader. | Scene prefab attaches outline shader only to `SubViewportTexture` quad. |
| 2026-05 | Leaving 20 prop `SubViewport` turntables on `UPDATE_ALWAYS` wasted GPU frame budget while idle. | Lock `SubViewport` to `UPDATE_DISABLED` and pulse `UPDATE_ONCE` strictly on angle/state change. | Turntable controller exposes dirty flag driving `UPDATE_ONCE`. |
