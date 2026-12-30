# Fast-Track Vertical Slice Brief (`docs/BRIEF_FAST_TRACK.md`)

> **Use Mode:** Replaces `GDD.md`, `SYSTEMS.md`, `ART_BIBLE.md`, and `BALANCE_LEDGER.md` during rapid prototyping / vertical slice validation. Graduate to full 4-doc blueprints before Chapter 04 commercial art lock or Chapter 06 store release.

## 1. Identity & Target Profile
- **Working Title:** `{{TITLE}}`
- **Profile ID (`profiles.json`):** `{{PROFILE}}`
- **Engine & Viewport:** `{{ENGINE}}` | Primary: `{{VIEWPORT}}`
- **One-Sentence Hook:** `<Player does [core verb] to achieve [goal] despite [twist/constraint].>`

## 2. Core 30-Second Loop
1. **Input / Core Verb:** `<Tap/click tile or drag direction -> executes deterministic move/action>`
2. **Immediate Feedback:** `<Anticipation -> travel -> impact flash/shake/SFX -> updated counter>`
3. **Win Condition:** `<Reach goal / clear wave / solve board within move/time budget>`
4. **Loss Condition:** `<HP == 0 / moves exhausted / timer == 0>` -> instant 1-tap `RETRY`

## 3. Visual & Audio Direction (Minimal Lock)
- **Art Style:** `<e.g., High-contrast stylized vector / 16-bit crisp pixel / warm low-poly diorama>`
- **Allow Abstract Assets:** `<true | false>`
- **5-Color Palette:** Primary `#______` | Secondary `#______` | Accent `#______` | Danger `#______` | Dark BG `#______`
- **Core 5 Audio Cues (`assets/asset_manifest.json`):** `sfx_move`, `sfx_hit`, `sfx_win`, `sfx_fail`, `bgm_loop`
- **Asset Classification (`assets/asset_manifest.json`):** Tag every planned asset by category (`3d_character`, `3d_prop`, `3d_environment`, `25d_stack`, `2d_character`, `2d_environment`, `ui_2d`, `vfx`, `audio`). All `3d_*` assets route automatically to the 3D pipeline (`gsk-ai-3d-mesh-gen` -> `gsk-blender-retopo-normal-bake` -> `gsk-3d-rig-and-motion` for animated actors).

## 4. Core Tunable Numbers (`data/config.json`)
| Key | Initial Value | Min–Max Safe Range | Effect |
|---|---|---|---|
| `player_hp` | `100` | `50–500` | Starting health / attempts |
| `move_limit` | `15` | `5–40` | Turn or move budget per stage |
| `tick_dt` | `0.05` | `0.016–0.1` | Fixed simulation step (seconds) |
| `score_base` | `100` | `10–1000` | Base reward per cleared objective |
| `combo_mult` | `1.25` | `1.0–3.0` | Multiplier per consecutive chain |

## 5. Vertical Slice Scope Fence
- **IN SCOPE (Ship in Slice):** Title -> Playable Level 1–3 -> Pause/Restart -> Win/Loss -> Retry; atomic save with `persist = false` guard; full mouse/touch + keyboard controls.
- **DEFERRED (Post-Slice):** Meta-progression shop, store IAP/AdMob, cloud saves, 10+ biomes, multi-language beyond `en.json`.

## 6. Exit Gate & Graduation Trigger
- **Slice Done When:** `python "$GSK_ACADEMY_ROOT/scripts/qa_pipeline.py" --target . --levels L0,L1,L2` returns `"ok": true` (0 warnings, deterministic sim, real-pointer E2E clear, clean offscreen visual shots at 16:9 & 9:16).
- **Expand to Full Docs When:** Core loop passes blind playtest (`ttfa_seconds <= 15`) and moves into Chapter 04 production art or Chapter 06 optimization.
