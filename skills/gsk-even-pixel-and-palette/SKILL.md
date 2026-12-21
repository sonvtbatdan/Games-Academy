---
name: gsk-even-pixel-and-palette
chapter: "04_assets_and_audio"
description: >-
  Enforces the Even-Pixels Rule across 2D and 2.5D pixel-art games so every art pixel
  renders at identical screen size on integer coordinates with 1:1 nearest-neighbor
  filtering and zero mixels. Drives scripts/pixel_forge.py for area/box downsampling
  with exact foot_y locking, hard binary alpha thresholding, shared palette quantization
  preserving emissive highlights, 1x1 orphan cleanup, 1px dark-tinted outlines (#120E16),
  and 1x-aligned Normal Map and Emissive Mask generation. Use after cutout when forging
  runtime pixel sprites; do not use for high-res painted UI or 3D meshes.
---

# Even-Pixels Enforcement, Shared Palette & 1x Map Forge

Eliminate "mixels" (mixed pixel sizes), sub-pixel shimmer, murky semi-transparent edges,
and inconsistent palettes in one deterministic pass. Every pixel sprite enters at high
cutout resolution (`2.5x-4.5x` oversampled) and exits `scripts/pixel_forge.py` locked to
an exact integer logical grid, exact `foot_y` baseline, hard binary alpha, unified game
palette, 1px dark-tinted outline, and matching `1x` Normal + Emissive maps.

## Chapter & Gate Contract

- **Chapter:** `04_assets_and_audio` (Pixel Forging Stage — consumes `gsk-cutout-defringe-watermark` outputs).
- **Required Inputs:**
  - Clean full-resolution RGBA cutouts in `work/cutout/<asset_id>.png` (never read-write `art/originals/`).
  - Canonical palette file (`data/palette.json` or `.gpl` from `docs/ART_BIBLE.md`).
  - Per-asset target grid size (`WxH`) and ground baseline (`foot_y`) from `data/asset_manifest.json`.
- **Required Outputs:**
  - Forged `1x` pixel-art sprites in `assets/sprites/<asset_id>.png`.
  - Optional `1x`-aligned Normal Maps (`<asset_id>_n.png`) and Emissive Masks (`<asset_id>_e.png`) when `--emit-maps` is enabled.
  - Machine-readable JSON forge stats proving `semi_transparent_pixels == 0` and exact `silhouette_foot_y == target_foot_y`.
- **Exit Gate:** `scripts/pixel_forge.py --self-test` exits `0`, every runtime sprite has zero semi-transparent pixels (`0 < alpha < 255`), 100% of non-emissive colors belong to the shared palette, and engine import presets lock nearest-neighbor filtering with mipmaps disabled.

## 3-Tier Execution Adapter

Check available Python imaging acceleration and engine tooling:

```bash
python adapters/detect_env.py --capability image_gen --json
python scripts/pixel_forge.py --self-test
```

- **Tier A (`tier == "A"`, Local Studio Pipeline + `scripts/pixel_forge.py` with Pillow/NumPy):**
  - Batch-invoke `scripts/pixel_forge.py` across all cutouts in `work/cutout/` with Pillow `BOX` premultiplied downsampling, shared palette JSON, `--foot-y`, `--outline-hex #120E16`, and `--emit-maps`.
- **Tier B (`tier == "B"`, `scripts/pixel_forge.py` + Optional Aseprite CLI Polish):**
  - Run `scripts/pixel_forge.py` for deterministic pixelization, foot locking, and map emission, then optionally touch up hero keyframes or pack animations with `aseprite -b`.
- **Tier C (`tier == "C"`, Pure-Stdlib `scripts/pixel_forge.py` Fallback):**
  - Zero external packages required: `scripts/pixel_forge.py` includes a complete pure-Python 8-bit PNG codec and premultiplied area/box downsampler, executing the exact same foot-lock, hard-alpha, orphan-clean, palette-snap, outline, and map-emission math in any Python 3.10+ environment.

## Step-by-Step Procedure

### 1. Obey the Five Non-Negotiable Laws of the Even-Pixels Rule

1. **Identical Screen Pixel Size:** Every tile, character, prop, and pixel VFX particle on screen must share the exact same world-pixels-per-art-pixel density (e.g., `16px` tiles, `32x48` actors, `16x16` loot — never mix a `128px` shrunk boss next to `16px` tiles).
2. **Integer Coordinates Only:** Render cameras, sprites, and UI pixel frames at snapped integer coordinates (`round(pos)` or viewport integer scaling); fractional positions produce uneven 1px/2px stair-stepping during motion.
3. **1:1 Draw with Nearest Filtering:** Set `CanvasItem.TEXTURE_FILTER_NEAREST` globally (or per-sprite) and disable mipmaps on all pixel-art textures.
4. **Never Rotate or Non-Integer Scale Pixel Textures:** Rotating a `2D` pixel sprite by `17°` in the renderer creates diagonal mixels that break aesthetic coherence. Pre-bake rotated pixel frames, or use `gsk-sprite-stacking-3d` for smooth 360° fake-3D rotation.
5. **Immutable Originals:** Always point `--input` to a working cutout under `work/cutout/` and `--output` under `assets/sprites/`. `pixel_forge.py` hard-blocks writing into `originals/` or overwriting `--input`.

### 2. Forge Sprites with `scripts/pixel_forge.py`

Run `scripts/pixel_forge.py` with explicit target dimensions, baseline lock, shared palette, dark-tinted outline, and 1x map generation:

```bash
python scripts/pixel_forge.py \
  --input work/cutout/knight_idle_00.png \
  --output assets/sprites/knight_idle_00.png \
  --size 48x48 \
  --foot-y 45 \
  --palette data/palette.json \
  --outline-hex "#120E16" \
  --alpha-threshold 128 \
  --emissive-luma 220 \
  --emit-maps \
  --json
```

Each internal pass solves a specific visual artifact:

| Stage | Operation | Artifact Eliminated |
|---|---|---|
| 1. Premultiplied Area/Box Downsample | Averages full source pixel footprint onto integer `WxH` grid | Eliminates Lanczos ringing halos and shimmering nearest-neighbor dropout. |
| 2. Exact `foot_y` Ground Lock | Places lowest opaque silhouette row directly onto `--foot-y` | Prevents vertical foot bouncing across animation frames or idle/walk transitions. |
| 3. Hard Binary Alpha (`>= 128 -> 255`) | Snaps every pixel to `alpha == 255` or `alpha == 0` | Removes muddy semi-transparent AI anti-aliasing fringe permanently. |
| 4. Orphan `1x1` Pixel Cleanup | Purges isolated opaque pixels with `0` 4-connected neighbors | Eliminates random cutout speckle dust without eating intentional limbs. |
| 5. Emissive-Preserving Palette Snap | Maps body pixels via perceptual Redmean distance to `data/palette.json` while shielding luma `>= 220` | Unifies lighting/hue harmony across dozens of AI sheets without dulling glowing eyes, runes, or spells. |
| 6. 1px Dark-Tinted Outline (`#120E16`) | Draws 4-connected 1px dark violet-charcoal rim around silhouette | Pops sprites cleanly over both bright and dark floors without harsh `#000000` dead ink. |
| 7. Matching `1x` Normal & Emissive Maps | Emits `*_n.png` (bevel + luma heightfield gradient) and `*_e.png` (glow mask) | Enables dynamic 2D point lights (`CanvasTexture` normal map) and selective glow shaders at exact pixel alignment. |

### 3. Batch Forging & Shared Palette Contract (`data/palette.json`)

Keep a single source-of-truth palette file (`data/palette.json`, typically `24-51` colors organized by ramp) so every biome, character, prop, and VFX sprite forged by any agent or tool converges onto one cohesive color harmony:

```json
{
  "name": "curated_game_palette_v1",
  "outline_hex": "#120E16",
  "emissive_luma_cutoff": 220,
  "colors": [
    "#120E16", "#261E30", "#40364E", "#665C76", "#9A94A8", "#DAD6E2", "#F8F6F0",
    "#4A2624", "#843A30", "#C45E3E", "#EEA254", "#F8DE80",
    "#244638", "#3E7652", "#76B06C", "#BAE08E",
    "#22365C", "#386098", "#609CD0", "#A6D8F2"
  ]
}
```

Batch-forge an entire actor folder while locking every frame to the exact same `--size` and `--foot-y`:

```bash
python -c "import pathlib, subprocess, sys; [subprocess.run([sys.executable, 'scripts/pixel_forge.py', '--input', str(p), '--output', str(pathlib.Path('assets/sprites')/p.name), '--size', '48x48', '--foot-y', '45', '--palette', 'data/palette.json', '--outline-hex', '#120E16', '--emit-maps'], check=True) for p in sorted(pathlib.Path('work/cutout').glob('knight_*.png'))]"
```

### 4. Configure Engine Import & Viewport Settings

- **Godot 4.x Project Settings:**
  ```ini
  [rendering]
  textures/canvas_textures/default_texture_filter=0
  2d/snap/snap_2d_transforms_to_pixel=true
  2d/snap/snap_2d_vertices_to_pixel=true

  [display]
  window/stretch/mode="viewport"
  window/stretch/scale_mode="integer"
  ```
- **Texture Import Preset:** For pixel art (`<= 256px`), use `compress/mode = 0` (Lossless) and `mipmaps/generate = false` — VRAM block compression (`BPTC`/`ETC2`) smears single-pixel outlines into `4x4` block artifacts.
- **2D Lighting Integration:** Pair `assets/sprites/<id>.png` with `<id>_n.png` inside a `CanvasTexture` (`diffuse_texture` + `normal_texture`) and feed `<id>_e.png` to an additive/unshaded emissive overlay so arcane runes and torches glow cleanly in dark scenes while maintaining 1:1 pixel parity.

## Verification Gate

Run both the tool self-test and a strict audit across `assets/sprites/`:

```bash
python scripts/pixel_forge.py --self-test
python -c "import json, pathlib; from PIL import Image; files = [p for p in pathlib.Path('assets/sprites').glob('*.png') if not p.stem.endswith(('_n','_e'))]; assert files, 'No forged sprites'; semi = 0; [semi := semi + sum(1 for _,_,_,a in (im.get_flattened_data() if hasattr(im,'get_flattened_data') else im.getdata()) if 0 < a < 255) for p in files for im in [Image.open(p).convert('RGBA')]]; assert semi == 0, f'Found {semi} semi-transparent pixels'; print(json.dumps({'gate': 'PASS', 'sprites_verified': len(files), 'semi_transparent_pixels': semi}))"
```

- [ ] `python scripts/pixel_forge.py --self-test` exits `0` and prints `{"self_test": "PASS", ...}`.
- [ ] Every forged sprite reports `semi_transparent_pixels == 0` (strictly binary alpha `0` or `255`).
- [ ] Every frame in an actor animation shares identical `silhouette_foot_y` and logical grid size `WxH`.
- [ ] Normal (`*_n.png`) and emissive (`*_e.png`) maps match exact `WxH` dimensions of their albedo sprite.
- [ ] Zero mixels visible when inspecting a live scene capture at `2x`, `3x`, and `4x` integer window scales.

## Lessons

| Date | Failure Mode Encountered | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2026-01 | Downsampling AI sprites with `LANCZOS` created glowing ringing edges and partial alpha dust. | Always downsample pixel grids using premultiplied `BOX`/Area averaging + binary alpha `>= 128`. | `scripts/pixel_forge.py` hard-locks premultiplied `BOX` + binary cutoff. |
| 2026-02 | Characters floated 1-2px up and down between idle and walk frames because crops centered vertically. | Lock every frame's bottom-most opaque pixel row to an explicit `--foot-y` integer baseline. | `pixel_forge.py --foot-y` asserts `silhouette_foot_y == target_foot_y`. |
| 2026-03 | Global palette quantization crushed glowing arcane eyes and sword runes into muddy gray. | Detect high-luminance/high-saturation emissive pixels before quantization and preserve them. | `--emissive-luma` shields glow pixels and exports `*_e.png`. |
| 2026-04 | Pure black `#000000` outlines vanished into dark dungeon floors and looked harsh on bright grass. | Use a dark-tinted outline (`#120E16` cool charcoal-violet) instead of pure `#000000`. | Default `--outline-hex "#120E16"` in `pixel_forge.py`. |
| 2026-05 | Enabling `BPTC`/`ETC2` compression on 48x48 pixel sprites smeared 1px outlines into 4x4 blotches. | Keep low-res pixel sprites Lossless with mipmaps disabled; reserve VRAM compression for large art. | Import audit checks `compress/mode = 0` and `mipmaps = false` for `assets/sprites/`. |
