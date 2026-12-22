---
name: gsk-orphan-vram-and-audio-diet
chapter: "06_optimization_60fps"
description: >-
  Eliminates dead weight from game builds and slashes GPU VRAM and audio
  footprint using scripts/orphan_and_dup_scanner.py (unreferenced asset/script
  detection and exact SHA-256 duplicate deduplication),
  scripts/godot_import_vram_opt.py (upgrading large Lossless RGBA8 PNGs to VRAM
  Compressed BPTC/S3TC desktop and ETC2/ASTC mobile/web for 4x VRAM savings
  plus selective mipmaps above 1024px), and ffmpeg audio diet conversion of
  heavy 320kbps MP3/WAV assets to OGG Vorbis q4 while preserving code-pinned
  WAV exceptions. Activate during Chapter 06 size and memory optimization. Do
  not use for initial loudness mastering (Chapter 04) or 3D mesh packing
  (see gsk-3d-reuse-lod-and-gltf-pack).
---

# Orphan Elimination, 4× VRAM Texture Compression & Audio Diet

## Chapter & Gate Contract

- **Chapter:** `06_optimization_60fps`
- **Required Inputs:**
  - Feature-complete project with bound assets (`gsk-safe-asset-binding`) and passing QA (`Chapter 05`).
  - Baseline VRAM, static RAM, and asset directory size snapshot (`qa/perf_before.json`).
- **Required Outputs (Exit Gate):**
  - `qa/orphan_dup_report.json` confirming `0` unreferenced assets and `0` exact SHA-256 duplicate files inside `assets/`.
  - `qa/vram_import_report.json` confirming eligible large textures (`>= 512px`) upgraded from `compress/mode=0` (Lossless RGBA8) to `compress/mode=2` (VRAM Compressed `BPTC/S3TC` desktop + `ETC2/ASTC` mobile/web) and `mipmaps/generate=true` enabled for `> 1024px` sprites, while keeping UI/icons/pixel-art whitelists crisp.
  - Audio assets converted from bloated `320kbps` MP3 or large uncompressed WAV into OGG Vorbis `q4` (`~128kbps` VBR), preserving any explicit code-pinned `.wav` exceptions, with `100%` of audio keys resolving cleanly.

## 3-Tier Execution Adapter

Resolve available binaries (`godot`, `ffmpeg`, `python`) before running the diet:

```bash
python adapters/detect_env.py --json
```

- **Tier A (Local Studio Work Suite):** Runs `scripts/orphan_and_dup_scanner.py` and `scripts/godot_import_vram_opt.py`, triggers full Godot resource re-import using the studio `godot_console` binary, transcodes heavy audio via `ffmpeg`, and recycles confirmed dead assets via the OS recycle bin.
- **Tier B (Standard CLI / Open Toolchain):** Runs both stdlib Python scripts directly, invokes `godot --headless --import` on `PATH` to regenerate `.godot/imported/` VRAM-compressed `.ctex` files, and uses system `ffmpeg` for OGG Vorbis `q4` conversion.
- **Tier C (Zero-Dependency / Web HTML5 Fallback):** Uses `scripts/orphan_and_dup_scanner.py` to prune unused assets and deduplicate hashes on Web/HTML5 projects, converts large textures to WebP/Basis/KTX2 with open CLIs, and transcodes audio to OGG/Opus/M4A for browser delivery.

## Step-by-Step Procedure

### 1. Audit Orphans & Exact SHA-256 Duplicates (Strictly Read-Only First)
1. Run the read-only scanner across your project to build a complete reference graph from `.gd`, `.tscn`, `.tres`, `.json`, `.js`, `.ts`, `.html`, and `.css` files:

```bash
python scripts/orphan_and_dup_scanner.py --root . --assets-dir assets --json > qa/orphan_dup_report.json
```

2. **Deduplicate exact SHA-256 groups first:**
   - For every group in `duplicate_groups`, keep `canonical_keep` (the shortest canonical path) and rewrite all code/scene/manifest references pointing at `duplicates` to point at `canonical_keep`.
   - Move the now-unreferenced duplicate files to the OS recycle bin.
