---
name: gsk-router
chapter: "00_orchestration"
description: >-
  Master entry-point and progressive-disclosure router for the 11-chapter,
  40-skill Games Academy (gsk-*) encyclopedia. Probes local capabilities via
  adapters/detect_env.py, turns a raw 1-sentence game pitch or existing game
  repository into a gated 11-chapter execution plan, and loads only 2-3
  relevant gsk-* skills per milestone so context stays sharp. Trigger whenever
  starting a new commercial game from scratch, onboarding an existing game repo
  into the Games Academy pipeline, or deciding which chapter skill to load
  next. Do not use to bypass chapter exit gates or load all 40 skills at once.
---

# Games Academy Master Router (`gsk-router`)

## Chapter & Gate Contract

- **Chapter:** `00_orchestration`
- **Required Inputs:**
  - Either a raw 1–5 sentence game pitch OR an existing game repository path
  - `manifest.json` (canonical 11-chapter, 40-skill catalog)
  - Environment probe output from `python adapters/detect_env.py --json`
- **Verified Outputs:**
  - `project_charter.json` (detected tier summary, active chapter index, entry mode `greenfield` vs `existing_repo`, and current milestone's active 2–3 `gsk-*` skills)
  - Verified handoff to the exact next chapter skill(s) with explicit gate prerequisites
- **Exit Gate:**
  - `python adapters/detect_env.py --json` returns `"ok": true` across all 16 capabilities
  - `project_charter.json` locks active chapter, target engine tier, and `len(active_skills) <= 3`
  - Progressive disclosure enforced: never load more than 3 chapter skills simultaneously

## 3-Tier Execution Adapter

Every Games Academy session begins by probing host capabilities with zero hardcoded paths:

```bash
python adapters/detect_env.py --json
```

- **Tier A (Local Studio Work Suite):** Activated when `GSK_WORK_SUITE_CONFIG` or `adapters/work_suite.local.json` resolves local binaries (`godot`, `image_gen`, `cutout`, `vector_svg`, `sprite_stacking`, `mesh_3d`, `blender`, `rig_3d`, `sfx`, `bgm`, `voice_tts`, `ad_video`, `ad_publish`, `community_ops`, `motion_ref`). Automatically pairs heavy GPU steps with `gsk-vram-scheduler` (`adapters/vram_guard.py`).
- **Tier B (Open CLI / MCP / Cloud APIs):** Activated when `PATH` tools (`godot`, `blender`, `ffmpeg`, `node`, `gltf-transform`, `vtracer`, `gh`) or cloud API env vars (`OPENAI_API_KEY`, `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `MESHY_API_KEY`, `TRIPO_API_KEY`, `ELEVENLABS_API_KEY`) are present without a local studio config.
- **Tier C (Zero-Dependency Procedural / CC0 Fallback):** Activated automatically when no external workers or API keys exist. Routes to stdlib/Python procedural scripts (`scripts/pixel_forge.py`, `scripts/views_align_4x4.py`, `scripts/dsp_ogg_synth.py`), Web HTML5/Three.js fallback if Godot is absent, and verified CC0 packs.

## Step-by-Step Procedure

### 1. Run Environment Discovery & Classify Entry Mode

1. Run `python adapters/detect_env.py --json` and inspect `tier_summary` (`A`, `B`, `C`) plus `capabilities`.
2. Determine the project entry mode:
   - **`greenfield` (1-sentence pitch or empty folder):** Start at Chapter `01` (`gsk-idea-teardown`).
   - **`existing_repo` (game files already exist):** Audit existing artifacts (`docs/GDD.md`, `docs/SYSTEMS.md`, `data/*.json`, `project.godot` or `package.json`, `assets/`, `qa/`, `docs/audit/`) to pinpoint the earliest unsatisfied Chapter Exit Gate, then resume there without redoing already-verified chapters.

### 2. Enforce Progressive Disclosure (2–3 Skills Max Per Milestone)

Loading all 40 `SKILL.md` files floods context and degrades instruction adherence. Follow this strict routing discipline:
1. Keep **only `gsk-router`** loaded during triage.
2. Select **at most 2–3 `gsk-*` skills** belonging to the current active milestone.
3. Do NOT advance from Chapter `N` to Chapter `N+1` until Chapter `N`'s Verification Gate prints `PASS` (or the user explicitly approves a scoped skip, such as skipping `gsk-desktop-companion-win32` for a mobile-only game).
4. Whenever a milestone requires 2+ parallel subagents or heavy local GPU workers, pair the active chapter skills with `gsk-wave-orchestrator` and/or `gsk-vram-scheduler`.

### 3. Complete 11-Chapter, 40-Skill Routing Map (`manifest.json`)

Use this exact canonical catalog when selecting skills for any milestone:

| Ch. | Chapter Scope | Canonical `gsk-*` Skills (Exact Folder Names) | Chapter Exit Gate |
|---|---|---|---|
| **00** | Orchestration, Parallel Waves & VRAM Guard | `gsk-router`, `gsk-wave-orchestrator`, `gsk-vram-scheduler` | `detect_env.py` OK, `docs/CONTRACT.md` disjoint, `vram_guard.py --self-test` PASS |
| **01** | Idea, Art Bible, Systems Math & Blueprint | `gsk-idea-teardown`, `gsk-world-lexicon-art-bible`, `gsk-systems-ledger-blueprint` | `docs/GDD.md`, `ART_BIBLE.md`, `SYSTEMS.md`, `BALANCE_LEDGER.md`, `data/*.json` valid |
| **02** | Core Framework, Headless Sim & Greybox | `gsk-engine-scaffold`, `gsk-headless-sim-core`, `gsk-atomic-save`, `gsk-responsive-ui-shell`, `gsk-desktop-companion-win32` | Playable 2-min greybox, `0` warnings, deterministic seed replay PASS |
| **03** | Solver Level Gen & Bot Balance Arena | `gsk-solver-level-gen`, `gsk-bot-balance-arena`, `gsk-combat-economy-item-balancer`, `gsk-live-crucible-studio` | `100%` solvable levels + `1,000+` bot runs within ledger targets |
| **04** | Full Assets: 2D, 2.5D, 3D & Mastered Audio | `gsk-batch-image-sheets`, `gsk-cutout-defringe-watermark`, `gsk-even-pixel-and-palette`, `gsk-spritesheet-ui-and-vfx`, `gsk-sprite-stacking-3d`, `gsk-ai-3d-mesh-gen`, `gsk-blender-retopo-normal-bake`, `gsk-3d-rig-and-motion`, `gsk-game-audio-sfx-bgm-voice` | Immutable `art/originals/`, clean runtime `assets/`, LUFS-mastered audio |
| **05** | Asset Binding, Offscreen QA, Playtest & Polish | `gsk-safe-asset-binding`, `gsk-offscreen-visual-tap-qa`, `gsk-blind-playtest-and-soak`, `gsk-seven-layer-game-feel` | `0` broken paths, visual/tap/soak/blind QA PASS, 7-layer feel verified |
| **06** | Extreme Optimization (`>= 60 FPS` & Smallest Binary) | `gsk-frustum-culling-pruner`, `gsk-orphan-vram-and-audio-diet`, `gsk-3d-reuse-lod-and-gltf-pack`, `gsk-runtime-60fps-and-binary-strip` | Worst-case scene `>= 60 FPS`, `0` orphans/dups, slim binary verified |
| **07** | Security, PCK Encryption, Anti-Cheat & Pentest | `gsk-pck-encrypt-and-gdmaim`, `gsk-client-anticheat-save-hmac`, `gsk-server-authoritative-pentest` | `0` Critical/High audit issues, `.pck` dump blocked, PoC suite PASS |
| **08** | Ad Trailers, Hook QC, Release Vault & Social Ops | `gsk-ad-trailer-director-qc`, `gsk-ad-vault-multiplatform-pub`, `gsk-community-seeding-and-mod` | Dual-line trailers (`Store-safe`/`Hype`) + 5 hooks `qc.html` green |
| **09** | Localization, Accessibility & AI/IP Legal Compliance | `gsk-i18n-a11y-ai-compliance` | `0` hardcoded strings/banned terms, WCAG `>= 4.5:1`, regional AI licenses clean |
| **10** | Monetization, Store Packaging, ASO & LiveOps | `gsk-monetize-export-liveops` | Real signed binary smoke-tested, ASO kit complete, anonymized telemetry active |

### 4. Write `project_charter.json` & Select Branching Skips

Record the active routing state at project root so any resumed session picks up cleanly:

```json
{
  "schema_version": 1,
  "entry_mode": "greenfield",
  "active_chapter": "01_idea_and_plan",
  "active_skills": ["gsk-idea-teardown", "gsk-world-lexicon-art-bible"],
  "tier_summary": {"A": 0, "B": 4, "C": 12},
  "optional_skills_skipped": {
    "gsk-desktop-companion-win32": "Mobile portrait game; no Win32 companion needed",
    "gsk-server-authoritative-pentest": "Pure offline single-player; client-side Ch.07 only"
  },
  "completed_gates": []
}
```

**Execution Order Note:** Complete Chapter `09` (i18n, a11y, AI regional licensing) and Chapter `10` (signed store packaging) cleanly with Chapter `08` (marketing clips captured from the polished, localized build) so store trailers reflect final localized visuals and obey `EU`/`UK`/`KR` asset rules.

### 5. Existing-Repo Triage & Gate-Resumption Matrix

When invoked on an existing game repository (`entry_mode: "existing_repo"`), scan for the highest satisfied gate before routing:

| Observed Repository State | Missing Gate | Route Immediately To |
|---|---|---|
| Raw pitch only, or missing `docs/GDD.md` / `docs/SYSTEMS.md` | Ch.01 Blueprint | `gsk-idea-teardown` -> `gsk-world-lexicon-art-bible` -> `gsk-systems-ledger-blueprint` |
| Design docs exist, no runnable greybox or no deterministic `sim/` | Ch.02 Core Framework | `gsk-engine-scaffold` + `gsk-headless-sim-core` + `gsk-atomic-save` |
| Playable greybox exists, no solver-verified levels or bot report | Ch.03 Gameplay & Balance | `gsk-solver-level-gen` + `gsk-bot-balance-arena` |
| Balanced greybox exists, missing final `assets/` or LUFS audio | Ch.04 Assets & Audio | Select 2–3 matching 2D/2.5D/3D/Audio skills + `gsk-vram-scheduler` |
| Assets exist, no offscreen QA shots or blind playtest report | Ch.05 Integration & Polish | `gsk-safe-asset-binding` + `gsk-offscreen-visual-tap-qa` + `gsk-seven-layer-game-feel` |
| Feature-complete game, unprofiled FPS or oversized build | Ch.06 Optimization | `gsk-orphan-vram-and-audio-diet` + `gsk-runtime-60fps-and-binary-strip` |
| Optimized game, missing `docs/audit/` or release hardening | Ch.07 / Ch.09 / Ch.10 | `gsk-pck-encrypt-and-gdmaim` + `gsk-i18n-a11y-ai-compliance` + `gsk-monetize-export-liveops` |

## Verification Gate

Verify router readiness, manifest integrity, and charter discipline before loading downstream skills:

```bash
# 1. Verify environment probe returns ok=true across all 16 capabilities
python -c "import json,subprocess; r=json.loads(subprocess.check_output(['python','adapters/detect_env.py','--json'],text=True)); assert r['ok'] and len(r['capabilities'])==16; print('DETECT_ENV_PASS', r['tier_summary'])"

# 2. Verify manifest.json lists all 11 chapters and 40 unique gsk-* skills
python -c "import json; m=json.load(open('manifest.json',encoding='utf-8')); sk=[s for c in m['chapters'] for s in c['skills']]; assert len(m['chapters'])==11 and len(sk)==40 and len(set(sk))==40, f'Bad manifest: ch={len(m[\"chapters\"])} sk={len(sk)}'; print('MANIFEST_40_SKILLS_PASS')"

# 3. Verify project_charter.json enforces progressive disclosure (<= 3 active skills)
python -c "import json; c=json.load(open('project_charter.json',encoding='utf-8')); assert 1<=len(c['active_skills'])<=3, 'Load only 1-3 skills per milestone'; print('CHARTER_PASS', c['active_chapter'], c['active_skills'])"
```

**Pass Criteria:**
- `detect_env.py --self-test` exits `0` with `"self_test": "PASS"`.
- `manifest.json` resolves exactly `11` chapters and `40` unique `gsk-*` skills.
- `project_charter.json` exists with `1 <= len(active_skills) <= 3` and every listed skill present in `manifest.json`.

## Lessons

| Mistake | Rule | Enforced By |
|---|---|---|
| Loading 15–40 `SKILL.md` files into one prompt bloats context and causes the model to skip verification gates | Enforce strict progressive disclosure: load `gsk-router` first, then at most 2–3 skills for the active milestone | `project_charter.json` `len(active_skills) <= 3` assert |
| Assuming local studio binaries exist crashes runs on contributor or CI machines | Always probe capabilities through `python adapters/detect_env.py --json` and dispatch Tier A/B/C commands dynamically | `adapters/detect_env.py --self-test` |
| Jumping straight from a 1-sentence pitch into engine code or art generation causes broken schemas and wasted asset quota | Gate every chapter transition strictly (`Ch.01 -> Ch.02 -> Ch.03 -> Ch.04 -> Ch.05 -> Ch.06 -> Ch.07/09 -> Ch.10/08`) | `project_charter.json` `completed_gates` |
| Running optional niche skills (Win32 companion bridge, multiplayer server pentest) on games that do not need them wastes time | Explicitly log scoped skips with justification inside `project_charter.json -> optional_skills_skipped` | Step 4 charter schema |
| Capturing ad trailers before localization and 60 FPS optimization yields stuttery or mismatched store videos | Keep final `gsk-ad-trailer-director-qc` capture after Ch.05–06 polish (and Ch.09 localization for store-safe builds) | Chapter 08/09/10 ordering rule |
