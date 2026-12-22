# Games Academy (`gsk-*`) — The Open-Source AI Game Development Encyclopedia

> **Turn a raw game idea into a shipped, 60 FPS, secured, marketed, commercial-ready game — with any AI coding agent.**
>
> *Bộ Bách Khoa Toàn Thư Skill Làm Game Mã Nguồn Mở (MIT) theo chuẩn đa-AI (`AGENTS.md` + `.agents/skills/` dùng chung cho Antigravity, OpenAI Codex, Claude Code) gồm **11 Chương · 41 Skill `gsk-*` · 5 Game Profiles · Bộ Adapter 3 Tầng · Pipeline Tự Động Hóa Khép Kín**.*

---

## Why Games Academy?

Most AI game-dev prompts stop at a fragile prototype. **Games Academy** encodes the complete production pipeline of an indie-to-commercial studio across **11 gated chapters**, targeting **Godot 4.8** (Windows `.exe`, Android `.apk`/`.aab`, iOS `.ipa`, WebAssembly) and **Web HTML5 / Three.js** (with an optional Unity bridge):

- **Multi-AI Single Standard (`AGENTS.md` + `CLAUDE.md` + `.agents/skills/`):** One canonical operating manual and skill mirror shared cleanly across **Antigravity**, **OpenAI Codex**, and **Claude Code** with zero duplicate global copies.
- **1 Entry Point + On-Demand Progressive Disclosure (`-Mode router`):** Global installs place only **3 gateway skills** (`gsk-router`, `gsk-wave-orchestrator`, `gsk-qa-autofix-gate`) plus `.gsk_root` markers so your agent's context is never flooded with 41 descriptions. Active phases load only **3–5 skills** (`1–2` skills per parallel worker).
- **Fast Dispatch & Fast-Track Vertical Slice (`FAST_DISPATCH.md` + `profiles.json`):** Pick 1 of 5 pre-tuned profiles (`2d_mobile_puzzle`, `2d_pixel_action`, `25d_sprite_stack`, `3d_lowpoly_multi`, `web_html5_casual`) and scaffold a workspace in seconds with `scripts/gsk_init.py`. Use `--fast-track` (`templates/BRIEF_FAST_TRACK.template.md`) + Mock Snapshot JSON (`templates/CONTRACT.template.md`) to run Wave 2 Sim and Wave 3 UI/VFX/Audio **in parallel**!
- **Closed-Loop QA & 3-Round Auto-Fix (`gsk-qa-autofix-gate` + `qa_pipeline.py`):** Automated L0 -> L4 verification (`check_scripts.gd`, `check_data_contracts.gd`, `soak_runner.gd`, safe off-screen `offscreen_shots.gd` with text-overflow/button-overlap/stderr checks, `perf_probe.gd`, and cross-platform `export_smoke_verify.py`) routed back to exact file owners.
- **3-Tier Portability Adapter (`adapters/detect_env.py`):**
  - **Tier A (Local Studio GPU Suite):** Hooks local image/cutout/3D/rig/SFX/BGM/TTS/video/publishing workers via a gitignored `adapters/work_suite.local.json`.
  - **Tier B (Open CLI, MCP & Cloud APIs):** Works out of the box with `blender-mcp`, `godot-mcp`, `ffmpeg`, `@gltf-transform/cli`, and standard cloud API keys.
  - **Tier C (Zero-Dependency Offline Fallback):** Ships real Python/GDScript tools (`pixel_forge.py`, `views_align_4x4.py`, `dsp_ogg_synth.py`, procedural shaders, CC0 packs) so **anyone with zero paid APIs or GPUs can still ship a complete game**.

---

## Quick Start (1 Minute)

### Option 1 — Universal Skills CLI (`npx skills add`)
```bash
npx skills add sonvtbatdan/Games-Academy
```

Or clone directly:
```bash
git clone https://github.com/sonvtbatdan/Games-Academy.git
```

### Option 2 — Local Multi-AI Installer (Windows / macOS / Linux)

By default, `-Global` uses `-Mode router` (installs only the **3 gateway skills** into `~/.agents/skills/`, mirrors them to `~/.claude/skills/` via Junction/symlink, and writes `.gsk_academy_root` + `.gsk_root` discovery markers).

```powershell
# List all 41 gsk-* skills (tags the 3 [gateway] skills)
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -List

# Recommended: Global multi-AI gateway install (3 router skills, zero context bloat)
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Global -Mode router

# Or install all 41 skills globally
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Global -Mode full

# Install into a specific game workspace (.agents/skills + .claude/skills junction + .gsk_root)
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Target "C:\path\to\my-new-game"

# Or copy full standalone bundle (all 41 skills + adapters/scripts/templates) into a game workspace
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Target "C:\path\to\my-new-game" -Standalone
```

```bash
# macOS / Linux / Git Bash
./install.sh --list
./install.sh --global --mode router
./install.sh --target /path/to/my-new-game
./install.sh --target /path/to/my-new-game --standalone
```

