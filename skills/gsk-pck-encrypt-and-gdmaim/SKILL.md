---
name: gsk-pck-encrypt-and-gdmaim
chapter: "07_security_anticheat"
description: >-
  Hardens commercial game builds against casual asset extraction, GDScript
  decompilation, and accidental source or secret leaks. Activates before any
  public demo, beta, store submission, or commercial export for Godot 4, Web,
  or Android targets. Does not replace server-side gameplay authority or
  runtime anti-cheat (see gsk-client-anticheat-save-hmac and
  gsk-server-authoritative-pentest).
---

# PCK Encryption, GDScript Obfuscation & Export Hygiene

## Chapter & Gate Contract

- **Chapter:** `07_security_anticheat`
- **Upstream Prerequisites:**
  - Verified release candidate build passing Chapter 05 QA and Chapter 06 performance targets.
  - Export presets configured in `export_presets.cfg` with zero plaintext encryption keys or signing passwords committed.
  - Asset provenance registry at `assets/manifest.json` documenting licenses and `blocked_regions`.
- **Mandatory Outputs (Gate Artifacts):**
  - Clean hygiene audit report from `scripts/build_hygiene_audit.py` (`0` violations across all categories).
  - Obfuscated & compressed binary-tokenized `.gdc` scripts inside an AES-256 encrypted `.pck` built with a custom export template.
  - Updated `docs/audit/YYYY-MM-DD_AUDIT.md` (cloned from `templates/SECURITY_AUDIT.template.md`) recording negative `GDRE Tools` unpack verification and post-obfuscation smoke tests.

## 3-Tier Execution Adapter

Resolve the active engine and toolchain before running export or template compilation steps:

```bash
python adapters/detect_env.py --capability godot --json
```

- **Tier A (Configured Studio Toolchain):** Uses the `godot` console binary resolved from `detect_env.py --capability godot --json`, local SCons/C++ custom export template toolchain, and CI/local secret vault injecting `SCRIPT_AES256_ENCRYPTION_KEY` into the build process environment.
- **Tier B (Open CLI & Community Plugins):** Uses `godot4` on `PATH`, `cherriesandmochi/gdmaim` addon for non-destructive export-time GDScript AST obfuscation, `KnifeXRage/Godot-Secure` or official Godot SCons custom template builds for AES-256 `.pck` encryption, `terser`/`javascript-obfuscator` for HTML5 builds, and Android Gradle R8/ProGuard.
- **Tier C (Zero-External-Plugin Fallback):** Runs `scripts/build_hygiene_audit.py`, enforces Godot 4 `Compressed Binary Tokens` (`.gdc`) export mode, strips debug symbols (`--export-release`), enforces strict `exclude_filter` lists in `export_presets.cfg`, and verifies zero plaintext `.gd` scripts remain in the archive.

## Step-by-Step Procedure

### 1. Pre-Export Build Hygiene Audit (Zero-Leak Gate)
Run the automated hygiene scanner against both the staging export directory and any loose release bundle before packaging:

```bash
python scripts/build_hygiene_audit.py --root build/staging --target-regions US,EU,UK,JP --json
```

Hard-block the build if any of the following exist inside the export tree or `.pck` include filters:
- **Forbidden directories:** `_Source/`, `workplace/`, `.git/`, `.godot/`, `raw_assets/`, `profiles/`, `cookies/`, `docs/internal/`.
- **Forbidden source/secret files:** `.blend`, `.blend1`, `.psd`, `.kra`, `.env`, `.bak`, `*.keystore`, `*.jks`, `*.p12`, `*.pem`, `*secret*`.
- **Hardcoded secrets or cheat flags:** Cloud API tokens, private key blocks, literal `SCRIPT_AES256_ENCRYPTION_KEY`, or debug unlocks (`DEBUG_UNLOCK_ALL`, `GOD_MODE_ENABLED`, `BYPASS_AUTH`).
- Mirror exclusions directly in `export_presets.cfg`:

```ini
exclude_filter="_Source/*, workplace/*, tests/*, tools/*, docs/*, *.md, *.blend, *.psd, *.bak, *.env, *.keystore"
```

### 2. Enable Godot 4 Compressed Binary Tokens (`.gdc`)
In every release export preset (`export_presets.cfg`), enforce binary script tokenization so plaintext `.gd` files never ship inside a release `.pck`:

```ini
script_export_mode=2
```

Binary tokenization strips comments, formatting, and whitespace while shrinking script footprint and raising the baseline bar against casual text searches inside `.pck` archives.

### 3. Non-Destructive GDScript AST Obfuscation (`cherriesandmochi/gdmaim`)
Install `cherriesandmochi/gdmaim` as an export-time plugin so source files in Git remain completely readable while exported scripts undergo AST-level symbol mangling, inline comment stripping, and control-flow hardening:
1. Enable `GDMaim` in `Project Settings -> Plugins` and restrict execution strictly to release exports.
2. **Mandatory Exclusion Tags (Prevent Reflection Breakage):** Annotate every symbol resolved dynamically by string name so obfuscation never breaks runtime dispatch:
   - **JSON / Save Dictionary Keys:** Serialized DTO field names and schema version keys (`##OBFUSCATE_STRINGS:false` or explicit string-key constants).
   - **Signals & Animation Callbacks:** Signal names referenced by `connect("signal_name", ...)` or AnimationPlayer Call Method tracks.
   - **Multiplayer `@rpc` Methods:** Client and server binaries must agree on identical RPC method identifiers.
   - **Dynamic Reflection & Input:** Any identifier passed to `call()`, `call_deferred()`, `get_node()`, `has_method()`, or `InputMap`.
   - **Scene Metadata & Autoloads:** Autoload singleton names referenced from `.tscn` / `.tres` or custom Resource properties.
3. Run a full headless smoke test against the obfuscated release binary to verify every signal, RPC, save/load round-trip, and animation callback fires with zero `Method not found` or `Invalid call` errors.

### 4. Custom Export Template with AES-256 `.pck` Encryption (`KnifeXRage/Godot-Secure`)
Official stock Godot export templates cannot decrypt custom-key `.pck` archives, and unhardened templates remain vulnerable to standard `GDRE Tools` header extraction. Compile a custom release export template with a per-title 256-bit (64-hex) key:
1. Generate a fresh cryptographically secure key inside your CI secret vault (never commit it to Git or any `.env` inside the repo):

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

2. Inject `SCRIPT_AES256_ENCRYPTION_KEY` strictly via CI environment variables during SCons compilation, optionally layering `KnifeXRage/Godot-Secure` patches to harden `.pck` header parsing and block automated `GDRE Tools` extraction:

```bash
# CI runner build (SCRIPT_AES256_ENCRYPTION_KEY exported by CI secret store)
scons platform=windows target=template_release production=yes optimize=size lto=full
scons platform=android arch=arm64 target=template_release production=yes optimize=size
```

3. Enable full archive and directory encryption in the release export preset (injecting the key at export time, never committing the live hex string):

```ini
encryption/encrypt_pck=true
encryption/encrypt_directory=true
encryption/include_filters="*.gdc, *.scn, *.res, *.tres, *.tscn, *.json, *.cfg, *.dat"
```

### 5. Web (HTML5) & Android Platform Hardening
- **Web / HTML5:**
  - Minify and obfuscate custom JavaScript wrappers/glue (`terser` + `javascript-obfuscator` for non-engine logic only; never break WASM loader exports).
  - Delete all `*.map` source maps before CDN upload.
  - Enforce strict HTTP response headers at CDN/origin:

```http
Access-Control-Allow-Origin: https://<your-game-domain>
Referrer-Policy: same-origin
Content-Security-Policy: frame-ancestors 'self' https://<trusted-portal>
X-Content-Type-Options: nosniff
```

- **Android (`.apk` / `.aab`):**
  - Enable R8/ProGuard shrinking and obfuscation in the custom Android Gradle build (`android/build/build.gradle`):

