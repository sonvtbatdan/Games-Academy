---
name: gsk-batch-image-sheets
chapter: "04_assets_and_audio"
description: >-
  Generates style-locked 2D game art in high-efficiency packed sheets using Zero-Waste
  Nyquist grid layouts (4x4 icons/items, 4x3 actor sheets, 4x2 hero sheets, 4-strip
  parallax biomes), padded 21:9/9:21 framing for elongated props, and copyright-safe
  prompting across Tier A headless multi-account batch runners, Tier B cloud image APIs,
  and Tier C procedural PIL/SVG or CC0 fallbacks. Use when producing bulk 2D sprites,
  icons, tiles, or biome layers; do not use for cutout, downsampling, or 3D mesh baking.
---

# Batch 2D Image Sheets (Style-Locked & Zero-Waste Nyquist Packing)

Produce coherent, production-ready 2D game art without burning image generation quota
one sprite at a time. Pack 4 to 16 related assets into every high-resolution generation
sheet at `2.5x-4.5x` Nyquist oversampling, lock visual identity with a style reference
sheet, archive raw outputs immutably under `art/originals/`, and slice downstream copies.

## Chapter & Gate Contract

- **Chapter:** `04_assets_and_audio` (2D Generation Stage — precedes cutout and pixel forging).
- **Required Inputs:**
  - `docs/ART_BIBLE.md` — lighting angle, camera projection, silhouette language, palette rules.
  - `data/asset_manifest.json` — target logical dimensions (`target_w x target_h`), sheet grouping, and asset IDs.
  - Optional style anchor image (`art/originals/style_anchor.png`) locked across all subsequent sheets.
- **Required Outputs:**
  - Immutable raw sheets archived under `art/originals/sheets/<sheet_id>.png` (never resized or overwritten in place).
  - Batch specification JSON (`work/batch_specs/<batch_id>.json`) documenting every prompt, aspect ratio, grid layout, and provenance metadata.
  - Sliced working copies under `work/sliced/<asset_id>.png` ready for `gsk-cutout-defringe-watermark`.
- **Exit Gate:** 100% of manifest IDs have raw archived sheets (`size > 0`), zero policy-blocked retries left unresolved, zero brand/IP terms in prompt logs, and Nyquist cell pixel density is within `2.5x-4.5x` of target runtime size.

## 3-Tier Execution Adapter

Resolve the active generation provider first; never hardcode local binary or drive paths:

```bash
python adapters/detect_env.py --capability image_gen --json
```

- **Tier A (`tier == "A"`, Local Studio Headless Multi-Account Batch Runner):**
  - Read `config.python`, `config.entry`, and `config.default_output_dir` from the JSON output.
  - Invoke headless batch mode: `"<config.python>" "<config.entry>" --batch work/batch_specs/sheet_batch.json`.
  - **Mandatory Multi-Lane Rule:** Always populate the explicit `"accounts"` array in the batch spec JSON (for example, all eligible Pro/Plus accounts for alpha-clean assets). Omitting `"accounts"` silently bottlenecks execution to a single lane.
  - **Preserve Default Output Directory:** Never override or clean `config.default_output_dir` and never move or delete original renders inside it; copy completed sheets into `art/originals/sheets/` so raw provenance remains intact.
  - Pass `"ref_images": ["art/originals/style_anchor.png"]` for style locking, `"format": "gif"` when requesting animated motion loops, and run the multi-asset cell splitter on copied sheets.
- **Tier B (`tier == "B"`, Cloud Image APIs):**
  - Uses `OPENAI_API_KEY`, `GEMINI_API_KEY`, or `GOOGLE_API_KEY` detected by `detect_env.py`.
  - Submit the same Nyquist-packed prompts and aspect ratios (`1:1`, `4:3`, `16:9`, `21:9`, `9:21`) with explicit seed/style-anchor conditioning where supported, saving raw full-resolution PNG responses to `art/originals/sheets/`.
- **Tier C (`tier == "C"`, Zero-Dependency Procedural PIL/SVG & CC0 Fallback):**
  - Generate crisp geometric/iconic vector sheets with inline SVG or Python Pillow (`scripts/pixel_forge.py` compatible) or pull verified CC0 sheets (Kenney, OpenGameArt) recorded with `"license": "CC0"` in `data/asset_manifest.json`.

## Step-by-Step Procedure

### 1. Pack Assets with Zero-Waste Nyquist Grid Layouts

