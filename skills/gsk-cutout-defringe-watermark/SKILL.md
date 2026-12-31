---
name: gsk-cutout-defringe-watermark
chapter: "04_assets_and_audio"
description: >-
  Cleans generated 2D game art by preserving immutable full-size originals, removing
  visible corner watermarks via deterministic reverse-alpha-blending on PNG and GIF
  assets, extracting crisp alpha mattes with GPU cutout models (isnet-anime,
  birefnet-massive, bria-rmbg) or #FF00FF magenta unmixing, purging stray connected-
  component islands, applying Euclidean Distance Transform (EDT) edge defringing, and
  auto-trimming tight RGBA bounds. Use after image generation and before pixel forging
  or atlas packing; do not use for generating art or downsampling pixel grids.
---

# Cutout, Defringe & Deterministic Watermark Cleanup

Transform raw generated sheets and sprites into razor-clean, halo-free RGBA assets
while enforcing absolute immutability on `art/originals/`. Eliminate corner watermarks
mathematically before alpha matting, select the exact segmentation model for the
subject backdrop, remove floating islands, defringe semi-transparent borders with EDT
color bleeding, and auto-trim empty space.

## Chapter & Gate Contract

- **Chapter:** `04_assets_and_audio` (Cleanup & Alpha Matting Stage — bridges `gsk-batch-image-sheets` and `gsk-even-pixel-and-palette`).
- **Required Inputs:**
  - Immutable raw source files under `art/originals/` (`.png` or `.gif`).
  - Background mode declaration from `docs/ART_BIBLE.md` (`gpu_matte` vs `magenta_key`).
- **Required Outputs:**
  - Clean full-resolution RGBA working assets under `work/cutout/<asset_id>.png` (or animated frame sequences under `work/cutout/<asset_id>/`).
  - Optional multi-size Windows icon bundle (`assets/icons/app.png` + `assets/icons/app.ico` with `16,24,32,48,64,128,256`).
  - JSON verification report confirming `0` magenta spill, `0` stray micro-islands, and untouched original SHA-256 hashes.
- **Exit Gate:** Original files under `art/originals/` have unchanged SHA-256 hashes and native pixel dimensions; cutout PNGs show zero white/gray/pink fringe when composited on both `#0D0E14` dark and `#F4F4F0` bright test backdrops.

## 3-Tier Execution Adapter

Query environment capabilities before invoking any cutout or watermark tool:

```bash
python adapters/detect_env.py --capability cutout --json
```

- **Tier A (`tier == "A"`, Local Studio Watermark Remover + GPU Cutout Runner):**
  - Read the `watermark` (`exe`) and local cutout runner (`python` + `entry`) fields returned in the `detect_env.py` JSON output.
  - **Step 1 (Watermark Removal — PNG & GIF):** Run `"<watermark_exe>" --input work/staged/raw.png --output work/clean_wm/raw.png` (supports both static PNG and multi-frame GIF via deterministic reverse-alpha-blending without inpainting blur).
  - **Step 2 (Native-Alpha Fast-Path vs GPU Cutout):**
    - **Pro/Plus Native Transparent PNG Fast-Path (SKIP Cutout):** Pro/Plus accounts on the Tier A image generator (`AnyImageSet`) natively output true transparent RGBA PNGs (`alpha == 0` background) when prompted with `transparent, alpha = 0`. Always inspect the image's alpha channel first (`mode == "RGBA"` and transparent corners/margins): **when native transparency is already present, SKIP GPU background removal completely** — only run Step 1 (watermark removal) + optional stray-island/EDT check + auto-trim! Running GPU cutout on already-transparent PNGs wastes GPU time and risks eroding crisp ink outlines or soft translucent details.
    - **Opaque Backdrop Fallback (GPU Cutout):** Only when the raw image is opaque (e.g. Free-tier lane, chroma backdrop, or noisy scene), run `"<cutout_python>" "<cutout_entry>" --cli --model <model> --input work/clean_wm/raw.png --output work/cutout/raw.png`.
  - Release conflicting heavy GPU services (via `adapters/vram_guard.py`) before batching `birefnet-massive` on `<= 16 GB` VRAM GPUs.
- **Tier B (`tier == "B"`, Open CLI `rembg` + Python Reverse-Alpha Cleaner):**
  - Run `rembg i -m isnet-anime work/clean_wm/raw.png work/cutout/raw.png` (or `birefnet-general` / `bria-rmbg` ONNX weights), preceded by a deterministic reverse-alpha unblending pass when known corner overlay templates are present.
