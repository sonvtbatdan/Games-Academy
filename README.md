# Games Academy (`gsk-*`) — The Open-Source AI Game Development Encyclopedia

> **Turn a raw game idea into a shipped, 60 FPS, secured, marketed, commercial-ready game — with any AI coding agent.**
>
> *Bộ Bách Khoa Toàn Thư Skill Làm Game Mã Nguồn Mở (MIT) gồm **11 Chương · 40 Skill `gsk-*` · Bộ Adapter 3 Tầng · 15 Script/Harness thực thi**, thiết kế để bất kỳ ai cũng có thể đưa cho AI của mình đọc và tự xây dựng game trọn gói từ ý tưởng ban đầu.*

---

## Why Games Academy?

Most AI game-dev prompts stop at a fragile prototype. **Games Academy** encodes the complete production pipeline of an indie-to-commercial studio across **11 gated chapters**, targeting **Godot 4.8** (Windows `.exe`, Android `.apk`/`.aab`, iOS `.ipa`, WebAssembly) and **Web HTML5 / Three.js** (with an optional Unity bridge):

- **Progressive Disclosure (`gsk-router`):** Never floods the AI context window — loads only the 2–3 skills needed for the active chapter and verifies every exit gate before advancing.
- **3-Tier Portability Adapter (`adapters/detect_env.py`):**
  - **Tier A (Local Studio GPU Suite):** Hooks local image/cutout/3D/rig/SFX/BGM/TTS/video/publishing workers via a gitignored `adapters/work_suite.local.json`.
  - **Tier B (Open CLI, MCP & Cloud APIs):** Works out of the box with `blender-mcp`, `godot-mcp`, `ffmpeg`, `@gltf-transform/cli`, and standard cloud API keys.
  - **Tier C (Zero-Dependency Offline Fallback):** Ships real Python/GDScript tools (`pixel_forge.py`, `views_align_4x4.py`, `dsp_ogg_synth.py`, procedural shaders, CC0 packs) so **anyone with zero paid APIs or GPUs can still ship a complete game**.
- **Real Engineering, Zero Fluff:** Encodes solver-verified level generation, headless bot auto-balancing, Nyquist `4×4` zero-waste pixel/sprite-stacking packing, camera frustum culling, `BPTC/ETC2/ASTC` VRAM compression, custom module-stripped binary exports, `GDMaim` + AES-256 `.pck` encryption, server-authoritative anti-cheat pentesting, dual-line `Store-safe` vs `Hype` trailers, and regional AI license compliance.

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

### Option 2 — Local Install Script (Windows / macOS / Linux)
```powershell
# List all 40 gsk-* skills
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -List

# Install into a specific game workspace (.agents/skills & .claude/skills)
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Target "C:\path\to\my-new-game"

# Or install globally for Antigravity, Claude Code, Codex, Cursor, Gemini CLI
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Global
```
```bash
# macOS / Linux / Git Bash
./install.sh --list
./install.sh --target /path/to/my-new-game
./install.sh --global
```

### Option 3 — Check Your Machine's 3-Tier Capabilities
```bash
python adapters/detect_env.py
python adapters/detect_env.py --json
```
*(To connect your own local GPU/Studio workers for Tier A, copy `adapters/work_suite.example.json` to `adapters/work_suite.local.json` and fill in your local paths — it is gitignored automatically.)*

### Start Building a Game
Open your AI coding assistant (Antigravity, Claude Code, Cursor, Codex, Gemini CLI) in your game folder and say:
> `Use gsk-router to design and build a portrait mobile puzzle game where a miner digs tunnels using chain-reaction TNT.`

---

## The 11-Chapter Encyclopedia (40 `gsk-*` Skills)

| Ch. | Chapter Name | Skills (`skills/gsk-*/SKILL.md`) |
|---|---|---|
| **00** | **Orchestration, Router & Portability** | `gsk-router`, `gsk-wave-orchestrator`, `gsk-vram-scheduler` |
| **01** | **Idea, Teardown, Plan & Theoretical Balance** | `gsk-idea-teardown`, `gsk-world-lexicon-art-bible`, `gsk-systems-ledger-blueprint` |
| **02** | **Core Framework & Playable Greybox** | `gsk-engine-scaffold`, `gsk-headless-sim-core`, `gsk-atomic-save`, `gsk-responsive-ui-shell`, `gsk-desktop-companion-win32` |
| **03** | **Gameplay Optimization, Math Levels & Balance** | `gsk-solver-level-gen`, `gsk-bot-balance-arena`, `gsk-combat-economy-item-balancer`, `gsk-live-crucible-studio` |
| **04** | **Full Asset Production (2D, 2.5D, 3D & Audio)** | `gsk-batch-image-sheets`, `gsk-cutout-defringe-watermark`, `gsk-even-pixel-and-palette`, `gsk-spritesheet-ui-and-vfx`, `gsk-sprite-stacking-3d`, `gsk-ai-3d-mesh-gen`, `gsk-blender-retopo-normal-bake`, `gsk-3d-rig-and-motion`, `gsk-game-audio-sfx-bgm-voice` |
| **05** | **Asset Binding, Multi-Dept QA & 7-Layer Polish** | `gsk-safe-asset-binding`, `gsk-offscreen-visual-tap-qa`, `gsk-blind-playtest-and-soak`, `gsk-seven-layer-game-feel` |
| **06** | **Extreme Optimization (Smallest Binary & >= 60 FPS)** | `gsk-frustum-culling-pruner`, `gsk-orphan-vram-and-audio-diet`, `gsk-3d-reuse-lod-and-gltf-pack`, `gsk-runtime-60fps-and-binary-strip` |
| **07** | **Security, Anti-Hack, Anti-RE & Asset Protection** | `gsk-pck-encrypt-and-gdmaim`, `gsk-client-anticheat-save-hmac`, `gsk-server-authoritative-pentest` |
| **08** | **Ad Clips, Trailers, Vault & Social Publishing** | `gsk-ad-trailer-director-qc`, `gsk-ad-vault-multiplatform-pub`, `gsk-community-seeding-and-mod` |
| **09** | **Localization, Accessibility & AI License Compliance** | `gsk-i18n-a11y-ai-compliance` |
| **10** | **Monetization, Multi-Platform Packaging & LiveOps** | `gsk-monetize-export-liveops` |

---

## Included Runnable Tools & Harnesses

- **Adapters (`adapters/`):** `detect_env.py`, `vram_guard.py`, `work_suite.example.json`
- **Python Utilities (`scripts/`):** `pixel_forge.py`, `views_align_4x4.py`, `dsp_ogg_synth.py`, `audio_lufs_master.py`, `orphan_and_dup_scanner.py`, `godot_import_vram_opt.py`, `build_hygiene_audit.py`, `i18n_lexicon_linter.py`, `ui_and_actor_asset_audit.py`
- **Godot 4.x & Win32 Harnesses (`scripts/godot_headless_harness/`):** `check_scripts.gd`, `offscreen_shots.gd`, `perf_probe.gd`, `cull_offscreen_3d.gd`, `win32_companion_helper.cs`
- **Studio Templates (`templates/`):** `GDD.template.md`, `SYSTEMS.template.md`, `ART_BIBLE.template.md`, `BALANCE_LEDGER.template.md`, `CONTRACT.template.md`, `SECURITY_AUDIT.template.md`

---

## Verify Repository Integrity

```bash
python tests/verify_academy.py
```

Validates all 40 `gsk-*` skills, manifest parity, all 10 Python tool `--self-test` suites, and enforces strict open-source hygiene (zero hardcoded local paths or secrets in tracked files).

## License

Released under the [MIT License](LICENSE).
