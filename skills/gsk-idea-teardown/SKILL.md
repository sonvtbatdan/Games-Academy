---
name: gsk-idea-teardown
chapter: "01_idea_and_plan"
description: >-
  Converts a raw 1-5 sentence game concept into a locked Game Design Document
  (docs/GDD.md) and machine-readable requirements.json in a single structured
  round, applying genre archetype teardown (core verb, hook, tension, failure
  modes) and primary engine selection (Godot 4.8 GL Compatibility vs Web
  HTML5/Three.js vs optional Unity bridge). Trigger at the start of any new
  game project or when formalizing an underspecified pitch. Do not use for
  low-level formulas (use gsk-systems-ledger-blueprint) or visual palettes
  (use gsk-world-lexicon-art-bible).
---

# Idea Interview, Genre Teardown & Engine Decision (`gsk-idea-teardown`)

## Chapter & Gate Contract

- **Chapter:** `01_idea_and_plan`
- **Required Inputs:**
  - Raw user pitch (1–5 sentences describing theme, genre, or inspiration)
  - Environment capability summary from `python adapters/detect_env.py --json`
  - Template: `templates/GDD.template.md`
- **Verified Outputs:**
  - `docs/GDD.md` (populated from `templates/GDD.template.md` with Core Loop, Player Verbs, Failure Modes, Non-Goals, and Exit Checklist)
  - `requirements.json` (locked machine-readable contract for engine, renderer, resolution, platforms, languages, session target, and MVP scope)
- **Exit Gate:**
  - Single unambiguous Core Verb playable within 30 seconds
  - Primary engine, renderer, target platforms, aspect ratios, and languages locked in `requirements.json`
  - At least 3 explicit MVP Non-Goals and 3 genre failure modes documented with concrete mitigations

## 3-Tier Execution Adapter

Check installed runtimes before locking the engine choice:

```bash
python adapters/detect_env.py --capability godot --json
```

- **Tier A (Local Studio Work Suite):** Local `Godot 4.8` console/GUI binary detected (`tier: "A"`). Default to **Godot 4.8 (`GL Compatibility`)** for native PC (`.exe`), Android (`.apk`/`.aab`), iOS (`.ipa`), and optional Web export.
- **Tier B (Open CLI / MCP / Cloud APIs):** `godot` on `PATH` (`tier: "B"`) supports full Godot 4.8 native builds; if `node` is present and the pitch prioritizes zero-install browser links, select **Web HTML5 / Canvas2D / Three.js**.
- **Tier C (Zero-Dependency Procedural / CC0 Fallback):** When neither Godot nor external cloud tools exist (`godot.tier == "C"`), select **Web HTML5 / Three.js (single-bundle browser build)** so the user can still build, playtest, and ship immediately with zero paid tooling.

## Step-by-Step Procedure

### 1. Run a Single-Round Structured Brief (Never Endless Interrogation)

Extract everything already stated in the user's pitch. Only ask **one compact batch** of missing high-leverage questions (maximum 5 bullets, each with a smart default if the user says "pick defaults"):

1. **Target Platform & Orientation:** Mobile Portrait (`1080x1920`), Mobile Landscape (`1920x1080`), Desktop (`1280x720` / `1920x1080`), Desktop Companion Widget, or Zero-Install Web?
2. **Core Loop & Session Length:** Short puzzle/arcade (`1–3 min`), run-based roguelite (`5–15 min`), or persistent idle/ARPG/strategy?
3. **Visual Dimension:** Crisp 2D Pixel/Vector, 2.5D Sprite-Stacking/Isometric, or Stylized Low-Poly 3D?
4. **Connectivity:** Pure Offline Single-Player, Offline + Leaderboard, or Authoritative Online Multiplayer?
5. **Distribution Regions & Languages:** Global (`en` + `vi`/others) vs regional (critical for AI 3D licensing in Chapter 01/09).

If the user already gave enough signal (or asks for full autonomy), lock sensible defaults immediately and record them as `assumed_defaults` in `requirements.json` for quick approval.

### 2. Perform Genre Archetype Teardown

Map the concept onto one primary genre archetype (and at most one secondary twist) to inherit proven structural guards and avoid classic traps:

