# Games Academy (`gsk-*`) — Multi-AI Operating Manual (`AGENTS.md`)

> **Single Source of Truth** for **Antigravity**, **OpenAI Codex**, **Claude Code**, Cursor, Gemini CLI, and any agent operating inside or consuming **Games Academy** (11 Chapters · 41 `gsk-*` Skills · 3-Tier Portability Adapters · Automated Gate Pipeline).

---

## 1. Repository Map

```text
<ACADEMY_ROOT>/
  AGENTS.md                        # Canonical multi-AI instructions (this file)
  CLAUDE.md                        # Claude Code bridge (@AGENTS.md + pointer notes)
  FAST_DISPATCH.md                 # 1-page lookup for 5 game profiles & Fast-Track mode
  profiles.json                    # Machine-readable profile registry (used by gsk_init.py)
  manifest.json                    # Canonical 11-chapter, 41-skill catalog
  install.ps1 / install.sh         # Multi-AI installer (-Mode router | full, -Standalone)
  adapters/
    detect_env.py                  # 3-Tier capability detector (Tier A / B / C)
    vram_guard.py                  # GPU VRAM mutex lock for heavy local workers
    work_suite.example.json        # Template for gitignored work_suite.local.json
  skills/gsk-*/SKILL.md            # 41 modular skills loaded strictly on demand
  scripts/
    gsk_init.py                    # Scaffold new game workspace from profiles.json
    wave_gate.py                   # Inter-wave disjoint ownership & gate verifier
    qa_pipeline.py                 # Closed-loop L0->L4 QA orchestrator
    export_smoke_verify.py         # Cross-platform timeout-safe export & binary smoke
    pixel_forge.py                 # Procedural 2D/pixel asset generator (Tier C)
    views_align_4x4.py             # Nyquist 4x4 sprite-stacking & multi-view aligner
    dsp_ogg_synth.py               # Zero-dependency procedural SFX/OGG synth (Tier C)
    audio_lufs_master.py           # LUFS audio loudness mastering
    orphan_and_dup_scanner.py      # Dead asset & SHA-256 duplicate auditor
    godot_import_vram_opt.py       # 4x VRAM texture compression (.import) optimizer
    build_hygiene_audit.py         # Export hygiene, secret scan & regional license gate
    i18n_lexicon_linter.py         # Locale key/placeholder/expansion & lexicon linter
    ui_and_actor_asset_audit.py    # 9-slice UI, animated actor & pointer-trap auditor
    godot_headless_harness/        # check_scripts.gd, check_data_contracts.gd,
                                   # offscreen_shots.gd, soak_runner.gd,
                                   # perf_probe.gd, cull_offscreen_3d.gd,
                                   # win32_companion_helper.cs
  templates/                       # GDD, SYSTEMS, ART_BIBLE, BALANCE_LEDGER,
                                   # BRIEF_FAST_TRACK, CONTRACT, SECURITY_AUDIT
  tests/verify_academy.py          # Repository integrity & Open-Source Leak Gate
```

---

## 2. Architecture: 1 Entry Point + On-Demand Progressive Disclosure

Do **NOT** preload all 41 `SKILL.md` files into an agent's context window.

1. **Global Gateway Footprint (`-Mode router`, default for `-Global`):**
   Only **3 gateway skills** are installed into `~/.agents/skills/` (shared natively by Antigravity & OpenAI Codex, junctioned/symlinked to `~/.claude/skills/` for Claude Code):
   - `gsk-router` — triage, profile selection, Fast-Track vs Full mode, phase routing
   - `gsk-wave-orchestrator` — multi-agent parallel wave dispatch & disjoint ownership
   - `gsk-qa-autofix-gate` — closed-loop L0->L4 QA pipeline & 3-round auto-fix router
2. **On-Demand Phase Loading:**
   - Load **3–5 active skills per phase** according to `FAST_DISPATCH.md` / `profiles.json`.
   - Give each parallel worker **at most 1–2 skills** scoped strictly to its owned files.
   - Read downstream skills directly from `$GSK_ACADEMY_ROOT/skills/<skill>/SKILL.md` on demand.

---

## 3. Academy Root Path Resolution (`$GSK_ACADEMY_ROOT` / `.gsk_root`)

Whenever an agent runs inside a downstream `<GAME_ROOT>`, resolve `<ACADEMY_ROOT>` in this exact priority order:

1. Environment variable `GSK_ACADEMY_ROOT` (if set and directory exists)
2. `<GAME_ROOT>/.gsk_root` (single-line UTF-8 path written by `install.ps1`/`install.sh` or `gsk_init.py`)
3. Installed gateway skill marker: `<GAME_ROOT>/.agents/skills/gsk-router/.gsk_root`
4. Global marker: `~/.agents/skills/.gsk_academy_root`
5. Fallback: current directory `.` (when running inside the Games Academy repo itself)

Never hardcode machine-specific absolute paths in tracked game or academy files.

---

## 4. Fast Dispatch & 5 Game Profiles

Before writing code or heavy design docs, select one of the **5 canonical profiles** in `FAST_DISPATCH.md` (`profiles.json`):

| Profile ID | Target Genre / Stack | Abstract Assets Allowed |
|---|---|---|
| `2d_mobile_puzzle` | 2D Portrait/Landscape Mobile Puzzle & Casual (Godot 4.8) | `true` (clean vector/geometric pieces allowed when styled) |
| `2d_pixel_action` | 2D Pixel-Art Action / Roguelite / Platformer (Godot 4.8) | `false` (strict integer pixel grid & sprite sheets required) |
| `25d_sprite_stack` | 2.5D Isometric / Sprite-Stacking / Diorama (Godot 4.8) | `false` (aligned 4x4/stacked sprites & depth passes required) |
| `3d_lowpoly_multi` | 3D Low-Poly Action / Arena / Multiplayer (Godot 4.8) | `false` (retopo `.glb`, rigged skeletons, LODs required) |
| `web_html5_casual` | Instant Web HTML5 / Canvas2D / Three.js Casual (ES Modules) | `true` (crisp Canvas/SVG/procedural primitives allowed) |