- **Tier C (`tier == "C"`, Pure-Python Chroma Unmixing + Border Flood-Fill):**
  - For `#FF00FF` magenta-keyed or flat-backdrop sprites, run pure-Python Pillow/NumPy chroma unmixing (`R, B` despill + alpha solve), 4-connected border flood-fill, connected-component filtering, and EDT edge color bleed.

## Step-by-Step Procedure

### 1. Enforce the Immutable Originals Rule

1. **Never** run `.resize()`, `.thumbnail()`, watermark removal, or cutout in-place on `art/originals/`.
2. Copy target assets into `work/staged/` first and record source hashes:
   - Originals remain full resolution forever so you can re-forge at higher resolutions, build trailers, or print marketing collateral without regenerating art.
3. For game runtime optimization, resize **only** downstream copies inside `work/` or `assets/`.

### 2. Deterministic Reverse-Alpha-Blending Watermark Removal (PNG & GIF)

Generated images often contain a semi-transparent corner emblem blended via standard Porter-Duff `over`:

$$C_{\text{obs}} = \alpha_w C_w + (1 - \alpha_w) C_{\text{orig}} \implies C_{\text{orig}} = \operatorname{clamp}\!\left(\frac{C_{\text{obs}} - \alpha_w C_w}{1 - \alpha_w},\; 0,\; 255\right)$$

- Apply reverse-alpha-blending **before** background removal or cropping (the corner template aligns strictly to the native full-frame pixel grid; cropping first breaks template alignment).
- For animated `.gif` files, decode every frame to RGBA, apply the exact reverse-alpha mask to each frame independently, and preserve original frame delays.
- Never replace this step with generative inpainting unless the watermark sits directly over opaque foreground geometry with $\alpha_w \ge 0.98$.

### 3. Select the Exact Cutout Model or Magenta Unmixing Path

Choose the extraction strategy based on asset type and backdrop contrast:

| Asset / Backdrop Profile | Recommended Method | Why |
|---|---|---|
| Pro/Plus native transparent RGBA PNG (`alpha == 0` backdrop) | **Skip cutout — Watermark removal + auto-trim only** | Native alpha from Pro/Plus lanes is already crisp; running AI cutout is unnecessary and risks chewing thin ink lines or translucent effects. |
| 2D sprites, anime/stylized characters, pixel-art sheets (opaque backdrop) | `isnet-anime` | Preserves crisp illustrated linework and thin accessories without eroding outlines. |
| Dark-fantasy props on dark/noisy/complex backdrops | `birefnet-massive` | High-resolution global context separates low-contrast dark silhouettes from dark smoke/fog. |
| Hard-surface UI icons, weapons, architectural props | `bria-rmbg` | Produces razor-clean hard silhouettes with minimal soft alpha fog. |
| Explicit `#FF00FF` chroma-key renders (strict palette workflows) | Magenta Unmixing | Solves exact per-pixel foreground alpha and strips pink spill from edge pixels (`magenta_spill == 0`). |

- **Magenta Unmixing Formula:** Detect pixels near `(255, 0, 255)`, compute key distance $d_m = \min(R, B) - G$, map border transition pixels smoothly to $\alpha$, and clamp $R \le G + \Delta$, $B \le G + \Delta$ on edge pixels to eliminate pink halos completely.

### 4. Connected-Component Island Cleanup

1. Label 8-connected foreground components where `alpha >= 16`.
2. Compute each component's pixel area relative to the largest primary silhouette (`main_area`).
3. Drop stray background specks with `area < max(16, 0.002 * main_area)` unless the asset is explicitly flagged `allow_detached_fx: true` (e.g., floating sparks or orbiting runes).
4. Fill single-pixel internal pinholes (`1x1` transparent holes completely enclosed by 4 opaque neighbors) that occur in glossy specular highlights.

### 5. Euclidean Distance Transform (EDT) Edge Defringing & Auto-Trim

Linear texture filtering and mipmaps sample RGB values from transparent neighbor pixels (`alpha == 0`). If those transparent pixels still hold white (`255,255,255`) or magenta (`255,0,255`) RGB values, sprites develop ugly bright outlines in-engine.