```groovy
android {
    buildTypes {
        release {
            minifyEnabled true
            shrinkResources true
            proguardFiles getDefaultProguardFile('proguard-android-optimize.txt'), 'proguard-rules.pro'
            ndk {
                debugSymbolLevel 'SYMBOL_TABLE'
            }
        }
    }
}
```

  - Keep ProGuard rules strictly scoped to Godot JNI/plugin entry points (`-keep class org.godotengine.** { *; }`).
  - Upload native `SYMBOL_TABLE` artifacts separately to Google Play Console for crash symbolication without shipping symbols inside the APK/AAB.

### 6. CI Release Hardening Checklist
| Stage | Artifact Checked | Required Result |
|---|---|---|
| Pre-export | `build/staging` + `assets/manifest.json` | `build_hygiene_audit.py` exits `0` |
| Script compile | `.pck` script entries | `100%` `.gdc` binary tokens, `GDMaim` mangled |
| Archive encrypt | Custom template + `.pck` | `GDRE Tools` unpack rejected |
| Web/Android | JS bundle / Gradle release | Zero `.map` files, R8 enabled, strict CORS/CSP |

## Safety Boundaries

- Never commit `SCRIPT_AES256_ENCRYPTION_KEY`, `*.keystore`, or signing passwords to Git history—if exposed, rotate keys immediately.
- Never assume `.pck` encryption or `GDMaim` makes a multiplayer client trustworthy; authoritative gameplay checks still belong on the server (`gsk-server-authoritative-pentest`).
- Always archive the exact `GDMaim` symbol map (outside the shipped build) alongside release builds so production crash stack traces remain diagnosable.

## Verification Gate

All four checks must return `PASS` before shipping or advancing to release packaging:

1. **Hygiene Gate:** `python scripts/build_hygiene_audit.py --root <export_dir> --target-regions <regions> --json` exits `0` with `"violation_count": 0`.
2. **Encryption Negative Test:** Run `GDRE Tools` (or an unauthenticated `.pck` header inspector) against the exported `.pck` / `.exe`. Extraction MUST fail with an encryption/magic-header rejection error.
3. **Obfuscation Runtime Smoke Test:** Launch the final encrypted, `GDMaim`-obfuscated release binary and verify startup, title-to-gameplay transition, save/load, signal dispatch, and RPC handshake complete with `0` `SCRIPT ERROR` log entries.
4. **Repository Secret Scan:** Confirm `git status` and `git grep` show zero occurrences of `SCRIPT_AES256_ENCRYPTION_KEY` values, `.keystore` files, or plaintext signing credentials.

## Lessons

| Date | Failure Mode Observed | Prevention Rule | Enforcing Mechanism |
|---|---|---|---|
| Baseline | `GDMaim` renamed `@rpc` methods and JSON save keys, causing silent multiplayer desync and empty inventory loads in release builds only. | Explicitly tag all `@rpc`, dynamic `call()`, signal strings, and serialized dict keys as obfuscation-excluded and smoke-test the exported binary, never only the editor. | Step 3 exclusion checklist + post-export smoke gate |
| Baseline | Developer committed `SCRIPT_AES256_ENCRYPTION_KEY` in `export_presets.cfg`, letting anyone with config access decrypt `.pck`. | Inject encryption keys solely from CI secret environment variables at build time; treat any committed 64-hex key as compromised and rotate immediately. | `scripts/build_hygiene_audit.py` regex rule |
| Baseline | `_Source/` high-res PSDs and `.blend` files accidentally shipped inside `.pck`, tripling download size and leaking raw art layers. | Maintain explicit `exclude_filter` lists in `export_presets.cfg` and run the hygiene audit script on every export directory. | `scripts/build_hygiene_audit.py` forbidden-dir check |
| Baseline | Encrypting only `.gdc` scripts left `.tscn` and `.json` economy tables readable in plaintext. | Enable both `encrypt_pck` and `encrypt_directory` and include `.scn`, `.res`, `.json`, and balance data in `encryption/include_filters`. | Verification Gate #2 (`GDRE Tools` rejection) |
