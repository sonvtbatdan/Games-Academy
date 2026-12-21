#!/usr/bin/env python3
"""EBU R128 two-pass loudness mastering and .ogg batch encoder (stdlib-only).

Wraps ffmpeg's loudnorm filter (two-pass linear mode with automatic short-clip
fallback), optional leading/trailing silence trimming, and Vorbis/Opus .ogg
encoding for consistent game audio mastering (-16 LUFS game mix / -14 LUFS
social mix, -1.0 dBTP true peak).

Usage:
  python scripts/audio_lufs_master.py --input raw.wav --output master.ogg
  python scripts/audio_lufs_master.py --input staging/sfx --output assets/sfx --profile game --json
  python scripts/audio_lufs_master.py --input staging/bgm --output assets/bgm --no-trim-silence
  python scripts/audio_lufs_master.py --self-test
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

AUDIO_EXTENSIONS = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac", ".aif", ".aiff"}

PROFILES: Dict[str, Dict[str, float]] = {
    "game": {"target_lufs": -16.0, "true_peak": -1.0, "lra": 11.0},
    "social": {"target_lufs": -14.0, "true_peak": -1.0, "lra": 9.0},
    "voice": {"target_lufs": -16.0, "true_peak": -1.0, "lra": 7.0},
}

_JSON_BLOCK_RE = re.compile(r"\{[^{}]*\"input_i\"[^{}]*\}", re.DOTALL)


def build_pre_filters(
    trim_silence: bool,
    silence_threshold_db: float = -50.0,
    min_silence_sec: float = 0.04,
) -> List[str]:
    """Build optional leading & trailing silence removal filters."""
    if not trim_silence:
        return []
    thr = f"{silence_threshold_db:.1f}dB"
    dur = f"{min_silence_sec:.3f}"
    # Trim leading silence, reverse, trim trailing silence, reverse back
    return [
        f"silenceremove=start_periods=1:start_duration={dur}:start_threshold={thr}",
        "areverse",
        f"silenceremove=start_periods=1:start_duration={dur}:start_threshold={thr}",
        "areverse",
    ]


def build_pass1_filtergraph(
    target_lufs: float,
    true_peak: float,
    lra: float,
    trim_silence: bool = True,
    silence_threshold_db: float = -50.0,
    min_silence_sec: float = 0.04,
) -> str:
    """Build ffmpeg -af filtergraph for Pass 1 EBU R128 measurement."""
    chain = build_pre_filters(trim_silence, silence_threshold_db, min_silence_sec)
    chain.append(
        f"loudnorm=I={target_lufs:.2f}:TP={true_peak:.2f}:LRA={lra:.2f}:print_format=json"
    )
    return ",".join(chain)


def parse_loudnorm_json(stderr_text: str) -> Optional[Dict[str, str]]:
    """Extract the JSON measurement block printed by ffmpeg loudnorm."""
    matches = _JSON_BLOCK_RE.findall(stderr_text)
    if not matches:
        return None
    try:
        data = json.loads(matches[-1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _is_finite_metric(value: Any) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def build_pass2_filtergraph(
    target_lufs: float,
    true_peak: float,
    lra: float,
    measured: Optional[Dict[str, str]],
    trim_silence: bool = True,
    silence_threshold_db: float = -50.0,
    min_silence_sec: float = 0.04,
) -> Tuple[str, str]:
    """Build Pass 2 loudnorm filtergraph; returns (filtergraph, mode).

    Uses linear two-pass loudnorm whenever Pass 1 produced finite metrics;
    falls back cleanly to dynamic single-pass loudnorm for ultra-short SFX
    where EBU R128 integrated loudness returns -inf.
    """
    chain = build_pre_filters(trim_silence, silence_threshold_db, min_silence_sec)
    keys = ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")
    if measured and all(_is_finite_metric(measured.get(k)) for k in keys):
        ln = (
            f"loudnorm=I={target_lufs:.2f}:TP={true_peak:.2f}:LRA={lra:.2f}"
            f":measured_I={float(measured['input_i']):.2f}"
            f":measured_TP={float(measured['input_tp']):.2f}"
            f":measured_LRA={float(measured['input_lra']):.2f}"
            f":measured_thresh={float(measured['input_thresh']):.2f}"
            f":offset={float(measured['target_offset']):.2f}"
            f":linear=true:print_format=json"
        )
        mode = "two_pass_linear"
    else:
        ln = f"loudnorm=I={target_lufs:.2f}:TP={true_peak:.2f}:LRA={lra:.2f}:print_format=json"
        mode = "single_pass_dynamic_fallback"
    chain.append(ln)
    return ",".join(chain), mode


def build_codec_args(codec: str, quality: float, bitrate: str, sample_rate: Optional[int], channels: Optional[int]) -> List[str]:
    """Construct ffmpeg audio output codec and format flags."""
    args: List[str] = []
    if channels is not None:
        args.extend(["-ac", str(channels)])
    if codec == "libvorbis":
        sr = sample_rate or 44100
        args.extend(["-ar", str(sr), "-c:a", "libvorbis", "-q:a", f"{quality:g}"])
    elif codec == "libopus":
        sr = sample_rate or 48000
        args.extend(["-ar", str(sr), "-c:a", "libopus", "-b:a", bitrate])
    elif codec == "pcm_s16le":
        sr = sample_rate or 44100
        args.extend(["-ar", str(sr), "-c:a", "pcm_s16le"])
    else:
        raise ValueError(f"Unsupported codec: {codec}")
    return args


def master_single_file(
    ffmpeg_bin: str,
    in_path: Path,
    out_path: Path,
    target_lufs: float,
    true_peak: float,
    lra: float,
    trim_silence: bool,
    silence_threshold_db: float,
    min_silence_sec: float,
    codec: str,
    quality: float,
    bitrate: str,
    sample_rate: Optional[int],
    channels: Optional[int],
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Run two-pass EBU R128 mastering on a single audio file."""
    pass1_af = build_pass1_filtergraph(
        target_lufs=target_lufs,
        true_peak=true_peak,
        lra=lra,
        trim_silence=trim_silence,
        silence_threshold_db=silence_threshold_db,
        min_silence_sec=min_silence_sec,
    )
    pass1_cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-nostats",
        "-i",
        str(in_path),
        "-af",
        pass1_af,
        "-f",
        "null",
        "-",
    ]
    codec_args = build_codec_args(codec, quality, bitrate, sample_rate, channels)

    if dry_run:
        pass2_preview, _ = build_pass2_filtergraph(
            target_lufs, true_peak, lra, None, trim_silence, silence_threshold_db, min_silence_sec
        )
        return {
            "ok": True,
            "dry_run": True,
            "input": str(in_path),
            "output": str(out_path),
            "pass1_cmd": pass1_cmd,
            "pass2_af_preview": pass2_preview,
            "codec_args": codec_args,
        }

    p1 = subprocess.run(pass1_cmd, capture_output=True, text=True)
    if p1.returncode != 0:
        raise RuntimeError(f"Pass 1 failed for {in_path.name}: {p1.stderr.strip()}")

    measured = parse_loudnorm_json(p1.stderr)
    pass2_af, mode = build_pass2_filtergraph(
        target_lufs=target_lufs,
        true_peak=true_peak,
        lra=lra,
        measured=measured,
        trim_silence=trim_silence,
        silence_threshold_db=silence_threshold_db,
        min_silence_sec=min_silence_sec,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    pass2_cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-nostats",
        "-y",
        "-i",
        str(in_path),
        "-af",
        pass2_af,
        *codec_args,
        str(out_path),
    ]
    p2 = subprocess.run(pass2_cmd, capture_output=True, text=True)
    if p2.returncode != 0:
        raise RuntimeError(f"Pass 2 failed for {in_path.name}: {p2.stderr.strip()}")

    out_metrics = parse_loudnorm_json(p2.stderr) or {}
    return {
        "ok": True,
        "input": str(in_path),
        "output": str(out_path),
        "mode": mode,
        "target_lufs": target_lufs,
        "true_peak_dbtp": true_peak,
        "input_i": measured.get("input_i") if measured else None,
        "output_i": out_metrics.get("output_i"),
        "output_tp": out_metrics.get("output_tp"),
        "output_bytes": out_path.stat().st_size if out_path.is_file() else 0,
    }


