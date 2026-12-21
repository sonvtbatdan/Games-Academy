---
name: gsk-headless-sim-core
chapter: "02_core_framework"
description: Designs and implements a strictly deterministic, headless-capable game simulation core with pure RefCounted data models, zero SceneTree or audio coupling, fixed 10Hz accumulator stepping or discrete command dispatch, independent per-subsystem seeded RNG streams, and an event-driven combat and proc hook bus. Use during Chapter 02 to build the core rules engine before attaching visuals, enabling 100x-realtime bot testing and exact replay verification.
---

# Deterministic Headless Simulation Core (`gsk-headless-sim-core`)

## Chapter & Gate Contract

- **Chapter:** `02_core_framework` (Architecture & Vertical Slice).
- **Entry Prerequisites:** Project scaffold from `gsk-engine-scaffold` passing `check_scripts.gd`, plus mathematical rules and state machine locked in `docs/SYSTEMS.md` and `data/*.json`.
- **Exit Gate:** Running the simulation headless twice with the same `seed` and input sequence produces bit-for-bit identical final state hashes (`sha256(state_a) == sha256(state_b)`), runs `>= 100` simulated seconds per wall-clock second, and contains zero `Node`, `SceneTree`, `Input`, or `Audio` references inside `scripts/sim/`.

## 3-Tier Execution Adapter

Resolve the headless test runner first:

```bash
python adapters/detect_env.py --capability godot --json
```

