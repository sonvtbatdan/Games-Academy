---
name: gsk-atomic-save
chapter: "02_core_framework"
description: Implements a crash-proof atomic save and forward state migration pipeline featuring temporary file staging, SHA-256 integrity digests, rotating 5-slot backup recovery (save_bak_1..5.json), deterministic save_version schema upgrades, portable executable-adjacent data routing for standalone desktop builds, and a mandatory persist=false safety guard for all test and screenshot harnesses. Use during Chapter 02 before storing any player progression.
---

# Atomic Save & State Migration (`gsk-atomic-save`)

## Chapter & Gate Contract

- **Chapter:** `02_core_framework` (Architecture & Vertical Slice).
- **Entry Prerequisites:** Serializable `SimWorld.to_dict()` / `from_dict()` state from `gsk-headless-sim-core`.
- **Exit Gate:** Automated headless tests verify (1) atomic write + SHA-256 verification, (2) corrupting the primary save file automatically recovers the newest valid backup (`save_bak_1.json`), (3) an old `save_version` fixture upgrades cleanly to the current schema, and (4) running with `persist = false` touches zero bytes on disk.

## 3-Tier Execution Adapter

Resolve the engine/runtime environment before running save verification tests:

```bash
python adapters/detect_env.py --capability godot --json
```