Target `2.5x-4.5x` oversampling per cell relative to the final runtime sprite size. Below `2.5x`, AI details blur when quantized; above `4.5x`, pixels are wasted that could hold more assets in the same render call.

| Sheet Archetype | Grid Layout | Canvas Aspect | Target Cell Runtime | Typical Raw Cell Density | Best For |
|---|---|---|---|---|---|
| Items / Icons / Relics | `4x4` (16 cells) | `1:1` | `48x48` – `64x64` | `256px` – `512px` (`4x-8x`) | Weapons, potions, status badges, loot |
| Actor Motion Sheet | `4x3` (12 frames) | `4:3` | `64x64` – `96x96` | `256px` – `384px` (`3x-4x`) | Idle + walk + attack + hit loops |
| Hero / Boss Sheet | `4x2` (8 frames) | `16:9` | `96x96` – `160x160` | `384px` – `512px` (`3x-4x`) | Complex armored bosses, multi-phase VFX |
| Parallax Biome Strips | `4-strip` (4 rows) | `16:9` | `480x120` – `640x160` | `1536px x 256px` (`2.5x-3x`) | Sky, far mountains, midground, foreground |

- Always specify generous uniform empty gutter spacing (`>= 10%` of cell width) and `"no grid lines, no labels, no borders, no drop shadows"` so downstream valley slicers cut cleanly without nicking silhouettes.

### 2. Frame Elongated Objects in Padded `21:9` / `9:21` Containers

Objects narrower than `9:21` or wider than `21:9` (lances, towers, beams, banners, scroll dividers) distort severely if stretched across standard square canvases.

1. Place the object centered inside a padded canvas capped at `21:9` (horizontal) or `9:21` (vertical).
2. Provide a clean silhouette layout reference image with the exact same `21:9` or `9:21` aspect ratio showing the centered strip and empty padding bands.
3. Run cutout on the full padded sheet, then **trim empty transparent margins only** — never resize the original source image to fix proportions.

### 3. Engineer Copyright-Safe, Policy-Resilient Prompts

Apply these five strict prompt rules to every entry in `work/batch_specs/*.json`:

1. **Standard Opener:** Start every prompt with `"Generate an image."` so text-and-image backends unconditionally enter image synthesis mode.
2. **Length Budget:** Keep every prompt strictly under `2500` characters; write concise visual specifications in English (lighting direction, material finish, camera angle, silhouette separation, background rule).
3. **Zero Protected References:** Never mention copyrighted game titles, movies, studios, franchises, named characters, or real artist names, and never use `"<Name>-style"` shorthand. Describe concrete visual traits instead (palette temperature, brushwork, bevel geometry, cloth weave).
4. **No Third-Party Reference Redraws:** Never pass third-party copyrighted sprites or screenshots as image-to-image inputs for redrawing or upscaling; use local upscalers for existing studio assets and only pass original studio art as style anchors.
5. **Rewrite on Policy Rejection:** If a provider returns a `"third-party content providers"` or safety refusal, rewrite the silhouette, armor motifs, and phrasing to remove ambiguous trademark similarities — **never resubmit the exact rejected prompt verbatim**.

### 4. Batch Spec JSON Template & Multi-Account Dispatch

Structure every Tier A / Tier B batch manifest under `work/batch_specs/<batch_id>.json` with explicit lanes, style reference locking, grid dimensions, and copyright-safe prompts:

```json
{
  "batch_id": "ch04_weapons_grid_01",
  "accounts": ["lane_pro_01", "lane_pro_02", "lane_pro_03", "lane_pro_04"],
  "format": "png",
  "ref_images": ["art/originals/style_anchor.png"],
  "jobs": [
    {
      "id": "weapons_4x4_tier1",
      "aspect_ratio": "1:1",
      "grid": "4x4",
      "target_cell_px": 64,
      "prompt": "Generate an image. 4x4 orthographic game inventory grid of 16 distinct medieval hand weapons (4 rows of 4 items), crisp dark-fantasy painted silhouette, top-left warm key light, cool rim light, generous empty spacing between every item, no grid lines, no text, no labels, no cast shadows, isolated on clean transparent background, alpha = 0."
    },
    {
      "id": "banner_tall_01",
      "aspect_ratio": "9:21",
      "grid": "1x1",
      "ref_images": ["art/originals/style_anchor.png", "work/guides/pad_9x21.png"],
      "prompt": "Generate an image. Single tattered vertical guild banner centered inside the vertical layout guide with wide empty margins on left and right, weathered crimson weave with brass finials, no text, isolated on clean transparent background, alpha = 0."
    }
  ]
}
```

