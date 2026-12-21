---
name: gsk-ad-trailer-director-qc
chapter: "08_marketing_ads_social"
description: >-
  Directs, renders, and quality-checks dual-line game trailers and user
  acquisition (UA) video creatives across Store-safe authentic gameplay and
  Hype cinematic pipelines. Activates when producing Steam/App Store trailers,
  9:16 vertical ad creatives, beat-synced EDL edits, or 5-variant A/B hook
  batches. Does not handle social platform publishing or release vaulting (see
  gsk-ad-vault-multiplatform-pub).
---

# Game Trailer & UA Ad Creative Director + QC Gate

## Chapter & Gate Contract

- **Chapter:** `08_marketing_ads_social`
- **Upstream Prerequisites:**
  - Playable build (Godot or Web) with deterministic offscreen capture scenes and polished audio/VFX.
  - `assets/manifest.json` documenting third-party and AI 3D/2D asset licenses and `blocked_regions`.
  - Approved creative brief specifying line (`Store-safe` vs `Hype`), aspect ratios (`16:9`, `9:16`, `1:1`), and target campaign regions.
- **Mandatory Outputs (Gate Artifacts):**
  - Reviewed `<60s` zero-quota Animatic draft signed off before heavy 3D/video renders.
  - Beat-synced `edl.json` timeline plus mastered MP4 creatives (`-14` LUFS YouTube/Steam or `-16` LUFS Mobile/Reels).
  - 5 A/B opening hook variants (`_hookA` through `_hookE`) sharing the mastered body/CTA.
  - Visual QC report (`qc.html`) with `0–100` attraction score, platform safe-zone overlays, and Store-safe / regional AI-license verdicts.

## 3-Tier Execution Adapter

Query available video, 3D, and motion-reference capabilities before selecting the render pipeline:

```bash
python adapters/detect_env.py --capability ad_video --json
python adapters/detect_env.py --capability blender --json
python adapters/detect_env.py --capability motion_ref --json
```

- **Tier A (Configured Studio Pipeline):** Uses the `ad_video` module (`python -m adsvid` resolved via `detect_env.py --capability ad_video --json`) combining offscreen Godot capture, Blender 5.1 EEVEE RGBA 3D shots, `motion_ref` clips, 44 Remotion FX templates, and automated `qc.html` generation.
- **Tier B (Open CLI Stack — Remotion + FFmpeg):** Uses Remotion (`npx remotion render`) for motion graphics, kinetic captions, and HUD callouts paired with `ffmpeg` (`loudnorm`, `xfade`, `overlay`) and Blender CLI (`blender -b -P render_shot.py`) for 3D hero shots.
- **Tier C (Zero-Dependency Fallback — Godot Capture + FFmpeg):** Captures deterministic gameplay directly via Godot `--write-movie` (AVI/PNG sequence) and assembles cuts, crossfades, text cards, and broadcast loudness normalization with pure `ffmpeg` filtergraphs.

## Step-by-Step Procedure

### 1. Enforce the Dual-Line Creative Contract (`Store-safe` vs `Hype`)
Declare the creative line explicitly inside `edl.json` before capturing a single frame:

```json
{
  "campaign_id": "launch_q3",
  "line": "store_safe",
  "aspect": "9:16",
  "bpm": 128,
  "target_lufs": -16,
  "target_regions": ["US", "EU", "UK", "JP"],
  "shots": [
    { "id": "s01", "source_type": "godot_capture", "beat_in": 0, "beat_out": 8 }
  ]
}
```

- **`Store-safe` Line (App Store, Google Play, Steam Store Page):**
  - MUST consist of **100% authentic in-game capture** (real gameplay mechanics, real UI, real camera).
  - Any non-gameplay cinematic, pre-rendered fake UI, or external AI-video clip referenced in a `Store-safe` EDL triggers an immediate **RED QC ERROR** blocking export.
- **`Hype` Line (Paid UA / Social Discovery — TikTok, Reels, Shorts):**
  - Combines high-impact offscreen Godot gameplay capture, Blender 5.1 EEVEE RGBA 3D hero shots, optional `motion_ref` clips, and up to 44 Remotion FX overlays (kinetic captions, hit-stop zoom, damage callouts, beat flashes, CTA end-cards).
  - Still transitions into real gameplay within the first 5–8 seconds to protect install-to-D1 retention and ad-policy compliance.

### 2. Build a `<60s` Zero-Quota Animatic First
Never burn GPU hours, cloud render credits, or Blender Cycles/EEVEE cycles before locking rhythm:
1. Author `edl.json` with exact beat markers derived from the BGM BPM, shot durations, aspect ratio, SFX cues, and caption strings.
2. Render a fast low-res Animatic (`<= 60s` wall-clock time, storyboard/greybox cards + temp BGM) to verify thumb-stop pacing and readability.
3. Obtain explicit human/director sign-off on the Animatic before kicking off full-resolution captures and 3D renders.

### 3. Produce the 5 A/B Opening Hook Variants (`_hookA`..`_hookE`)
Keep the core body and CTA end-card identical (`seconds 3.5–25.0`) while swapping the first `0.0–3.5s` hook across 5 proven UA psychological angles:

| Suffix | Hook Angle | 0.0–3.5s Creative Blueprint | Primary Metric Targeted |
|---|---|---|---|
| `_hookA` | Fail / Near-Miss | Unmistakable split-second mistake triggering dramatic collapse ("Don't break THAT tile!") | 3s thumb-stop rate |
| `_hookB` | Direct Challenge | Quantified skill dare ("Only 4% survive Wave 10 without upgrading towers") | Comment & click CTR |
| `_hookC` | Before / After | Crisp split-screen or beat wipe from Lv.1 starter shack to Lv.99 fortress | Progression curiosity |
| `_hookD` | Micro-Drama | 3-second visual tension spike (peaceful camp swarmed by towering boss) | Watch-time retention |
| `_hookE` | Satisfying ASMR | Tactile chain-reaction combo, crunching SFX, and rhythmic loot burst on-beat | Replay & completion rate |