| Genre Archetype | Core Verb | Primary Tension | Classic Failure Modes to Block Early |
|---|---|---|---|
| **Grid / Spatial Puzzle** | Move / Slide / Place / Route | Limited moves (`par`) vs star/secondary objective | Unwinnable soft-locks; trial-and-error without telegraphed rules; trivial decoy paths |
| **Roguelite / Deckbuilder** | Draft / Position / Trigger synergy | Risky greed vs survival HP across escalating floors | Single dominant build; dead draws; runaway snowballing or flat scaling |
| **Action RPG / Desktop Idle** | Strike / Loot / Equip / Ascend | Time-to-kill efficiency vs build glass-cannon risk | Stat bloat with meaningless +1% upgrades; offline/AFK imbalance; focus-stealing windows |
| **Survival / Management** | Allocate / Build / Defend | Multi-resource scarcity vs escalating wave/time pressure | Death spirals with zero recovery; resource hoarding with no late-game sink |
| **Turn-Based Strategy / Tactics** | Command / Flank / Counter | Action economy vs terrain/cooldown opportunity cost | First-player dominance; sluggish turn resolution; opaque hit/damage math |
| **Platformer / Action** | Jump / Dash / Parry | Momentum precision vs hazard timing | Floaty input lag; unfair blind jumps; un-coyote-timed ledges |
| **Arcade / Endless** | Dodge / Chain / Score | Multiplier greed vs instant failure | Monotonous spawn patterns; sudden unreadable difficulty spikes |
| **Multiplayer PvP / Co-op** | Aim / Coordinate / Outplay | Skill expression vs latency/match fairness | Client-trust exploits (speed/aim/currency); stalled room state machines |

### 3. Apply the Engine & Renderer Decision Matrix

Select the engine strictly from technical requirements — never by hype:

| Criterion | **Godot 4.8 (`GL Compatibility`)** *(Primary Native)* | **Web HTML5 / Canvas2D / Three.js** *(Primary Browser)* | **Unity** *(Optional Bridge)* |
|---|---|---|---|
| **Best Fit** | Native PC `.exe`, Android `.apk`/`.aab`, iOS `.ipa`, 2D/2.5D/Stylized 3D, Desktop Companion | Instant URL share, embedded web portals, lightweight 2D/3D browser games, Tier C no-Godot hosts | Existing Unity studio teams or mandatory third-party Unity SDKs |
| **Headless Testing & Bot Sim** | First-class (`godot --headless --script`), deterministic `RefCounted` sim | First-class (`node` headless sim + browser verification) | Slower batch-mode startup; heavier CI footprint |
| **Binary Size & 60 FPS Floor** | Smallest native footprint with custom export template + GL Compatibility | Zero-install instant load (target `< 10 MB` initial bundle) | Larger baseline runtime overhead |
| **Mandatory Setting** | Set `renderer/rendering_method = "gl_compatibility"` and `gdscript/warnings = error` | Strict TypeScript/ES modules, fixed-timestep loop, offscreen simulation module | Locked LTS version + asmdef boundaries |

### 4. Design the 3-Horizon Core Loop & Skill Atoms

Populate `docs/GDD.md` using `templates/GDD.template.md`:
- **Micro Loop (`5–30s`):** Input -> immediate visual/audio telegraph -> world consequence.
- **Session Loop (`2–10m`):** Objective -> escalation -> climax -> clear win/loss settlement -> instant 1-tap retry.
- **Meta Loop (`Days/Weeks`):** Unlocks, mastery ratings (par/stars), progression tiers, or endless ladder.
- **Cognitive Budget Law:** Introduce at most **2 new mechanics per chapter/world**; every primary mechanic must be teachable by a safe 10-second playable encounter rather than a wall of tutorial text.
- **Explicit Non-Goals:** Cut 3–5 tempting scope traps (e.g., no custom map editor, no live chat, no branching 10-hour dialogue tree in MVP).

### 5. Write `requirements.json`

Emit a validated `requirements.json` at the project root so Chapters 02–10 read the exact locked constraints:

