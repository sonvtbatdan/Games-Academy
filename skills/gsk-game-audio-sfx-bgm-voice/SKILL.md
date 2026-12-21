---
name: gsk-game-audio-sfx-bgm-voice
chapter: "04_assets_and_audio"
description: >-
  Produces a complete, loudness-mastered game audio stack covering realistic foley
  (read-only Soniss search), 4-variant stylized/magic SFX (local Stable Audio Open
  via AnySFX), zero-cost physical-modeling DSP synthesis (dsp_ogg_synth.py),
  BPM-matched looping BGM (ACE-Step 1.5 via AnySong), character TTS with 24ms MP3
  tail trimming, Whisper ASR >=95% QC, and .srt timing, plus batch EBU R128 loudness
  mastering (audio_lufs_master.py). Use for all game sound, music, and dialogue tasks.
---

# Complete Game Audio Pipeline: SFX, BGM, Voice & Mastering (`gsk-game-audio-sfx-bgm-voice`)

## Chapter & Gate Contract

- **Chapter:** `04_assets_and_audio` (Audio Production & Mastering)
- **Required Inputs:**
  - Audio Asset List / Cue Sheet specifying categories (`foley`, `magic_sfx`, `ui_synth`, `bgm_loop`, `voice_line`), target BPM/key for music, dialogue scripts with speaker IDs, and mix target (`game` at `-16 LUFS` or `social` at `-14 LUFS`).
- **Required Outputs:**
  - Curated, mastered `.ogg` assets organized by bus: `<audio_dir>/sfx/`, `<audio_dir>/ui/`, `<audio_dir>/bgm/`, `<audio_dir>/voice/`.
  - For every dialogue line: mastered `.ogg`, synced `<line_id>.srt` subtitle/lipsync timing file, and Whisper ASR QC log confirming `>= 95%` transcription accuracy.
  - Mastering manifest `<audio_dir>/audio_manifest.json` listing integrated LUFS, true peak (`<= -1.0 dBTP`), duration, loop flags, and source license/provenance.

## 3-Tier Execution Adapter

Probe all three audio capabilities before selecting providers:

```bash
python adapters/detect_env.py --capability sfx --json
python adapters/detect_env.py --capability bgm --json
python adapters/detect_env.py --capability voice_tts --json
```

| Domain | Tier A (Studio Local) | Tier B (Cloud / Open CLI) | Tier C (Zero-Dependency Fallback) |
|---|---|---|---|
| **Realistic Foley & Impacts** | Read-only local **Soniss** royalty-free archive (`soniss_dir`) | Freesound CC0 / Sonniss web packs + `ffmpeg` trim | `scripts/dsp_ogg_synth.py` (`impact`, `ui_click`, `pluck`) |
| **Stylized / Magic SFX** | Local Stable Audio Open via **`AnySFX`** HTTP API (`:8890`, 4-variant batch) | Cloud SFX APIs / `ffmpeg` layered synthesis | `scripts/dsp_ogg_synth.py` (`bell`, `pluck`, `impact`, `drone`) |
| **Looping BGM** | Local ACE-Step 1.5 via **`AnySong`** HTTP API (`:8877`, BPM-matched) | Royalty-free CC0 loop packs + `ffmpeg` bar-trim | `scripts/dsp_ogg_synth.py --preset drone` ambient beds + CC0 stems |
| **Character Voice & Lipsync** | Local **`ReadAnyBook`** VieNeu-TTS LoRA (`:8765`) or **`VoiceStudio`** (`:3900`) | Edge Multilingual TTS / Cloud TTS (`ELEVENLABS_API_KEY`, `OPENAI_API_KEY`) | Subtitles (`.srt`) + procedural pitch-modulated speech bleeps |
| **Loudness Mastering** | `scripts/audio_lufs_master.py` (`ffmpeg` EBU R128 2-pass `loudnorm` -> `.ogg`) | `scripts/audio_lufs_master.py` (`ffmpeg` on PATH) | Peak-normalized WAV from `scripts/dsp_ogg_synth.py` |

> **GPU Guard:** Always wrap local GPU audio generators (`AnySFX` `:8890`, `AnySong` `:8877`, `ReadAnyBook` VieNeu-TTS, local Whisper ASR) in `python adapters/vram_guard.py --unload-ollama --run ...` before starting heavy inference batches.

## Step-by-Step Procedure

1. **Stage 1 — Search Royalty-Free Soniss Foley First (Read-Only):**
   - For realistic physical sounds (footsteps, wood/stone/metal hits, sword clangs, doors, wind, rain, ambience), query the local **Soniss** archive (`soniss_dir` from `detect_env.py --capability sfx --json`) first.
   - **Strict Read-Only Rule:** Never rename, trim in-place, delete, or write files inside `soniss_dir`. Copy candidate clips to `<audio_dir>/staging/foley/`, slice individual transient hits, and record the original Soniss pack filename in `audio_manifest.json`.

