---
name: gsk-router
chapter: "00_orchestration"
description: >-
  Master entry-point and Fast-Dispatch router for Games Academy (41 gsk-*
  skills). Activate for any game development task: creating a new game,
  classifying game assets on intake (2D, 2.5D, 3D character/prop/env, UI, VFX,
  audio), building 2D/2.5D/3D game assets (vector-to-ImageSet concept,
  Meshy/Hunyuan3D mesh gen, Blender retopo/normal bake, AnyRig auto-rigging/
  animation, audio), gameplay/balance, QA, 60 FPS optimization, or export.
  Probes 3-Tier env, selects 1 of 5 profiles, runs Asset Triage &
  Classification, enforces <= 5 skills/phase, and runs Fast-Track or Full
  pipelines.
---

# Games Academy Master Router (`gsk-router`)

## Chapter & Gate Contract

- **Chapter:** `00_orchestration`
- **Required Inputs:**
  - Either a raw 1–5 sentence game pitch OR an existing game repository path (`<GAME_ROOT>`)
  - Resolved `<ACADEMY_ROOT>` (`$GSK_ACADEMY_ROOT`, `.gsk_root`, or `~/.agents/skills/.gsk_academy_root`)
  - `manifest.json` (canonical 11-chapter, 41-skill catalog), `FAST_DISPATCH.md`, and `profiles.json`
  - Environment probe output from `python "$GSK_ACADEMY_ROOT/adapters/detect_env.py" --json`
- **Verified Outputs:**
  - Initialized workspace via `python "$GSK_ACADEMY_ROOT/scripts/gsk_init.py"` (or audited existing repo)
  - `project_charter.json` locking profile ID, mode (`fast_track` vs `full`), tier summary, active phase, `active_skills` (`<= 5` per phase, `1–2` per worker), and `optional_skills_skipped`
  - `assets/asset_manifest.json` locking the **Asset Triage & Classification** ledger (every planned asset tagged by category `3d_character` / `3d_prop` / `3d_environment` / `25d_stack` / `2d_character` / `2d_environment` / `ui_2d` / `vfx` / `audio` and routed to its exact Chapter 04 pipeline)
- **Exit Gate:**
  - `detect_env.py --json` returns `"ok": true` across all 16 capabilities
  - `project_charter.json` locks profile ID, active phase, and `1 <= len(active_skills) <= 5`
  - Progressive disclosure enforced: never load all 41 skills at once; each parallel worker receives `<= 2` skills

## 3-Tier Execution Adapter

First resolve `<ACADEMY_ROOT>` using this exact priority chain (zero hardcoded local paths):

1. `$GSK_ACADEMY_ROOT` environment variable
2. `<GAME_ROOT>/.gsk_root` (written by `install.ps1` / `install.sh` / `gsk_init.py`)
3. `<GAME_ROOT>/.agents/skills/gsk-router/.gsk_root`
4. `~/.agents/skills/.gsk_academy_root`
5. Current directory `.` (when running directly inside Games Academy)

Then probe host capabilities:

```bash
python "$GSK_ACADEMY_ROOT/adapters/detect_env.py" --json
```

