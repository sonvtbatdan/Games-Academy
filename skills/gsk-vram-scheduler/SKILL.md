---
name: gsk-vram-scheduler
chapter: "00_orchestration"
description: >-
  Manages single-GPU 12-16 GB VRAM budgets across local AI workers by
  unloading resident local LLMs (Ollama) and serializing heavy GPU workloads
  behind a cross-process mutex (Windows Named Mutex Local\WorkSuite_GPU_Heavy
  or POSIX flock) via adapters/vram_guard.py. Trigger before launching local
  3D mesh generation, 3D auto-rigging, AI music/SFX synthesis, or local TTS
  training/inference. Do not use for CPU-only scripts, cloud-only Tier B APIs,
  or procedural Tier C fallbacks (where it gracefully no-ops).
---

# Hardware VRAM Scheduler (`gsk-vram-scheduler`)

## Chapter & Gate Contract

- **Chapter:** `00_orchestration`
- **Required Inputs:**
  - `adapters/detect_env.py` capability report confirming whether the target job runs on local GPU (`Tier A`) or remote/CPU (`Tier B`/`Tier C`)
  - Target heavy command to execute (3D mesh generation, rigging, AI BGM/SFX, local TTS, or neural cutout)
- **Verified Outputs:**
  - Clean VRAM headroom before worker launch (resident Ollama models evicted via `keep_alive: 0`)
  - Serialized exclusive execution under cross-process GPU lock with zero CUDA out-of-memory (OOM) collisions
  - Clean VRAM reclamation (`del` + `gc.collect()` + `torch.cuda.empty_cache()`) upon job exit
- **Exit Gate:**
  - `python adapters/vram_guard.py --self-test` prints `{"self_test": "PASS", ...}` with exit code `0`
  - Wrapped GPU worker completes with exit code `0` and releases the mutex even on exception or timeout

## 3-Tier Execution Adapter

Probe local environment and Ollama endpoint first:

```bash
python adapters/detect_env.py --json
```

- **Tier A (Local Studio Work Suite — 12–16 GB Single GPU):** Mandatory serialization via `python adapters/vram_guard.py --unload-ollama --run <cmd>`. Unloads resident Ollama weights (~6–10 GB VRAM) via `POST /api/generate` with `keep_alive: 0` and acquires `Local\WorkSuite_GPU_Heavy` (Windows `CreateMutexW`) or `/tmp/gsk_gpu_heavy.lock` (`fcntl.flock` on POSIX) so at most one heavy GPU job runs at any instant.
- **Tier B (Open CLI / MCP / Cloud APIs):** Remote inference (cloud image, cloud 3D, cloud voice APIs) consumes zero local VRAM. `vram_guard.py` safely no-ops when Ollama is unreachable and can be skipped for purely remote HTTP API calls, while still protecting local Blender Cycles/EEVEE GPU renders if invoked.
- **Tier C (Zero-Dependency Procedural / CC0 Fallback):** Pure CPU procedural synthesis (`scripts/pixel_forge.py`, `scripts/dsp_ogg_synth.py`) needs zero GPU allocation. `vram_guard.py --unload-ollama` returns `{"ok": true, "ollama_unload": {"reachable": false, "unloaded": []}}` without raising errors.

## Step-by-Step Procedure

### 1. Classify Workload VRAM Footprint (12–16 GB Budget Table)

Before launching any worker in Chapter 04 or Chapter 08, classify its peak VRAM tier:

| Workload Class | Typical Capabilities (`detect_env.py`) | Est. Peak VRAM | Requires `--unload-ollama`? | Requires Exclusive GPU Lock? |
|---|---|---:|---|---|
| **Heavy 3D Generation** | `mesh_3d` (Hunyuan3D-2.1, TRELLIS) | `8.5–13.5 GB` | **YES (Mandatory)** | **YES (Mandatory)** |
| **3D Rigging & Motion** | `rig_3d` (UniRig, MoMask, AnyTop) | `6.0–11.0 GB` | **YES (Mandatory)** | **YES (Mandatory)** |
| **AI Music / SFX / TTS** | `bgm`, `sfx`, `voice_tts` (ACE-Step, Stable Audio, neural TTS/LoRA) | `4.5–9.5 GB` | **YES (Mandatory)** | **YES (Mandatory)** |
| **Neural Cutout / Video** | `cutout` (BiRefNet/ISNet GPU), Blender Cycles GPU | `3.0–7.0 GB` | Recommended if Ollama >= 8B | **YES** |
| **Remote / Headless Browser / CPU** | `image_gen` (cloud/browser lanes), `vector_svg`, `godot --headless`, `ffmpeg` CPU | `< 1.0 GB` | No | No (safe to run concurrently) |

**Budget Rule:** On a 12–16 GB GPU, `OS + Desktop Compositor (~1.2 GB)` + `Resident 8B–14B Ollama LLM (~6–10 GB)` leaves only `2–8 GB` free. Launching any `>= 4.5 GB` PyTorch/CUDA worker without evicting Ollama first causes immediate `CUDA out of memory` or silent shared-RAM spillover (10× slower).

### 2. Evict Local LLMs & Acquire the Cross-Process Mutex

Always wrap local heavy GPU jobs with `adapters/vram_guard.py`:

```bash
# Unload Ollama only (standalone pre-flight check)
python adapters/vram_guard.py --unload-ollama

# Unload Ollama + acquire exclusive mutex + run heavy GPU command
python adapters/vram_guard.py --unload-ollama --timeout-sec 300 --run <python_exe> <worker_script> [args...]
```

