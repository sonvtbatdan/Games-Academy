# Game Security & Anti-Cheat Audit Report (`docs/audit/YYYY-MM-DD_AUDIT.md`)

- **Game / Target:** `<Game Name & Version>`
- **Threat Profile:** `Offline Single-Player` | `Leaderboard` | `Server-Authoritative Multiplayer`
- **Scope Tested:** `<Export build, PCK/binary, save files, server handlers, web endpoints>`
- **Method:** Static inspection + Automated Build Hygiene Scan + Live PoC Packet/Save Tampering Tests (isolated test environment only)

## 1. Executive Summary
| Severity | Count | Status |
|---|---:|---|
| Critical | `0` | `<Open / Patched & Verified>` |
| High | `0` | `<Open / Patched & Verified>` |
| Medium | `0` | `<Open / Patched & Verified>` |
| Low / Info | `0` | `<Accepted / Patched>` |

## 2. Detailed Findings
### `[CRITICAL-01]` `<Finding Title>`
- **Location:** `<file:line>`
- **Root Cause:** `<Why the exploit works>`
- **PoC Evidence:** `<Exact test command and output before fix>`
- **Remediation:** `<Exact code/config fix>`
- **Post-Fix Verification:** `<Exact test command and PASS output after fix>`

## 3. Packaging & Asset Protection Checklist
- [ ] `scripts/build_hygiene_audit.py` returned `0` leaked source/secret/env files
- [ ] GDScript exported as Compressed Binary Tokens (`.gdc`) + `GDMaim` obfuscated
- [ ] `.pck` AES-256 encrypted with custom export template (`GDRE Tools` unpack rejected)
- [ ] Local saves protected with `AES-256-GCM` / `HMAC-SHA256` tamper verification
- [ ] All multiplayer ownership checks enforce `WHERE Id = ? AND UserId = ?` + DB row locks
- [ ] All PoC pentest scripts pass `100%`
