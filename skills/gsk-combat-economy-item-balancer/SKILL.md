---
name: gsk-combat-economy-item-balancer
chapter: "03_gameplay_and_balance"
description: Performs quantitative system balancing across Combat and Classes (1,000+ cross-class CPI, TTK, and EHP parity benchmarks targeting <= 8% spread), Finance and Economy (multi-week Source/Sink inflation and bankruptcy-recovery simulations), and Progression and Itemization (rarity tiers, affixes, +0..+15 upgrade expected values, set/synergy hooks, and Monte Carlo drop-table pity verification). Use during Chapter 03 to mathematically lock data/*.json before asset lock.
---

# Quantitative Combat, Economy & Itemization Balancer (`gsk-combat-economy-item-balancer`)

## Chapter & Gate Contract

- **Chapter:** `03_gameplay_and_balance` (Gameplay Optimization, Level Generation & Systems Balance).
- **Entry Prerequisites:** Deterministic `SimWorld` (`gsk-headless-sim-core`), `docs/SYSTEMS.md` formulas, `docs/BALANCE_LEDGER.md` target bands, and bot harness (`gsk-bot-balance-arena`).
- **Exit Gate:** (1) Cross-class/weapon **Composite Power Index (CPI)** parity spread `<= 8%` across `1,000+` headless combat simulations, (2) multi-week Source/Sink economy simulation demonstrates zero runaway inflation and clean bankruptcy-to-recovery paths, and (3) `10,000`-pull Monte Carlo itemization/pity/upgrade (`+0..+15`) audit matches expected value curves within `<= 2%` statistical tolerance.

## 3-Tier Execution Adapter

Resolve available simulation and Python numerical tools first:

```bash
python adapters/detect_env.py --json
```

| Tier | Detection Result | Quantitative Balancing Execution Strategy |
|---|---|---|
| **Tier A** | `godot: Tier A` + `python_libs.numpy: true` | Runs `1,000+` real headless Godot combat benchmarks (`tools/balance/benchmark_cpi_parity.gd`) plus fast vectorized Python economy & Monte Carlo drop simulators (`tools/balance/econ_sim.py`, `item_mc.py`). |
| **Tier B** | `godot: Tier B` or `python_libs.numpy: false` | Executes the identical headless Godot benchmark via `PATH` Godot and pure-Python stdlib (`math`, `random`, `statistics`) economy/Monte Carlo scripts. |
| **Tier C** | `godot: Tier C` | Runs all combat parity, economy flow, and Monte Carlo itemization suites directly in Node.js (`node tools/balance/benchmark_cpi_parity.mjs`) or stdlib Python against the shared `data/*.json` schemas. |

## Step-by-Step Procedure

### 1. Combat & Class Parity Benchmark (`CPI`, `TTK`, `EHP <= 8%` Spread)

Never balance classes by comparing raw sheet DPS alone—shields, dodge, crowd control, lifesteal, and proc hooks dramatically alter real survivability. Measure true performance inside `SimWorld` over `1,000+` matched encounters per class/build across standard enemy tiers (Trash Mob, Elite, Boss, Swarm):

1. **Core Metrics Computed Per Class `c`:**
   - **EHP (Effective HP):** `max_hp / (1 - mitigation_rate)` accounting for armor, block, dodge, shields, and sustained self-healing over combat duration.
   - **TTK (Time-To-Kill):** Mean simulated seconds required to defeat the standardized tier benchmark dummy/encounter.
   - **Clear Rate & Survival Margin:** Fraction of benchmark waves cleared and average remaining HP %.
   - **CPI (Composite Power Index):** Geometric mean normalizing offense, durability, and clear speed relative to the roster median:
     ```text
     CPI(c) = 100 * (median_TTK / TTK(c))^0.45 * (EHP(c) / median_EHP)^0.35 * (ClearRate(c) / median_ClearRate)^0.20
     ```
2. **Parity Target Gate:** Compute `spread = (max(CPI) - min(CPI)) / mean(CPI)`. Iterate exclusively on `data/entities.json` and `data/skills.json` until `spread <= 0.08` (`<= 8%`), while ensuring each class retains a distinct tactical identity (e.g., burst glass-cannon vs attrition tank—identical CPI via different `TTK`/`EHP` profiles, never homogenized clones!).

Example CPI parity audit table (`N = 1,000` encounters per class):

| Class | Mean TTK (s) | Mean EHP | Clear Rate | CPI | Delta vs Mean | Status |
|---|---:|---:|---:|---:|---:|---|
| `vanguard` (Tank) | `18.4` | `2,420` | `94.2%` | `101.8` | `+1.8%` | PASS |
| `assassin` (Burst) | `11.2` | `1,180` | `91.0%` | `99.1` | `-0.9%` | PASS |
| `arcanist` (DoT/Proc) | `14.1` | `1,540` | `93.5%` | `102.4` | `+2.4%` | PASS |
| `ranger` (Kite/Crit) | `13.0` | `1,360` | `92.1%` | `96.7` | `-3.3%` | PASS (`spread=5.7% <= 8%`) |

### 2. Multi-Week Economy Source / Sink & Bankruptcy-Recovery Simulator

Write `tools/balance/econ_sim.py` to simulate player cashflow across the full retention arc (Day 1 through Week 30) for three player profiles (`casual`, `average`, `hardcore`):
- **Model Every Source & Sink Directly From `data/balance.json`:**
  - *Sources:* Stage rewards, daily quests, salvage/dismantle, passive idle trickle, market sales, boss bounties.
  - *Sinks:* Gear upgrades, consumables, repair/upkeep, crafting rerolls, cosmetics, prestige resets.
- **Check 3 Structural Economy Health Invariants:**
  1. **Zero Hyperinflation:** Net currency stock-to-sink ratio stays within `[0.8x, 3.5x]` of the next meaningful tier purchase across Weeks 2–30 (players never accumulate `100x` useless gold).
  2. **Zero Unrecoverable Starvation:** Deliberately inject a "worst-case failure" shock at Weeks 2, 6, and 12 (player loses all liquid gold / fails 5 consecutive runs). Verify the built-in recovery loop (free base income, salvage, repeatable safe floor) restores operational solvency within `<= 3` sessions.
  3. **Upgrade Pacing Rhythm:** Time-to-next-upgrade grows smoothly (sub-exponential early, bounded asymptotic sink late) without 10-hour dead-zone plateaus.

### 3. Itemization, Rarity Tiers, Affixes & `+0..+15` Upgrade Curves

Encode the complete item budget in `data/items.json` using explicit power-budget formulas rather than arbitrary hand-typed stats:
- **Rarity Multiplier Ladder:** Define explicit item-budget multipliers and affix-slot counts (e.g., `Common 1.0x / 1 affix`, `Uncommon 1.25x / 2`, `Rare 1.6x / 3`, `Epic 2.1x / 4`, `Legendary 2.75x / 4 + unique hook`, `Mythic 3.4x / 5 + set/synergy hook`).
- **Additive vs Multiplicative Stacking Guard:** Separate flat bonuses, additive `%` buckets, and true multiplicative buckets explicitly in `docs/SYSTEMS.md` to prevent unintended `10,000x` exponential damage explosions when combining 3+ endgame affixes.
- **Upgrade `+0..+15` Expected Value Audit:** For systems with probabilistic enhancement, pity-free streaks, or failure protection:
  - Compute exact expected gold/material cost `E[cost(0 -> k)]`, p90 worst-case cost, and power-per-cost efficiency at every tier `+1` through `+15`.
  - Guarantee no upgrade step causes catastrophic net-negative player progression unless explicitly designed and capped with a protection floor (e.g., safe checkpoints at `+5` and `+10`).
- **Set & Synergy Hook Validation:** Register every set bonus and cross-item synergy on the `HookBus` (`on_hit`, `on_crit`, `on_kill`, `on_hp_threshold`) and benchmark full-set builds inside the CPI harness to ensure best-in-slot sets stay within `<= 1.25x` of non-set legendary combinations (never invalidating 95% of loot).

### 4. Monte Carlo Drop-Table & Pity Verification (`10,000+` Trials)

Run `tools/balance/item_mc.py` simulating `10,000` independent player drop histories per loot table:
- Verify empirical drop rates converge within `<= 2%` relative error of configured weights in `data/items.json`.
- Verify **Bad-Luck Protection (Pity / Soft-Pity):** Confirm hard-pity guarantees a target rarity within `<= N_pity` pulls (`p100 <= N_pity`), and verify soft-pity increases effective mean drop rate transparently (documenting both base and consolidated rates).
- Check for unreachable zero-weight items, duplicate IDs, or broken affix-tag filters.

Canonical upgrade (`+0..+15`) & pity schema fragment (`data/items.json`):

```json
{
  "upgrade_curve": {
    "max_level": 15,
    "safe_checkpoints": [5, 10],
    "base_cost": 100,
    "cost_growth": 1.32,
    "power_per_level": 0.08,
    "success_rates": [1.0, 1.0, 1.0, 0.95, 0.90, 0.85, 0.75, 0.65, 0.55, 0.45, 0.40, 0.35, 0.30, 0.25, 0.20],
    "fail_pity_bonus_per_miss": 0.05
  },
  "drop_pity": {
    "epic": { "base_rate": 0.06, "soft_pity_start": 12, "hard_pity": 20 },
    "legendary": { "base_rate": 0.012, "soft_pity_start": 55, "hard_pity": 80 }
  }
}
```

Stdlib Python Monte Carlo verifier pattern (`tools/balance/item_mc.py`):

```python
def verify_pity_table(base_rate, soft_start, hard_pity, trials=10000, seed=42):
    rng = random.Random(seed)
    pulls_to_hit = []
    for _ in range(trials):
        for n in range(1, hard_pity + 1):
            p = 1.0 if n >= hard_pity else (base_rate + max(0, n - soft_start) * 0.04)
            if rng.random() < min(1.0, p):
                pulls_to_hit.append(n)
                break
    pulls_to_hit.sort()
    assert max(pulls_to_hit) <= hard_pity
    return {"mean_pulls": sum(pulls_to_hit) / trials, "p90": pulls_to_hit[int(0.9 * trials)], "p100": max(pulls_to_hit)}
```

### 5. Write Back Clean Ledger Updates

Record final verified tables (CPI matrix, Week 1–30 cashflow summary, `+0..+15` expected cost curve, Monte Carlo pity quantiles) into `docs/BALANCE_LEDGER.md` and `docs/BALANCE_REPORT.md` alongside the git/SHA-256 fingerprint of `data/*.json`.

## Verification Gate

Run all three quantitative auditors before locking Chapter 03:

```bash
<godot_console> --headless --audio-driver Dummy --path <project_root> --script tools/balance/benchmark_cpi_parity.gd -- --runs 1000
python tools/balance/econ_sim.py --weeks 30 --data data/
python tools/balance/item_mc.py --trials 10000 --data data/
```

Mandatory pass criteria:
1. **Combat Parity:** Cross-class/weapon `CPI` spread `<= 8.0%` across `>= 1,000` runs with `0` sim errors.
2. **Economy Stability:** Zero runaway inflation (`stock / next_sink <= 3.5` by Week 30) and `100%` pass on Weeks 2/6/12 bankruptcy-recovery probes.
3. **Itemization Integrity:** `10,000`-trial Monte Carlo drop rates match configured expectations within `<= 2%`, hard pity holds at `p100 <= N_pity`, and `+0..+15` expected cost curve is strictly monotonic with zero NaN/overflow.
4. **Zero Hardcoded Balance:** Grep confirms all tuned numbers live inside `data/*.json`.

## Lessons

| Pitfall / Failure Mode | Root Cause | Concrete Guardrail |
|---|---|---|
| One class dominates endgame by 45% despite identical sheet DPS | Lifesteal, crit procs, and attack-speed scaling multiplied nonlinearly in real combat. | Benchmark full `SimWorld` encounters over 1,000+ runs using `CPI` (`TTK` + `EHP` + `ClearRate`) targeting `<= 8%` spread. |
| Players hoard millions of gold by Week 4 and ignore all rewards | Economy had linear/exponential income scaling with only one-time flat sinks. | Run a 30-week Source/Sink simulation with recurring percentage or scaling sinks before shipping. |
| Unlucky 1% of players quit after failing a 5% drop 80 times in a row | Pure memoryless RNG without bad-luck protection creates extreme tail frustration. | Add explicit soft/hard pity counters in `data/items.json` and verify `p99`/`p100` via 10,000-trial Monte Carlo. |
| Unintended multiplicative affix stacking breaks boss HP in 1 second | Every `% damage` affix multiplied the total instead of summing within an additive bucket. | Explicitly separate additive vs multiplicative modifier buckets in `docs/SYSTEMS.md` and test max-synergy builds in CPI. |
| Bankruptcy soft-locks a player who overspent on failed upgrades | Game charged upkeep/entry fees without a zero-cost recovery source. | Inject forced-bankruptcy shocks at Weeks 2, 6, and 12 in `econ_sim.py` and verify recovery in `<= 3` runs. |
| Tweaking one number breaks three downstream systems silently | Constants were duplicated across code and multiple JSON files. | Keep one canonical JSON source per constant and re-run all three auditors after every tuning commit. |
