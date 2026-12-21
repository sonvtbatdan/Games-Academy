---
name: gsk-i18n-a11y-ai-compliance
chapter: "09_localization_a11y_legal"
description: >-
  Prepares games for global commercial launch by enforcing decoupled
  localization keys, automated i18n and brand lexicon linting, Vietnamese and
  CJK glyph coverage, WCAG accessibility and 1-thumb mobile ergonomics, and
  AI/third-party asset provenance plus regional license compliance (EU/UK/KR).
  Activates before store submission or regional expansion. Does not handle
  store ASO copy or binary export signing (see gsk-monetize-export-liveops).
---

# Global Localization (I18n), Accessibility (A11y) & AI Legal Compliance

## Chapter & Gate Contract

- **Chapter:** `09_localization_a11y_legal`
- **Upstream Prerequisites:**
  - Feature-complete UI, HUD, tutorial, and narrative strings externalized into `locales/*.json` (zero hardcoded display text in gameplay scripts).
  - Canonical brand lexicon (`docs/lexicon.json`) listing approved lore terminology and forbidden off-theme terms.
  - Asset provenance ledger (`assets/manifest.json`) tracking generator, license, and `blocked_regions` for every shipped asset.
- **Mandatory Outputs (Gate Artifacts):**
  - Clean `scripts/i18n_lexicon_linter.py` pass (`0` missing/orphan keys, `0` placeholder mismatches, `0` expansion overflows, `0` forbidden terms).
  - Verified font fallback stack covering Vietnamese stacked diacritics and CJK glyphs with zero tofu boxes (`□`).
  - Passing Accessibility & Mobile Ergonomics audit (WCAG `>= 4.5:1`, shape+color cues, reduced motion, 1-thumb portrait reach).
  - Generated `THIRD_PARTY_NOTICES.md`, Store AI Disclosure summary, GDPR/COPPA privacy policy + consent flow, and clean regional audit from `scripts/build_hygiene_audit.py`.

## 3-Tier Execution Adapter

Check available engine and regional 3D model licensing metadata before running compliance audits:

```bash
python adapters/detect_env.py --capability mesh_3d --json
python adapters/detect_env.py --capability godot --json
```

- **Tier A (Configured Studio Toolchain):** Uses `scripts/i18n_lexicon_linter.py`, `scripts/build_hygiene_audit.py`, automated headless Godot pseudo-localization screenshot sweeps across `en`, `vi`, `ja`, `ko`, `zh`, and `de`, and `mesh_3d` regional license metadata from `detect_env.py`.
- **Tier B (Standard Open CLI Stack):** Uses Python stdlib linters, `fontTools` (`pyftsubset` / glyph coverage check), and automated WCAG luminance contrast checks against theme token files.
- **Tier C (Zero-External-Dependency Fallback):** Runs `scripts/i18n_lexicon_linter.py` and `scripts/build_hygiene_audit.py` (100% Python 3.10+ stdlib), manual in-game locale toggle checks, and hand-verified `THIRD_PARTY_NOTICES.md`.

## Step-by-Step Procedure

### 1. Decouple Internal Keys from Localized Player-Facing Strings
Never couple gameplay state, save data, or telemetry to translated UI strings:
- Use hierarchical semantic keys (`ui.hud.wave_counter`, `item.iron_sword.name`, `dialog.merchant.greet_01`) everywhere in code and tables.
- Preserve exact named placeholders (`{player}`, `{count}`, `{damage}`) across all locales and never stitch translated fragments with string concatenation (subject-verb-object order varies widely across English, Vietnamese, Japanese, and German).
- Format numbers, currency symbols, dates, and plurals through locale-aware helpers rather than hardcoded English `"s"` suffixes.

### 2. Run the Automated I18n & Lexicon Linter
Define canonical forbidden terms in `docs/lexicon.json` and run the stdlib linter against every locale file on each commit and pre-release gate:

```json
{
  "case_sensitive": false,
  "forbidden_terms": ["TODO", "TBD", "FIXME", "LOREM", "TEMP_STRING"]
}
```

```bash
python scripts/i18n_lexicon_linter.py --locales-dir locales --lexicon docs/lexicon.json --max-ratio 1.4 --json
```

Fix all four error classes until `"error_count": 0`:
- **Locale Key Parity:** Every target locale (`vi.json`, `ja.json`, `de.json`, etc.) must contain the exact key set of the base locale (`en.json`)—zero missing keys and zero orphan keys.
- **`{placeholder}` Integrity:** Every `{token}` in the base string must match identically in every translation so runtime formatting never throws errors or leaks literal `{count}` text.
- **UI Expansion Ratio (`<= 1.4x`):** Catch verbose translations (especially German, French, and Vietnamese) that clip buttons or HUD labels; tighten copy or enable auto-wrap/shrink containers.
- **Forbidden Off-Theme Terms:** Reject leftover `TODO`/`TBD` placeholders, external trademark names, or lore-breaking slang defined in `docs/lexicon.json`.

### 3. Vietnamese & CJK Font / Glyph Coverage Verification
- Audit every primary UI font and pixel/bitmap font for complete coverage of **Vietnamese stacked diacritics** (`ă, â, đ, ê, ô, ơ, ư` combined with all 5 tone marks such as `ệ, ử, ẫ, ợ, ắ, ồ`) plus CJK Unified Ideographs, Kana, and Hangul when shipping in East Asia.
- Configure ordered `FontFile` fallback chains in Godot Theme resources so no glyph renders as a tofu box (`□`).
- Add `extra_spacing_top >= 2px` and `extra_spacing_bottom >= 1px` on tight pixel fonts so stacked Vietnamese accents and descenders never clip against button borders.
- Run a visual stress test displaying `"+40% expansion"` pseudo-localized strings plus `"Tiếng Việt: Đ Ư Ơ ệ ử ẫ ợ ắ ồ"` across every UI screen.