| Tier | Detection Result | Simulation Execution Strategy |
|---|---|---|
| **Tier A** | `provider: "work_suite_godot"` | Runs pure `RefCounted` simulation tests via local Godot 4.8+ `--headless --script tests/run_sim_tests.gd` with `--audio-driver Dummy`. |
| **Tier B** | `provider: "path_godot"` | Executes the identical GDScript headless runner via system `PATH` Godot binary (or `dotnet test` if using the optional Unity pure-C# `.asmdef` sim layer). |
| **Tier C** | `provider: "web_html5_fallback"` | Executes `src/sim/` ES modules directly inside `node tests/run_sim_tests.mjs` with zero browser/DOM dependency. |

## Step-by-Step Procedure

### 1. Enforce Absolute Sim / View Separation

Place every rule, entity stat, timer, inventory, combat resolver, and progression calculation inside `scripts/sim/` (all scripts `extends RefCounted`). Establish a strict one-way dependency arrow:

```text
  Input / Bot  --->  SimCore (scripts/sim/)  --->  Emitted Events / Snapshot
                                                        |
                                                        v
                                              View / HUD / Audio (scripts/view/)
```

Hard bans inside `scripts/sim/`:
- **NO** `extends Node`, `Node2D`, `Node3D`, `Control`, or `Resource` coupled to visuals.
- **NO** `get_tree()`, `Input.is_action_pressed()`, `Time.get_ticks_msec()`, or global `randf()` / `randi()`.
- **NO** direct audio playback, tweening, camera shake, or particle spawning. Emit typed event dictionaries into an `event_log` buffer that the View layer drains each frame.

### 2. Choose the Deterministic Step Architecture

Select one of two canonical execution models (both support exact replay):

#### Model A: Fixed-Timestep Accumulator (`10Hz` Default for Idle, ARPG, Strategy, Sim)
Use an explicit fixed step `SIM_DT := 0.1` (`10Hz`, or `1.0 / 30.0` for tighter action timing) driven by an accumulator in the app host:

```gdscript
const SIM_DT: float = 0.1
const MAX_FRAME_DELTA: float = 0.25
var _accum: float = 0.0

func host_process(raw_delta: float) -> void:
	_accum += minf(raw_delta, MAX_FRAME_DELTA)
	while _accum >= SIM_DT:
		sim.step(SIM_DT)
		_accum -= SIM_DT
	view.render_snapshot(sim.get_snapshot(), _accum / SIM_DT)
```

Clamping `raw_delta <= 0.25s` prevents the "spiral of death" after OS sleep, window drag, or debugger pause while keeping headless fast-forward as simple as calling `for i in range(6000): sim.step(0.1)`.

#### Model B: Command Dispatcher (`Game.cmd(action, args)` for Puzzle, Card, Turn-Based)
Route every player or bot decision through a single serializable gateway:

```gdscript
func cmd(action: String, args: Dictionary = {}) -> Dictionary:
	# Returns { "ok": bool, "error": String, "events": Array[Dictionary], "state_hash": String }
```

Every valid command is appended to `command_history: Array[Dictionary]`, enabling instant Undo/Redo stacks, deterministic bug reproduction, and automated solver verification.

### 3. Isolate Per-Subsystem Seeded RNG Streams

Never call global `randi()` or share a single `RandomNumberGenerator` across unrelated systems—doing so means a cosmetic crit roll or shop refresh shifts the dungeon layout. Derive isolated child streams from one master run seed:

```gdscript
class_name_avoided_sim_rng
var master_seed: int
var combat_rng: RandomNumberGenerator = RandomNumberGenerator.new()
var loot_rng: RandomNumberGenerator = RandomNumberGenerator.new()
var map_rng: RandomNumberGenerator = RandomNumberGenerator.new()
var event_rng: RandomNumberGenerator = RandomNumberGenerator.new()

func init_streams(seed_value: int) -> void:
	master_seed = seed_value
	combat_rng.seed = hash([seed_value, "combat"])
	loot_rng.seed = hash([seed_value, "loot"])
	map_rng.seed = hash([seed_value, "map"])
	event_rng.seed = hash([seed_value, "event"])
```

Save each stream's `.state` integer inside save files so save-scumming or reloading mid-run preserves exact determinism.

### 4. Implement the Unified Event-Driven Combat & Proc Hook Bus

Avoid tangled `if item == "fire_ring"` branches inside damage formulas. Route all modifiers, status effects, set bonuses, relics, and passives through a uniform ordered hook pipeline inside `scripts/sim/hook_bus.gd`:

- **Canonical Hook Points:**
  1. `on_tick(ctx)` — periodic regen, burn/poison DoT, cooldown reduction, resource trickle.
  2. `on_hit(ctx)` — pre-mitigation and post-mitigation hit triggers (`ctx.damage`, `ctx.is_crit`, `ctx.tags`, `ctx.source`, `ctx.target`).
  3. `on_crit(ctx)` — critical-strike procs (lifesteal, lightning chain, cooldown reset).
  4. `on_kill(ctx)` — on-death explosions, gold/XP multipliers, frenzy stacks.
  5. `on_hp_threshold(ctx)` — execute bonuses (`target_hp_pct <= 0.20`), cheat-death shields, boss phase transitions.
- **Re-Entrancy & Infinite-Loop Guard:** Track `ctx.proc_depth` (max depth `<= 3`) and a deterministic `hook_priority` integer sort key so chained procs never cause stack overflow or order-dependent nondeterminism.
- **View Event Emission:** Whenever a hook mutates HP, status, currency, or state, append a plain Dictionary (`{"type": "damage", "target": id, "amount": 42, "crit": true, "tick": sim.tick}`) to `sim.frame_events`. The View consumes and clears `frame_events` without ever mutating sim state.

### 5. Keep All Balance Constants Data-Driven

Load `data/balance.json`, `data/entities.json`, and `data/items.json` into an immutable `SimConfig` dictionary passed into `SimWorld.new(config, seed)`. Reject unknown effect keys at load time against the closed enum documented in `docs/SYSTEMS.md`.

### 6. Expose a Stable State Snapshot & Digest

Implement `sim.to_dict()` (sorted keys, integer or fixed-precision rounded floats) and `sim.compute_digest() -> String` (SHA-256 of canonical JSON). Headless tests use `compute_digest()` to guarantee determinism across refactors.

## Verification Gate

Execute the headless determinism and throughput suite:

```bash
<godot_console> --headless --audio-driver Dummy --path <project_root> --script tests/run_sim_tests.gd
```

Mandatory pass criteria:
1. **Bit-Exact Replay:** Two independent `SimWorld` instances given `seed = 1337` and identical commands/ticks produce identical `compute_digest()` strings.
2. **RNG Isolation:** Calling `loot_rng.randf()` 50 times in run B does not alter `combat_rng` results compared to run A.
3. **Hook Depth Guard:** Cyclic proc test (`on_hit` triggering `on_hit`) terminates cleanly at `proc_depth == 3` with zero recursion crash.
4. **Throughput Floor:** `10,000` fixed `10Hz` ticks (`1,000` simulated seconds) complete in `< 2.0s` wall-clock headless.
5. **Import Boundary Check:** Zero references to `Node`, `SceneTree`, `Input`, `DisplayServer`, or `AudioStream` inside `scripts/sim/`.

## Lessons

| Pitfall / Failure Mode | Root Cause | Concrete Guardrail |
|---|---|---|
| Replay desyncs between headless bot and live GUI | Live GUI called global `randf()` for screen shake or particle jitter, advancing the shared RNG. | Isolate `combat_rng`, `loot_rng`, `map_rng`, `event_rng` as dedicated `RandomNumberGenerator` instances inside `SimWorld`. |
| Game explodes or teleports after laptop wake or window drag | Unclamped `delta` fed `12.0s` directly into physics/timers. | Clamp host delta (`minf(raw_delta, 0.25)`) before feeding the fixed `10Hz` (`0.1s`) accumulator. |
| Infinite stack overflow when two items proc each other on hit | `on_hit` item A dealt bonus damage that fired `on_hit` item B indefinitely. | Pass `proc_depth` in hook context and block secondary procs when `proc_depth >= 3` or `ctx.is_proc == true`. |
| Headless bot tests fail with `get_tree() == null` or audio device errors | Simulation code directly triggered `Audio.play()` or `get_tree().create_timer()`. | Emit plain event Dictionaries from `scripts/sim/`; let `scripts/view/` subscribe and play VFX/SFX. |
| Floating-point drift breaks cross-platform state hash comparison | Unrounded floats serialized differently across runs (`0.30000000000000004`). | Store integer milli-units for currencies/HP where practical and round snapshot floats to 4 decimals before hashing. |
| Tests slow down to realtime (1s per 1s) | Logic relied on `await get_tree().create_timer(1.0).timeout`. | Replace all `SceneTreeTimer` gameplay waits with explicit tick counters inside `SimWorld.step(dt)`. |