```json
{
  "schema_version": 1,
  "title": "Working Title",
  "slug": "working-title",
  "genre_primary": "grid_puzzle",
  "core_verb": "slide_and_bridge",
  "engine": "godot_4_8",
  "renderer": "gl_compatibility",
  "platforms": ["android", "windows"],
  "aspect_ratios": ["1080x1920", "1280x720"],
  "languages": ["en", "vi"],
  "distribution_regions": ["US", "EU", "UK", "KR", "JP", "SEA"],
  "connectivity": "offline_singleplayer",
  "session_length_minutes": [2, 5],
  "mvp_non_goals": ["multiplayer_pvp", "user_level_editor", "voice_acting"],
  "assumed_defaults": []
}
```

### 6. First-Minute Onboarding & Vertical-Slice Litmus Check

Before closing `gsk-idea-teardown`, run a 5-point design sanity audit on `docs/GDD.md`:
1. **30-Second Hook:** Does the player perform the Core Verb within 30 seconds of pressing Start (zero multi-screen lore walls)?
2. **One-Screen Clarity:** Can every critical state (goal, remaining moves/HP, active hazard) fit legibly inside the primary target resolution (`1080x1920` or `1280x720`) without tiny sub-12px text?
3. **Clear Win/Loss Causality:** When a player loses, can they state in one sentence *why* they lost and *what* they would try differently on retry?
4. **Greybox Viability:** Can the core loop be genuinely fun using colored rectangles/primitives in Chapter 02 before a single art asset is generated?
5. **Scope Guard:** Can MVP ship with `<= 1` core scene/arena, `<= 3` enemy/obstacle archetypes, and `<= 2` resource currencies? If not, trim excess features into `mvp_non_goals`.

## Verification Gate

Validate both outputs before exiting to `gsk-world-lexicon-art-bible`:

```bash
# 1. Verify required files exist and are non-empty
python -c "from pathlib import Path; import json,sys; g=Path('docs/GDD.md'); r=Path('requirements.json'); assert g.is_file() and g.stat().st_size>500, 'GDD missing/short'; d=json.loads(r.read_text(encoding='utf-8')); req={'title','genre_primary','core_verb','engine','renderer','platforms','aspect_ratios','languages','distribution_regions','connectivity','mvp_non_goals'}; miss=req-set(d); assert not miss and len(d['mvp_non_goals'])>=3, f'Missing:{miss}'; print('GDD_AND_REQ_PASS')"
```

**Pass Criteria:**
- `docs/GDD.md` contains all 5 template sections with zero unresolved `<placeholder>` angle brackets.
- `requirements.json` parses cleanly, contains all 11 required keys, and lists `>= 3` concrete `mvp_non_goals`.
- `distribution_regions` is explicitly populated so `gsk-world-lexicon-art-bible` can lock AI 3D licensing immediately.

## Lessons

| Mistake | Rule | Enforced By |
|---|---|---|
| Interrogating the user across 4+ turns before producing any design artifact stalls momentum | Run at most 1 compact brief round with smart defaults and write `docs/GDD.md` + `requirements.json` immediately | Step 1 single-round brief protocol |
| Picking Forward+ or Mobile Vulkan renderer on broad-target indie games breaks low-end GPUs and web/driver fallbacks | Default native Godot projects to `GL Compatibility` unless high-end PBR/GI is an explicit requirement | Engine Decision Matrix + `requirements.json` |
| Starting code without listing explicit MVP Non-Goals causes silent feature creep across later waves | Lock at least 3 concrete `mvp_non_goals` in both `docs/GDD.md` and `requirements.json` | Verification Gate `len(mvp_non_goals) >= 3` check |
| Deferring regional distribution decisions until Chapter 10 forces expensive 3D asset rebuilds due to territorial model licenses | Capture `distribution_regions` in `requirements.json` during Chapter 01 before any 3D asset is generated | `requirements.json` schema + Ch.01/Ch.09 license gate |
| Dumping 5 new mechanics into Level 1 causes blind playtesters to quit within 30 seconds | Enforce a hard cognitive budget of `<= 2` new mechanics per chapter with zero wall-of-text tutorials | GDD Core Loop & Skill Atoms checklist |
