---
name: gsk-monetize-export-liveops
chapter: "10_monetize_publish_liveops"
description: >-
  Implements ethical AdMob/IAP monetization, cross-platform timeout-safe
  exports via export_smoke_verify.py, Store ASO kits, anonymized telemetry, and
  signed remote balance LiveOps.
---

# Monetization, Multi-Platform Export, Store ASO & LiveOps

## Chapter & Gate Contract

- **Chapter:** `10_monetize_publish_liveops`
- **Upstream Prerequisites:**
  - Release candidate passing Chapter 06 (`>= 60 FPS`, trimmed binary), Chapter 07 (clean `build_hygiene_audit.py`, `.pck` encryption, save HMAC / server pentest), and Chapter 09 (`i18n_lexicon_linter.py`, regional license clearance, GDPR/COPPA privacy policy).
  - Signing credentials (`*.keystore`, Apple provisioning certs, Steamworks tokens) stored exclusively outside Git in CI secrets or a local vault.
- **Mandatory Outputs (Gate Artifacts):**
  - Clean `ads.gd` / `admob_backend.gd` monetization layer with PC mock adapter, test IDs only in Git, and server-verified IAP/DLC validation.
  - Signed release binaries per platform (Android `.apk`/`.aab`, iOS Xcode/Fastlane archive guide, Windows 1-file `.exe` + `Setup.exe` + 7-size `.ico`, WebAssembly/PWA bundle, Steamworks depot).
  - Complete Store/ASO kit (`PUBLISHING.md`, store capsules, screenshots, `Store-safe` trailer, `app-ads.txt`).
  - LiveOps stack: privacy-safe PostHog funnel telemetry, Ed25519-signed remote JSON balance hot-patching, and player bug-report -> staged AI fix workflow.

## 3-Tier Execution Adapter

Probe the active engine and export toolchain before running headless builds:

```bash
python adapters/detect_env.py --capability godot --json
python adapters/detect_env.py --capability ad_video --json
```

- **Tier A (Configured Studio Toolchain):** Uses the resolved `godot` console binary from `detect_env.py --capability godot --json`, local JDK 17 + Android SDK, Inno Setup (`ISCC`) / release export templates, and automated upload CLIs (`steamcmd`, Fastlane, Google Play API).
- **Tier B (Standard Open CLI & CI Runners):** Uses GitHub Actions / Fastlane / `godot4 --headless --export-release`, Gradle Android SDK, macOS Xcode runners for iOS `.ipa`, `steamcmd`/`butler`, and PostHog Cloud or self-hosted telemetry.
- **Tier C (Zero-Cloud Fallback):** Runs timeout-wrapped local headless exports, exercises all monetization branches through the deterministic `ads.gd` PC mock layer, and generates complete offline `PUBLISHING.md`, `app-ads.txt`, and manual upload checklists.

## Step-by-Step Procedure

### 1. Ethical Monetization: AdMob Pacing & Server-Verified IAP / DLC
- **Decoupled Ad Architecture (`ads.gd` + `admob_backend.gd`):**
  - Route all gameplay scripts strictly through `ads.gd`; delegate mobile builds to `admob_backend.gd` and desktop/editor runs to a deterministic **PC Mock Layer** simulating `loaded`, `rewarded`, `dismissed`, and `failed` callbacks so every edge case is QA-tested on PC:

```gdscript
# ads.gd — single gameplay-facing monetization facade
signal rewarded_granted(placement_id: String)
signal ad_dismissed(placement_id: String)
signal ad_failed(placement_id: String, reason: String)

func show_rewarded(placement_id: String) -> void:
    if OS.has_feature("mobile"):
        _admob_backend.show_rewarded(placement_id)
    else:
        _pc_mock_show_rewarded(placement_id)
```

  - **Test IDs Only in Git:** Commit ONLY official Google AdMob test unit IDs (`ca-app-pub-3940256099942544/...`) in source control. Inject production unit IDs strictly via CI release variables. Never commit `*.keystore`, `*.jks`, or signing passwords.
  - **Ethical Pacing Rules:**
    - Keep Rewarded Ads 100% opt-in with transparent reward previews (continue run, bonus chest, shop reroll).
    - Restrict Interstitial Ads to natural level-end breaks with `>= 90–120s` cooldown and zero ads during first-session onboarding.
    - Honor "Remove Ads" IAP permanently across reinstalls via platform restore-purchases flow.