### Option 3 — Probe Capabilities & Scaffold a Game Workspace
```bash
# Check your machine's 3-Tier capabilities (Tier A / B / C)
python adapters/detect_env.py --json

# Scaffold a new game from profiles.json (Fast-Track Vertical Slice mode)
python scripts/gsk_init.py --target /path/to/my-new-game --profile 2d_mobile_puzzle --title "My Game" --fast-track

# Enforce inter-wave disjoint ownership after every parallel Wave
python scripts/wave_gate.py --target /path/to/my-new-game --wave W2

# Run closed-loop L0 -> L4 QA pipeline
python scripts/qa_pipeline.py --target /path/to/my-new-game --levels L0,L1,L2
```
*(To connect local GPU/Studio workers for Tier A, copy `adapters/work_suite.example.json` to `adapters/work_suite.local.json` and fill in your local paths — it is gitignored automatically.)*

### Start Building a Game
Open your AI coding assistant (**Antigravity**, **Claude Code**, **OpenAI Codex**, Cursor, Gemini CLI) in your game folder and say:
> `Use gsk-router in Fast-Track mode with profile 2d_mobile_puzzle to build a portrait mobile puzzle game where a miner digs tunnels using chain-reaction TNT.`

---

## The 11-Chapter Encyclopedia (41 `gsk-*` Skills)

| Ch. | Chapter Name | Skills (`skills/gsk-*/SKILL.md`) |
|---|---|---|
| **00** | **Orchestration, Router & Portability** | `gsk-router`, `gsk-wave-orchestrator`, `gsk-vram-scheduler` |
| **01** | **Idea, Teardown, Plan & Theoretical Balance** | `gsk-idea-teardown`, `gsk-world-lexicon-art-bible`, `gsk-systems-ledger-blueprint` |
| **02** | **Core Framework & Playable Greybox** | `gsk-engine-scaffold`, `gsk-headless-sim-core`, `gsk-atomic-save`, `gsk-responsive-ui-shell`, `gsk-desktop-companion-win32` |
| **03** | **Gameplay Optimization, Math Levels & Balance** | `gsk-solver-level-gen`, `gsk-bot-balance-arena`, `gsk-combat-economy-item-balancer`, `gsk-live-crucible-studio` |
| **04** | **Full Asset Production (2D, 2.5D, 3D & Audio)** | `gsk-batch-image-sheets`, `gsk-cutout-defringe-watermark`, `gsk-even-pixel-and-palette`, `gsk-spritesheet-ui-and-vfx`, `gsk-sprite-stacking-3d`, `gsk-ai-3d-mesh-gen`, `gsk-blender-retopo-normal-bake`, `gsk-3d-rig-and-motion`, `gsk-game-audio-sfx-bgm-voice` |
| **05** | **Asset Binding, Closed-Loop QA & 7-Layer Polish** | `gsk-safe-asset-binding`, `gsk-offscreen-visual-tap-qa`, `gsk-blind-playtest-and-soak`, `gsk-seven-layer-game-feel`, `gsk-qa-autofix-gate` |
| **06** | **Extreme Optimization (Smallest Binary & >= 60 FPS)** | `gsk-frustum-culling-pruner`, `gsk-orphan-vram-and-audio-diet`, `gsk-3d-reuse-lod-and-gltf-pack`, `gsk-runtime-60fps-and-binary-strip` |
| **07** | **Security, Anti-Hack, Anti-RE & Asset Protection** | `gsk-pck-encrypt-and-gdmaim`, `gsk-client-anticheat-save-hmac`, `gsk-server-authoritative-pentest` |
| **08** | **Ad Clips, Trailers, Vault & Social Publishing** | `gsk-ad-trailer-director-qc`, `gsk-ad-vault-multiplatform-pub`, `gsk-community-seeding-and-mod` |
| **09** | **Localization, Accessibility & AI License Compliance** | `gsk-i18n-a11y-ai-compliance` |
| **10** | **Monetization, Multi-Platform Packaging & LiveOps** | `gsk-monetize-export-liveops` |

---

## Included Runnable Tools, Profiles & Harnesses

- **Multi-AI Entry & Dispatch:** `AGENTS.md`, `CLAUDE.md`, `FAST_DISPATCH.md`, `profiles.json`
- **Adapters (`adapters/`):** `detect_env.py`, `vram_guard.py`, `work_suite.example.json`
- **Automation & Gate Scripts (`scripts/`):** `gsk_init.py`, `wave_gate.py`, `qa_pipeline.py`, `export_smoke_verify.py`, `pixel_forge.py`, `views_align_4x4.py`, `dsp_ogg_synth.py`, `audio_lufs_master.py`, `orphan_and_dup_scanner.py`, `godot_import_vram_opt.py`, `build_hygiene_audit.py`, `i18n_lexicon_linter.py`, `ui_and_actor_asset_audit.py`
- **Godot 4.x & Win32 Harnesses (`scripts/godot_headless_harness/`):** `check_scripts.gd`, `check_data_contracts.gd`, `offscreen_shots.gd`, `soak_runner.gd`, `perf_probe.gd`, `cull_offscreen_3d.gd`, `win32_companion_helper.cs`
- **Studio Templates (`templates/`):** `GDD.template.md`, `SYSTEMS.template.md`, `ART_BIBLE.template.md`, `BALANCE_LEDGER.template.md`, `BRIEF_FAST_TRACK.template.md`, `CONTRACT.template.md`, `SECURITY_AUDIT.template.md`

---

## Verify Repository Integrity

```bash
python tests/verify_academy.py
```

Validates all 41 `gsk-*` skills, manifest & profile parity, all Python tool `--self-test` suites, and enforces the strict Open-Source Leak Gate (zero hardcoded local paths, usernames, or private repo names in tracked files).

## License

Released under the [MIT License](LICENSE).