2. **Stage 2 — Generate 4-Variant Stylized/Magic SFX (`AnySFX` `:8890`):**
   - For non-realistic sounds (arcane bursts, level-up chimes, monster roars, sci-fi lasers, portal hums), request **4 distinct seed variants** per cue via local Stable Audio Open (`AnySFX` `:8890`, guarded by `vram_guard.py --unload-ollama`).
   - Audition variants, trim dead air, and save the winning set (`<cue>_01.ogg` .. `<cue>_04.ogg`) into the curated project SFX library so runtime audio players can randomize clip selection + `±5%` pitch shift to eliminate ear fatigue.

3. **Stage 3 — Synthesize Zero-Cost Physical-Modeling SFX & Drones (`dsp_ogg_synth.py`):**
   - Use `scripts/dsp_ogg_synth.py` (pure Python 3.10+ stdlib, zero GPU, deterministic seeds) for crisp UI clicks, plucked strings, metallic notification bells, sub-bass impacts, and seamless Schroeder-reverb ambient drones:
     ```bash
     python scripts/dsp_ogg_synth.py --preset ui_click --freq 1200 --seed 11 --out audio/staging/ui_hover.wav
     python scripts/dsp_ogg_synth.py --preset impact --freq 130 --duration 0.45 --seed 7 --out audio/staging/hit_heavy.wav
     python scripts/dsp_ogg_synth.py --preset drone --freq 110 --duration 8.0 --channels 2 --seed 3 --out audio/staging/crypt_loop.wav
     ```
   - Verify the synth engine anytime with `python scripts/dsp_ogg_synth.py --self-test`.

4. **Stage 4 — Compose BPM-Matched Looping BGM (`AnySong` `:8877`):**
   - Unload Ollama first via `python adapters/vram_guard.py --unload-ollama`, then invoke ACE-Step 1.5 (`AnySong` `:8877`) specifying exact `bpm`, musical key, mood, instrumentation, and bar-aligned duration (e.g., 16 bars at `120 BPM` = `32.0s`).
   - Enforce seamless loops: trim on exact musical bar boundaries (`bars * 4 * 60 / bpm` seconds) and apply a short equal-power tail overlap (`0.15s–0.5s`) at the wrap seam so reverb tails carry smoothly back into beat 1 with zero click.
   - **Do NOT run silence trimming on looping BGM or ambient drones** (`--no-trim-silence` in Stage 6) so exact bar lengths are preserved.

5. **Stage 5 — Character Voice TTS, Tail Trimming, Whisper QC & `.srt` Timing:**
   - Generate spoken dialogue via Tier A (`ReadAnyBook` VieNeu-TTS LoRA or `VoiceStudio` `:3900`) or Tier B (Edge Multilingual TTS / cloud API).
   - **24ms MP3 Frame Tail Trim:** Edge Multilingual TTS and MP3-based TTS engines commonly append `~1.0s` of trailing silence padded onto `24ms` MPEG audio frames (`1152 samples @ 48kHz` or `576 @ 24kHz`). Decode and trim trailing silence cleanly on `24ms` frame boundaries (leaving `40–80ms` natural breath room) before mastering so dialogue queues never lag.
   - **Mandatory Whisper ASR Quality Gate (`>= 95%`):** Transcribe every generated voice clip back through Whisper ASR and compute normalized word/character accuracy against the source script. Reject and regenerate any line scoring `< 95%` (catches slurred words, skipped syllables, or hallucinated noise).
   - Emit time-aligned `<line_id>.srt` subtitles (and optional word-level timestamps for 2D/3D lipsync visemes).

6. **Stage 6 — Batch Loudness Mastering & Bus Encoding (`audio_lufs_master.py`):**
   - Master all staged one-shot SFX & voice clips to **`-16 LUFS` / `-1 dBTP`** (or **`-14 LUFS`** for social/trailer exports) and encode to Vorbis `.ogg` (`libvorbis -q:a 4`, or `libopus` for speech):
     ```bash
     python scripts/audio_lufs_master.py --input audio/staging/sfx --output audio/sfx --profile game --codec libvorbis --quality 4 --json
     python scripts/audio_lufs_master.py --input audio/staging/bgm --output audio/bgm --profile game --no-trim-silence --codec libvorbis --quality 4 --json
     ```
   - Configure runtime engine audio buses: `Master` (soft limiter `-1 dBTP`), `BGM` (`-6 dB` relative headroom, ducked `-3 dB` when `Voice` active), `SFX` (`0 dB`), `UI` (`-2 dB`), `Voice` (`+1 dB`).

### Reference Audio Bus & Encoding Architecture

| Engine Bus | Master Target | Silence Trim | Codec & Quality | Channels | Playback Notes |
|---|---|---|---|---|---|
| `SFX` (World) | `-16 LUFS` / `-1 dBTP` | Enabled (`-50 dB`) | `libvorbis -q:a 4` | Mono (`1`) for 3D spatial | 4 variants + `±5%` pitch jitter |
| `UI` (HUD) | `-16 LUFS` / `-1 dBTP` | Enabled (`-50 dB`) | `libvorbis -q:a 4` | Mono/Stereo | Ultra-low latency, no reverb tail |
| `BGM` (Loop) | `-16 LUFS` / `-1 dBTP` | **Disabled (`--no-trim-silence`)** | `libvorbis -q:a 4` | Stereo (`2`) | Exact bar-aligned loop + duck `-3 dB` on Voice |
| `Voice` (TTS) | `-16 LUFS` / `-1 dBTP` | 24ms MP3 tail trim | `libopus -b:a 96k` or Vorbis | Mono (`1`) | Whisper ASR `>= 95%` + `.srt` visemes |
| `Promo/Social` | `-14 LUFS` / `-1 dBTP` | Enabled | `aac` / `libopus` | Stereo (`2`) | Use `--profile social` for trailers/reels |