3. **Verify and retire orphans:**
   - Cross-check each item in `orphans` for dynamic string concatenation (e.g., `"res://assets/cards/%s.png" % card_id`) before moving anything. Add any dynamically addressed prefix to your manifest (`assets/asset_manifest.json`) so future scans track it cleanly.
   - Move confirmed dead assets (and their `.import` sidecars) to the OS recycle bin—never keep "just in case" junk inside `assets/`.

### 2. Upgrade Large Textures to 4× Smaller VRAM Compression
1. Lossless RGBA8 (`compress/mode=0`) consumes `4 bytes/pixel` on GPU (`2048×2048` = `16 MB` VRAM per texture!). Switching large illustrations, backdrops, and 3D textures to **VRAM Compressed (`compress/mode=2`)** drops GPU memory to `~1 byte/pixel` (`BPTC/S3TC` on desktop, `ETC2/ASTC` on mobile/web) — a **`4×` VRAM reduction** plus faster GPU cache fetches.
2. Enable `mipmaps/generate=true` on textures `> 1024px` to eliminate distant shimmering and improve texture cache locality when sprites scale down.

| Asset Class | Size Threshold | `compress/mode` | `mipmaps/generate` | GPU Format (Desktop / Mobile) |
|---|---|---|---|---|
| Backdrops, Portraits, Illustrations | `>= 512px` | `2` (VRAM Compressed) | `true` if `> 1024px` | `BPTC/S3TC` / `ETC2/ASTC` (`~4×` smaller) |
| 3D PBR Albedo / ORM / Normal | `>= 512px` | `2` (VRAM Compressed) | `true` | `BPTC/S3TC` / `ETC2/ASTC` |
| UI 9-Slice, Icons, Cursors, Fonts | Any | `0` (Lossless) | `false` | Whitelisted to keep 1px edges razor sharp |
| Pixel Art Sprites & Color LUTs | Any | `0` (Lossless) | `false` | Whitelisted to prevent block/color corruption |

3. Preview changes in `--dry-run` mode first so you can inspect the whitelist (`ui/`, `hud/`, `icons/`, `cursors/`, `fonts/`, `pixel/`, `9slice`, `lut`):

```bash
# Dry-run preview (makes zero disk changes)
python scripts/godot_import_vram_opt.py --root . --min-px 512 --mipmap-px 1024 --dry-run --json

# Apply compression & mipmap flags to eligible .import files
python scripts/godot_import_vram_opt.py --root . --min-px 512 --mipmap-px 1024 --apply --json > qa/vram_import_report.json
```

4. Ensure `project.godot` enables mobile/web GPU texture formats under `[rendering]` before re-importing:
   - `textures/vram_compression/import_etc2_astc=true` (required for Android/iOS/Web).
   - `textures/vram_compression/import_s3tc_bptc=true` (required for Windows/macOS/Linux).
5. Force Godot to re-bake compressed `.ctex` cache files cleanly:

```bash
godot --headless --path . --import --quit
```

### 3. Put Bloated Audio on an OGG Vorbis `q4` Diet
1. Scan `assets/audio/` for oversized `320kbps` MP3 files or multi-megabyte PCM `.wav` files (especially BGM, ambience, and long voice/SFX stems).
2. **Respect code-pinned WAV exceptions:** Before converting any `.wav` file, grep `scripts/`, `scenes/`, and `data/` for hardcoded `.wav` paths or low-latency procedural PCM loops (`AudioStreamWAV` sample-rate/loop manipulation). Keep those explicitly whitelisted `.wav` files intact.

| Audio Category | Source Typical Size | Target Format | Expected Reduction |
|---|---|---|---|
| BGM & Looping Ambience | `320kbps` MP3 / 16-bit WAV (`8–35 MB`) | OGG Vorbis `q4` (`~128kbps` VBR, `loop=true`) | `65–88%` smaller |
| Voice / Narrative / Long SFX | Uncompressed WAV (`1–6 MB`) | OGG Vorbis `q4` (mono if non-spatial) | `75–90%` smaller |
| Code-Pinned Ultra-Short UI/Impact WAV | `< 150 KB` WAV referenced as `AudioStreamWAV` | Keep `.wav` (whitelisted exception) | `0%` (zero latency / code safety) |

3. Transcode eligible heavy `.wav` and `320kbps` `.mp3` files to **OGG Vorbis `q4`** (`-c:a libvorbis -q:a 4`):

