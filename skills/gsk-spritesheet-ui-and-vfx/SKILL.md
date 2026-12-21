---
name: gsk-spritesheet-ui-and-vfx
chapter: "04_assets_and_audio"
description: >-
  Builds complete 2D sprite animation atlases, crisp responsive UI chrome, and
  gl_compatibility-safe 2D VFX shaders across four tracks: (1) vector pose guides and
  frame grids, (2) animated GIF or image-to-video motion reference extraction with
  cutout, foot-anchor alignment, and .png/.json atlas packing, (3) 9-slice UI panels,
  4-state buttons, and vtracer raster-to-SVG crisp UI icons, and (4) procedural 2D
  pixel/glow VFX (244-effect pixelfx sheets plus dual-layer blend_mix backing and
  blend_add 3-tier fake-HDR shaders with smoothstep vignette falloff). Use for 2D
  animation, HUD chrome, icons, and 2D effects; do not use for 3D skeletal rigs.
---

# 2D Spritesheet Animation, 9-Slice/SVG UI & Procedural 2D VFX

Deliver cohesive motion, razor-sharp UI across every viewport aspect ratio, and
high-impact 2D VFX that run locked at 60+ FPS even under `gl_compatibility` / WebGL2
without expensive `WorldEnvironment` HDR glow passes.

## Chapter & Gate Contract

- **Chapter:** `04_assets_and_audio` (2D Animation, UI & VFX Production Stage).
- **Required Inputs:**
  - `docs/ART_BIBLE.md` (animation frame counts, UI chrome margins, VFX color tiers).
  - Clean character/UI base renders from `gsk-batch-image-sheets` and `gsk-cutout-defringe-watermark`.
- **Required Outputs:**
  - Packed animation atlases (`assets/atlases/<actor>.png` + `assets/atlases/<actor>.json` with frame rects, durations, pivot, loop flags).
  - 9-slice UI panels (`assets/ui/panels/*.png`), 4-state buttons (`normal/hover/pressed/disabled`), and vector SVG icons (`assets/ui/icons/*.svg`).
  - Procedural VFX sprite sheets (`assets/vfx/*.png`) and `gl_compatibility` shaders (`shaders/vfx_*.gdshader`).
- **Exit Gate:** All animation frames share identical cell size and zero foot jitter; 9-slice panels pass 3-aspect-ratio stretch tests with zero corner distortion; every VFX shader passes dark and light backdrop inspection with zero rectangular quad halo edges.

## 3-Tier Execution Adapter

Query capabilities for motion reference, vector tracing, and image/cutout helpers:

```bash
python adapters/detect_env.py --capability motion_ref --json
python adapters/detect_env.py --capability vector_svg --json
python adapters/detect_env.py --capability image_gen --json
```

- **Tier A (`tier == "A"`, Local Studio Motion Ref + `vtracer` + Local `pixelfx`):**
  - Motion loops: run Local Studio batch generator with `--format gif` (`image_gen`), or feed a static hero keyframe to the Local Studio image-to-video motion runner (`motion_ref`: `config.python` + `config.entry`).
  - Crisp UI icons: invoke `"<vector_svg.config.exe>" --input work/cutout/icon.png --output assets/ui/icons/icon.svg --colormode color --mode spline --filter_speckle 4`.
  - Procedural pixel VFX: invoke the local `pixelfx` 244-effect library (`pixelfx_dir` in local config) to export deterministic pixel burst/slash/aura sprite sheets.
- **Tier B (`tier == "B"`, `ffmpeg` + `vtracer` on PATH + Open Shaders):**
  - Extract frames from GIF/MP4 references via `ffmpeg -i ref.mp4 -vf fps=12 work/frames/f_%03d.png`, trace icons with `vtracer` on PATH, and bake procedural VFX sheets via Python Pillow/NumPy scripts.
- **Tier C (`tier == "C"`, Pure Pose-Guide Keyframing + Inline SVG + Code Shaders):**
  - Build silhouette pose guides programmatically, compose inline minimal `<svg>` UI icons directly in code (clean `<path>` primitives, zero raster bloat), and drive all hit flashes, slashes, shockwaves, and 3-tier fake-HDR glows purely through lightweight `canvas_item` shaders.

## Step-by-Step Procedure

### Track 1 — Vector Pose Guides & Uniform Frame Grids

1. Before generating multi-frame actor sheets (`4x2` or `4x3`), render a clean vector/stick-figure pose guide sheet (`work/guides/<actor>_pose_guide.png`) with exact uniform cells, consistent head-to-foot height, and a horizontal baseline tick mark on every cell.
2. Pass both `style_anchor.png` and `<actor>_pose_guide.png` to `gsk-batch-image-sheets` so limbs hit exact anticipation, contact, recoil, and recovery beats instead of drifting off-cell.
3. Slice frames along uniform cell gutters and verify keyframe readability as an animated preview GIF before packing.

### Track 2 — GIF / Image-to-Video Motion Extraction & Atlas Packing

