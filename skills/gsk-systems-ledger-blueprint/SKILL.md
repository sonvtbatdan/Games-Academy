---
name: gsk-systems-ledger-blueprint
chapter: "01_idea_and_plan"
description: >-
  Authors the data-driven Systems Specification (docs/SYSTEMS.md), initial
  data/*.json schemas with zero hardcoded balance constants, closed effect-key
  registries, deterministic multi-stream RNG architecture, mathematical
  Source/Sink economy and TTK/DPS balance ledger (docs/BALANCE_LEDGER.md), and
  milestone blueprint (docs/ROADMAP.md + docs/CONTRACT.md). Trigger after
  docs/GDD.md and docs/ART_BIBLE.md are locked, before writing Chapter 02
  engine code. Do not use for running Monte Carlo bot simulations (use Chapter
  03 skills).
---

# Data-Driven Systems, Balance Ledger & Production Blueprint (`gsk-systems-ledger-blueprint`)

## Chapter & Gate Contract

- **Chapter:** `01_idea_and_plan`
- **Required Inputs:**
  - `docs/GDD.md`, `requirements.json`, `docs/ART_BIBLE.md`, `data/lexicon.json`
  - Templates: `templates/SYSTEMS.template.md`, `templates/BALANCE_LEDGER.template.md`, `templates/CONTRACT.template.md`
- **Verified Outputs:**
  - `docs/SYSTEMS.md` (single source of truth for formulas, tick/determinism rules, closed effect-key enum, state machine)
  - `docs/BALANCE_LEDGER.md` (resource Sources/Sinks, TTK/DPS/EHP baseline targets, win-rate bands, symptom-to-JSON tuning knobs)
  - `docs/ROADMAP.md` (M0–M7 milestones mapped to chapters and acceptance tests)
  - `docs/CONTRACT.md` (initial Wave 1–5 disjoint file ownership contract)
  - Starter `data/*.json` files (`data/balance.json`, `data/entities.json`, `data/items.json`, `data/effects.json`, `data/levels.json`)
- **Exit Gate:**
  - Every formula in `docs/SYSTEMS.md` references named keys that exist in `data/*.json`
  - Every effect key referenced in `data/items.json` or `data/entities.json` exists in `data/effects.json` (closed registry)
  - Zero numeric balance constants left unspecified or embedded in prose without a matching JSON key

## 3-Tier Execution Adapter

This skill is pure architecture, mathematics, and JSON schema authoring — it runs identically at 100% fidelity across all tiers:

- **Tier A (Local Studio Work Suite):** Uses local Python to validate JSON schemas, compute analytical TTK/DPS/Source-Sink curves, and pre-wire `docs/CONTRACT.md` for parallel multi-agent + local worker waves.
- **Tier B (Open CLI / MCP / Cloud APIs):** Identical stdlib Python schema & math verification; maps Wave 2–4 tasks to available CLI/MCP tooling reported by `python adapters/detect_env.py --json`.
- **Tier C (Zero-Dependency Procedural / CC0 Fallback):** Identical stdlib Python verification; assigns procedural art/audio scripts in `docs/ROADMAP.md` so Milestones M0–M7 remain fully executable offline.

## Step-by-Step Procedure

### 1. Define the Data-Driven Architecture (`docs/SYSTEMS.md` + `data/*.json`)

Populate `docs/SYSTEMS.md` from `templates/SYSTEMS.template.md` obeying the **Zero Hardcoded Constants Law**: game scripts read numbers strictly from `data/*.json`; changing balance NEVER requires recompiling or hunting magic numbers inside scripts.

Design the minimum core schema set:
- `data/balance.json`: tick rate (`fixed_dt: 0.1`), global scaling exponents, starting resources, combat armor constant, economy tax/sink multipliers, pity thresholds.
- `data/entities.json`: player archetypes/classes, enemies, bosses, base HP/attack/armor/speed, loot table IDs.
- `data/items.json`: equipment, cards, upgrades, costs, tier weights, and `effects: [{ "key": "...", "value": ... }]`.
- `data/effects.json`: **Closed Effect-Key Registry** — the canonical enum of every mechanic the engine implements (`add_hp`, `add_shield`, `apply_burn`, `grant_gold`, `spawn_unit`, `modify_moves`). Any unknown effect key in JSON MUST fail fast at load time.
- `data/levels.json`: stage progression curve, generator parameters or authored stage list, and `par` / star thresholds.

### 2. Lock the Deterministic Simulation & RNG Stream Contract

To unlock Chapter 03 headless bot testing (1,000+ games/minute) and reproducible bug reports, lock these three simulation invariants in `docs/SYSTEMS.md`:

1. **Pure Data Simulation:** Simulation logic lives in headless modules (`scripts/sim/`) with ZERO calls to rendering, audio, camera, or OS clock APIs.
2. **Fixed Tick or Discrete Turns:** Either fixed `10 Hz` (`dt = 0.1s`, frame delta clamped `<= 0.25s`) or pure discrete command-driven turns.
3. **Isolated Seeded RNG Streams:** Never share one global RNG across unrelated systems. Derive deterministic sub-seeds from `master_seed`:

```text
combat_rng = PRNG(hash(master_seed, "combat"))
loot_rng   = PRNG(hash(master_seed, "loot"))
map_rng    = PRNG(hash(master_seed, "map"))
event_rng  = PRNG(hash(master_seed, "event"))
```

**Why:** Toggling a visual particle effect or opening a shop tooltip MUST NEVER advance `combat_rng` or alter a replay.

### 3. Build the Initial Mathematical Balance Ledger (`docs/BALANCE_LEDGER.md`)

Populate `templates/BALANCE_LEDGER.template.md` with analytical baseline formulas BEFORE writing gameplay code:

- **Combat & Survivability Formulas (for Action / RPG / Strategy):**
  - `effective_damage = base_damage * (1 + offensive_mult) * (armor_k / (armor_k + armor))` (typical `armor_k = 100.0`)
  - `EHP = max_hp * (1 + armor / armor_k)`
  - `TTK = target_EHP / max(1.0, attacker_effective_dps)`
  - Target baseline bands: trash enemy `TTK = 2–4s` (or `1–2` hits), elite `TTK = 8–15s`, boss `TTK = 45–90s`.
- **Scaling & Economy Source/Sink Formulas:**
  - `stage_power(n) = base_power * (n ^ power_exp)` (keep `power_exp` in `1.10–1.35` to avoid premature overflow).
  - `upgrade_cost(k) = base_cost * (cost_growth ^ k)` (typical `cost_growth = 1.15–1.30`, outpacing flat linear income so higher tiers require progression).
  - **Net Runway Check:** For every currency (`gold`, `energy`, `moves`, `shards`), verify `Sum(Sources_per_stage) / Sum(Mandatory_Sinks_per_stage)` stays within `[0.95, 1.35]` in early game so players feel meaningful tension without unwinnable starvation or runaway hoarding.
- **Tuning Knobs Table:** Map at least 4 foreseeable failure symptoms (`Phase 1 death rate > 10%`, `Class parity spread > 8%`, `Late-game currency bloat`, `Single dominant strategy`) to exact dot-paths in `data/balance.json`.

### 4. Draft the Milestone Roadmap & Ownership Contract (`docs/ROADMAP.md` + `docs/CONTRACT.md`)

Break delivery into 8 verifiable milestones mapped directly to Games Academy chapters:

| Milestone | Chapter(s) | Core Deliverable | Automated Acceptance Gate |
|---|---|---|---|
| **M0: Blueprint** | Ch.00–01 | `GDD`, `ART_BIBLE`, `SYSTEMS`, `BALANCE_LEDGER`, `CONTRACT`, `data/*.json` | Cross-JSON schema & effect-key validator `PASS` |
| **M1: Vertical Slice** | Ch.02 | Greybox playable 2-minute loop + atomic save + headless `sim/` | `check_scripts` 0 warnings + determinism test `PASS` |
| **M2: Balanced Core** | Ch.03 | Solver-verified levels + 1,000-run bot balance report | `100%` solvable levels + win-rate/CPI within ledger band |
| **M3: Full Assets** | Ch.04 | Immutable `art/originals/`, runtime `assets/`, LUFS-mastered audio | Manifest `100%` resolved + LUFS/alpha/polycount checks `PASS` |
| **M4: Integrated & Polished** | Ch.05 | Asset binding, offscreen visual/tap QA, blind playtest, 7-layer feel | `0` console errors, `0` P0/P1 UX issues, soak test flat |
| **M5: 60 FPS & Slim Build** | Ch.06 | Frustum cull, orphan removal, VRAM/glTF/OGG compression, loop trim | `>= 60 FPS` worst-case scene + binary size target met |
| **M6: Hardened & Compliant** | Ch.07, 09 | Build hygiene, PCK/save/server security, i18n, a11y, AI licenses | `0` Critical/High audit findings + `0` untranslated/banned terms |
| **M7: Ship & Promote** | Ch.08, 10 | Signed store exports, ASO kit, telemetry, dual-line ad clips | Real binary smoke test `PASS` + `qc.html` green |

Copy `templates/CONTRACT.template.md` to `docs/CONTRACT.md` and specialize the File Ownership Table for this project's actual directories before entering Chapter 02.

## Verification Gate

Run this cross-file schema, registry, and analytical ledger validator before exiting Chapter 01:

```bash
python -c "
import json
from pathlib import Path

required_docs = ['docs/SYSTEMS.md', 'docs/BALANCE_LEDGER.md', 'docs/ROADMAP.md', 'docs/CONTRACT.md']
for p in required_docs:
    fp = Path(p)
    assert fp.is_file() and fp.stat().st_size > 400, f'Missing or empty: {p}'

effects = json.loads(Path('data/effects.json').read_text(encoding='utf-8'))
valid_keys = set(effects.get('registry', []))
assert len(valid_keys) >= 1, 'data/effects.json registry is empty'

for data_file in ['data/balance.json', 'data/entities.json', 'data/items.json', 'data/levels.json']:
    obj = json.loads(Path(data_file).read_text(encoding='utf-8'))
    if data_file == 'data/items.json':
        for item in obj.get('items', []):
            for eff in item.get('effects', []):
                assert eff['key'] in valid_keys, f'Unregistered effect key: {eff[\"key\"]}'

print(f'SYSTEMS_BLUEPRINT_PASS registered_effects={len(valid_keys)}')
"
```

**Pass Criteria:**
- All 4 design documents and all 5 `data/*.json` files parse cleanly with zero unresolved template placeholders.
- Every effect key in `data/items.json` and `data/entities.json` is registered in `data/effects.json`.
- Every milestone `M0–M7` in `docs/ROADMAP.md` has a concrete automated exit command.

## Lessons

| Mistake | Rule | Enforced By |
|---|---|---|
| Hardcoding damage, cooldown, or drop constants inside engine scripts forces code edits for every balance tweak | Store 100% of numeric balance parameters in `data/*.json` and document every formula in `docs/SYSTEMS.md` | `docs/SYSTEMS.md` Golden Rule + Ch.05 static audit |
| Using free-form string effect names in JSON leads to silent typos (`add_sheild`) that do nothing in-game | Maintain a closed enum in `data/effects.json` and fail fast on any unregistered effect key at load/CI time | Verification Gate closed-registry assert |
| Sharing a single global RNG between simulation and UI/VFX breaks deterministic replays and bot tests | Isolate seeded PRNG streams per subsystem (`combat_rng`, `loot_rng`, `map_rng`, `event_rng`) and forbid UI from advancing them | `docs/SYSTEMS.md` determinism contract + Ch.02 seed test |
| Tuning economy numbers by intuition creates late-game inflation or early-game soft-locks | Write explicit Source/Sink ratios, TTK/EHP bands, and symptom-to-JSON tuning knobs in `docs/BALANCE_LEDGER.md` before coding | `docs/BALANCE_LEDGER.md` + Ch.03 bot simulator |
| Starting parallel coding without a locked `docs/CONTRACT.md` causes agents to collide on shared files | Author `docs/CONTRACT.md` alongside `docs/ROADMAP.md` as the final deliverable of Chapter 01 | `docs/CONTRACT.md` + `gsk-wave-orchestrator` |