| Tier | Detection Result | Save Persistence & Test Strategy |
|---|---|---|
| **Tier A** | `provider: "work_suite_godot"` | Runs `tests/test_save_service.gd` headless via local Godot 4.8+ console binary using an isolated temporary directory (`user://test_save_sandbox/`). |
| **Tier B** | `provider: "path_godot"` | Runs the identical GDScript test suite via `PATH` Godot binary (or native OS filesystem tests for Unity/C#). |
| **Tier C** | `provider: "web_html5_fallback"` | Implements the identical envelope (`save_version`, `sha256`, `payload`) over `localStorage` / `IndexedDB` with dual-slot A/B shadow keys (`save_slot_a`, `save_slot_b`) and verifies via Node.js mock storage tests. |

## Step-by-Step Procedure

### 1. Define the Self-Describing Save Envelope

Never write raw unversioned simulation dictionaries directly to disk. Wrap every save in a deterministic envelope:

```json
{
  "save_version": 3,
  "saved_at_unix": 1735689600,
  "app_version": "0.4.0",
  "payload_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "payload": {
    "sim_tick": 18420,
    "rng_states": { "combat": 991201, "loot": 44219 },
    "profile": {},
    "world": {}
  }
}
```

Compute `payload_sha256` over the canonical UTF-8 JSON string of `payload` (sorted dictionary keys, no trailing whitespace). Note: SHA-256 here guards against truncation, power-loss corruption, and partial writes; anti-tamper HMAC/encryption is layered cleanly in Chapter 07 without changing this envelope layout.

### 2. Route Save Paths Cleanly (Portable Desktop vs OS User Dir)

Implement a single `resolve_save_dir() -> String` helper:
- **Standalone Portable Desktop Builds** (`OS.has_feature("standalone")` on Windows/Linux desktop when `portable_mode` is enabled): store saves in `<ExeDir>/data/saves/` (`OS.get_executable_path().get_base_dir().path_join("data/saves")`), keeping user data and `app_debug.log` cleanly alongside the portable executable. Fall back to `user://saves/` if `<ExeDir>` is read-only (e.g., `Program Files` or macOS `.app` bundle).
- **Mobile (Android/iOS) & Editor Dev Runs:** store in `user://saves/`.
- **Web (Tier C):** store in `localStorage` / `IndexedDB` namespaced by `<app_id>_save_v1`.

### 3. Implement the 5-Step Atomic Write & Backup Rotation Pipeline

Never call `FileAccess.open(primary_path, WRITE)` directly on the active save file—a crash or power cut mid-write destroys the player's entire profile. Execute this strict sequence:

1. **Guard Check:** If `persist == false`, immediately return `{"ok": true, "skipped": true}` without creating directories or writing files.
2. **Stage to `.tmp`:** Serialize `payload` deterministically, compute `payload_sha256`, build the envelope JSON, and write to `save.json.tmp`. Call `file.flush()` and close the handle.
3. **Read-Back & Verify `.tmp`:** Re-open `save.json.tmp`, parse JSON, and verify `sha256(canonical_json(payload)) == envelope.payload_sha256`. Abort and delete `.tmp` if verification fails.
4. **Rotate Rolling Backups (`save_bak_1.json` .. `save_bak_5.json`):**
   - Shift `save_bak_4.json` -> `save_bak_5.json`, ..., `save_bak_1.json` -> `save_bak_2.json`.
   - Copy or move current valid `save.json` -> `save_bak_1.json`.
5. **Atomic Swap:** Rename `save.json.tmp` -> `save.json` (`DirAccess.rename_absolute`). On Windows, if the target exists and `rename_absolute` returns non-OK on an older FS driver, remove the already-backed-up `save.json` only after `save_bak_1.json` is verified on disk, then rename `save.json.tmp` -> `save.json`.

### 4. Implement Automatic Corruption Recovery on Load

Build a candidate chain in priority order:

```text
[ "save.json", "save_bak_1.json", "save_bak_2.json", "save_bak_3.json", "save_bak_4.json", "save_bak_5.json" ]
```

Iterate through candidates:
1. Read UTF-8 text and parse JSON.
2. Validate required keys (`save_version`, `payload_sha256`, `payload`).
3. Recompute SHA-256 of `payload` and confirm exact match.
4. If the primary file failed and a backup `save_bak_k.json` succeeded:
   - Quarantine the corrupted primary as `save.corrupt.<unix_ts>.json` for diagnostics.
   - Restore the recovered payload via forward migration, immediately write a fresh valid `save.json`, and emit a non-blocking `save_recovered` notice so the player knows their progress was saved.
5. If every candidate is missing (first launch), return a fresh default state without error.

### 5. Build Forward-Only `save_version` Migrations

Maintain a pure, idempotent migration chain inside `scripts/services/save_migrator.gd`:

```gdscript
const CURRENT_SAVE_VERSION: int = 3

func migrate(envelope: Dictionary) -> Dictionary:
	var ver: int = int(envelope.get("save_version", 1))
	if ver > CURRENT_SAVE_VERSION:
		return {"ok": false, "error": "future_save_version"}
	var payload: Dictionary = envelope["payload"].duplicate(true)
	while ver < CURRENT_SAVE_VERSION:
		match ver:
			1: payload = _migrate_v1_to_v2(payload)
			2: payload = _migrate_v2_to_v3(payload)
			_: return {"ok": false, "error": "missing_migrator_for_v%d" % ver}
		ver += 1
	return {"ok": true, "save_version": ver, "payload": payload}
```

- Always duplicate before mutating so failed migrations never corrupt in-memory state.
- Keep migration functions strictly pure (no live game globals or SceneTree calls).

### 6. Enforce the Mandatory `persist = false` Harness Guard

Every automated test, balance bot, smoke test, and visual screenshot harness MUST initialize `SaveService` with `persist = false` (or pass `--no-persist` on CLI):
- Prevents QA runs from overwriting a developer's or player's real progression.
- Prevents dirty timestamp diffs in portable `data/` folders during CI.
- Still executes full in-memory serialization/deserialization so schema bugs are caught immediately.

## Verification Gate

Run the headless atomic save test suite:

```bash
<godot_console> --headless --audio-driver Dummy --path <project_root> --script tests/test_save_service.gd
```

Mandatory assertions:
1. **Round-Trip Integrity:** Save 6 consecutive mutations; verify `save.json` plus `save_bak_1.json` through `save_bak_5.json` all exist and hold strictly descending `sim_tick` values.
2. **Corruption Auto-Recovery:** Overwrite `save.json` with truncated garbage bytes (`"{\"save_version\":3,\"paylo"`). Call `load_state()`; assert recovery succeeds from `save_bak_1.json`, `recovered == true`, and `save.corrupt.*.json` was quarantined.
3. **Bit-Flip Detection:** Flip 1 character inside `payload` without updating `payload_sha256`; assert primary is rejected and backup loads cleanly.
4. **Forward Migration:** Load a frozen `v1` JSON fixture; assert it migrates cleanly to `CURRENT_SAVE_VERSION` with all new fields populated.
5. **No-Persist Guarantee:** Instantiate `SaveService.new(sandbox_dir, false)`, call `save_state()`, and assert zero files were created in `sandbox_dir`.

## Lessons

| Pitfall / Failure Mode | Root Cause | Concrete Guardrail |
|---|---|---|
| Player loses 20-hour save after Windows crash or laptop battery drop | Direct overwrite of `save.json` truncated the file to 0 bytes before flush completed. | Stage to `save.json.tmp`, verify SHA-256 read-back, rotate `save_bak_1..5.json`, then atomic rename. |
| Screenshot or smoke-test script wipes the developer's local save file | Harness booted the real scene without disabling disk writes. | Enforce `persist = false` (and `--no-persist` CLI flag) in every test, bot, and screenshot script. |
| Save fails silently on Windows when installed under `Program Files` | Portable `<ExeDir>/data/` lacked write permissions. | Probe writability on startup; fall back cleanly to `user://saves/` if `<ExeDir>` is read-only. |
| Upgrading the game crashes returning players with `Invalid get index` | New code assumed newly added dictionary keys existed in older save files. | Version every save with `save_version` and route all loads through sequential pure migrators. |
| SHA-256 hash fails spuriously on valid saves | Dictionary key iteration order differed between save and load verification. | Canonicalize JSON with sorted keys (`JSON.stringify(payload, "", true)`) on both write and verify. |
| Unbounded `.corrupt.*` or backup files fill disk | Recovery created timestamped backups on every boot without pruning. | Cap rolling backups at 5 (`save_bak_1..5.json`) and retain at most 3 quarantined `.corrupt` files. |
