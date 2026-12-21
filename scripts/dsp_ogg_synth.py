#!/usr/bin/env python3
"""Zero-dependency procedural DSP synthesizer for game SFX & seamless drones.

Uses only the Python 3.10+ standard library (math, wave, struct, random,
subprocess) to synthesize deterministic 44.1 kHz mono/stereo WAV assets and
optionally encode to .ogg when ffmpeg is available on PATH.

Presets:
  - pluck    : Karplus-Strong physical-modeling plucked string
  - bell     : Inharmonic metallic chime with modal decay
  - impact   : Pitch-swept sub-bass thump + filtered noise burst
  - ui_click : Crisp tactile high-Q micro-transient tick
  - drone    : Seamless equal-power crossfaded Schroeder-reverb ambient loop

Usage:
  python scripts/dsp_ogg_synth.py --preset ui_click --out click.wav
  python scripts/dsp_ogg_synth.py --preset drone --duration 6.0 --channels 2 --out loop.ogg
  python scripts/dsp_ogg_synth.py --self-test
"""
from __future__ import annotations

import argparse
import json
import math
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

DEFAULT_SR = 44100

PRESET_DEFAULTS: Dict[str, Dict[str, float | int]] = {
    "pluck": {"duration": 1.2, "freq": 220.0, "channels": 1},
    "bell": {"duration": 1.8, "freq": 523.25, "channels": 1},
    "impact": {"duration": 0.45, "freq": 130.0, "channels": 1},
    "ui_click": {"duration": 0.06, "freq": 1350.0, "channels": 1},
    "drone": {"duration": 4.0, "freq": 110.0, "channels": 2},
}


def _dc_block(samples: List[float], r: float = 0.995) -> List[float]:
    """Remove DC offset using a first-order high-pass filter."""
    out = [0.0] * len(samples)
    x_prev = 0.0
    y_prev = 0.0
    for i, x in enumerate(samples):
        y = x - x_prev + r * y_prev
        out[i] = y
        x_prev = x
        y_prev = y
    return out