How `adapters/vram_guard.py` guarantees safety across independent processes and parallel subagents:
1. Queries `GET <ollama_url>/api/ps` (default `http://127.0.0.1:11434`, configurable via `OLLAMA_HOST` or `--ollama-url`) with a `3.0s` timeout. If Ollama is not installed or stopped, it records `reachable: false` and continues without failing.
2. For each active model returned by `/api/ps`, sends `POST /api/generate` with `{"model": "<name>", "keep_alive": 0}` so Ollama immediately drops the weights from VRAM.
3. Acquires the OS-level exclusive lock:
   - **Windows:** `kernel32.CreateMutexW(None, False, "Local\\WorkSuite_GPU_Heavy")` + `WaitForSingleObject(handle, timeout_ms)`. Handles `WAIT_ABANDONED` (`0x80`) cleanly if a prior worker crashed hard.
   - **Linux / macOS:** `fcntl.flock(fd, fcntl.LOCK_EX)` on `<tempdir>/gsk_gpu_heavy.lock`.
4. Executes the child command synchronously inside a `try ... finally` block that ALWAYS releases and closes the lock handle on exit.

### 3. Pipeline CPU/Network Work Concurrently with Serialized GPU Work

To maximize throughput without causing OOM:
- **Never** run two `mesh_3d`, `rig_3d`, `bgm`, or `sfx` GPU jobs in parallel on a single GPU. Queue them sequentially under `vram_guard.py` (using `--timeout-sec 600` for batch queues).
- **Do** run CPU/network lanes in parallel with the single active GPU lane:
  - Lane 1 (GPU Mutex): `mesh_3d` -> `rig_3d` -> `bgm` -> `sfx` (strictly serialized).
  - Lane 2 (CPU): Godot headless simulation tests, level solver generation, JSON schema checks.
  - Lane 3 (Network/Browser): Cloud API or multi-account image generation (`image_gen`).

### 4. Enforce Post-Job VRAM Reclamation in Custom Python Workers

Whenever authoring or invoking custom PyTorch/CUDA helper scripts inside a game repo (`tools/`), enforce deterministic teardown before process exit:

```python
import gc

def release_gpu_memory(*objects) -> None:
    for obj in objects:
        del obj
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
    except ImportError:
        pass
```

Also ensure any persistent local HTTP worker (such as local audio or TTS servers) exposes an idle unload or runs strictly one job per queue slot so it never retains unfreed tensors across waves.

### 5. Diagnose & Recover from OOM or Lock Contention

If a local GPU worker fails with `CUDA out of memory` or `Timed out waiting for GPU mutex`:
1. Confirm no resident Ollama model reloaded via background chat (`python adapters/vram_guard.py --unload-ollama`).
2. Inspect active GPU-heavy child processes (Blender headless renders, local TTS/audio servers, or a lingering previous wave worker) and wait for clean exit or kill ONLY the PID owned by the current automation run.
3. For 12 GB cards running heavy 3D or audio inference, enable worker-level low-VRAM flags (e.g., `fp16`/`bf16`, sequential CPU offload, smaller batch size `1`) before retrying under `--timeout-sec 600`.
4. Never bypass `Local\WorkSuite_GPU_Heavy` by spawning a second parallel GPU lane to "go faster" — shared-RAM thrashing makes two parallel jobs take 4–10× longer than two serialized jobs.

## Verification Gate

Run the built-in self-test and confirm safe fallback behavior before dispatching GPU asset waves:

```bash
# 1. Verify cross-process mutex acquire/release and unreachable-Ollama graceful no-op
python adapters/vram_guard.py --self-test

# 2. Verify live Ollama eviction (safe no-op if Ollama is offline)
python adapters/vram_guard.py --unload-ollama

# 3. Verify wrapped command exit code propagation
python adapters/vram_guard.py --unload-ollama --timeout-sec 30 --run python -c "print('GPU_SLOT_OK')"
```

**Pass Criteria:**
- `--self-test` exits `0` and prints `{"self_test": "PASS", "lock_backend": "windows_mutex" | "posix_flock"}`.
- `--unload-ollama` exits `0` whether Ollama is running or absent.
- Wrapped test command prints `GPU_SLOT_OK` and exits `0`; lock is released immediately afterward.

## Lessons

| Mistake | Rule | Enforced By |
|---|---|---|
| Starting 3D mesh generation or AI music while a local 14B Ollama model sits idle in VRAM causes instant CUDA OOM | Always pass `--unload-ollama` to `adapters/vram_guard.py` before any `>= 4.5 GB` local GPU job | `adapters/vram_guard.py` `unload_ollama_models()` |
| Two parallel subagents launch local GPU jobs simultaneously and thrash into Windows Shared GPU Memory (10x slowdown) | Serialize every local GPU job behind `Local\WorkSuite_GPU_Heavy` (Windows) or `fcntl.flock` (POSIX) | `adapters/vram_guard.py` `acquire_gpu_lock()` |
| Hardcoding `nvidia-smi` or assuming Ollama is always running breaks Tier B/C users on laptops or cloud CI | Treat unreachable Ollama as a clean no-op (`reachable: false`) and use stdlib-only OS locking | `adapters/vram_guard.py --self-test` |
| Leaving a crashed worker's lock stuck blocks all subsequent waves until manual reboot | Use OS kernel mutexes (`WAIT_ABANDONED` auto-recovery on Windows, kernel fd release on POSIX) instead of plain `.lock` sentinel files | `acquire_gpu_lock()` kernel handle lifecycle |
| Forgetting to terminate child Python/PyTorch subprocess trees leaks gigabytes of orphaned VRAM after a timeout | Call `release_gpu_memory()` on teardown and kill full process trees when a GPU command exceeds its watchdog timeout | Post-job cleanup + orchestrator timeout policy |
