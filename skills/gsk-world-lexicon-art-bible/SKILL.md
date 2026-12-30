---
name: gsk-world-lexicon-art-bible
chapter: "01_idea_and_plan"
description: >-
  Locks visual direction, camera projection, Even-Pixels vs 3D PBR rules, a
  fixed master color palette (32-51 swatches), a world lexicon with
  linter-enforced forbidden terms (lexicon.json), immutable art/originals/ vs
  runtime assets/art/ directory boundaries, and upfront AI/IP regional
  licensing rules (flagging EU/UK/KR restrictions on specific 3D models vs
  MIT TRELLIS or CC0). Trigger right after docs/GDD.md and requirements.json
  are approved and before generating any art or writing player-facing copy. Do
  not use for gameplay math (use gsk-systems-ledger-blueprint) or actual asset
  generation (use Chapter 04 skills).
---

# World Lexicon, Art Bible & License Policy (`gsk-world-lexicon-art-bible`)

## Chapter & Gate Contract

- **Chapter:** `01_idea_and_plan`
- **Required Inputs:**
  - `docs/GDD.md` and `requirements.json` (from `gsk-idea-teardown`)
  - Template: `templates/ART_BIBLE.template.md`
  - Environment probe output from `python adapters/detect_env.py --json`
- **Verified Outputs:**
  - `docs/ART_BIBLE.md` (locked visual pillar, camera math, texel/pixel rules, palette table, asset classification matrix, asset immutability contract, regional license policy)
  - `assets/asset_manifest.json` (classified asset inventory tagging every asset as `3d_character`, `3d_prop`, `3d_environment`, `25d_stack`, `2d_character`, `2d_environment`, `ui_2d`, `vfx`, or `audio` with its exact Chapter 04 pipeline and `rig_archetype` for 3D actors)
  - `data/palette.json` (32–51 canonical hex swatches grouped by semantic role)
  - `data/lexicon.json` (display-term mapping, tone rules, and linter-enforced `forbidden_terms`)
  - `data/asset_license_policy.json` (allowed generators, `blocked_regions` guard, provenance fields)
- **Exit Gate:**
  - `assets/asset_manifest.json` classifies all planned game assets by category and maps every `3d_*` entry to the 3D pipeline (`gsk-ai-3d-mesh-gen` -> `gsk-blender-retopo-normal-bake` -> `gsk-3d-rig-and-motion` for animated characters)
  - `data/palette.json` defines valid hex swatches within target budget (`32–51` for pixel/stylized 2D, or role-locked PBR ramps for 3D)
  - `data/lexicon.json` separates internal code keys from player display terms and contains a non-empty `forbidden_terms` array
  - Regional AI/IP license policy matches `requirements.json` `distribution_regions` with zero unresolved `EU`/`UK`/`KR` conflicts

## 3-Tier Execution Adapter

Probe available visual generation and 3D capabilities before locking pipeline rules:

```bash
python adapters/detect_env.py --capability image_gen --json
python adapters/detect_env.py --capability mesh_3d --json
```

- **Tier A (Local Studio Work Suite):** Records exact local capabilities (`image_gen`, `cutout`, `sprite_stacking`, `mesh_3d`, `rig_3d`) and explicitly inspects `mesh_3d.hunyuan3d_blocked_regions` (`["EU", "UK", "KR"]`) vs `mesh_3d.trellis_license` (`"MIT"`). Automatically locks `TRELLIS` (MIT) or Blender/CC0 whenever `requirements.json` includes `EU`, `UK`, or `KR`.
- **Tier B (Open CLI / MCP / Cloud APIs):** Locks cloud image/3D API style-prompt templates and Blender MCP/CLI PBR/retopo standards without referencing any local machine paths.
- **Tier C (Zero-Dependency Procedural / CC0 Fallback):** Locks deterministic palette-quantized procedural Python pixel art (`scripts/pixel_forge.py`), inline SVG UI icons, and verified CC0 packs (e.g., Kenney, Quaternius, KayKit) with attribution metadata.

## Step-by-Step Procedure

### 1. Lock Camera Projection & Pixel/Texel Density Rules

Choose ONE primary visual architecture in `docs/ART_BIBLE.md` and prohibit mixing incompatible resolutions or filters:

- **Path A — Even-Pixels 2D / 2.5D Rule:**
  - `1 art pixel = 1 logical screen pixel` drawn at integer scale (`1x`, `2x`, `3x`) with `TEXTURE_FILTER_NEAREST` and integer snap positions (`floor(pos)`).
  - Hard binary alpha (`alpha >= 128 -> 255`, else `0`) on pixel sprites to avoid blurry semi-transparent halos.
  - Shared `foot_y` baseline across all animation frames and characters so feet never jitter.
  - For 2.5D sprite-stacking, lock orthographic squash ratio (e.g., `0.75`) and minimum thin-feature thickness (`>= 4 texels` on blades/poles so slices never fracture).
- **Path B — Stylized Low-Poly / Modular 3D PBR Rule:**
  - Lock camera projection (`Perspective FOV 40–50°`, pitch angle, or `Orthographic` isometric), world scale (`1 unit = 1 meter`), pivot convention (bottom-center `(0, 0, 0)` facing `-Z` in Godot), and polygon budgets (`hero/major piece <= 6,000 tris`, `prop <= 4,000 tris`).
  - Lock texture tier budgets: foreground heroes/surfaces `1024px`, distant backgrounds & ORM/Normal maps `512px`, VRAM compressed (`BPTC/S3TC` PC, `ETC2/ASTC` Mobile/Web).
  - Restrict shading to `GL Compatibility`-safe PBR + baked Normal Maps (avoid heavy screen-space GI/volumetrics).

### 1B. Lock the Mandatory Character Animation & UI Skinning Fidelity Contract

Never allow production milestones (Chapter 04–05) to ship static single-frame hero stickers or greybox `StyleBoxFlat`-only UI chrome. Lock BOTH contracts explicitly in `docs/ART_BIBLE.md`:

- **Anti-Static-Actor Contract (Choose One Production Track):**
  - **3D Rigged Character Track (`3d_rigged_glb` — preferred whenever Blender/3D is available, including hybrid 2D/2.5D mobile games via a transparent `SubViewport` hero rig):** Real 3D character mesh under `assets/models/<hero>.glb` with `Skeleton3D` armature (`>= 1` skin) and **`>= 5` baked skeletal clips** (`idle`, `run`/`dash`, `special`/`jump`, `hit`/`bonk`, `victory`).
  - **2D Multi-Frame Sprite-Sheet Track (`2d_spritesheet_atlas`):** Uniform-cell packed atlas under `assets/atlases/<hero>.png` + `.json` with **`>= 24` distinct drawn pose frames across `>= 4` clips** (`idle >= 6f`, `move >= 6f`, `action/hit >= 6f`, `victory >= 6f`). Squashing a single static PNG with `scale` does NOT satisfy this contract.
- **Production 9-Slice UI & Icon Contract:**
  - Declare the complete runtime UI skinning manifest under `assets/ui/` (4-state 9-slice button textures `normal`/`hover`/`pressed`/`disabled`, 9-slice card/HUD/modal/frame panels, pill badges) plus crisp illustrated icons under `assets/ui/icons/` (`>= 4` PNG/SVG icons). Code-drawn `StyleBoxFlat` is strictly temporary greybox / missing-texture fallback only.

### 1C. Classify Every Game Asset into `assets/asset_manifest.json` (Intake Triage)

Before generating a single image, mesh, or sound, populate `assets/asset_manifest.json` (scaffolded by `gsk_init.py`) so every asset has an explicit **category**, **dimension**, **pipeline**, and **budget**:

- **3D Assets (`3d_character`, `3d_prop`, `3d_environment`) -> Routed directly to the 3D Asset Pipeline:**
  - `3d_character`: requires `rig_archetype` (`humanoid` | `quadruped` | `winged_monster` | `robot`), `clips` (`>= 5` clips), `poly_budget <= 6000`, and pipeline `["gsk-ai-3d-mesh-gen", "gsk-blender-retopo-normal-bake", "gsk-3d-rig-and-motion"]`.
  - `3d_prop`: requires `poly_budget <= 4000`, `collision: "COL_"`, and pipeline `["gsk-ai-3d-mesh-gen", "gsk-blender-retopo-normal-bake"]`.
  - `3d_environment`: requires `modular_grid_m` (`0.5` or `1.0`), `collision: "COL_"`, and pipeline `["gsk-ai-3d-mesh-gen", "gsk-blender-retopo-normal-bake", "gsk-3d-reuse-lod-and-gltf-pack"]`.