def _apply_fade(samples: List[float], fade_in_samples: int, fade_out_samples: int) -> None:
    """Apply click-free linear/cosine fades in place."""
    n = len(samples)
    fi = min(fade_in_samples, n // 2)
    fo = min(fade_out_samples, n // 2)
    for i in range(fi):
        samples[i] *= 0.5 * (1.0 - math.cos(math.pi * i / max(1, fi)))
    for i in range(fo):
        idx = n - 1 - i
        samples[idx] *= 0.5 * (1.0 - math.cos(math.pi * i / max(1, fo)))


def _normalize_channels(channels: List[List[float]], peak_db: float = -1.0) -> List[List[float]]:
    """Peak-normalize all channels jointly to peak_db dBFS."""
    target_peak = 10.0 ** (peak_db / 20.0)
    peak = 0.0
    for ch in channels:
        for s in ch:
            a = abs(s)
            if a > peak:
                peak = a
    if peak <= 1e-12:
        return channels
    gain = target_peak / peak
    return [[max(-1.0, min(1.0, s * gain)) for s in ch] for ch in channels]


def _synth_pluck_mono(duration: float, freq: float, sr: int, rng: random.Random) -> List[float]:
    """Karplus-Strong plucked string with damped averaging filter."""
    n = max(1, int(round(duration * sr)))
    period = max(4, int(round(sr / max(30.0, freq))))
    # Band-limited noise burst excitation
    ring = [rng.uniform(-1.0, 1.0) for _ in range(period)]
    # Smooth initial burst slightly so it sounds organic rather than harsh
    for _ in range(2):
        prev = ring[-1]
        for i in range(period):
            cur = ring[i]
            ring[i] = 0.5 * (cur + prev)
            prev = cur

    decay = 0.9965 if freq < 400.0 else 0.9945
    out = [0.0] * n
    idx = 0
    for i in range(n):
        cur = ring[idx]
        nxt = ring[(idx + 1) % period]
        out[i] = cur
        # Karplus-Strong two-point low-pass feedback
        ring[idx] = decay * 0.5 * (cur + nxt)
        idx = (idx + 1) % period

    out = _dc_block(out)
    _apply_fade(out, int(0.002 * sr), int(0.04 * sr))
    return out


def synth_pluck(duration: float, freq: float, sr: int, channels: int, seed: int) -> List[List[float]]:
    rng_l = random.Random(seed)
    left = _synth_pluck_mono(duration, freq, sr, rng_l)
    if channels == 1:
        return [left]
    rng_r = random.Random(seed + 101)
    right = _synth_pluck_mono(duration, freq * 1.003, sr, rng_r)
    return [left, right]


def synth_bell(duration: float, freq: float, sr: int, channels: int, seed: int) -> List[List[float]]:
    """Inharmonic metallic chime via modal additive synthesis."""
    rng = random.Random(seed)
    n = max(1, int(round(duration * sr)))
    # Classic bronze/metallic bell partial ratios, amplitudes, and decay rates
    partials: Sequence[Tuple[float, float, float]] = (
        (1.000, 1.00, 1.35),
        (2.000, 0.62, 1.95),
        (2.404, 0.50, 2.60),
        (2.997, 0.36, 3.20),
        (4.198, 0.25, 4.40),
        (5.430, 0.17, 5.80),
        (6.810, 0.11, 7.50),
    )
    two_pi = 2.0 * math.pi
    inv_sr = 1.0 / sr

    def _render_channel(detune_mul: float, ch_rng: random.Random) -> List[float]:
        buf = [0.0] * n
        phases = [ch_rng.uniform(0.0, two_pi) for _ in partials]
        # Short metallic strike transient (first 12ms)
        strike_n = min(n, int(0.012 * sr))
        for i in range(strike_n):
            t = i * inv_sr
            env = math.exp(-t * 320.0)
            buf[i] += 0.35 * env * ch_rng.uniform(-1.0, 1.0)

        for idx, (ratio, amp, decay_rate) in enumerate(partials):
            f_a = freq * ratio * detune_mul
            f_b = f_a * (1.0 + 0.0018 * (1 + (idx % 3)))
            if f_a >= sr * 0.45:
                continue
            w_a = two_pi * f_a * inv_sr
            w_b = two_pi * f_b * inv_sr
            p_a = phases[idx]
            p_b = phases[idx] * 0.5
            k = decay_rate * inv_sr
            for i in range(n):
                env = math.exp(-k * i)
                buf[i] += amp * env * (0.65 * math.sin(w_a * i + p_a) + 0.35 * math.sin(w_b * i + p_b))
        _apply_fade(buf, int(0.0015 * sr), int(0.06 * sr))
        return buf

    left = _render_channel(1.0, rng)
    if channels == 1:
        return [left]
    right = _render_channel(1.0015, random.Random(seed + 202))
    return [left, right]


def synth_impact(duration: float, freq: float, sr: int, channels: int, seed: int) -> List[List[float]]:
    """Punchy sub-thump with pitch drop + low-pass filtered noise burst."""
    n = max(1, int(round(duration * sr)))
    inv_sr = 1.0 / sr
    two_pi = 2.0 * math.pi

    def _render_channel(ch_rng: random.Random, tone_offset: float) -> List[float]:
        buf = [0.0] * n
        phase = 0.0
        lp_state = 0.0
        lp_state2 = 0.0
        start_f = max(60.0, freq + tone_offset)
        end_f = max(28.0, start_f * 0.28)
        for i in range(n):
            t = i * inv_sr
            # Exponential pitch sweep for punchy body thump
            inst_f = end_f + (start_f - end_f) * math.exp(-t * 28.0)
            phase += two_pi * inst_f * inv_sr
            sub_env = math.exp(-t * 11.5)
            sub = math.sin(phase) * sub_env

            # Filtered noise crunch with dynamic cutoff sweep
            noise = ch_rng.uniform(-1.0, 1.0)
            cutoff = 0.08 + 0.52 * math.exp(-t * 22.0)
            lp_state += cutoff * (noise - lp_state)
            lp_state2 += cutoff * (lp_state - lp_state2)
            noise_env = math.exp(-t * 18.0)

            # Sharp initial transient snap
            click_env = math.exp(-t * 180.0)
            click = math.sin(two_pi * 920.0 * t) * click_env

            sample = 0.85 * sub + 0.65 * lp_state2 * noise_env + 0.25 * click
            # Soft tanh saturation for perceived punch
            buf[i] = math.tanh(sample * 1.45)

        buf = _dc_block(buf)
        _apply_fade(buf, int(0.001 * sr), int(0.03 * sr))
        return buf

    left = _render_channel(random.Random(seed), 0.0)
    if channels == 1:
        return [left]
    right = _render_channel(random.Random(seed + 303), 1.5)
    return [left, right]


def synth_ui_click(duration: float, freq: float, sr: int, channels: int, seed: int) -> List[List[float]]:
    """Crisp tactile UI micro-tick combining resonant chirp and damped impulse."""
    n = max(1, int(round(duration * sr)))
    inv_sr = 1.0 / sr
    two_pi = 2.0 * math.pi

    def _render_channel(ch_rng: random.Random, detune: float) -> List[float]:
        buf = [0.0] * n
        phase = 0.0
        lp = 0.0
        f0 = max(400.0, freq * detune)
        for i in range(n):
            t = i * inv_sr
            # Downward micro-chirp gives tactile wooden/glass snap
            inst_f = f0 * (0.55 + 0.45 * math.exp(-t * 190.0))
            phase += two_pi * inst_f * inv_sr
            tone_env = math.exp(-t * 110.0)
            tone = math.sin(phase) * tone_env + 0.35 * math.sin(2.0 * phase) * math.exp(-t * 180.0)

            imp = ch_rng.uniform(-1.0, 1.0)
            lp += 0.45 * (imp - lp)
            imp_env = math.exp(-t * 340.0)
            buf[i] = 0.8 * tone + 0.35 * lp * imp_env

        buf = _dc_block(buf)
        _apply_fade(buf, max(4, int(0.0005 * sr)), max(16, int(0.008 * sr)))
        return buf

    left = _render_channel(random.Random(seed), 1.0)
    if channels == 1:
        return [left]
    right = _render_channel(random.Random(seed + 404), 1.01)
    return [left, right]


def _schroeder_reverb(dry: List[float], sr: int, wet: float = 0.45) -> List[float]:
    """4 parallel feedback comb filters + 2 series allpass diffusers."""
    scale = sr / 44100.0
    # Mutually prime delay lengths tuned for smooth metallic-free decay
    comb_specs = (
        (max(16, int(round(1557 * scale))), 0.78),
        (max(16, int(round(1617 * scale))), 0.76),
        (max(16, int(round(1491 * scale))), 0.79),
        (max(16, int(round(1422 * scale))), 0.77),
    )
    allpass_specs = (
        (max(8, int(round(225 * scale))), 0.5),
        (max(8, int(round(556 * scale))), 0.5),
    )

    n = len(dry)
    acc = [0.0] * n

    # Parallel comb bank with subtle 1-pole damping inside each loop
    for delay_len, fb in comb_specs:
        ring = [0.0] * delay_len
        damp = 0.0
        idx = 0
        for i in range(n):
            y = ring[idx]
            damp = 0.25 * damp + 0.75 * y
            ring[idx] = dry[i] + fb * damp
            acc[i] += y
            idx += 1
            if idx == delay_len:
                idx = 0

    inv_combs = 0.25
    bus = [x * inv_combs for x in acc]

    # Series allpass diffusers
    for delay_len, g in allpass_specs:
        ring = [0.0] * delay_len
        idx = 0
        out = [0.0] * n
        for i in range(n):
            delayed = ring[idx]
            inp = bus[i]
            v = inp + g * delayed
            ring[idx] = v
            out[i] = delayed - g * v
            idx += 1
            if idx == delay_len:
                idx = 0
        bus = out

    dry_gain = 1.0 - wet
    return [dry_gain * dry[i] + wet * bus[i] for i in range(n)]


def synth_drone(duration: float, freq: float, sr: int, channels: int, seed: int) -> List[List[float]]:
    """Seamless equal-power crossfaded Schroeder-reverb ambient drone loop."""
    n = max(int(0.5 * sr), int(round(duration * sr)))
    # Pre-roll warms up the reverb tail before sample 0; fade_len blends tail into head
    warmup = int(0.35 * sr)
    fade_len = min(n // 3, int(0.5 * sr))
    total = warmup + n + fade_len
    two_pi = 2.0 * math.pi
    inv_sr = 1.0 / sr

    def _render_channel(ch_rng: random.Random, spread: float) -> List[float]:
        # Harmonic + fifth + octave detuned oscillator cluster
        voices = (
            (freq * (1.0 - 0.004 * spread), 0.42, 0.19),
            (freq * (1.0 + 0.005 * spread), 0.40, 0.23),
            (freq * 1.498 * (1.0 + 0.002 * spread), 0.24, 0.13),
            (freq * 2.002 * (1.0 - 0.003 * spread), 0.18, 0.29),
            (freq * 0.5, 0.30, 0.11),
        )
        phases = [ch_rng.uniform(0.0, two_pi) for _ in voices]
        lfo_phases = [ch_rng.uniform(0.0, two_pi) for _ in voices]

        dry = [0.0] * total
        for v_idx, (vf, amp, lfo_hz) in enumerate(voices):
            w = two_pi * vf * inv_sr
            wl = two_pi * lfo_hz * inv_sr
            p0 = phases[v_idx]
            lp0 = lfo_phases[v_idx]
            for i in range(total):
                mod = 0.72 + 0.28 * math.sin(wl * i + lp0)
                dry[i] += amp * mod * math.sin(w * i + p0)

        # Gentle airy noise bed low-passed heavily
        lp = 0.0
        for i in range(total):
            lp += 0.025 * (ch_rng.uniform(-1.0, 1.0) - lp)
            dry[i] = math.tanh((dry[i] + 0.22 * lp) * 0.9)

        wet = _dc_block(_schroeder_reverb(dry, sr, wet=0.48))
        # Discard warmup so both reverb and DC blocker are in steady state at index 0
        steady = wet[warmup:]
        # Equal-power overlap-add wrap: out[0] == steady[n], contiguous with out[n-1] == steady[n-1]
        out = steady[:n]
        half_pi = 0.5 * math.pi
        for i in range(fade_len):
            alpha = i / float(fade_len)
            w_head = math.sin(half_pi * alpha)
            w_tail = math.cos(half_pi * alpha)
            out[i] = w_head * steady[i] + w_tail * steady[n + i]

        return out

    left = _render_channel(random.Random(seed), 1.0)
    if channels == 1:
        return [left]
    right = _render_channel(random.Random(seed + 505), -1.0)
    return [left, right]


SYNTH_DISPATCH = {
    "pluck": synth_pluck,
    "bell": synth_bell,
    "impact": synth_impact,
    "ui_click": synth_ui_click,
    "drone": synth_drone,
}


def write_wav(path: Path, channels: List[List[float]], sr: int) -> None:
    """Write 16-bit signed PCM mono or stereo WAV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    n_ch = len(channels)
    n_frames = len(channels[0])
    interleaved: List[int] = []
    if n_ch == 1:
        interleaved = [max(-32767, min(32767, int(round(s * 32767.0)))) for s in channels[0]]
    else:
        c0, c1 = channels[0], channels[1]
        for i in range(n_frames):
            interleaved.append(max(-32767, min(32767, int(round(c0[i] * 32767.0)))))
            interleaved.append(max(-32767, min(32767, int(round(c1[i] * 32767.0)))))

    raw = struct.pack(f"<{len(interleaved)}h", *interleaved)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(n_ch)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(raw)


def read_wav_stats(path: Path) -> Dict[str, float | int]:
    """Read back a PCM16 WAV and compute RMS, peak, and loop boundary delta."""
    with wave.open(str(path), "rb") as wf:
        n_ch = wf.getnchannels()
        sr = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)
    ints = struct.unpack(f"<{n_frames * n_ch}h", raw)
    floats = [v / 32767.0 for v in ints]
    sq_sum = sum(x * x for x in floats)
    rms = math.sqrt(sq_sum / max(1, len(floats)))
    peak = max((abs(x) for x in floats), default=0.0)
    # Per-channel boundary jump between last frame and first frame
    deltas = []
    for c in range(n_ch):
        first_s = floats[c]
        last_s = floats[(n_frames - 1) * n_ch + c]
        deltas.append(abs(first_s - last_s))
    return {
        "channels": n_ch,
        "sample_rate": sr,
        "frames": n_frames,
        "duration_sec": round(n_frames / float(sr), 4),
        "rms": round(rms, 6),
        "peak": round(peak, 6),
        "boundary_delta": round(max(deltas), 6),
        "bytes": path.stat().st_size,
    }


def encode_ogg_with_ffmpeg(wav_path: Path, ogg_path: Path, quality: float = 4.0) -> None:
    """Encode WAV to Vorbis .ogg via ffmpeg if available on PATH."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found on PATH; output a .wav file or install ffmpeg for .ogg encoding.")
    ogg_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(wav_path),
        "-c:a",
        "libvorbis",
        "-q:a",
        str(quality),
        str(ogg_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg .ogg encode failed: {proc.stderr.strip()}")


def generate_asset(
    preset: str,
    out_path: Path,
    duration: float | None = None,
    freq: float | None = None,
    channels: int | None = None,
    sr: int = DEFAULT_SR,
    seed: int = 42,
    peak_db: float = -1.0,
    ogg_quality: float = 4.0,
) -> Dict[str, object]:
    defaults = PRESET_DEFAULTS[preset]
    dur = float(duration if duration is not None else defaults["duration"])
    f0 = float(freq if freq is not None else defaults["freq"])
    ch = int(channels if channels is not None else defaults["channels"])
    if ch not in (1, 2):
        raise ValueError("channels must be 1 or 2")

    raw_channels = SYNTH_DISPATCH[preset](dur, f0, sr, ch, seed)
    norm_channels = _normalize_channels(raw_channels, peak_db=peak_db)

    if out_path.suffix.lower() == ".ogg":
        with tempfile.TemporaryDirectory(prefix="gsk_dsp_") as td:
            tmp_wav = Path(td) / "tmp.wav"
            write_wav(tmp_wav, norm_channels, sr)
            stats = read_wav_stats(tmp_wav)
            encode_ogg_with_ffmpeg(tmp_wav, out_path, quality=ogg_quality)
        stats["encoded_format"] = "ogg"
        stats["encoded_bytes"] = out_path.stat().st_size
    else:
        write_wav(out_path, norm_channels, sr)
        stats = read_wav_stats(out_path)
        stats["encoded_format"] = "wav"

    return {
        "ok": True,
        "preset": preset,
        "output": str(out_path),
        "seed": seed,
        "freq_hz": f0,
        **stats,
    }


def _self_test() -> int:
    results: Dict[str, Dict[str, object]] = {}
    ffmpeg_present = shutil.which("ffmpeg") is not None
    ogg_tested = False

    with tempfile.TemporaryDirectory(prefix="gsk_dsp_selftest_") as td:
        tmp_dir = Path(td)
        test_durations = {
            "pluck": 0.6,
            "bell": 0.7,
            "impact": 0.35,
            "ui_click": 0.05,
            "drone": 1.6,
        }
        for idx, preset in enumerate(("pluck", "bell", "impact", "ui_click", "drone")):
            wav_file = tmp_dir / f"{preset}.wav"
            ch = 2 if preset == "drone" else 1
            info = generate_asset(
                preset=preset,
                out_path=wav_file,
                duration=test_durations[preset],
                channels=ch,
                sr=DEFAULT_SR,
                seed=100 + idx,
            )
            assert wav_file.is_file() and wav_file.stat().st_size > 44, f"Missing/empty WAV for {preset}"
            rms = float(info["rms"])
            peak = float(info["peak"])
            bdelta = float(info["boundary_delta"])
            assert rms > 0.005, f"RMS too low for {preset}: {rms}"
            assert 0.1 < peak <= 1.0, f"Peak out of range for {preset}: {peak}"
            if preset == "drone":
                assert bdelta < 0.04, f"Drone loop boundary discontinuity too large: {bdelta}"
            else:
                assert bdelta < 0.02, f"One-shot boundary click risk for {preset}: {bdelta}"
            results[preset] = {
                "rms": rms,
                "peak": peak,
                "boundary_delta": bdelta,
                "bytes": info["bytes"],
            }

        if ffmpeg_present:
            ogg_file = tmp_dir / "ui_click.ogg"
            ogg_info = generate_asset(
                preset="ui_click",
                out_path=ogg_file,
                duration=0.05,
                channels=1,
                sr=DEFAULT_SR,
                seed=77,
            )
            assert ogg_file.is_file() and ogg_file.stat().st_size > 0, "OGG encode produced empty file"
            ogg_tested = True
            results["ogg_smoke"] = {"encoded_bytes": ogg_info["encoded_bytes"]}

    print(
        json.dumps(
            {
                "self_test": "PASS",
                "presets_verified": 5,
                "ogg_tested": ogg_tested,
                "results": results,
            }
        )
    )
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Zero-dependency procedural DSP game audio synthesizer.")
    ap.add_argument("--preset", choices=sorted(SYNTH_DISPATCH.keys()), help="Synthesizer preset name")
    ap.add_argument("--out", help="Output file path (.wav, or .ogg when ffmpeg is installed)")
    ap.add_argument("--duration", type=float, default=None, help="Clip duration in seconds")
    ap.add_argument("--freq", type=float, default=None, help="Base frequency in Hz")
    ap.add_argument("--channels", type=int, choices=(1, 2), default=None, help="1 (mono) or 2 (stereo)")
    ap.add_argument("--sample-rate", type=int, default=DEFAULT_SR, help="Sample rate in Hz (default 44100)")
    ap.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed")
    ap.add_argument("--peak-db", type=float, default=-1.0, help="Peak normalization ceiling in dBFS")
    ap.add_argument("--ogg-quality", type=float, default=4.0, help="Vorbis quality (-q:a) when outputting .ogg")
    ap.add_argument("--batch-dir", help="Generate all 5 presets into a target directory as WAV files")
    ap.add_argument("--self-test", action="store_true", help="Run built-in verification test across all 5 presets")
    args = ap.parse_args()

    if args.self_test:
        return _self_test()

    if args.batch_dir:
        out_dir = Path(args.batch_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        report = []
        for idx, name in enumerate(("pluck", "bell", "impact", "ui_click", "drone")):
            res = generate_asset(
                preset=name,
                out_path=out_dir / f"{name}.wav",
                sr=args.sample_rate,
                seed=args.seed + idx,
                peak_db=args.peak_db,
            )
            report.append(res)
        print(json.dumps({"ok": True, "generated": report}, indent=2))
        return 0

    if not args.preset or not args.out:
        ap.error("--preset and --out are required (or pass --self-test / --batch-dir).")

    res = generate_asset(
        preset=args.preset,
        out_path=Path(args.out),
        duration=args.duration,
        freq=args.freq,
        channels=args.channels,
        sr=args.sample_rate,
        seed=args.seed,
        peak_db=args.peak_db,
        ogg_quality=args.ogg_quality,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