```bash
ffmpeg -y -i assets/audio/bgm/boss_theme.wav -c:a libvorbis -q:a 4 assets/audio/bgm/boss_theme.ogg
```

4. Update `assets/asset_manifest.json` / `audio_manifest.json` to reference the `.ogg` path, remove the superseded `.wav`/`.mp3` to the OS recycle bin (preserving source masters in `art/originals/audio/` if kept outside the build tree), and verify loop points (`loop=true` in `.ogg.import`) remain seamless.

## Verification Gate

```bash
# 1. Verify scanner self-tests and clean 0-orphan / 0-duplicate project state
python scripts/orphan_and_dup_scanner.py --self-test
python scripts/godot_import_vram_opt.py --self-test
python scripts/orphan_and_dup_scanner.py --root . --assets-dir assets --json > qa/orphan_dup_after.json

# 2. Assert 0 orphans and 0 duplicate groups remain
python -c "import json, pathlib, sys; r=json.loads(pathlib.Path('qa/orphan_dup_after.json').read_text(encoding='utf-8')); ok=(r.get('ok') and r['orphan_count']==0 and r['duplicate_group_count']==0); print('DIET_CLEAN:', ok, 'ORPHANS:', r['orphan_count'], 'DUPS:', r['duplicate_group_count']); sys.exit(0 if ok else 1)"

# 3. Verify visual quality (no severe banding) and measure VRAM drop safely off-screen (secondary monitor or -16000,-16000, always_on_top=false)
godot --path . --position -16000,-16000 --no-focus --audio-driver Dummy \
  --script scripts/godot_headless_harness/perf_probe.gd -- \
  --out=qa/perf_after_vram_diet.json
```

**PASS Criteria:**
- `orphan_count == 0` and `duplicate_group_count == 0` in `qa/orphan_dup_after.json`.
- `texture_mem_mb` in `qa/perf_after_vram_diet.json` drops significantly (typically `50–75%` VRAM reduction on texture-heavy games).
- Offscreen visual inspection (`gsk-offscreen-visual-tap-qa`) confirms crisp UI/pixel icons and zero severe gradient banding.
- Every audio cue in `audio_manifest.json` plays cleanly with zero missing-file errors and zero broken `.wav` code references.

## Safety Guardrails

- **Never delete files blindly:** `orphan_and_dup_scanner.py` is strictly read-only; always verify dynamic string patterns and move confirmed dead files to the OS recycle bin.
- **Never VRAM-compress pixel art, LUTs, or sharp 9-slice UI borders:** Block compression smears 1px outlines and corrupts color lookup tables; keep them in the `--exclude` whitelist.
- **Never overwrite source masters** in `art/originals/`; perform all OGG conversions and texture edits only on runtime `assets/`.

## Lessons

| Date | Failure Mode Observed | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2025-10 | 42 unused prototype PNGs and 11 duplicate icon copies added 94 MB to a mobile APK. | Run `orphan_and_dup_scanner.py` before every release build to enforce 0 orphans and 0 SHA-256 duplicates. | CI verification gate asserts `orphan_count == 0` and `duplicate_group_count == 0`. |
| 2025-11 | Large 2048px painted backdrops left at `compress/mode=0` exhausted 512 MB VRAM on budget Android phones. | Upgrade non-UI textures `>= 512px` to `compress/mode=2` (`BPTC/ETC2/ASTC`) and enable mipmaps above `1024px`. | `godot_import_vram_opt.py --apply` + `import_etc2_astc=true` check. |
| 2025-12 | Batch-converting all `.wav` files to `.ogg` broke a rhythmic hit-combo script pinned explicitly to `AudioStreamWAV` byte buffers. | Grep for `.wav` literal pins and `AudioStreamWAV` casts before transcoding; whitelist pinned WAVs. | Audio manifest validator verifies 100% referenced paths exist post-diet. |
| 2026-01 | Compressing a `256x16` color-grading LUT with BPTC/S3TC introduced severe posterization artifacts. | Exclude `lut`, `ui/`, `icons/`, and `pixel/` from VRAM block compression by default. | `DEFAULT_SKIP_TOKENS` whitelist inside `godot_import_vram_opt.py`. |