- **2D / 2.5D / UI / VFX / Audio Assets:**
  - `25d_stack`: `["gsk-batch-image-sheets", "gsk-cutout-defringe-watermark", "gsk-sprite-stacking-3d"]`
  - `2d_character`: `["gsk-batch-image-sheets", "gsk-cutout-defringe-watermark", "gsk-spritesheet-ui-and-vfx"]` (+ `gsk-even-pixel-and-palette` for pixel art)
  - `2d_environment`: `["gsk-batch-image-sheets", "gsk-cutout-defringe-watermark"]` (+ `gsk-even-pixel-and-palette` for pixel art)
  - `ui_2d`: `["gsk-batch-image-sheets", "gsk-cutout-defringe-watermark", "gsk-spritesheet-ui-and-vfx"]`
  - `vfx`: `["gsk-spritesheet-ui-and-vfx", "gsk-seven-layer-game-feel"]`
  - `audio`: `["gsk-game-audio-sfx-bgm-voice"]`

Record the summarized table in `docs/ART_BIBLE.md` (Section 6) so `gsk-wave-orchestrator` can dispatch `3D`, `2D/UI`, and `Audio` asset lanes cleanly in Chapter 04.

### 2. Author the Master Color Palette (`data/palette.json`)

Define a disciplined palette (32–51 swatches for pixel/2D, or 4–6 semantic color ramps for 3D) separated by perceptual luminance so interactive actors always separate cleanly from backgrounds:

```json
{
  "schema_version": 1,
  "mode": "even_pixels_48",
  "luminance_rules": {
    "background_max_saturation": 0.35,
    "actor_min_contrast_vs_ground": 3.0,
    "ui_text_min_contrast_wcag": 4.5
  },
  "roles": {
    "deep_shadow_outline": ["#120E16", "#1E1824", "#2B2233", "#382D42"],
    "ground_walls_midtone": ["#3A3442", "#4B4454", "#5A5263", "#70677A"],
    "focal_accent_danger": ["#E6482E", "#FF6F47", "#FFB84D", "#FFE082"],
    "emissive_magic_ui": ["#4DEEEA", "#2CB8C7", "#FF6B9D", "#B86BFF"]
  }
}
```

### 3. Lock the World Lexicon & Forbidden Terms (`data/lexicon.json`)

Prevent tonal drift and broken localization by strictly decoupling **internal code/JSON keys** from **player-facing display terms**, and listing forbidden anachronistic or meta-jargon strings:

```json
{
  "schema_version": 1,
  "tone": "grim_medieval_dark_fantasy",
  "display_overrides": {
    "level": { "en": "Floor", "vi": "Tang" },
    "turns": { "en": "Moves", "vi": "Luot" },
    "hp": { "en": "Vitality", "vi": "Sinh Luc" },
    "gold": { "en": "Crowns", "vi": "Dong Vuong" }
  },
  "forbidden_terms": [
    "XP", "DPS", "Crit", "HP", "AFK", "Idle", "Offline", "NFT", "AI-generated"
  ],
  "prompt_safety_rules": {
    "require_prefix": "Generate an image.",
    "max_prompt_chars": 2500,
    "forbid_third_party_ip_names": true,
    "forbid_artist_or_studio_names": true
  }
}
```

**Why this matters:** Internal code stays clean and refactor-free (`state.level`, `state.turns`), while `data/locales/*.json` and the Chapter 09 i18n linter automatically reject any player-facing string containing a term from `forbidden_terms` or raw emoji.

### 4. Enforce the Immutable Asset Directory Contract

Create and document the four-tier asset folder boundary in `docs/ART_BIBLE.md` (with `.gdignore` in staging folders so engines never import raw scratch files):

| Directory | Role | Mutability & Engine Rule |
|---|---|---|
| `art/originals/` | 100% full-size generated or master source art | **IMMUTABLE.** Never call `.resize()` or `.thumbnail()` here. Never load directly in runtime game code. |
| `art/clean/` | Full-size transparent RGBA cutouts (watermark-free, defringed) | Derived copy from `art/originals/`. Never loaded directly by runtime engine. |
| `assets/art/` | Downscaled, palette-snapped, VRAM-optimized runtime assets | **ONLY** art directory loaded by the game engine. |
| `workplace/` | Temporary prompts, intermediate renders, pose guides | Must contain `.gdignore` and be listed in `.gitignore`; zero code references allowed. |

### 5. Lock Upfront AI & IP Regional License Policy (`data/asset_license_policy.json`)

Cross-check `requirements.json -> distribution_regions` against known model territorial limits BEFORE Chapter 04 starts:

- If `distribution_regions` intersects `{"EU", "UK", "KR"}`:
  - Mark `hunyuan3d_2_1` as `status: "DISALLOWED"` (`blocked_regions: ["EU", "UK", "KR"]`).
  - Set default 3D generators to `TRELLIS` (`MIT`), Blender procedural modeling, and verified `CC0` kits.
- Require every asset in Chapter 04 to log `provenance`, `generator`, `license`, and `blocked_regions` in `assets/manifest.json` so Chapter 09 compliance audit passes automatically.

## Verification Gate

Run this validator to verify all Chapter 01 visual/lexicon/license contracts:

```bash
python -c "
import json, re, sys
from pathlib import Path

req = json.loads(Path('requirements.json').read_text(encoding='utf-8'))
pal = json.loads(Path('data/palette.json').read_text(encoding='utf-8'))
lex = json.loads(Path('data/lexicon.json').read_text(encoding='utf-8'))
pol = json.loads(Path('data/asset_license_policy.json').read_text(encoding='utf-8'))
man = json.loads(Path('assets/asset_manifest.json').read_text(encoding='utf-8'))

valid_cats = {'3d_character','3d_prop','3d_environment','25d_stack','2d_character','2d_environment','ui_2d','vfx','audio'}
assert 'pipeline_routes' in man and isinstance(man.get('assets'), list), 'Invalid asset_manifest.json'
for item in man['assets']:
    assert item.get('category') in valid_cats, f'Invalid asset category: {item}'
    if item['category'] == '3d_character':
        assert item.get('rig_archetype') in {'humanoid','quadruped','winged_monster','robot'}, f'Missing rig_archetype: {item}'

hex_re = re.compile(r'^#[0-9A-Fa-f]{6}$')
swatches = [c for grp in pal['roles'].values() for c in grp]
assert len(swatches) >= 16 and all(hex_re.match(c) for c in swatches), 'Invalid palette swatches'
assert len(lex.get('forbidden_terms', [])) >= 3, 'Add forbidden_terms'
assert Path('docs/ART_BIBLE.md').stat().st_size > 600, 'ART_BIBLE too short'

restricted = set(req.get('distribution_regions', [])) & {'EU', 'UK', 'KR'}
if restricted:
    assert 'hunyuan3d_2_1' not in pol.get('allowed_3d_generators', []), f'Hunyuan3D conflicts with {restricted}'
print(f'ART_BIBLE_PASS swatches={len(swatches)} restricted_regions={sorted(restricted)}')
"
```

**Pass Criteria:**
- `docs/ART_BIBLE.md`, `data/palette.json`, `data/lexicon.json`, and `data/asset_license_policy.json` all exist and pass validation.
- Every palette swatch is a valid 6-digit hex code and `workplace/.gdignore` exists.
- Zero territorial license conflicts with `requirements.json -> distribution_regions`.

## Lessons

| Mistake | Rule | Enforced By |
|---|---|---|
| Downscaling or overwriting master images in-place destroys detail needed for trailers, icons, and HD re-exports | Keep `art/originals/` strictly immutable; copy to `art/clean/` and downscale only into `assets/art/` | Asset immutability contract + Ch.05 grep gate for `.resize()` |
| Mixing pixel sizes (`1x` UI next to `1.7x` scaled sprites) or soft alpha fringes makes 2D games look amateurish | Lock the Even-Pixels rule (`1:1` integer scale, `NEAREST`, binary alpha `>= 128`, shared `foot_y`) in `docs/ART_BIBLE.md` | `docs/ART_BIBLE.md` + Ch.04 `gsk-even-pixel-and-palette` |
| Letting code terms (`level`, `turns`, `DPS`, `Idle`) leak into player UI breaks world immersion | Maintain `data/lexicon.json` mapping internal keys to diegetic display terms plus a linter-enforced `forbidden_terms` list | `data/lexicon.json` + Ch.09 `test_i18n` |
| Generating 3D assets with a territorially restricted model for a global EU/UK/KR launch forces full asset replacement before store submission | Cross-check `distribution_regions` in Chapter 01 and enforce `TRELLIS` (MIT) or CC0 whenever `EU`, `UK`, or `KR` is targeted | Verification Gate regional conflict assert |
| Referencing trademarked game/franchise/artist names in image prompts triggers provider blocks and IP liability | Encode prompt hygiene rules (`"Generate an image."`, `<= 2500` chars, zero third-party IP/artist names) in `data/lexicon.json` | `prompt_safety_rules` + Ch.04 prompt linter |