def _collect_jobs(in_path: Path, out_path: Path, codec: str) -> List[Tuple[Path, Path]]:
    ext = ".wav" if codec == "pcm_s16le" else ".ogg"
    if in_path.is_file():
        dst = out_path if out_path.suffix else out_path / (in_path.stem + ext)
        return [(in_path, dst)]
    if in_path.is_dir():
        jobs: List[Tuple[Path, Path]] = []
        for src in sorted(in_path.rglob("*")):
            if src.is_file() and src.suffix.lower() in AUDIO_EXTENSIONS:
                rel = src.relative_to(in_path).with_suffix(ext)
                jobs.append((src, out_path / rel))
        return jobs
    raise FileNotFoundError(f"Input path does not exist: {in_path}")


def _build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="EBU R128 two-pass loudness mastering & .ogg encoder.")
    ap.add_argument("--input", help="Input audio file or directory for batch mastering")
    ap.add_argument("--output", help="Output file or directory")
    ap.add_argument("--profile", choices=sorted(PROFILES.keys()), default="game", help="Preset loudness profile")
    ap.add_argument("--target-lufs", type=float, default=None, help="Override target integrated LUFS (default -16.0)")
    ap.add_argument("--true-peak", type=float, default=None, help="Override true peak ceiling dBTP (default -1.0)")
    ap.add_argument("--lra", type=float, default=None, help="Override loudness range target (default 11.0)")
    ap.add_argument("--trim-silence", dest="trim_silence", action="store_true", default=True, help="Trim leading/trailing silence (default)")
    ap.add_argument("--no-trim-silence", dest="trim_silence", action="store_false", help="Disable silence trimming (required for loops/BGM)")
    ap.add_argument("--silence-threshold", type=float, default=-50.0, help="Silence threshold in dB (default -50.0)")
    ap.add_argument("--min-silence-sec", type=float, default=0.04, help="Minimum silence duration in seconds")
    ap.add_argument("--codec", choices=("libvorbis", "libopus", "pcm_s16le"), default="libvorbis", help="Output codec (default libvorbis)")
    ap.add_argument("--quality", type=float, default=4.0, help="Vorbis quality -q:a (default 4.0)")
    ap.add_argument("--bitrate", default="96k", help="Opus bitrate when --codec libopus (default 96k)")
    ap.add_argument("--sample-rate", type=int, default=None, help="Optional output sample rate (44100 Vorbis / 48000 Opus)")
    ap.add_argument("--channels", type=int, choices=(1, 2), default=None, help="Optional channel count (1 or 2)")
    ap.add_argument("--dry-run", action="store_true", help="Print planned commands without executing ffmpeg")
    ap.add_argument("--json", action="store_true", help="Emit machine-readable JSON output")
    ap.add_argument("--self-test", action="store_true", help="Run built-in verification test")
    return ap


