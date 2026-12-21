---
name: gsk-client-anticheat-save-hmac
chapter: "07_security_anticheat"
description: >-
  Protects game clients at runtime against speed-hacks, binary/PCK tampering,
  memory injection, and casual Notepad or hex-editor save-file manipulation.
  Activates for offline single-player games with leaderboards or monetization,
  hybrid clients, and multiplayer clients requiring local integrity defense.
  Does not replace server-authoritative validation for multiplayer state (see
  gsk-server-authoritative-pentest).
---

# Client Runtime Anti-Cheat, Save HMAC & Transport Pinning

## Chapter & Gate Contract

- **Chapter:** `07_security_anticheat`
- **Upstream Prerequisites:**
  - Atomic save manager with rolling 5-backup rotation already implemented in Chapter 02.
  - Hardened export pipeline from `gsk-pck-encrypt-and-gdmaim` producing deterministic release binaries and `.pck` archives.
- **Mandatory Outputs (Gate Artifacts):**
  - Integrated runtime integrity monitor (`kS222138/DER-AntiCheat-` or equivalent native/GDScript integrity autoload).
  - Authenticated encrypted save pipeline (`AES-256-GCM` + `HMAC-SHA256`) preserving atomic write-rename and 5-backup rotation.
  - Local credential/PIN `scrypt` hashing helper, dual-pin TLS certificate pinning config, and Ed25519 signed OTA manifest verifier.
  - Negative tamper-test evidence recorded in `docs/audit/YYYY-MM-DD_AUDIT.md`.

## 3-Tier Execution Adapter

Check available engine and cryptographic tooling before wiring runtime checks:

```bash
python adapters/detect_env.py --capability godot --json
```

- **Tier A (Configured Studio Toolchain):** Uses the resolved `godot` console binary from `detect_env.py --capability godot --json` with native GDExtension/C++ crypto modules, automated headless tamper test harnesses, and CI-signed Ed25519 OTA manifests.
- **Tier B (Open Plugins & Standard Engine Crypto):** Integrates `kS222138/DER-AntiCheat-` for Godot runtime checks (clock-drift, binary/PCK SHA-256, injection/sandbox probes), OpenSSL/libsodium GDExtension for `AES-256-GCM` + `scrypt`, and Godot `TLSOptions.client(trusted_chain)`.
- **Tier C (Zero-External-Plugin Fallback):** Pure GDScript/Python `AES-256-CBC` with Encrypt-then-MAC (`HMAC-SHA256` over `version || nonce || ciphertext || slot_id`), monotonic-vs-wall-clock speed-hack detector, and pure-script streaming SHA-256 `.pck` self-check.

## Step-by-Step Procedure

### 1. Integrate Client Runtime Integrity (`kS222138/DER-AntiCheat-`)
Deploy `kS222138/DER-AntiCheat-` (or an equivalent hardened integrity autoload) as the first singleton initialized before gameplay or economy systems boot:
- **Speed-Hack / Clock-Drift Detection:**
  - Sample both monotonic ticks (`Time.get_ticks_usec()`) and wall-clock time (`Time.get_unix_time_from_system()`) across rolling `5.0s` windows.
  - Clamp huge positive wall-clock jumps (`dt > 10.0s`) caused by OS sleep/suspend so laptop lid-close or mobile backgrounding never triggers false positives.
  - Flag tamper telemetry or invalidate leaderboard submissions only when simulated gameplay time persistently outruns wall-clock time (`ratio > 1.15` for `3` consecutive windows).
- **Binary & `.pck` SHA-256 Integrity Check:**
  - Stream-hash the executable and `.pck` archive in 1 MiB chunks on a worker thread at startup to prevent main-thread frame stutters.
  - Compare computed digests against a build-time signed hash manifest embedded in the release binary.
- **Memory, Injection & Sandbox Checks:**
  - Detect attached user-mode debuggers, unexpected injected shared libraries (`.dll`/`.so`), patched executable text sections, and untrusted root/emulator hooks where OS APIs expose them.