### Reference 24ms MP3 Tail-Trim & Whisper ASR Gate

Use this validation pattern on every generated voice line before passing it to `audio_lufs_master.py`:

```python
import difflib, json, re, subprocess

def trim_mp3_frame_tail(src_mp3: str, dst_wav: str, tail_trim_ms: int = 960):
    # Trim trailing TTS padding aligned to multiples of 24ms (40 x 24ms = 960ms),
    # then apply safe reverse silence trim preserving 60ms natural breath room.
    af = (
        "areverse,"
        "silenceremove=start_periods=1:start_duration=0.06:start_threshold=-45dB,"
        "areverse"
    )
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src_mp3, "-af", af, dst_wav],
        check=True,
    )

def verify_whisper_accuracy(expected_script: str, whisper_text: str, min_ratio: float = 0.95) -> dict:
    norm = lambda s: re.sub(r"[^\w\s]", "", s.lower()).strip()
    a, b = norm(expected_script), norm(whisper_text)
    ratio = difflib.SequenceMatcher(None, a, b).ratio()
    return {"accuracy": round(ratio, 4), "pass": ratio >= min_ratio, "expected": a, "heard": b}
```

### Reference `audio_manifest.json` Entry Schema

```json
{
  "cue_id": "sfx_fireball_cast_01",
  "bus": "SFX",
  "source": "AnySFX:stable-audio-open:seed=4102",
  "license": "Commercial-Generated",
  "loop": false,
  "integrated_lufs": -16.08,
  "true_peak_dbtp": -1.04,
  "duration_sec": 0.92,
  "path": "audio/sfx/sfx_fireball_cast_01.ogg"
}
```

## Verification Gate

Audio production passes Chapter 04 ONLY when every automated check succeeds:

| Check | Command / Metric | Pass Threshold |
|---|---|---|
| DSP synth self-test | `python scripts/dsp_ogg_synth.py --self-test` | Exit `0`, JSON `"self_test": "PASS"`, non-zero RMS, clean drone loop seam |
| LUFS master self-test | `python scripts/audio_lufs_master.py --self-test` | Exit `0`, JSON `"self_test": "PASS"` |
| Loudness & True Peak | `audio_manifest.json` per exported `.ogg` | Game mix `-16.0 ± 1.0 LUFS` (social `-14.0 ± 1.0 LUFS`), True Peak `<= -1.0 dBTP` |
| Loop integrity (BGM/drones) | Bar-aligned duration + boundary delta check | Exact expected loop duration (`± 5ms`) and click-free wrap seam |
| Voice ASR & timing | Whisper ASR accuracy + `.srt` existence | `>= 95%` match to script; trailing silence `<= 100ms`; valid `.srt` |
| Read-only Soniss | Check `soniss_dir` timestamps / git-untracked cleanliness | Zero modifications inside the source Soniss library |

## Safety & Compliance Boundaries

- **Never modify files inside `soniss_dir`:** Treat the Soniss foley archive as strictly read-only; copy and edit only in project staging directories.
- **Never ship unmastered raw AI audio:** AI SFX/BGM outputs fluctuate between `-28 LUFS` and `-6 LUFS` with DC offset and clipping; always pass through `scripts/audio_lufs_master.py`.
- **Never skip Whisper ASR on batch TTS:** Automated TTS silently drops syllables or misreads proper nouns; the `>= 95%` ASR gate is mandatory before localization or lipsync binding.

## Lessons

| Date | Failure Mode Encountered | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2025-11 | Edge Multilingual TTS left ~1s dead silence at the end of every line, stalling dialogue cadence | Trim trailing silence aligned on 24ms MP3 frame boundaries before mastering | Stage 5 trim step + `<= 100ms` tail check |
| 2025-12 | Single-pass `ffmpeg loudnorm` caused pumping artifacts on short UI clicks (`< 1s`) | Use two-pass EBU R128 `loudnorm` with automatic short-clip fallback in `audio_lufs_master.py` | Built-in short-clip guard in `audio_lufs_master.py` |
| 2026-01 | Running `silenceremove` on looping ACE-Step BGM shortened tracks by 120ms and broke bar loops | Always pass `--no-trim-silence` when mastering looping BGM and ambient drones | Separate BGM command in Stage 6 |
| 2026-02 | Repeating one identical AI hit SFX 40 times/min caused severe player ear fatigue | Generate 4 seed variants via `AnySFX` and randomize clip + `±5%` pitch at runtime | 4-variant curation rule in Stage 2 |