def _resolve_targets(args: argparse.Namespace) -> Tuple[float, float, float]:
    prof = PROFILES[args.profile]
    lufs = args.target_lufs if args.target_lufs is not None else prof["target_lufs"]
    tp = args.true_peak if args.true_peak is not None else prof["true_peak"]
    lra = args.lra if args.lra is not None else prof["lra"]
    return lufs, tp, lra


def _write_test_wav(path: Path, duration: float = 1.2, sr: int = 44100) -> None:
    """Create a clean 1.2s stereo test tone with 0.1s leading/trailing silence."""
    n = int(duration * sr)
    pad = int(0.1 * sr)
    two_pi = 2.0 * math.pi
    frames: List[int] = []
    for i in range(n):
        if i < pad or i >= n - pad:
            s = 0.0
        else:
            t = (i - pad) / float(sr)
            s = 0.25 * math.sin(two_pi * 220.0 * t) + 0.15 * math.sin(two_pi * 330.0 * t)
        val = max(-32767, min(32767, int(round(s * 32767.0))))
        frames.append(val)
        frames.append(val)
    raw = struct.pack(f"<{len(frames)}h", *frames)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(raw)


def _self_test() -> int:
    ap = _build_arg_parser()

    # 1. Verify argument parsing across profiles and flags
    parsed_game = ap.parse_args(["--input", "a.wav", "--output", "a.ogg", "--profile", "game"])
    assert _resolve_targets(parsed_game) == (-16.0, -1.0, 11.0)
    assert parsed_game.trim_silence is True

    parsed_social = ap.parse_args(
        ["--input", "b.wav", "--output", "b.ogg", "--profile", "social", "--no-trim-silence", "--codec", "libopus"]
    )
    assert _resolve_targets(parsed_social) == (-14.0, -1.0, 9.0)
    assert parsed_social.trim_silence is False

    # 2. Verify Pass 1 & Pass 2 filtergraph generation + stderr JSON parsing
    p1_af = build_pass1_filtergraph(-16.0, -1.0, 11.0, trim_silence=True)
    assert "silenceremove" in p1_af and "loudnorm=I=-16.00:TP=-1.00:LRA=11.00:print_format=json" in p1_af

    p1_nots = build_pass1_filtergraph(-16.0, -1.0, 11.0, trim_silence=False)
    assert "silenceremove" not in p1_nots

    sample_stderr = (
        "[Parsed_loudnorm_4 @ 0000] \n"
        "{\n"
        '  "input_i" : "-22.40",\n'
        '  "input_tp" : "-4.10",\n'
        '  "input_lra" : "6.20",\n'
        '  "input_thresh" : "-32.80",\n'
        '  "target_offset" : "0.15"\n'
        "}\n"
    )
    parsed_metrics = parse_loudnorm_json(sample_stderr)
    assert parsed_metrics is not None and parsed_metrics["input_i"] == "-22.40"
    p2_af, mode = build_pass2_filtergraph(-16.0, -1.0, 11.0, parsed_metrics, trim_silence=True)
    assert mode == "two_pass_linear" and "linear=true" in p2_af and "measured_I=-22.40" in p2_af

    # Verify -inf short-clip fallback
    inf_stderr = '{"input_i": "-inf", "input_tp": "-inf", "input_lra": "0.00", "input_thresh": "-70.00", "target_offset": "inf"}'
    inf_metrics = parse_loudnorm_json(inf_stderr)
    p2_fb, fb_mode = build_pass2_filtergraph(-16.0, -1.0, 11.0, inf_metrics, trim_silence=False)
    assert fb_mode == "single_pass_dynamic_fallback" and "linear=true" not in p2_fb

    # 3. Optional live ffmpeg round-trip test
    ffmpeg_bin = shutil.which("ffmpeg")
    live_status = "SKIPPED_NO_FFMPEG"
    live_detail: Dict[str, Any] = {}
    if ffmpeg_bin:
        with tempfile.TemporaryDirectory(prefix="gsk_lufs_selftest_") as td:
            src_wav = Path(td) / "tone.wav"
            dst_ogg = Path(td) / "tone_master.ogg"
            _write_test_wav(src_wav)
            res = master_single_file(
                ffmpeg_bin=ffmpeg_bin,
                in_path=src_wav,
                out_path=dst_ogg,
                target_lufs=-16.0,
                true_peak=-1.0,
                lra=11.0,
                trim_silence=True,
                silence_threshold_db=-50.0,
                min_silence_sec=0.04,
                codec="libvorbis",
                quality=4.0,
                bitrate="96k",
                sample_rate=44100,
                channels=2,
                dry_run=False,
            )
            assert dst_ogg.is_file() and dst_ogg.stat().st_size > 0, "Mastered .ogg missing or empty"
            live_status = "PASS"
            live_detail = {
                "mode": res["mode"],
                "input_i": res["input_i"],
                "output_i": res["output_i"],
                "output_bytes": res["output_bytes"],
            }

    print(
        json.dumps(
            {
                "self_test": "PASS",
                "parser_checks": "PASS",
                "filtergraph_checks": "PASS",
                "live_ffmpeg_test": live_status,
                "live_detail": live_detail,
            }
        )
    )
    return 0