1. **Extract Frames:** Decode `--format gif` or image-to-video `.mp4` motion references into numbered PNGs (`work/frames/<actor>_<anim>/f_000.png`), sampling `6-12` key frames that form a clean seamless cycle (first and last frame pose distance minimized).
2. **Clean & Cutout:** Run `gsk-cutout-defringe-watermark` on every extracted frame (watermark removal first on full-frame PNG/GIF, then GPU cutout + EDT defringe).
3. **Foot-Anchor Alignment:** Align every frame via `scripts/pixel_forge.py --size WxH --foot-y Y` (for pixel games) or center-X + bottom-foot-Y bounding alignment (for HD 2D games) so the character never slides horizontally or hops vertically mid-stride.
4. **Pack Atlas `.png` + `.json`:** Pack all aligned frames into a power-of-two or uniform-strip atlas `assets/atlases/<actor>.png` paired with `assets/atlases/<actor>.json`:
   ```json
   {
     "texture": "assets/atlases/knight.png",
     "cell_size": [64, 64],
     "pivot": [32, 60],
     "animations": {
       "idle": {"row": 0, "frames": 4, "fps": 8, "loop": true},
       "walk": {"row": 1, "frames": 6, "fps": 12, "loop": true},
       "attack": {"row": 2, "frames": 6, "fps": 16, "loop": false}
     }
   }
   ```

### Track 3 — 9-Slice UI Panels, 4-State Buttons & Crisp SVG Icons

- **9-Slice Panels (`NinePatchRect` / `StyleBoxTexture`):**
  - Author ornate corners and border trim inside fixed pixel margins (`patch_margin_left/right/top/bottom`), and keep the **center interior region completely flat or cleanly tileable**.
  - Never place diagonal gradients, centered emblems, or curved ornaments inside the stretched center cell — they warp immediately on wide banners or tall tooltips.
- **4-State Interactive Buttons (Dedicated Color Variants vs Tint):**
  - Deliver explicit `normal`, `hover`, `pressed`, and `disabled` 9-slice textures under `assets/ui/` with consistent baseline padding, `>= 4.5:1` label contrast, clear keyboard `focus-visible` rim, and `2px-4px` downward content shift on `pressed`.
  - **Glossy Specular Tip:** Do not rely purely on tinting a monochrome white button with `modulate_color` if the art style features crisp pure-white candy/glass highlights — tinting darkens specular highlights too. Bake dedicated color-variant 4-state 9-slice button sets (e.g., `btn_primary_{normal,hover,pressed}.png`, `btn_secondary_*`, `btn_disabled.png`) so top highlights stay bright white while body gradients and bottom 3D lips stay saturated.
- **Raster-to-SVG Crisp UI Icons (`vtracer`):**
  - Vectorize clean flat/cel-shaded UI icons from `work/cutout/` via `vtracer` (`--mode spline --filter_speckle 4 --color_precision 6`), strip unnecessary `<rect>` backgrounds, and enforce a unified `viewBox="0 0 64 64"` stroke weight so icons stay razor sharp from `16px` HUD badges to `4K` menus.

### Track 4 — Procedural 2D Pixel VFX & `gl_compatibility` Fake-HDR Shaders

1. **Procedural Pixel VFX (`pixelfx`):** Use the 244 procedural code-driven pixel effects (explosions, slash arcs, smoke puffs, lightning bolts, magic rings, sparks) exported at native integer pixel density so VFX match the game's Even-Pixels scale with zero manual frame-by-frame drawing.
2. **Dual-Layer `gl_compatibility` Glow Architecture:**
   - Do **not** rely on `WorldEnvironment` HDR `glow_enabled` for 2D compatibility/WebGL builds (performance cost and inconsistent mobile blending).
   - Instead, pair two lightweight `canvas_item` layers:
     1. **Backing Layer (`render_mode blend_mix;`):** Soft dark/colored contrast plate (`alpha 0.35-0.65`) behind bright energy so flashes stay readable even over white snow or bright UI panels.
     2. **3-Tier Fake-HDR Additive Layer (`render_mode blend_add;`):** Combine three concentric falloff bands in one fragment shader — white-hot core (`pow(mask, 4.0)`), saturated mid-flame (`pow(mask, 2.0)`), and soft outer aura (`mask * 0.45`).
