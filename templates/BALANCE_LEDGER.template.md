# Economy & Difficulty Balance Ledger (`docs/BALANCE_LEDGER.md`)

> Never tune balance by gut feeling. Adjust `data/*.json`, run headless bot simulations, inspect this table, and iterate.

## 1. Resource Sources & Sinks
| Resource | Unit | Initial | Sources (Rate / Trigger) | Sinks (Cost / Cap) | Target Runway |
|---|---|---|---|---|---|
| `gold` | int | `100` | Stage clear, ore tiles, bounties | Upgrades, shop items, crafting | Tight early, surplus only via mastery |
| `energy` / `moves` | int | `par + slack` | Per stage reset | Core player actions | 0 unwinnable soft-locks |

## 2. Experience Milestones (Measurable Targets)
| Phase | Range | Target Win Rate (Safe Bot) | Target Win Rate (Optimal Bot) | Desired Feel |
|---|---|---|---|---|
| Onboarding | Levels 1–5 | `>= 95%` | `100%` | Safe discovery, immediate payoff |
| Escalation | Levels 6–25 | `65–80%` | `>= 95%` | Meaningful trade-offs, first close calls |
| Mastery | Levels 26–60 | `35–55%` | `85–95%` | Requires combining mechanics & builds |
| Endgame / Endless | 60+ | `< 20%` | `40–70%` | Natural scaling ceiling |

## 3. Tuning Levers (Symptom -> Exact JSON Knob)
| Observed Symptom | JSON Knob to Adjust | Direction |
|---|---|---|
| Players die too often in Phase 1 | `start.resources` / `stage_1_hp` | Increase `+10–15%` |
| One class dominates > 15% above mean CPI | `classes.<id>.skill_mult` | Nerf `-5%` or buff lagging classes |
| Currency hoarded with nothing to buy | `shop.sink_tier_2_cost` / `upgrade_exp` | Raise sink exponent `+0.05` |
| Bot wins via single dominant strategy | `enemy.counter_trait` / `action_cooldown` | Add counter-pressure |
