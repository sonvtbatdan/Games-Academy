# Systems Specification (`docs/SYSTEMS.md`) — Single Source of Truth

> **Golden Rule:** Every numeric constant lives in `data/*.json`. Code reads JSON; code NEVER embeds balance numbers. Any mechanic change MUST update this document and `data/*.json` in the same commit.

## 1. Data Files Schema Map
| File | Owns | Validator Test |
|---|---|---|
| `data/balance.json` | Global pacing, timers, damage/economy coefficients | `tests/run_tests.gd` |
| `data/entities.json` | Characters, enemies, bosses, stats | `tests/run_tests.gd` |
| `data/items.json` | Items, affixes, upgrades, drop tables | `tests/run_tests.gd` |
| `data/levels.json` | Authored or solver-generated stages + par | `tests/run_tests.gd` |

## 2. Simulation Tick & Determinism Contract
- **Tick Model:** `Fixed 10Hz (dt = 0.1s, clamp delta <= 0.25s)` OR `Turn-based discrete actions`
- **RNG Streams:** Separate seeded PRNG streams per subsystem (`combat_rng`, `loot_rng`, `map_rng`, `event_rng`)
- **UI/Audio Isolation:** Presentation NEVER mutates simulation state or advances simulation RNG.

## 3. Core Mathematical Formulas
### 3.1. Combat / Resolution Formula
```text
effective_damage = base_damage * (1 + offensive_mult) * (100 / (100 + armor))
```
### 3.2. Progression / Difficulty Scaling Formula
```text
stage_power(n) = base_power * (n ^ exponent) * modifier(n)
```

## 4. Effect Keys Registry (Closed Enum)
Every effect key referenced in JSON MUST be registered here and validated at load time:
- `add_hp`, `add_shield`, `apply_burn`, `grant_gold`, `spawn_unit`

## 5. State Machine & Transitions
`READY -> PLAYING -> (PAUSED) -> VICTORY | DEFEAT -> READY`
