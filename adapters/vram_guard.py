#!/usr/bin/env python3
"""Games Academy GPU VRAM Guard & Cross-Process Lock (stdlib-only).

Safely unloads local Ollama models (if running) and acquires an exclusive
cross-process GPU mutex before executing heavy VRAM jobs (3D gen, rigging,
AI music/SFX, TTS training). Gracefully no-ops when Ollama is absent.

Usage:
  python adapters/vram_guard.py --unload-ollama
  python adapters/vram_guard.py --unload-ollama --run <cmd> [args...]
  python adapters/vram_guard.py --self-test
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Iterator, List

DEFAULT_MUTEX_NAME = "Local\\WorkSuite_GPU_Heavy"


def unload_ollama_models(ollama_url: str = "http://127.0.0.1:11434", timeout: float = 3.0) -> dict:
    """Query Ollama /api/ps and unload any active models with keep_alive=0."""
    base = ollama_url.rstrip("/")
    unloaded: List[str] = []
    try:
        req = urllib.request.Request(f"{base}/api/ps", method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        return {"reachable": False, "unloaded": [], "note": str(exc)}

    models = [m.get("name") for m in data.get("models", []) if m.get("name")]
    for model_name in models:
        payload = json.dumps({"model": model_name, "keep_alive": 0}).encode("utf-8")
        try:
            req = urllib.request.Request(
                f"{base}/api/generate",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout):
                unloaded.append(model_name)
        except Exception:
            continue
    return {"reachable": True, "unloaded": unloaded}


@contextlib.contextmanager
def acquire_gpu_lock(mutex_name: str = DEFAULT_MUTEX_NAME, timeout_ms: int = 30000) -> Iterator[dict]:
    """Acquire a Windows Named Mutex or POSIX flock lockfile."""
    if platform.system() == "Windows":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, mutex_name)
        if not handle:
            raise RuntimeError("Failed to create Windows GPU mutex")
        WAIT_OBJECT_0 = 0x00000000
        WAIT_ABANDONED = 0x00000080
        res = kernel32.WaitForSingleObject(handle, int(timeout_ms))
        if res not in (WAIT_OBJECT_0, WAIT_ABANDONED):
            kernel32.CloseHandle(handle)
            raise TimeoutError(f"Timed out waiting for GPU mutex {mutex_name}")
        try:
            yield {"backend": "windows_mutex", "name": mutex_name}
        finally:
            kernel32.ReleaseMutex(handle)
            kernel32.CloseHandle(handle)
    else:
        import fcntl

        lock_path = Path(tempfile.gettempdir()) / "gsk_gpu_heavy.lock"
        fh = open(lock_path, "w", encoding="utf-8")
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            yield {"backend": "posix_flock", "path": str(lock_path)}
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            fh.close()


def _self_test() -> int:
    # Verify lock acquire/release works and unreachable Ollama URL fails safely without throwing
    with acquire_gpu_lock(mutex_name="Local\\GSK_SelfTest_Mutex", timeout_ms=5000) as lock_info:
        assert "backend" in lock_info
    res = unload_ollama_models("http://127.0.0.1:19", timeout=0.3)
    assert res["reachable"] is False
    print(json.dumps({"self_test": "PASS", "lock_backend": lock_info["backend"]}))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="GPU VRAM scheduler and exclusive lock helper.")
    ap.add_argument("--ollama-url", default=os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434"))
    ap.add_argument("--unload-ollama", action="store_true", help="Unload running Ollama models before proceeding")
    ap.add_argument("--timeout-sec", type=int, default=60, help="Lock wait timeout in seconds")
    ap.add_argument("--self-test", action="store_true", help="Run built-in verification test")
    ap.add_argument("--run", nargs=argparse.REMAINDER, help="Command to run under the GPU lock")
    args = ap.parse_args()

    if args.self_test:
        return _self_test()

    unload_info = None
    if args.unload_ollama:
        unload_info = unload_ollama_models(args.ollama_url)

    if args.run:
        with acquire_gpu_lock(timeout_ms=args.timeout_sec * 1000):
            proc = subprocess.run(args.run)
            return proc.returncode

    print(json.dumps({"ok": True, "ollama_unload": unload_info}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