3. **Mandatory Dual-Layer `gl_compatibility` Shader Reference:**
   Always pair a soft `blend_mix` contrast backing with a 3-tier `blend_add` fake-HDR shader and multiply final output by a radial `smoothstep` edge vignette so quad borders NEVER show a hard rectangular halo on dark arenas:
   ```glsl
   shader_type canvas_item;
   render_mode blend_add, unshaded;

   uniform vec4 core_color : source_color = vec4(1.0, 0.98, 0.90, 1.0);
   uniform vec4 mid_color  : source_color = vec4(1.0, 0.55, 0.15, 1.0);
   uniform vec4 aura_color : source_color = vec4(0.85, 0.20, 0.05, 1.0);
   uniform float intensity : hint_range(0.0, 3.0) = 1.4;

   void fragment() {
       float dist = length(UV - vec2(0.5));
       float radial = clamp(1.0 - dist * 2.0, 0.0, 1.0);
       float tex_mask = texture(TEXTURE, UV).a * radial;
       // 3-tier fake-HDR stack (no WorldEnvironment HDR required)
       vec3 tier_core = core_color.rgb * pow(tex_mask, 4.0) * 1.6;
       vec3 tier_mid  = mid_color.rgb  * pow(tex_mask, 2.0) * 1.0;
       vec3 tier_aura = aura_color.rgb * tex_mask * 0.45;
       // Mandatory smoothstep vignette clears emission before quad edge
       float edge = 1.0 - smoothstep(0.32, 0.49, dist);
       COLOR.rgb = (tier_core + tier_mid + tier_aura) * intensity * edge;
       COLOR.a = clamp(tex_mask * edge, 0.0, 1.0);
   }
   ```
4. **UI NinePatch & 4-State StyleBox Contract:**
   Keep border margins identical across `normal`, `hover`, `pressed`, and `disabled` button StyleBoxes so hovering or pressing never triggers layout reflow jitter; shift label content by `+1px` Y on `pressed` for tactile weight.

## Verification Gate

Validate non-empty UI 9-slice textures, crisp icons, and multi-frame atlas consistency (never allow vacuous `0`-file passes!):

```bash
python -c "import json, pathlib; ui_tex = [p for p in pathlib.Path('assets/ui').rglob('*') if p.is_file() and p.suffix.lower() in {'.png','.webp'} and 'icons' not in p.parts]; icons = [p for p in pathlib.Path('assets/ui/icons').glob('*') if p.is_file() and p.suffix.lower() in {'.png','.svg'}]; assert len(ui_tex) >= 4, f'Need >=4 9-slice UI textures, got {len(ui_tex)}'; assert len(icons) >= 4, f'Need >=4 UI icons, got {len(icons)}'; atlases = list(pathlib.Path('assets/atlases').glob('*.json')); [(_ for _ in ()).throw(AssertionError(f'Missing pivot in {a}')) for a in atlases if 'pivot' not in json.loads(a.read_text(encoding='utf-8'))]; svgs = [p for p in icons if p.suffix.lower() == '.svg']; [(_ for _ in ()).throw(AssertionError(f'Missing viewBox in {s}')) for s in svgs if 'viewbox' not in s.read_text(encoding='utf-8').lower()]; print(json.dumps({'gate': 'PASS', 'ui_textures': len(ui_tex), 'icons': len(icons), 'atlases': len(atlases), 'svgs': len(svgs)}))"
```

- [ ] At least 4 production 9-slice UI button/panel textures exist under `assets/ui/` and at least 4 crisp UI icons exist under `assets/ui/icons/`.
- [ ] Every atlas `.json` declares `cell_size`, `pivot`, `fps`, and `loop`, `atlas.width % cell_w == 0`, and 2D hero atlases contain `>= 16` distinct pose frames across `>= 4` animation clips.
- [ ] Looping animations show zero foot sliding or vertical bobbing across wrap-around (`last -> first` frame).
- [ ] Every 9-slice panel renders cleanly at `1:1`, `3:1` (banner), and `1:3` (sidebar) with zero corner distortion.
- [ ] Every `.svg` icon includes a valid `viewBox`, uniform stroke/style, and zero stray background rectangle.
- [ ] Every additive VFX shader passes visual inspection on both dark (`#0D0E14`) and bright (`#EAEAE4`) test stages with zero hard rectangular box halo.

## Lessons

| Date | Failure Mode Encountered | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2026-01 | Raw GIF/video extractions jumped 4-8px per frame because each frame auto-cropped to its own bbox. | Lock every extracted frame to a shared integer `foot_y` and horizontal center before packing. | Atlas packer runs `pixel_forge.py --foot-y` or shared baseline aligner. |
| 2026-02 | Ornate decorative borders inside the center patch of a 9-slice panel stretched into blurry smears. | Restrict stretched 9-slice interior to flat or seamlessly tiled fill; keep ornaments inside fixed margins. | 3-ratio stretch QA (`1:1`, `3:1`, `1:3`) before UI sign-off. |
| 2026-03 | Pure `blend_add` spells vanished completely over bright desert and snow arenas. | Always layer a `blend_mix` tinted backing plate beneath 3-tier `blend_add` fake-HDR shaders. | VFX test stage renders every effect on both dark and bright backdrops. |
| 2026-04 | Additive glow shaders showed crisp square box edges around `Sprite2D`/`ColorRect` quads. | Multiply final emission/alpha by radial `1.0 - smoothstep(0.32, 0.49, length(UV - 0.5))`. | Shader lint flags `blend_add` shaders lacking `smoothstep` edge vignette. |
| 2026-05 | Raw `vtracer` output preserved hundreds of tiny anti-aliasing speckles as bloated SVG paths. | Cutout and defringe first, then trace with `--filter_speckle 4` and verify clean `viewBox`. | Gate script checks `viewBox` and flags SVG files exceeding `25 KB`. |