- **Shadow Variables for Critical Offline Counters:**
  - Wrap sensitive client counters (score, offline gold, wave timer, ammo) in XOR-masked + checksum-paired structs so casual 4-byte Cheat Engine scans do not match raw values.

### 2. Local Save Protection (`AES-256-GCM` + `HMAC-SHA256` + Atomic 5-Backup Rotation)
Defeat Notepad and hex-editor tampering while guaranteeing zero save corruption on mid-write crashes:
1. **Authenticated Envelope Format:**

```json
{
  "v": 2,
  "slot": "slot_0",
  "nonce": "<12-byte base64url CSPRNG nonce>",
  "ct": "<AES-256-GCM ciphertext base64url>",
  "tag": "<16-byte GCM authentication tag base64url>",
  "hmac": "<HMAC-SHA256 over v|slot|nonce|ct|tag>"
}
```

2. **Key Derivation & Associated Data (AAD):**
   - Derive separate encryption (`K_enc`) and MAC (`K_mac`) subkeys via HKDF-SHA256 from obfuscated split app key material combined with a per-install salt (or OS Keychain / Android Keystore / Windows DPAPI secret).
   - Pass `v || "|" || slot` as GCM AAD and include it in the outer `HMAC-SHA256` so copying a maxed save from `slot_1` over `slot_0` fails verification.
3. **Preserve Atomic 5-Backup Rotation:**
   - Write order: `serialize -> encrypt (AES-256-GCM) -> HMAC-SHA256 -> write save.tmp -> flush/fsync -> rotate save.bak.4..5 -> rename save.dat -> save.bak.1 -> atomic rename save.tmp -> save.dat`.
   - Load order: verify `HMAC-SHA256` in constant time first, then decrypt and verify GCM tag. On failure, log a tamper/corruption event and fall back strictly to the newest **cryptographically verified** `save.bak.N`.
   - Never fall back to parsing unauthenticated plaintext JSON in release builds.

### 3. Local Credential / PIN Hashing (`scrypt`)
Whenever a client stores local profile PINs, parental locks, or offline unlock passcodes:
- Hash exclusively with `scrypt` (`N = 32768`, `r = 8`, `p = 1`, 16-byte CSPRNG salt, 32-byte derived key); never use MD5, SHA-1, or fast unsalted SHA-256.
- Store structured verifier metadata so future cost upgrades remain seamless:

```json
{
  "algo": "scrypt",
  "N": 32768,
  "r": 8,
  "p": 1,
  "salt": "<16-byte base64url CSPRNG salt>",
  "hash": "<32-byte base64url derived key>"
}
```

- Verify digests with constant-time byte comparison (`hmac.compare_digest` / constant-time XOR loop) and enforce exponential lockout backoff (`5s -> 30s -> 120s`) after 5 consecutive failures.

### 4. Dual-Pin TLS Certificate Pinning
Block trivial MitM proxies (Charles, mitmproxy, Burp) from sniffing session tokens, IAP receipts, or leaderboard payloads:
- Bundle at least **two** SPKI SHA-256 pins (active intermediate/leaf pin + cold backup CA pin) so scheduled certificate renewals never brick deployed installs:

```json
{
  "api_host": "api.yourgame.example",
  "spki_sha256_pins": [
    "sha256/<PRIMARY_INTERMEDIATE_PIN_BASE64>",
    "sha256/<BACKUP_ROOT_OR_SECONDARY_CA_PIN_BASE64>"
  ],
  "pin_rotation_deadline": "2027-06-01"
}
```

- In Godot 4, configure `TLSOptions.client(trusted_x509_chain, expected_hostname)` on `HTTPClient` and `WebSocketPeer`, rejecting user-installed root certificates in release builds.
- Allow pinning bypass ONLY when compiled with debug features (`OS.has_feature("debug")`), never via editable `.cfg` or environment flags in release builds.

### 5. Signed OTA Balance & DLC Update Bundles
For downloadable JSON balance patches, live-event configs, or `.pck` DLC packs:
- Sign every bundle offline with an **Ed25519** private key kept solely inside CI/release infrastructure; ship only the Ed25519 public key in the client binary.
- Enforce signed manifest structure with monotonic anti-rollback versioning:

```json
{
  "bundle_id": "balance_hotfix",
  "version": 14,
  "sha256": "<64-hex digest of payload>",
  "sig_ed25519": "<base64 signature over canonical manifest + payload>"
}
```

- Verify `Ed25519(bundle_bytes, manifest.sig_ed25519, PUBKEY)` AND `manifest.version >= installed_version` before applying JSON overrides or mounting `.pck` packs via `ProjectSettings.load_resource_pack()`.

### 6. Threat-to-Control Matrix
| Attack Vector | Primary Defense | Failure / Recovery Behavior |
|---|---|---|
| Notepad / hex save edit | `AES-256-GCM` + `HMAC-SHA256` + AAD | Reject tampered file; recover latest verified `save.bak.N` |
| Cheat Engine speed-hack | `DER-AntiCheat` rolling clock-drift window | Invalidate leaderboard run; emit tamper telemetry |
| Patched `.pck` / DLL hook | Startup worker-thread SHA-256 + injection probe | Flag session integrity; block online ranked submission |
| Local MitM proxy sniff | Dual-pin `TLSOptions.client` | Abort handshake immediately; zero token transmission |
| Malicious OTA downgrade | Ed25519 signature + monotonic version check | Reject payload; remain on last verified bundle |

## Safety Boundaries

- Never silently wipe a player's progress on a transient I/O glitch; always attempt verified fallback across `save.bak.1..5` before offering a clean reset.
- Never hard-ban players on a single client-side heuristic signal (clock spikes or antivirus hooks); use client checks for offline/leaderboard hygiene and server-side evidence for account bans.
- Never leave plaintext save fallback, pinning bypass, or `DER-AntiCheat` disable toggles reachable in release builds.

## Verification Gate

Run and record all five negative tests in `docs/audit/YYYY-MM-DD_AUDIT.md`:

1. **Save Tamper Test:** Flip 1 byte in `ct`, `tag`, or `hmac` of `save.dat`, or overwrite `save.dat` with plaintext JSON. Verify loader rejects the tampered file (`0` unauthorized stat edits) and cleanly restores `save.bak.1`.
2. **Speed-Hack Simulation Test:** Inject a `2.0x` synthetic clock multiplier in an isolated harness; verify detection triggers within `<= 15s`, while a `30s` simulated OS sleep pause produces `0` false positives.
3. **Binary/PCK Integrity Test:** Append 1 byte to a sandbox copy of `.pck`; verify SHA-256 check flags mismatch on boot.
4. **TLS Pinning Negative Test:** Proxy a release test build through a local self-signed MitM cert; verify TLS handshake aborts with `0` tokens leaked.
5. **OTA Signature & Rollback Test:** Alter 1 byte in a remote balance JSON or replay an older `version` manifest; verify updater refuses to apply it.

## Lessons

| Date | Failure Mode Observed | Prevention Rule | Enforcing Mechanism |
|---|---|---|---|
| Baseline | Encrypting saves without atomic write-rename caused full profile loss when players force-closed mid-write. | Always write encrypted bytes to `save.tmp`, flush, rotate 5 backups, and atomically rename. | Step 2 atomic 5-backup pipeline |
| Baseline | Pinning only a single leaf TLS certificate bricked live installs when the server cert auto-renewed. | Always bundle at least two SPKI pins (primary + cold backup CA/intermediate) and schedule pin rotation 90 days ahead. | Step 4 dual-pin policy |
| Baseline | Naive wall-clock speed-hack check falsely flagged laptop players who closed the lid and resumed 10 minutes later. | Clamp extreme sleep deltas (`dt > 10s`) and alert only when `game_time` persistently outruns `wall_time` across 3 windows. | Step 1 rolling-window rule |
| Baseline | Release build silently fell back to parsing plaintext JSON saves when decryption failed, bypassing HMAC completely. | Remove plaintext save fallback in release builds; recover strictly from cryptographically verified `save.bak.N` slots. | Verification Gate #1 |