- **Server-Verified IAP & Downloadable Theme/DLC Packs:**
  - Validate Google Play Billing, Apple StoreKit 2, and Steam Microtransaction receipts on your backend server before granting entitlements or premium currency (never trust client-side success callbacks alone).
  - Package downloadable cosmetic themes or expansion packs as Ed25519-signed `.pck` DLC bundles verified prior to `ProjectSettings.load_resource_pack()`.

### 2. Timeout-Wrapped Cross-Platform Multi-Platform Export
Never rely on POSIX-only `timeout` wrappers that break on Windows PowerShell 5.1. Run headless exports with a cross-platform Python subprocess timeout (`subprocess.run(..., timeout=300)`), then verify artifact size, `LastWriteTime` freshness, and safe off-screen boot smoke via `scripts/export_smoke_verify.py` plus `scripts/build_hygiene_audit.py`:

```bash
# 1. Cross-platform timeout-safe Godot release export (Windows PowerShell / macOS / Linux / CI)
python -c "import subprocess; subprocess.run(['godot', '--headless', '--path', '.', '--export-release', 'Windows Desktop', 'build/windows/Game.exe'], timeout=300, check=True)"
python -c "import subprocess; subprocess.run(['godot', '--headless', '--path', '.', '--export-release', 'Android AAB', 'build/android/game.aab'], timeout=300, check=True)"

# 2. Verify artifact freshness, size cap, and off-screen real binary launch smoke
python "$GSK_ACADEMY_ROOT/scripts/export_smoke_verify.py" --artifact build/windows/Game.exe --source . --max-mb 150 --boot-seconds 3
python "$GSK_ACADEMY_ROOT/scripts/export_smoke_verify.py" --artifact build/android/game.aab --source . --max-mb 150 --skip-launch

# 3. Audit exported trees for forbidden files, secrets, and regional license blocks
python "$GSK_ACADEMY_ROOT/scripts/build_hygiene_audit.py" --root build/android --target-regions US,EU,UK,JP --json
python "$GSK_ACADEMY_ROOT/scripts/build_hygiene_audit.py" --root build/windows --target-regions US,EU,UK,JP --json
```

| Platform | Deliverables | Toolchain & Signing Requirements | Mandatory Post-Build Check |
|---|---|---|---|
| Android | Play `.aab` + QA `.apk` | JDK 17 + Android SDK + NDK; keystore via CI env vars only | `arm64-v8a` included; current `targetSdkVersion` |
| iOS | Xcode project -> `.ipa` | macOS runner + Xcode / Fastlane (`match`, `gym`, `pilot`) | ATT prompt only if IDFA used; TestFlight smoke run |
| Windows | 1-file `.exe` + `Setup.exe` + 7-size `.ico` | Embedded encrypted `.pck`; Inno Setup/NSIS installer | `.ico` packs `16,24,32,48,64,128,256`; saves in `%APPDATA%` |
| Web / PWA | WASM + `manifest.webmanifest` + SW | Single-threaded WASM for portals, or `COOP`/`COEP` headers | Zero `.map` files; loads cleanly offline/PWA |
| Steamworks | Depot build (`app_build.vdf`) | `steamcmd` + Steamworks SDK achievements & Cloud Saves | Launch via Steam client verified before `default` |

### 3. Complete Store & ASO Listing Kit (`PUBLISHING.md`)
Assemble a versioned store launch directory containing:
- **`PUBLISHING.md`:** Localized title, short pitch (`<= 80` chars Google Play / `<= 30` chars iOS subtitle), keyword-researched long description, release notes, IARC/ESRB/PEGI content rating answers, and support URL.
- **Required Store Visual Matrix:**
  - **Steam Capsules:** Header `920x430`, Small `462x174`, Main `1232x706`, Vertical `748x896`, Library Hero `3840x1240`.
  - **Google Play / iOS:** Feature Graphic `1024x500`, App Icon `512x512` (Play) / `1024x1024` (iOS, zero alpha), `6–8` authentic gameplay screenshots per aspect ratio, plus the `Store-safe` trailer from `gsk-ad-trailer-director-qc`.