def main() -> int:
    ap = _build_arg_parser()
    args = ap.parse_args()

    if args.self_test:
        return _self_test()

    if not args.input or not args.output:
        ap.error("--input and --output are required (or pass --self-test).")

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin and not args.dry_run:
        print(json.dumps({"ok": False, "error": "ffmpeg not found on PATH"}))
        return 2

    target_lufs, true_peak, lra = _resolve_targets(args)
    jobs = _collect_jobs(Path(args.input), Path(args.output), args.codec)
    if not jobs:
        print(json.dumps({"ok": False, "error": f"No supported audio files found in {args.input}"}))
        return 2

    results: List[Dict[str, Any]] = []
    for src, dst in jobs:
        res = master_single_file(
            ffmpeg_bin=ffmpeg_bin or "ffmpeg",
            in_path=src,
            out_path=dst,
            target_lufs=target_lufs,
            true_peak=true_peak,
            lra=lra,
            trim_silence=args.trim_silence,
            silence_threshold_db=args.silence_threshold,
            min_silence_sec=args.min_silence_sec,
            codec=args.codec,
            quality=args.quality,
            bitrate=args.bitrate,
            sample_rate=args.sample_rate,
            channels=args.channels,
            dry_run=args.dry_run,
        )
        results.append(res)

    summary = {
        "ok": True,
        "profile": args.profile,
        "target_lufs": target_lufs,
        "true_peak_dbtp": true_peak,
        "codec": args.codec,
        "files_processed": len(results),
        "results": results,
    }
    print(json.dumps(summary, indent=None if args.json else 2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