1. Run an EDT (`scipy.ndimage.distance_transform_edt(..., return_indices=True)` or multi-pass morphological dilation in pure Python) from the opaque interior mask (`alpha >= 200`):
   ```python
   import numpy as np
   from scipy.ndimage import distance_transform_edt

   def defringe_edt(rgba: np.ndarray, opaque_cutoff: int = 200, bleed_px: int = 3) -> np.ndarray:
       out = rgba.copy()
       interior = out[..., 3] >= opaque_cutoff
       if not interior.any():
           return out
       dist, (iy, ix) = distance_transform_edt(~interior, return_indices=True)
       # Replace RGB on semi-transparent fringe AND a narrow transparent bleed gutter
       replace_mask = (~interior) & ((out[..., 3] > 0) | (dist <= bleed_px))
       out[replace_mask, :3] = out[iy[replace_mask], ix[replace_mask], :3]
       return out
   ```
2. Auto-trim to the tight alpha bounding box (`alpha > 0`), optionally adding uniform `2px` transparent safety padding so UV sampling never hits texture borders.
3. Never `.resize()` originals during trimming — trimming only crops empty transparent outer rows and columns while preserving 100% native pixel fidelity of the artwork.
4. When building desktop application icons, generate both the full-size RGBA `.png` and a multi-resolution `.ico` bundle containing `[16, 24, 32, 48, 64, 128, 256]` directly from the trimmed master copy:
   ```python
   from PIL import Image
   im = Image.open("work/cutout/app_icon_trimmed.png").convert("RGBA")
   im.save("assets/icons/app.ico", format="ICO", sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
   ```

### 6. Dual-Backdrop Halo Inspection

Before approving a batch of cutouts, composite a quick QA contact sheet placing every cutout side-by-side over both `#0D0E14` (deep night) and `#F4F4F0` (bright parchment). White fringe pops instantly on `#0D0E14`; dark mud pops instantly on `#F4F4F0`. Reject and re-run EDT defringing on any sprite showing edge contamination.

## Verification Gate

Verify every cutout batch before passing assets to `gsk-even-pixel-and-palette` or engine import:

```bash
python -c "import json, pathlib; from PIL import Image; outs = list(pathlib.Path('work/cutout').glob('*.png')); assert outs, 'No cutout PNGs'; spill = 0; [spill := spill + sum(1 for r,g,b,a in (im.get_flattened_data() if hasattr(im,'get_flattened_data') else im.getdata()) if a > 20 and r > 220 and b > 220 and g < 60) for p in outs for im in [Image.open(p).convert('RGBA')]]; assert spill == 0, f'Magenta spill pixels: {spill}'; print(json.dumps({'gate': 'PASS', 'cutouts_checked': len(outs), 'magenta_spill': spill}))"
```

- [ ] `art/originals/` SHA-256 hashes and native dimensions are 100% identical before and after cleanup.
- [ ] Corner watermark region matches surrounding clean background with zero ghosting on both PNG and GIF frames.
- [ ] `magenta_spill == 0` across all opaque/edge pixels; zero white or gray halo visible on `#0D0E14` dark backdrop composite.
- [ ] Connected-component count matches expected silhouette count (no stray floating background dust).
- [ ] Tight alpha bounding box leaves zero wasted empty canvas margins (aside from explicit uniform safety pad).

## Lessons

| Date | Failure Mode Encountered | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2026-01 | Cropping sheets before watermark removal shifted the corner badge off the template grid. | Always run reverse-alpha watermark removal on native full-frame copies prior to slicing. | Pipeline stage order locks watermark step before grid slicer. |
| 2026-02 | Using `isnet-anime` on dark Gothic sprites over dark fog ate half the cloak silhouette. | Switch to `birefnet-massive` for low-contrast dark-on-dark backdrops and `bria-rmbg` for hard icons. | Model selection table keyed by backdrop contrast in manifest. |
| 2026-03 | Skipping EDT alpha bleed caused white halos around sprites as soon as the camera zoomed. | Always copy nearest interior opaque RGB across fringe and `2px-4px` transparent gutter. | Post-cutout visual composite test on `#0D0E14` dark canvas. |
| 2026-04 | Simple `#FF00FF` color-key thresholding left 1px neon pink edges on anti-aliased rims. | Perform true magenta unmixing + R/B despill rather than hard exact-color equality. | Verification gate asserts `magenta_spill == 0` on all outputs. |
| 2026-05 | Batch cleanup accidentally overwrote `art/originals/` with trimmed low-res copies. | Hard-forbid any write operation targeting paths containing `originals/`. | Scripts raise `ValueError` if output path resolves inside `originals/`. |