- **`app-ads.txt`:** Host authorized AdMob seller lines at `https://<developer-domain>/app-ads.txt` and verify `HTTP 200` `text/plain` crawlability before enabling live mediation:

```text
google.com, pub-0000000000000000, DIRECT, f08c47fec0942fa0
```

### 4. Post-Launch LiveOps Loop (Telemetry, Remote Balance & Staged AI Fixes)
- **Privacy-Safe PostHog Funnel Telemetry:** Emit anonymous progression funnel events keyed by random per-install UUIDs—zero PII, zero raw emails/IPs, strictly respecting GDPR opt-out:

```json
{
  "event": "level_clear",
  "distinct_id": "<random-per-install-uuid>",
  "properties": {
    "build_version": "1.0.0",
    "platform": "android",
    "level_id": 3,
    "duration_sec": 74,
    "retries": 1
  }
}
```

- **Signed Remote JSON Balance Hot-Patching:** Host `balance_vN.json` + Ed25519 signature on CDN; on boot, client verifies signature, monotonic `version >= current_version`, and strict numeric min/max schema bounds before overriding enemy HP, drop rates, or cooldowns (auto-falling back to bundled defaults on any parse or signature error).
- **Player Bug-Report -> Staged AI Fix Workflow:**
  1. In-game "Report Bug" attaches build version, platform, anonymized last-50-lines log, and player description to the GM triage queue.
  2. Write a deterministic failing headless regression test reproducing the exact bug first.
  3. Apply minimal targeted fix on a staging branch, re-run Chapter 05/06/07 verification gates + `build_hygiene_audit.py`, soak-test, and ship via staged percentage rollout (`5% -> 25% -> 100%`) before closing the player ticket.

## Safety Boundaries

- Never commit live AdMob unit IDs, `*.keystore` files, Apple `.p12` certs, or Steamworks credentials to Git.
- Never deploy an unvalidated remote balance JSON without Ed25519 signature verification and min/max schema clamping.
- Never push an AI-generated hotfix directly to `100%` of players without a failing->passing regression test and staged rollout.

## Verification Gate

1. **Build Artifact Verification:** `python "$GSK_ACADEMY_ROOT/scripts/export_smoke_verify.py"` confirms every target platform artifact exists (`size > 0`), has `LastWriteTime` newer than the latest source edit, passes real binary launch smoke, embeds the 7-size `.ico` (Windows), and passes `scripts/build_hygiene_audit.py` (`0` violations).
2. **Monetization Mock & Receipt Check:** `ads.gd` PC mock exercises `loaded`, `rewarded`, `dismissed`, and `failed` cleanly; backend IAP verifier rejects tampered/replayed receipts.
3. **Store Kit Check:** `PUBLISHING.md`, all required capsule sizes, `Store-safe` trailer, Privacy Policy URL, and `app-ads.txt` (`HTTP 200`) are verified present.
4. **LiveOps Round-Trip:** PostHog staging receives clean PII-free funnel events, and client applies a valid Ed25519-signed `balance_vN.json` while rejecting an unsigned/tampered payload.

## Lessons

| Date | Failure Mode Observed | Prevention Rule | Enforcing Mechanism |
|---|---|---|---|
| Baseline | Shipping real AdMob unit IDs during internal QA triggered invalid-traffic warnings and ad serving suspension. | Commit only official Google AdMob test unit IDs in Git and inject live IDs strictly in CI release builds. | Step 1 + `build_hygiene_audit.py` |
| Baseline | Windows installer wrote save files inside `C:\Program Files\`, causing silent save loss for standard user accounts. | Always store saves and logs under user-writable `user://` (`%APPDATA%`) or portable local `data/` outside protected OS folders. | Step 2 Windows packaging rule |
| Baseline | Unbounded remote balance JSON pushed a typo (`boss_hp: 0`), breaking all bosses live until a store hotfix cleared review. | Enforce Ed25519 signature verification plus strict min/max numeric schema bounds with automatic fallback to bundled defaults. | Step 4 LiveOps Gate |
| Baseline | Missing `app-ads.txt` on the developer root domain dropped AdMob fill rate and eCPM by over 40% post-launch. | Publish and curl-verify `https://<domain>/app-ads.txt` (`HTTP 200`) as a mandatory pre-launch gate item. | Verification Gate #3 |
