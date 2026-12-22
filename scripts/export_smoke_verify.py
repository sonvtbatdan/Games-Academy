#!/usr/bin/env python3
"""Games Academy Export Artifact Freshness & Offscreen Smoke Verifier (stdlib-only).

Verifies an exported game artifact (desktop .exe / binary or HTML5 export directory):
  1. Artifact exists, total size > 0 bytes, and size <= `--max-mb`.
  2. Artifact LastWriteTime is newer than the newest source file under
     `scripts/`, `scenes/`, and `data/` in `--source`.
  3. For executable binaries (unless `--skip-launch`), launches off-screen
     (`--position -16000,-16000 --audio-driver Dummy`), verifies it does not
     crash or emit `SCRIPT ERROR` during `--boot-seconds`, and forcibly kills
     the entire child process tree (`taskkill /F /T /PID` on Windows).

Usage:
  python scripts/export_smoke_verify.py --artifact dist/game.exe --source . [--max-mb 150] [--boot-seconds 3] [--skip-launch]
  python scripts/export_smoke_verify.py --self-test
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SOURCE_SUBDIRS = ("scripts", "scenes", "data")
IGNORED_SUBDIRS = {"__pycache__", ".godot", ".import", ".git"}
RUNTIME_ERROR_RE = re.compile(r"(SCRIPT ERROR|Parse Error|Assertion failed|FATAL ERROR|CRASH)", re.IGNORECASE)


def _measure_artifact(artifact: Path) -> Tuple[bool, int, float, str, int]:
    """Return (exists, total_bytes, newest_mtime, kind, file_count)."""
    if not artifact.exists():
        return False, 0, 0.0, "missing", 0
    if artifact.is_file():
        st = artifact.stat()
        return True, st.st_size, st.st_mtime, "file", 1
    if artifact.is_dir():
        total = 0
        newest = 0.0
        count = 0
        for p in artifact.rglob("*"):
            if p.is_file():
                st = p.stat()
                total += st.st_size
                newest = max(newest, st.st_mtime)
                count += 1
        return True, total, newest, "directory", count
    return False, 0, 0.0, "unknown", 0


def _newest_source_file(source_root: Path) -> Tuple[Optional[str], float]:
    newest_path: Optional[str] = None
    newest_mtime = 0.0
    for sub in SOURCE_SUBDIRS:
        sub_dir = source_root / sub
        if not sub_dir.is_dir():
            continue
        for cur, dirs, files in os.walk(sub_dir):
            dirs[:] = [d for d in dirs if d not in IGNORED_SUBDIRS and not d.startswith(".")]
            cur_p = Path(cur)
            for fname in files:
                fpath = cur_p / fname
                try:
                    mt = fpath.stat().st_mtime
                except OSError:
                    continue
                if mt > newest_mtime:
                    newest_mtime = mt
                    newest_path = fpath.relative_to(source_root).as_posix()
    return newest_path, newest_mtime


def _kill_process_tree(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception:
            pass
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            pass
    try:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=5)
    except Exception:
        pass


def _smoke_boot_command(cmd: List[str], cwd: Path, boot_seconds: float) -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {
        "cwd": str(cwd),
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name == "nt":
        kwargs["creationflags"] = (
            getattr(subprocess, "CREATE_NO_WINDOW", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        )
    else:
        kwargs["start_new_session"] = True

    try:
        proc = subprocess.Popen(cmd, **kwargs)
    except Exception as exc:
        return {
            "launched": False,
            "ok": False,
            "error": f"launch_failed:{exc}",
            "stderr_errors": [],
        }

    stayed_alive = False
    early_rc: Optional[int] = None
    try:
        early_rc = proc.wait(timeout=max(0.2, boot_seconds))
    except subprocess.TimeoutExpired:
        stayed_alive = True
        _kill_process_tree(proc)

    stdout_txt = ""
    stderr_txt = ""
    try:
        out_rem, err_rem = proc.communicate(timeout=3)
        stdout_txt = out_rem or ""
        stderr_txt = err_rem or ""
    except Exception:
        _kill_process_tree(proc)

    err_lines = [
        line.strip()[:240]
        for line in (stderr_txt + "\n" + stdout_txt).splitlines()
        if line.strip() and RUNTIME_ERROR_RE.search(line)
    ]

    crashed_early = (not stayed_alive) and (early_rc is not None) and (early_rc != 0)
    ok = (not crashed_early) and (len(err_lines) == 0)
    return {
        "launched": True,
        "ok": ok,
        "stayed_alive": stayed_alive,
        "early_exit_code": early_rc,
        "crashed_early": crashed_early,
        "stderr_error_count": len(err_lines),
        "stderr_errors": err_lines[:10],
    }


def verify_export(
    artifact: Path,
    source: Path,
    max_mb: float = 150.0,
    boot_seconds: float = 3.0,
    skip_launch: bool = False,
) -> Dict[str, Any]:
    artifact_path = artifact.resolve()
    source_root = source.resolve()
    errors: List[str] = []

    exists, size_bytes, art_mtime, kind, file_count = _measure_artifact(artifact_path)
    size_mb = round(size_bytes / (1024.0 * 1024.0), 4)

    if not exists:
        errors.append(f"artifact_not_found:{artifact_path}")
    elif size_bytes <= 0:
        errors.append(f"artifact_empty_zero_bytes:{artifact_path}")
    elif size_mb > max_mb:
        errors.append(f"artifact_too_large:{size_mb:.2f}MB>{max_mb:.2f}MB")

    newest_src, newest_src_mtime = _newest_source_file(source_root) if source_root.is_dir() else (None, 0.0)
    fresh = True
    if exists and newest_src is not None and art_mtime + 1e-6 < newest_src_mtime:
        fresh = False
        errors.append(f"stale_artifact:older_than_source:{newest_src}")

    smoke_result: Dict[str, Any] = {"launched": False, "skipped": True, "reason": "not_applicable"}
    is_executable_file = exists and kind == "file" and (
        artifact_path.suffix.lower() in {".exe", ".bat", ".cmd"} or (os.name != "nt" and os.access(artifact_path, os.X_OK))
    )

    if exists and is_executable_file:
        if skip_launch:
            smoke_result = {"launched": False, "skipped": True, "reason": "skip_launch_flag"}
        else:
            cmd = [str(artifact_path), "--position", "-16000,-16000", "--audio-driver", "Dummy"]
            smoke_result = _smoke_boot_command(cmd, cwd=artifact_path.parent, boot_seconds=boot_seconds)
            if not smoke_result.get("ok"):
                if smoke_result.get("error"):
                    errors.append(str(smoke_result["error"]))
                if smoke_result.get("crashed_early"):
                    errors.append(f"crashed_on_boot:exit_code={smoke_result.get('early_exit_code')}")
                for e_line in smoke_result.get("stderr_errors", []):
                    errors.append(f"runtime_script_error:{e_line}")
    elif exists and kind == "directory":
        smoke_result = {"launched": False, "skipped": True, "reason": "directory_export_no_exe"}

    return {
        "ok": len(errors) == 0,
        "artifact": str(artifact_path),
        "artifact_kind": kind,
        "file_count": file_count,
        "size_bytes": size_bytes,
        "size_mb": size_mb,
        "max_mb": max_mb,
        "source": str(source_root),
        "newest_source_file": newest_src,
        "fresh_vs_source": fresh,
        "smoke_boot": smoke_result,
        "error_count": len(errors),
        "errors": errors,
    }


def _self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="gsk_export_verify_test_") as tmp:
        base = Path(tmp)
        src = base / "game_src"
        (src / "scripts").mkdir(parents=True)
        (src / "scenes").mkdir(parents=True)
        (src / "data").mkdir(parents=True)
        src_file = src / "scripts" / "main.gd"
        src_file.write_text("extends Node\n", encoding="utf-8")

        now = time.time()
        os.utime(src_file, (now - 10.0, now - 10.0))

        # Case 1: Fresh binary artifact with --skip-launch -> PASS
        exe_stub = base / "dist" / "game.exe"
        exe_stub.parent.mkdir(parents=True)
        exe_stub.write_bytes(b"MZ" + b"\x00" * 1024)
        os.utime(exe_stub, (now, now))
        res_ok = verify_export(exe_stub, src, max_mb=50.0, skip_launch=True)
        assert res_ok["ok"] is True and res_ok["fresh_vs_source"] is True, res_ok

        # Case 2: Stale artifact older than source -> FAIL
        os.utime(exe_stub, (now - 60.0, now - 60.0))
        res_stale = verify_export(exe_stub, src, max_mb=50.0, skip_launch=True)
        assert res_stale["ok"] is False and not res_stale["fresh_vs_source"], res_stale

        # Case 3: Oversized artifact -> FAIL
        os.utime(exe_stub, (now, now))
        res_big = verify_export(exe_stub, src, max_mb=0.0001, skip_launch=True)
        assert res_big["ok"] is False and any("artifact_too_large" in e for e in res_big["errors"]), res_big

        # Case 4: HTML5 export directory -> PASS
        html_dir = base / "html5_export"
        html_dir.mkdir(parents=True)
        (html_dir / "index.html").write_text("<html><body>Game</body></html>", encoding="utf-8")
        res_html = verify_export(html_dir, src, max_mb=25.0)
        assert res_html["ok"] is True and res_html["artifact_kind"] == "directory", res_html

        # Case 5: Real subprocess tree smoke-boot + forced kill (healthy sleep & crashing SCRIPT ERROR)
        boot_good = _smoke_boot_command(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            cwd=base,
            boot_seconds=0.4,
        )
        assert boot_good["ok"] is True and boot_good["stayed_alive"] is True, boot_good

        boot_bad = _smoke_boot_command(
            [sys.executable, "-c", "import sys; sys.stderr.write('SCRIPT ERROR: null ref\\n'); sys.exit(2)"],
            cwd=base,
            boot_seconds=2.0,
        )
        assert boot_bad["ok"] is False and boot_bad["crashed_early"] is True and boot_bad["stderr_error_count"] >= 1, boot_bad

    print(json.dumps({"ok": True, "self_test": "PASS", "cases_verified": 5}))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify exported game binary/HTML5 freshness, size, and off-screen smoke boot.")
    parser.add_argument("--artifact", help="Path to exported .exe/binary or HTML5 export directory")
    parser.add_argument("--source", default=".", help="Game project source directory (checks scripts/, scenes/, data/)")
    parser.add_argument("--max-mb", type=float, default=150.0, help="Maximum allowed export size in MB (default: 150)")
    parser.add_argument("--boot-seconds", type=float, default=3.0, help="Seconds to observe off-screen boot before clean kill (default: 3)")
    parser.add_argument("--skip-launch", action="store_true", help="Verify size and freshness without executing the binary")
    parser.add_argument("--json", action="store_true", help="Emit compact JSON output")
    parser.add_argument("--self-test", action="store_true", help="Run built-in verification test")
    args = parser.parse_args()

    if args.self_test:
        return _self_test()

    if not args.artifact:
        parser.error("--artifact is required unless --self-test is specified.")

    report = verify_export(
        artifact=Path(args.artifact),
        source=Path(args.source),
        max_mb=args.max_mb,
        boot_seconds=args.boot_seconds,
        skip_launch=args.skip_launch,
    )
    print(json.dumps(report, indent=None if args.json else 2, ensure_ascii=False))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