### 5. Lock Backgrounds, Archive Immutably & Split Copies

- For transparent workflows (especially on Pro/Plus lanes), specify `"isolated on clean transparent background, alpha = 0, crisp edges, no cast floor shadow"` — Pro/Plus accounts natively output true transparent RGBA PNGs, so downstream `gsk-cutout-defringe-watermark` skips background removal and only runs watermark removal + auto-trim. When the project's cutout contract explicitly mandates chroma keying, specify `"flat unlit solid magenta #FF00FF background, zero magenta reflection on subject"`.
- For animated sequences (e.g., idle loops, torches, water ripples), set `"format": "gif"` and pass the resulting multi-frame GIF straight into `gsk-cutout-defringe-watermark` before slicing frames.
- Copy generated sheets from `config.default_output_dir` into `art/originals/sheets/<sheet_id>.png` and record SHA-256 hashes + generation provenance in `data/asset_manifest.json`.
- Slice **working copies** into `work/sliced/<asset_id>.png` using alpha-density valleys (zero-occupancy troughs between rows and columns) so slight off-grid drift never nicks weapon tips or capes.
- Never delete, move, or overwrite files inside `config.default_output_dir` or `art/originals/`.

## Verification Gate

Run this gate before advancing to cutout or pixel forging:

```bash
python -c "import json, pathlib; specs = list(pathlib.Path('work/batch_specs').glob('*.json')); assert specs, 'No batch specs'; bad = json.loads(pathlib.Path('data/blocked_terms.json').read_text(encoding='utf-8')) if pathlib.Path('data/blocked_terms.json').exists() else ['franchise_placeholder']; errs = []; [errs.append((str(p), j.get('id'))) for p in specs for d in [json.loads(p.read_text(encoding='utf-8'))] for j in d.get('jobs', []) if not j.get('prompt','').startswith('Generate an image.') or len(j.get('prompt','')) >= 2500 or any(w.lower() in j.get('prompt','').lower() for w in bad)]; assert not errs, f'Prompt gate failed: {errs}'; print(json.dumps({'gate': 'PASS', 'spec_files': len(specs)}))"
```

- [ ] Every sheet in `art/originals/sheets/` exists, `st_size > 0`, and retains full native resolution (zero `.resize()` calls).
- [ ] Every Tier A batch spec explicitly declares a non-empty `"accounts"` list and preserves `default_output_dir`.
- [ ] Every prompt starts with `"Generate an image."`, is `< 2500` characters, and contains zero IP/brand/artist names.
- [ ] Elongated assets (`> 21:9` or `< 9:21`) used padded `21:9`/`9:21` layout refs and trim-only post-processing.
- [ ] Every sliced cell in `work/sliced/` matches its expected grid slot with `0` clipped extremities and `2.5x-4.5x` Nyquist oversampling.

## Lessons

| Date | Failure Mode Encountered | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2026-01 | Omitting `"accounts"` in Tier A batch specs serialized 40 sheets onto 1 lane (8x slower). | Always declare the full explicit `"accounts"` list in every batch JSON. | Spec pre-flight check rejects empty or missing `"accounts"`. |
| 2026-02 | Generating 1 icon per call burned 16x quota and caused wild style drift across items. | Pack `4x4`, `4x3`, `4x2`, or `4-strip` Nyquist grids with a locked `style_anchor.png`. | Art manifest groups related assets into grid sheets before dispatch. |
| 2026-03 | Retrying a prompt blocked by `"third-party content providers"` burned quota repeatedly. | Rewrite visual descriptors cleanly on first policy block; never retry verbatim. | Batch runner logs blocked IDs and requires prompt hash change before re-run. |
| 2026-04 | Elongated spears/banners generated on `1:1` canvases lost tip detail and bent off-axis. | Frame elongated objects in padded `21:9` / `9:21` canvases with matching layout ref, then trim. | Aspect-ratio check flags assets with ratio `> 2.33` or `< 0.43`. |
| 2026-05 | Overwriting `default_output_dir` or resizing files in `art/originals/` destroyed hi-res masters. | Keep `default_output_dir` untouched and treat `art/originals/` as append-only read-only. | Downstream scripts refuse writes inside any `originals/` path. |