### 4. Beat-Synced Editing & Broadcast Audio Mastering
- Snap hard cuts, camera zoom punches, and Remotion FX bursts to `edl.json` beat timestamps (`+-33ms` tolerance at 30/60 FPS).
- Master stereo audio via two-pass FFmpeg `loudnorm`:

```bash
# Mobile 9:16 UA master (-16 LUFS, -1.0 dBTP)
ffmpeg -i raw_mix.mp4 -af "loudnorm=I=-16:TP=-1.0:LRA=7" -c:v copy -c:a aac -b:a 192k master_9x16.mp4

# YouTube / Steam 16:9 trailer master (-14 LUFS, -1.0 dBTP)
ffmpeg -i raw_mix_16x9.mp4 -af "loudnorm=I=-14:TP=-1.0:LRA=7" -c:v copy -c:a aac -b:a 192k master_16x9.mp4
```

- Duck BGM `-4 to -6 dB` under voiceover or signature gameplay impacts so feedback cuts cleanly through small phone speakers.

### 5. Visual, Safe-Zone & Regional License QC (`qc.html`)
Generate an inspectable `qc.html` report containing frame contact sheets, safe-zone overlays, and automated hard-gate verdicts:
- **Attraction Score (`0–100`):** Weighted rubric across 5 dimensions (release bar `>= 75/100`):
  - `0–25 pts`: 3-second visual hook contrast & immediate motion readability.
  - `0–20 pts`: Beat-sync cut precision & dead-air avoidance (`0` static gaps `> 1.2s`).
  - `0–20 pts`: Mobile thumbnail legibility & high-contrast caption hierarchy.
  - `0–20 pts`: Audio dynamics, SFX punch, and LUFS compliance.
  - `0–15 pts`: Clear game logo + store CTA end-card.
- **Platform Safe-Zone Overlays:** Draw UI danger zones in `qc.html` and hard-fail any caption or logo crossing unsafe margins:

| Platform / Aspect | Top Margin | Bottom Margin | Right Rail | Safe Action Box |
|---|---|---|---|---|
| TikTok (`9:16`) | `12%` | `22%` | `16%` | `x: 6%–84%`, `y: 12%–78%` |
| Instagram / FB Reels (`9:16`) | `14%` | `20%` | `15%` | `x: 6%–85%`, `y: 14%–80%` |
| YouTube Shorts (`9:16`) | `10%` | `20%` | `14%` | `x: 6%–86%`, `y: 10%–80%` |
| Steam / YouTube (`16:9`) | `5%` | `10%` | `5%` | `x: 5%–95%`, `y: 5%–90%` |

- **Store-Safe Integrity Check:** Red hard-fail if `line == "store_safe"` contains any non-gameplay `source_type`.
- **Regional AI-License Gate:** Cross-check every 3D/visual asset in `edl.json` against `assets/manifest.json` `blocked_regions` (blocking region-restricted 3D outputs from EU/UK/KR ad sets).

### 6. Automated Pre-Delivery Probe
Verify technical spec compliance on every exported hook variant before handoff to `gsk-ad-vault-multiplatform-pub`:

```bash
ffprobe -v error -select_streams v:0 -show_entries stream=width,height,r_frame_rate,codec_name -of json exports/trailer_9x16_hookA.mp4
```

## Safety Boundaries

- Never submit a `Hype` creative with pre-rendered non-gameplay footage to App Store or Google Play Store preview slots.
- Never upscale or resize untouched master key-art files in-place; always export working derivatives for video overlays.
- Always honor regional asset license blocks (`blocked_regions`) per target campaign geo before publishing.

## Verification Gate

1. `qc.html` exists, opens cleanly, reports `0` Red QC errors, and scores Attraction `>= 75/100`.
2. `ffprobe` confirms exact target resolution (`1080x1920` or `1920x1080`), constant `30`/`60` FPS, H.264/AAC codec, and integrated loudness within `+-1.0 LU` of `-14`/`-16 LUFS`.
3. All 5 hook variants (`_hookA.mp4` .. `_hookE.mp4`) exist with non-zero byte size, distinct opening 3 seconds, and zero text clipped by safe-zone overlays.
4. For `Store-safe` exports, `100%` of shots resolve to authentic in-game capture URIs.

## Lessons

| Date | Failure Mode Observed | Prevention Rule | Enforcing Mechanism |
|---|---|---|---|
| Baseline | Rendering full Blender EEVEE shots before checking pacing wasted hours when the hook dragged at 2.5s. | Always produce and approve a `<60s` zero-quota Animatic from `edl.json` before full-res rendering. | Step 2 Animatic Gate |
| Baseline | Mobile ad captions overlapped TikTok/Reels right-hand like/share rail and bottom description bar. | Overlay platform safe-zone guides in `qc.html` and reject any caption bounding box crossing unsafe margins. | Safe-zone check in `qc.html` |
| Baseline | A pre-rendered Blender hype clip slipped into an App Store preview trailer, causing store review rejection. | Tag every source clip with provenance (`godot_capture` vs `hype_3d`) and trigger a Red QC Error if non-gameplay appears in `Store-safe`. | Dual-line QC validator |
| Baseline | Unnormalized trailer audio clipped harshly on phone speakers while voiceover was buried under BGM. | Apply two-pass FFmpeg `loudnorm` (`-14`/`-16 LUFS`, `-1.0 dBTP`) with ducked BGM on every final export. | Step 4 `ffprobe`/LUFS gate |