**Fast-Track Vertical Slice Mode:** For rapid prototyping or game jams, skip the 4 heavy Wave 0/1 docs (`GDD.md`, `SYSTEMS.md`, `ART_BIBLE.md`, `BALANCE_LEDGER.md`) and generate a single 1-page `docs/BRIEF_FAST_TRACK.md` + `docs/CONTRACT.md`. Graduate to full docs before locking Chapter 04 production art or Chapter 06 commercial release.

---

## 5. Unified Game Workspace Folder Tree

Every Godot 4.8 game scaffolded by Games Academy MUST adhere to this single canonical layout (so `wave_gate.py`, `qa_pipeline.py`, and all 41 skills share identical paths):

```text
<GAME_ROOT>/
  project.godot
  scenes/main.tscn               # Thin root scene; build UI/sub-trees code-first
  scripts/
    sim/                         # Pure deterministic RefCounted sim (ZERO Node/Audio)
    core/                        # Thin autoloads (EventBus, DataRegistry, Config)
    services/                    # Atomic save (persist=false guard), i18n, ads, telemetry
    view/                        # Gameplay renderers, camera, InputRouter
    view/ui/                     # Code-first HUD, screens, modals, UiKit
    vfx/                         # Pooled particles, hit-stop, trauma shake, shaders
    audio/                       # Bus router (Master/BGM/SFX/UI/Voice), pitch SFX/BGM
  data/
    config.json                  # Tunable balance constants
    lexicon.json                 # Canonical brand terms & forbidden terms
    locales/en.json              # Base localization table (+ vi.json, etc.)
  assets/
    asset_manifest.json          # Single authoritative asset + regional license ledger
  art/originals/                 # Immutable master art (.gdignore REQUIRED)
  tests/                         # Headless unit, sim, input E2E, data contract tests
  qa/                            # Reports & screenshots (.gdignore REQUIRED)
  docs/                          # CONTRACT.md, BRIEF_FAST_TRACK.md or full 4 docs
```

---

## 6. Standard Automation Commands

```bash
# 1. Probe host 3-Tier capabilities (Tier A / B / C)
python "$GSK_ACADEMY_ROOT/adapters/detect_env.py" --json

# 2. Initialize a new game workspace from profiles.json (Fast-Track or Full)
python "$GSK_ACADEMY_ROOT/scripts/gsk_init.py" --target "<GAME_ROOT>" --profile 2d_mobile_puzzle --title "My Game" --fast-track

# 3. Verify inter-wave disjoint ownership & blocking gate after every Wave
python "$GSK_ACADEMY_ROOT/scripts/wave_gate.py" --target "<GAME_ROOT>" --wave W2

# 4. Run closed-loop QA pipeline (L0 static -> L1 sim/soak -> L2 visual/tap -> L3 perf -> L4 export)
python "$GSK_ACADEMY_ROOT/scripts/qa_pipeline.py" --target "<GAME_ROOT>" --levels L0,L1,L2

# 5. Cross-platform timeout-safe export artifact freshness & real binary smoke check
python "$GSK_ACADEMY_ROOT/scripts/export_smoke_verify.py" --artifact "<GAME_ROOT>/build/windows/Game.exe" --source "<GAME_ROOT>" --max-mb 150 --boot-seconds 3

# 6. Verify Games Academy repo integrity & Open-Source Leak Gate
python "$GSK_ACADEMY_ROOT/tests/verify_academy.py"
```

---

## 7. Multi-AI Dispatch & Safety Laws

| Capability | Antigravity | Claude Code | OpenAI Codex | Fallback (Single Agent) |
|---|---|---|---|---|
| Skill Discovery | `~/.agents/skills/` + `<GAME_ROOT>/.agents/skills/` | `~/.claude/skills/` + `<GAME_ROOT>/.claude/skills/` | `~/.agents/skills/` + `<GAME_ROOT>/.agents/skills/` | Read `$GSK_ACADEMY_ROOT/skills/*/SKILL.md` |
| Parallel Workers | `invoke_subagent` + `schedule` watchdog (`180–300s`) | `Agent` tool (parallel calls in one turn) | Parallel task threads / worktrees | Sequential lane execution per Wave |
| Ownership Gate | `wave_gate.py` between waves | `wave_gate.py` between waves | `wave_gate.py` between waves | `wave_gate.py` after each lane |

**Non-Negotiable Safety & Hygiene Rules:**
1. **Strict Disjoint File Ownership:** Parallel workers NEVER edit outside their `docs/CONTRACT.md` globs. Out-of-scope needs are emitted as `schema_proposals` for the Coordinator to apply between waves.
2. **Safe Off-Screen GPU Testing:** Never open test windows on the primary monitor or steal user focus. Always route GUI/GPU visual checks to a secondary monitor (`--screen <non_primary>`) or off-screen coordinates `--position -16000,-16000` with `always_on_top = false`, `--no-focus`, `--audio-driver Dummy`, and `persist = false`.
3. **Immutable Originals:** Never call `.resize()` or `.thumbnail()` on `art/originals/`; always copy into `assets/` first.
4. **Open-Source Hygiene:** Keep local machine paths and secrets exclusively in gitignored `adapters/work_suite.local.json` or CI environment variables. Never commit personal usernames, local drive roots, or private project names into tracked files.
