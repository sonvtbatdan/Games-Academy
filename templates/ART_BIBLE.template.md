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