### 4. Accessibility (A11y) & 1-Thumb Mobile Ergonomics
Verify every UI screen and gameplay loop against this commercial accessibility baseline:

| Pillar | Quantitative Requirement | Implementation Pattern |
|---|---|---|
| Contrast (WCAG AA) | Normal text `>= 4.5:1`; large headers/icons `>= 3.0:1` | Add dark translucent backing pills or crisp 2px outlines over moving scenes |
| Colorblind Safety | Zero color-only gameplay distinctions | Pair every color channel with unique silhouette, icon, pattern, or label |
| Reduced Motion | Single Settings toggle + OS preference respect | Disable screen shake, rapid camera zoom, white hit-flashes, parallax sway |
| 1-Thumb Mobile Reach | Primary actions in lower thumb arc; `>= 48x48 dp` (`44 pt` iOS) | Maintain `>= 8 dp` gap between destructive and primary touch targets |
| Audio & Text Access | Subtitles for all dialogue/key cues; UI text scale `100–130%` | Visual directional indicators for offscreen hazards and critical SFX |

### 5. AI / Asset Provenance & Regional License Gate (`EU`, `UK`, `KR`)
Protect store accounts from DMCA claims, territorial license breaches, and AI-disclosure rejections:
1. Maintain `assets/manifest.json` recording every shipped asset's provenance and regional rights:

```json
{
  "assets": [
    {
      "id": "prop_lantern_3d",
      "path": "assets/models/lantern.glb",
      "source": "ai_3d_trellis",
      "license": "MIT",
      "blocked_regions": []
    },
    {
      "id": "boss_prototype_3d",
      "path": "_Source/models/boss_draft.glb",
      "source": "ai_3d_restricted",
      "license": "Regional-Restricted",
      "blocked_regions": ["EU", "UK", "KR"]
    }
  ]
}
```

2. **Block Restricted Territorial Outputs Automatically:** Any 3D or media generator carrying regional exclusions (`blocked_regions: ["EU", "UK", "KR"]`) MUST be blocked from builds targeting those regions. For global launches covering EU/UK/KR, replace restricted models with MIT-licensed (`TRELLIS`), CC0, or hand-authored Blender assets.
3. Run the automated regional hygiene gate before every release build:

```bash
python scripts/build_hygiene_audit.py --root build/release --target-regions US,EU,UK,KR,JP --json
```

4. **Ship Complete Legal Deliverables:**
   - Generate `THIRD_PARTY_NOTICES.md` (and link an in-game Credits/Licenses modal) attributing Godot Engine (MIT), OFL fonts, CC0/commercial audio packs, shaders, and plugins.
   - Prepare truthful **Store AI Content Disclosures** (e.g., Steam AI disclosure form) directly reconciled against `assets/manifest.json`.
   - Implement a compliant **Privacy Policy & GDPR/COPPA Flow**:
     - Neutral age gate when targeting mixed/general audiences.
     - Opt-in consent (UMP/GDPR) before personalized ads or telemetry in EEA/UK.
     - Zero PII collection from children under 13/16 and a clear data-deletion request channel.

## Safety Boundaries

- Never ship an asset with `blocked_regions` overlapping the build's target distribution regions.
- Never collect personal data or show behavioral ads before obtaining valid GDPR/UMP consent in EEA/UK or verifying COPPA age compliance.
- Never omit required MIT/BSD/OFL license attributions from `THIRD_PARTY_NOTICES.md`.

## Verification Gate

1. `python scripts/i18n_lexicon_linter.py --locales-dir locales --lexicon docs/lexicon.json --max-ratio 1.4 --json` exits `0` with `"error_count": 0`.
2. `python scripts/build_hygiene_audit.py --root <build_dir> --target-regions <launch_regions> --json` exits `0` with `0` regional license conflicts.
3. Visual screenshot spot-check across `en`, `vi`, and any targeted CJK locale confirms `0` tofu glyphs (`□`), `0` clipped diacritics, `0` button overflows, and `>= 4.5:1` text contrast.
4. `THIRD_PARTY_NOTICES.md`, Store AI Disclosure text, and Privacy Policy / GDPR-COPPA consent screen are present and functional in the release candidate.

## Lessons

| Date | Failure Mode Observed | Prevention Rule | Enforcing Mechanism |
|---|---|---|---|
| Baseline | Translator renamed `{count}` to `{so_luong}` in Vietnamese JSON, crashing the HUD formatter at runtime. | Enforce exact `{placeholder}` token parity across every locale before merging or exporting. | `scripts/i18n_lexicon_linter.py` |
| Baseline | Shipping a region-restricted AI 3D mesh in a global Steam/Play release violated EU/UK/KR license terms. | Track `blocked_regions` in `assets/manifest.json` and fail builds when target regions overlap; use MIT `TRELLIS`/CC0 for global titles. | `scripts/build_hygiene_audit.py --target-regions` |
| Baseline | Pixel font lacked stacked Vietnamese glyphs (`ệ`, `ử`), displaying empty boxes across tutorial prompts. | Run a Vietnamese + CJK glyph coverage audit and configure `FontFile` fallbacks with vertical spacing padding early. | Step 3 glyph stress test |
| Baseline | Color-only puzzle tiles were indistinguishable for deuteranopia players, driving immediate 1-star reviews. | Pair every color-coded gameplay element with a distinct shape, icon, or pattern overlay by default. | Step 4 A11y gate |
