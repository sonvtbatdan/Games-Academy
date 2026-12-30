# Art Bible & World Lexicon (`docs/ART_BIBLE.md`)

## 1. Visual Pillar & Camera Contract
- **Art Style:** `<e.g., Painted VGA Pixel Art / Dark Gothic 2.5D / Stylized Low-Poly 3D>`
- **Camera Projection:** `<Orthographic 1:1 / 3/4 Top-Down squash=0.75 / Perspective FOV 45 deg pitch 58 deg>`
- **Pixel / Texel Density Rule:** `<e.g., Even-Pixels Rule: 1 art pixel = 1 logical pixel, integer scale, nearest filter>`

## 2. Master Color Palette
| Role | Hex Swatches | Usage Rule |
|---|---|---|
| Deep Shadow / Outline | `#120E16`, `#1E1824` | Outer 1px silhouettes & recesses |
| Midtone Ground / Walls | `#3A3442`, `#5A5263` | Low saturation so actors pop |
| Focal Accent / Danger | `#E6482E`, `#FFB84D` | Reserved for hazards, hits, interactive cues |
| Emissive / Magic | `#4DEEEA`, `#FF6B9D` | Additive glow layer only |

## 3. World Lexicon & Forbidden Terms
- **Tone:** `<e.g., Grim Medieval European / Whimsical Cozy Workshop>`
- **Display Terms vs Internal Keys:** Players see `"Floor"` and `"Moves"` (internal code/JSON keeps `level`, `turns`).
- **Forbidden Terms (Linter-Enforced):** `<e.g., XP, DPS, Crit, Idle, Offline, raw emoji>`

## 4. Asset Directory & Immutability Contract
- `art/originals/` — **100% full-size immutable originals.** NEVER call `.resize()` or `.thumbnail()` here.
- `art/clean/` — Full-size transparent RGBA cutouts (watermark-free, defringed).
- `assets/art/` — Downscaled, palette-snapped, VRAM-optimized runtime copies (ONLY folder loaded by engine).
- `workplace/` — Scratch staging (`.gdignore` + `.gitignore`); NEVER referenced by game code.

## 5. Asset Provenance & Regional License Policy
- **Target Distribution Regions:** `<Global (US, EU, UK, KR, JP, SEA)>`
- **3D Gen Engine Policy:** If distributing in `EU`, `UK`, or `KR`, use MIT-licensed `TRELLIS`, Blender procedural, or CC0 (`blocked_regions` guard enforced).

## 6. Asset Classification Matrix (`assets/asset_manifest.json`)
Classify every asset needed by the game before Chapter 04 production. All `3d_*` items route directly into the 3D Asset Pipeline (`gsk-ai-3d-mesh-gen` -> `gsk-blender-retopo-normal-bake` -> `gsk-3d-rig-and-motion` for animated characters/creatures/mechs).

| Asset ID | Category | Dimension | Rig Archetype / Format | Budget / Spec | Target Pipeline |
|---|---|---|---|---|---|
| `hero_main` | `3d_character` / `2d_character` | `3D` / `2D` | `humanoid` / `24f atlas` | `<= 6k tris` / `64x64` | `gsk-ai-3d-mesh-gen -> gsk-blender-retopo-normal-bake -> gsk-3d-rig-and-motion` |
| `prop_crate` | `3d_prop` / `2d_environment` | `3D` / `2D` | `static` | `<= 4k tris, COL_` | `gsk-ai-3d-mesh-gen -> gsk-blender-retopo-normal-bake` |
| `env_wall_kit` | `3d_environment` / `2d_environment` | `3D` / `2D` | `modular 1m grid` | `COL_, MultiMesh` | `gsk-ai-3d-mesh-gen -> gsk-blender-retopo-normal-bake -> gsk-3d-reuse-lod-and-gltf-pack` |
| `ui_hud_pack` | `ui_2d` | `2D` | `9-slice + icons` | `4-state buttons, >=4 icons` | `gsk-batch-image-sheets -> gsk-cutout-defringe-watermark -> gsk-spritesheet-ui-and-vfx` |
| `vfx_hit_pack` | `vfx` | `2D/Shader` | `smooth falloff` | `0 hard bands` | `gsk-spritesheet-ui-and-vfx -> gsk-seven-layer-game-feel` |
| `sfx_bgm_pack` | `audio` | `Audio` | `OGG/WAV LUFS` | `5+ SFX, 1+ BGM` | `gsk-game-audio-sfx-bgm-voice` |
