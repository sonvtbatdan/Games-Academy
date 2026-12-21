# Multi-Agent Parallel Execution Contract (`docs/CONTRACT.md`)

> **Strict Disjoint File Ownership:** Every parallel agent owns an exclusive list of files/directories. An agent MUST NEVER edit files owned by another active agent. If a shared schema needs an addition, record a proposal in your completion report for the Coordinator to apply between waves.

## 1. Wave Schedule & Blocking Gates
| Wave | Parallel Agents | Blocking Gate Before Next Wave |
|---|---|---|
| Wave 1 | Data schemas, core engine scaffold, shared interfaces | Schema validator + `check_scripts` PASS |
| Wave 2 | Simulation subsystems + background asset generation | Headless unit tests + 0 warnings PASS |
| Wave 3 | Modular UI screens/drawers + VFX/Audio wiring | Offscreen smoke + tap QA PASS |
| Wave 4 | Bot balance tuning + optimization + security audit | `>= 60 FPS` + `0` Critical/High findings |
| Wave 5 | Export packaging + smoke test on real build | Real binary runs & passes smoke check |

## 2. File Ownership Table
| Agent Role | Exclusive Write Paths | Read-Only Dependencies |
|---|---|---|
| `Agent-Sim` | `scripts/sim/**`, `tests/test_sim*.gd` | `docs/SYSTEMS.md`, `data/*.json` |
| `Agent-UI` | `scripts/ui/**` | `scripts/core/events.gd`, `data/locales/**` |
| `Agent-Art` | `art/**`, `assets/art/**`, `tools/art/**` | `docs/ART_BIBLE.md` |
| `Agent-QA` | `tests/**`, `qa/**` | Entire repo (read-only) |

## 3. Shared Cross-System API (Frozen During Active Wave)
- **Commands (UI -> Sim):** `Game.cmd(action_name: String, args: Dictionary) -> Dictionary`
- **Signals (Sim -> UI):** `Events.state_changed`, `Events.combat_event`, `Events.run_ended`
- **Test Isolation Rule:** Every test or screenshot script MUST set `persist = false` before mutating state.