- **Tier A (Local Studio Work Suite):** Activated when `GSK_WORK_SUITE_CONFIG` or `$GSK_ACADEMY_ROOT/adapters/work_suite.local.json` resolves local GPU/studio workers (`godot`, `image_gen`, `cutout`, `vector_svg`, `sprite_stacking`, `mesh_3d`, `blender`, `rig_3d`, `sfx`, `bgm`, `voice_tts`, `ad_video`, `ad_publish`, `community_ops`, `motion_ref`). Pair heavy local GPU tasks with `gsk-vram-scheduler` (`adapters/vram_guard.py`).
- **Tier B (Open CLI / MCP / Cloud APIs):** Activated when `PATH` tools (`godot`, `blender`, `ffmpeg`, `node`, `gltf-transform`, `vtracer`, `gh`) or cloud API env vars (`OPENAI_API_KEY`, `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `MESHY_API_KEY`, `TRIPO_API_KEY`, `ELEVENLABS_API_KEY`) are detected without a local studio config.
- **Tier C (Zero-Dependency Procedural / CC0 Fallback):** Activated automatically when no external workers or API keys exist. Routes to stdlib/Python procedural scripts (`scripts/pixel_forge.py`, `scripts/views_align_4x4.py`, `scripts/dsp_ogg_synth.py`), Web HTML5/Three.js fallback if Godot is absent, and verified CC0 packs.

## Step-by-Step Procedure

### 1. Probe Capabilities & Pick a Profile (`FAST_DISPATCH.md` + `profiles.json`)

1. Run `python "$GSK_ACADEMY_ROOT/adapters/detect_env.py" --json` and inspect `tier_summary` (`A`, `B`, `C`).
2. Read `$GSK_ACADEMY_ROOT/FAST_DISPATCH.md` and `$GSK_ACADEMY_ROOT/profiles.json` to pick **1 of the 5 canonical profiles**:
   - `2d_mobile_puzzle` (Godot 4.8, `allow_abstract_assets: true`)
   - `2d_pixel_action` (Godot 4.8, `allow_abstract_assets: false`)
   - `25d_sprite_stack` (Godot 4.8, `allow_abstract_assets: false`)
   - `3d_lowpoly_multi` (Godot 4.8, `allow_abstract_assets: false`)
   - `web_html5_casual` (Web HTML5 / Three.js, `allow_abstract_assets: true`)
3. Choose the execution track:
   - **Fast-Track Vertical Slice (`--fast-track`):** For prototypes, jams, or validating a core loop quickly. Replaces the 4 heavy Wave 0/1 docs (`GDD.md`, `SYSTEMS.md`, `ART_BIBLE.md`, `BALANCE_LEDGER.md`) with 1-page `docs/BRIEF_FAST_TRACK.md` + `docs/CONTRACT.md` (with frozen Mock Snapshot JSON) and launches Wave 2 + Wave 3 in parallel immediately. Expand to full docs before Chapter 04 commercial art lock or Chapter 06 release.
   - **Full Commercial Pipeline:** Uses full Chapter 01–10 blueprints (`GDD.md`, `SYSTEMS.md`, `ART_BIBLE.md`, `BALANCE_LEDGER.md`, `CONTRACT.md`).
4. Scaffold a greenfield workspace in one command:

```bash
python "$GSK_ACADEMY_ROOT/scripts/gsk_init.py" \
  --target "<GAME_ROOT>" \
  --profile 2d_mobile_puzzle \
  --title "My Game" \
  --fast-track
```

For an `existing_repo`, audit existing artifacts (`docs/`, `project.godot`, `data/*.json`, `assets/asset_manifest.json`, `qa/`) and resume at the earliest unsatisfied gate without redoing passed chapters.

### 1B. Mandatory Asset Triage & Classification (`assets/asset_manifest.json`)

Immediately after selecting the profile and scaffolding the workspace (both Fast-Track and Full modes), classify **every** asset required by the new game into `assets/asset_manifest.json` before entering production. Never assume a single profile covers every asset type (for example, a 3D game still requires `ui_2d`, `vfx`, and `audio`, and a 2D/2.5D game may include a hybrid `3d_character` hero):

| Category | Dimension / Role | Chapter 04 Production Pipeline |
|---|---|---|
| `3d_character` | 3D Hero, Enemy, Boss, NPC, Creature, Mech *(animated)* | **Full 3-Stage 3D Pipeline:** Stage 1 `gsk-ai-3d-mesh-gen` (Vector→ImageSet concept → Draft `Hunyuan3D-2.1` or Production `Meshy` Game Asset / MIT `TRELLIS`) → Stage 2 `gsk-blender-retopo-normal-bake` (`<= 6k tris`, UV/Normal/AO, `Z=0`) → Stage 3 `gsk-3d-rig-and-motion` (`AnyRig` CLI / Blender Rigify by archetype: `humanoid`/`quadruped`/`winged_monster`/`robot`) |
| `3d_prop` | 3D Weapon, Pickup, Obstacle, Interactive Prop *(static)* | **2-Stage 3D Pipeline:** Stage 1 `gsk-ai-3d-mesh-gen` → Stage 2 `gsk-blender-retopo-normal-bake` (`<= 4k tris`, `COL_` collider) *(skip Stage 3 unless articulated)* |
| `3d_environment` | 3D Modular Wall, Floor, Tile, Pillar, Diorama Kit | **2-Stage Modular 3D Pipeline:** Stage 1 `gsk-ai-3d-mesh-gen` → Stage 2 `gsk-blender-retopo-normal-bake` (`0.5m/1m` grid snap + `COL_`) → Ch.06 `gsk-3d-reuse-lod-and-gltf-pack` |
| `25d_stack` | 2.5D Sprite-Stacking / Isometric Multi-Slice Objects | `gsk-batch-image-sheets` → `gsk-cutout-defringe-watermark` → `gsk-sprite-stacking-3d` |
| `2d_character` | 2D Animated Hero, Enemy, NPC (`>= 24` frames / `>= 4` clips) | `gsk-batch-image-sheets` → `gsk-cutout-defringe-watermark` → (`gsk-even-pixel-and-palette` if pixel) → `gsk-spritesheet-ui-and-vfx` |
| `2d_environment` | 2D Backgrounds, Parallax Strips, Tilesets, Static Props | `gsk-batch-image-sheets` → `gsk-cutout-defringe-watermark` → (`gsk-even-pixel-and-palette` if pixel) |
| `ui_2d` | 9-Slice Buttons (4-state), Panels, HUD, Modals, Icons, Portraits | `gsk-batch-image-sheets` → `gsk-cutout-defringe-watermark` → `gsk-spritesheet-ui-and-vfx` *(always active, including on 3D games)* |
| `vfx` | Particles, Hit/Impact, Aura, Trails, Shaders *(smooth falloff)* | `gsk-spritesheet-ui-and-vfx` + `gsk-seven-layer-game-feel` |
| `audio` | SFX, BGM, UI Cues, Voice | `gsk-game-audio-sfx-bgm-voice` |

**Hybrid Auto-Routing Rule:**
- Every entry in `assets/asset_manifest.json` tagged `3d_character`, `3d_prop`, or `3d_environment` is automatically queued into the **3D Asset Pipeline** (`gsk-ai-3d-mesh-gen` → `gsk-blender-retopo-normal-bake` → `gsk-3d-rig-and-motion` for animated characters/creatures/mechs), even if the primary project profile is 2D/2.5D.
- Conversely, `ui_2d` and `vfx` entries on a `3d_lowpoly_multi` project unlock `gsk-batch-image-sheets`, `gsk-cutout-defringe-watermark`, and `gsk-spritesheet-ui-and-vfx` on demand for the UI/VFX lane without exceeding `<= 5` skills per phase or `<= 2` skills per worker.

### 2. Enforce Progressive Disclosure (`<= 5` Skills/Phase, `1–2` Skills/Worker)

Global installs use `install.ps1 -Global` (`-Mode router` default), exposing only the **3 gateway skills** (`gsk-router`, `gsk-wave-orchestrator`, `gsk-qa-autofix-gate`) so agent context stays razor-sharp:

1. Load **3–5 active skills** for the current phase from `profiles.json` -> `profiles[id].phases[phase]`.
2. When dispatching parallel workers via `gsk-wave-orchestrator`, pass **only 1–2 skills per worker** matching its owned globs (e.g., `Agent-Sim` gets `gsk-headless-sim-core`; `Agent-UI` gets `gsk-responsive-ui-shell`).
3. Automatically skip every skill listed in `profiles[id].skip_skills` unless the user explicitly overrides.
4. Read downstream skill instructions directly from `$GSK_ACADEMY_ROOT/skills/<skill_name>/SKILL.md` only when that phase begins.

### 3. Cross-AI Platform Mapping

Games Academy uses a single `AGENTS.md` + `.agents/skills/` standard across all major AI coding environments:

| AI Platform | Skill Discovery Path | Multi-Agent Dispatch Mechanism | Watchdog / Gate Command |
|---|---|---|---|
| **Antigravity** | `~/.agents/skills/` & `<GAME_ROOT>/.agents/skills/` | `invoke_subagent` (parallel lanes) | `schedule` (`180–300s`) + `wave_gate.py` + `qa_pipeline.py` |
| **Claude Code** | `~/.claude/skills/` & `<GAME_ROOT>/.claude/skills/` *(junction/symlink)* | `Agent` tool (parallel calls in 1 turn) | `wave_gate.py` + `qa_pipeline.py` |
| **OpenAI Codex** | `~/.agents/skills/` & `<GAME_ROOT>/.agents/skills/` | Parallel task threads / isolated worktrees | `wave_gate.py` + `qa_pipeline.py` |
| **Fallback (Single AI)** | Read `$GSK_ACADEMY_ROOT/skills/*/SKILL.md` directly | Sequential lane execution respecting `CONTRACT.md` | `wave_gate.py` + `qa_pipeline.py` |

### 4. Complete 11-Chapter, 41-Skill Routing Map (`manifest.json`)

| Ch. | Chapter Scope | Canonical `gsk-*` Skills (Exact Folder Names) | Chapter Exit Gate |
|---|---|---|---|
| **00** | Orchestration, Parallel Waves & VRAM Guard | `gsk-router`, `gsk-wave-orchestrator`, `gsk-vram-scheduler` | `detect_env.py` OK, `docs/CONTRACT.md` disjoint, `wave_gate.py` PASS |
| **01** | Idea, Art Bible, Systems Math & Blueprint | `gsk-idea-teardown`, `gsk-world-lexicon-art-bible`, `gsk-systems-ledger-blueprint` | `BRIEF_FAST_TRACK.md` (Fast-Track) OR full 4 docs + valid `data/*.json` |
| **02** | Core Framework, Headless Sim & Greybox | `gsk-engine-scaffold`, `gsk-headless-sim-core`, `gsk-atomic-save`, `gsk-responsive-ui-shell`, `gsk-desktop-companion-win32` | Playable 2-min greybox, `0` warnings, deterministic seed replay PASS |
| **03** | Solver Level Gen & Bot Balance Arena | `gsk-solver-level-gen`, `gsk-bot-balance-arena`, `gsk-combat-economy-item-balancer`, `gsk-live-crucible-studio` | `100%` solvable levels + `1,000+` bot runs within ledger targets |
| **04** | Full Assets: 2D, 2.5D, 3D & Mastered Audio | `gsk-batch-image-sheets`, `gsk-cutout-defringe-watermark`, `gsk-even-pixel-and-palette`, `gsk-spritesheet-ui-and-vfx`, `gsk-sprite-stacking-3d`, `gsk-ai-3d-mesh-gen`, `gsk-blender-retopo-normal-bake`, `gsk-3d-rig-and-motion`, `gsk-game-audio-sfx-bgm-voice` | Immutable `art/originals/`, clean runtime `assets/`, LUFS-mastered audio |
| **05** | Asset Binding, QA Auto-Fix Loop & 7-Layer Polish | `gsk-safe-asset-binding`, `gsk-offscreen-visual-tap-qa`, `gsk-blind-playtest-and-soak`, `gsk-seven-layer-game-feel`, `gsk-qa-autofix-gate` | `qa_pipeline.py --target . --levels L0,L1,L2` PASS, `0` broken paths, visual/tap/soak/blind QA PASS |
| **06** | Extreme Optimization (`>= 60 FPS` & Smallest Binary) | `gsk-frustum-culling-pruner`, `gsk-orphan-vram-and-audio-diet`, `gsk-3d-reuse-lod-and-gltf-pack`, `gsk-runtime-60fps-and-binary-strip` | Worst-case scene `>= 60 FPS`, `0` orphans/dups, slim binary verified |
| **07** | Security, PCK Encryption, Anti-Cheat & Pentest | `gsk-pck-encrypt-and-gdmaim`, `gsk-client-anticheat-save-hmac`, `gsk-server-authoritative-pentest` | `0` Critical/High audit issues, `.pck` dump blocked, PoC suite PASS |
| **08** | Ad Trailers, Hook QC, Release Vault & Social Ops | `gsk-ad-trailer-director-qc`, `gsk-ad-vault-multiplatform-pub`, `gsk-community-seeding-and-mod` | Dual-line trailers (`Store-safe`/`Hype`) + 5 hooks `qc.html` green |
| **09** | Localization, Accessibility & AI/IP Legal Compliance | `gsk-i18n-a11y-ai-compliance` | `0` hardcoded strings/banned terms, WCAG `>= 4.5:1`, regional AI licenses clean |
| **10** | Monetization, Store Packaging, ASO & LiveOps | `gsk-monetize-export-liveops` | `export_smoke_verify.py` PASS on signed binary, ASO kit + LiveOps active |

### 5. Write `project_charter.json` & Triage Existing Repos

Record active routing state at `<GAME_ROOT>/project_charter.json` (generated automatically by `gsk_init.py` or created manually):

```json
{
  "schema_version": 2,
  "profile": "2d_mobile_puzzle",
  "mode": "fast_track",
  "entry_mode": "greenfield",
  "active_phase": "phase_2_core",
  "active_skills": [
    "gsk-wave-orchestrator",
    "gsk-engine-scaffold",
    "gsk-headless-sim-core",
    "gsk-atomic-save",
    "gsk-responsive-ui-shell"
  ],
  "tier_summary": {"A": 0, "B": 4, "C": 12},
  "optional_skills_skipped": ["gsk-desktop-companion-win32", "gsk-ai-3d-mesh-gen"],
  "completed_gates": ["phase_1_design"]
}
```

## Verification Gate

Verify academy root resolution, environment probe, profile registry, and charter discipline before launching Phase 2+:

```bash
# 1. Verify environment probe returns ok=true across all 16 capabilities
python -c "import json,os,subprocess; root=os.environ.get('GSK_ACADEMY_ROOT','.'); r=json.loads(subprocess.check_output(['python',os.path.join(root,'adapters','detect_env.py'),'--json'],text=True)); assert r['ok'] and len(r['capabilities'])==16; print('DETECT_ENV_PASS', r['tier_summary'])"

# 2. Verify manifest.json (41 skills) and profiles.json (5 profiles, <=5 skills/phase)
python -c "import json,os; root=os.environ.get('GSK_ACADEMY_ROOT','.'); m=json.load(open(os.path.join(root,'manifest.json'),encoding='utf-8')); sk=[s for c in m['chapters'] for s in c['skills']]; p=json.load(open(os.path.join(root,'profiles.json'),encoding='utf-8')); assert len(m['chapters'])==11 and len(sk)==41 and len(set(sk))==41 and len(p['profiles'])==5; print('MANIFEST_41_PROFILES_5_PASS')"

# 3. Verify project_charter.json enforces progressive disclosure (<= 5 skills/phase)
python -c "import json; c=json.load(open('project_charter.json',encoding='utf-8')); assert 1<=len(c['active_skills'])<=5; print('CHARTER_PASS', c.get('profile'), c.get('active_phase'), c['active_skills'])"
```

**Pass Criteria:**
- `detect_env.py --self-test` exits `0` with `"self_test": "PASS"`.
- `manifest.json` resolves `11` chapters and `41` unique `gsk-*` skills; `profiles.json` defines `5` profiles with `<= 5` skills per phase.
- `project_charter.json` locks `profile`, `mode`, and `1 <= len(active_skills) <= 5`.

## Lessons

| Mistake | Rule | Enforced By |
|---|---|---|
| Installing all 41 skills globally floods every session's prompt with irrelevant descriptions | Default `-Global` installs to `-Mode router` (only 3 gateway skills) and load chapter skills on demand from `$GSK_ACADEMY_ROOT/skills/` | `install.ps1` / `install.sh` `-Mode router` |
| Spending 45 minutes authoring 4 heavy docs before validating if a prototype core loop is fun | Use Fast-Track Vertical Slice mode (`--fast-track`) with `BRIEF_FAST_TRACK.md` + `CONTRACT.md` to reach a playable slice fast | `FAST_DISPATCH.md` + `gsk_init.py --fast-track` |
| Hardcoding absolute user paths breaks `.agents/skills` when cloned or run across machines | Always resolve `<ACADEMY_ROOT>` via `$GSK_ACADEMY_ROOT` -> `.gsk_root` -> `~/.agents/skills/.gsk_academy_root` | `.gsk_root` markers written by installer |
| Giving a single parallel worker 5+ skills causes scope drift and out-of-bounds edits | Keep phase budgets at `<= 5` skills and cap every parallel worker brief at `1–2` skills | `profiles.json` + `wave_gate.py` |
| Skipping profile-based exclusions wastes tokens running 3D/Win32 skills on a 2D mobile puzzle | Select 1 of the 5 profiles in `profiles.json` on turn 1 and honor `skip_skills` automatically | `project_charter.json` + `gsk_init.py` |
