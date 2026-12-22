---
name: gsk-offscreen-visual-tap-qa
chapter: "05_integration_qa_polish"
description: >-
  Automates offscreen visual rendering, real screen-coordinate tap and click
  verification, responsive 16:9 desktop and 9:16 mobile hitbox audits, and
  closed-loop AI screenshot inspection using
  scripts/godot_headless_harness/offscreen_shots.gd. Activate after binding
  assets or changing UI/HUD layout to catch clipping, zero-size controls,
  unreachable buttons, and visual regressions without stealing window focus or
  corrupting saves. Do not use for subjective newcomer UX playtesting or long
  soak leak tests (see gsk-blind-playtest-and-soak).
---

# Offscreen Visual & Real-Coordinate Tap QA

## Chapter & Gate Contract

- **Chapter:** `05_integration_qa_polish`
- **Required Inputs:**
  - Runnable game build with assets bound (`gsk-safe-asset-binding` passed).
  - Save/profile autoloads supporting an in-memory `persist = false` guard for automated test runs.
  - Target scene paths and primary interactive flow button names (e.g., Title -> Play -> Pause -> Retry).
- **Required Outputs (Exit Gate):**
  - Timestamped screenshot gallery under `qa/shots/` covering both desktop `16:9` (`1280x720`) and mobile `9:16` (`390x844`) viewports across initial and post-tap states.
  - Structured JSON audit `qa/shots/offscreen_shots_report.json` with `"ok": true`, `0` zero-size visible controls, `0` out-of-bounds controls, and `100%` target tap hitboxes verified.
  - Closed-loop visual inspection log confirming every detected overlap, clipping bug, or font defect has been fixed and re-captured cleanly.

## 3-Tier Execution Adapter

Resolve the active Godot binary first:

```bash
python adapters/detect_env.py --capability godot --json
```

- **Tier A (Local Studio Work Suite):** Runs the local studio `godot_console` binary from `adapters/detect_env.py --json` with safe off-screen placement (secondary monitor or `--position -16000,-16000 --no-focus --audio-driver Dummy`, `always_on_top = false`) executing `scripts/godot_headless_harness/offscreen_shots.gd`, then inspects generated PNGs directly via multimodal vision.
- **Tier B (Standard CLI / Open Toolchain):** Runs `godot` / `godot4` on `PATH` (or `xvfb-run` on headless Linux CI) with the exact same `offscreen_shots.gd` harness and parses `qa/shots/offscreen_shots_report.json` in CI gates.
- **Tier C (Zero-Dependency / Web HTML5 Fallback):** For HTML5/Canvas/Three.js builds, runs headless Playwright/Chromium at `1280x720` and `390x844` with `localStorage` mocked in-memory, dispatching real pointer coordinates to DOM/Canvas bounds and capturing PNGs to `qa/shots/`.

## Step-by-Step Procedure

### 1. Launch Offscreen Without Stealing Focus or Touching Saves
1. Never launch interactive QA windows on the user's primary monitor or with active audio output. Always enforce safe off-screen placement:
   - Push to a **secondary monitor** (`--screen <non_primary>`) when available, OR use safe off-screen coordinates `--position -16000,-16000` (keeps GPU/GLES rendering active so `Viewport.get_texture().get_image()` produces real frames without risking landing on wide multi-monitor desktops).
   - Disable `always_on_top = false` on all windows/subwindows/tooltips and pass `--no-focus` (prevents stealing keyboard/mouse focus or covering user apps).
   - Pass `--audio-driver Dummy` (eliminates audio noise and device contention).
2. Ensure every Save/Progression autoload exposes a `persist: bool` property (or `set_persist(false)` method). `offscreen_shots.gd` automatically sets `persist = false` on all root autoloads before instantiating the test scene.
3. Run the harness across both landscape desktop and portrait mobile aspect ratios:

```bash
godot --path . --position -16000,-16000 --no-focus --audio-driver Dummy \
  --script scripts/godot_headless_harness/offscreen_shots.gd -- \
  --scene=res://scenes/main.tscn \
  --out=qa/shots \
  --viewports=desktop_16x9:1280x720,mobile_9x16:390x844 \
  --taps=StartButton,PauseButton,RetryButton \
  --settle-frames=6
```

### 2. Verify Real Screen-Coordinate Input, Pointer-Eating Containers & Pure-Pointer Gameplay E2E
1. **Never fake UI or gameplay flows by calling `button.emit_signal("pressed")`, `main.start_level()`, or `Sim.slide()` alone.** Direct method calls bypass `mouse_filter`, Z-order occlusion, `_unhandled_input` pointer consumption, zero-size `Control` containers, and touch/click gesture bugs.
2. `offscreen_shots.gd` audits every visible `Control` before and after tapping:
   - Flags `zero_size_controls` (`width <= 0.5` or `height <= 0.5`) — a classic failure caused by setting anchors without `set_anchors_and_offsets_preset()`.
   - Flags **`pointer_eating_containers`** — visible `MarginContainer`, `VBoxContainer`, `HBoxContainer`, `GridContainer`, `CenterContainer`, etc. still sitting at `MOUSE_FILTER_STOP` (which silently kills all mouse/touch playfield clicks while keyboard arrows still work!).
   - Flags `tiny_buttons` (`BaseButton` smaller than `--min-hitbox=24`, or `44px` on mobile targets).
   - Flags `out_of_bounds_controls` whose global `Rect2` does not intersect the active viewport rect.
3. For every target in `--taps`, `--clicks=x,y`, and `--swipes=x1,y1>x2,y2`, the harness injects real `InputEventMouseButton` / `InputEventMouseMotion` events through **`root.push_input(event)`** (Godot 4's true `Viewport` GUI routing path), compares a SHA-256 viewport frame signature BEFORE and AFTER the gesture, and **fails `"ok": false` (`input_had_no_visual_effect`)** if the click or swipe did not visibly change the rendered frame!
4. **Mandatory Pure-Pointer Gameplay E2E Test (`tests/test_e2e_input.gd`):** In addition to screenshot capture, ship a dedicated offscreen Godot test that boots the real main scene and plays **from Title Screen through winning at least 1 complete level** using **100% synthesized `root.push_input()` mouse/touch clicks and drags** (testing both single-click/tap-to-move AND swipe/drag, with zero direct gameplay method calls!).

| Viewport Preset | Resolution | Aspect | Minimum Tap Target | Key Failure Modes Caught |
|---|---|---|---|---|
| `desktop_16x9` | `1280x720` | `16:9` | `28x28 px` | Over-stretched HUD bars, clipped side tooltips, oversized modal dialogs |
| `mobile_9x16` | `390x844` | `9:16` | `44x44 px` | Narrow-screen label wrapping, notch/safe-area collisions, overlapping footer buttons |
| `tablet_4x3` *(optional)* | `1024x768` | `4:3` | `36x36 px` | Camera framing cropping left/right edges of arena or board |

### 3. Execute the Closed-Loop AI Visual Inspection Cycle
1. Open and visually inspect every PNG in `qa/shots/` (both `16:9` and `9:16`, before and after taps) using an image-reading tool. Check a strict 7-point visual rubric:
   - **Text & Font Hygiene:** No clipped labels, ellipsis truncation on critical numbers, missing glyphs/tofu boxes, or low-contrast text (`< 4.5:1`).
   - **Safe Area & Margins:** No HUD panels colliding with notches, rounded corners, or viewport edges on `390x844`.
   - **9-Slice & Aspect Distortion:** No stretched button corners, squashed icons, or pixel-art fractional scaling shimmer.
   - **Z-Order & Occlusion:** Tooltips, modals, and pause menus render cleanly above gameplay entities and particles.
   - **Alpha & Cutout Cleanliness:** No white/grey/magenta halo fringes around sprites against dark or bright backgrounds.
   - **Hitbox Alignment:** Visual button frame matches clickable bounds and responds to the real-coordinate tap.
   - **State Coherence:** Post-tap screenshot visibly reflects the expected screen transition.
2. Record every visual defect in a structured remediation queue (`qa/visual_defects.json`) before patching:

```json
{
  "cycle": 1,
  "defects": [
    {
      "shot": "qa/shots/mobile_9x16_initial.png",
      "severity": "P1",
      "category": "clipping",
      "detail": "GoldCounterLabel overflows right margin by 14px at 390x844.",
      "fix_file": "scripts/view/ui/hud_top_bar.gd",
      "verified_after_recapture": false
    }
  ]
}
```

3. Patch the scene/UI layout code, **re-run `offscreen_shots.gd`**, and re-inspect the newly generated PNGs until zero P0/P1 visual or tap defects remain and every defect entry sets `"verified_after_recapture": true`. Never mark a visual fix complete without viewing the post-fix screenshot.

## Verification Gate

```bash
# Re-run the offscreen visual & tap harness after final fixes (safe off-screen, always_on_top=false)
godot --path . --position -16000,-16000 --no-focus --audio-driver Dummy \
  --script scripts/godot_headless_harness/offscreen_shots.gd -- \
  --scene=res://scenes/main.tscn \
  --out=qa/shots \
  --viewports=desktop_16x9:1280x720,mobile_9x16:390x844 \
  --taps=StartButton,SettingsButton \
  --settle-frames=6

# Assert JSON report ok == true and all PNGs exist with size > 0
python -c "import json, pathlib, sys; r=json.loads(pathlib.Path('qa/shots/offscreen_shots_report.json').read_text(encoding='utf-8')); shots=[v['initial_shot']['file'] for v in r['viewports']]; ok=r.get('ok') is True and all(pathlib.Path(s).stat().st_size>0 for s in shots); print('VISUAL_QA_OK:', ok, 'SHOTS:', len(shots)); sys.exit(0 if ok else 1)"
```

**PASS Criteria:**
- `offscreen_shots_report.json` reports `"ok": true` and `"persist_disabled": true`.
- Every viewport (`desktop_16x9` and `mobile_9x16`) produces non-empty PNG files (`size > 0`).
- `zero_size_controls == []`, `out_of_bounds_controls == []`, and every target in `--taps` succeeds.
- Post-fix visual inspection confirms zero clipping, occlusion, or halo defects.

## Safety Guardrails

- **Never use `--headless` when capturing GPU screenshots:** Godot's headless dummy renderer produces empty viewport textures. Route the GPU window to a secondary monitor or `--position -16000,-16000 --no-focus --audio-driver Dummy` (with `always_on_top = false`) instead.
- **Never close a running user Godot Editor:** Only terminate the specific child PID spawned by the test command if a timeout triggers.
- **Always enforce `persist = false`:** Automated UI clicks must never overwrite the player's real save slots or settings.

## Lessons

| Date | Failure Mode Observed | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2025-11 | Calling `button.emit_signal("pressed")` passed unit tests while real players could not click the button due to a full-screen `ColorRect` with `MOUSE_FILTER_STOP`. | Always test UI flows with real screen-coordinate pointer events (`Input.parse_input_event`). | `offscreen_shots.gd` taps `get_global_rect().get_center()` and captures post-tap state. |
| 2025-12 | Code-built `Control` container omitted `set_anchors_and_offsets_preset`, collapsing to `0x0` on mobile `9:16`. | Audit every visible `Control` rect across both `1280x720` and `390x844` viewports. | `offscreen_shots.gd` fails `"ok"` whenever `zero_size_controls` is non-empty. |
| 2026-01 | Running `--headless` produced blank `0x0` images during screenshot QA. | Capture real rendered frames safely off-screen (secondary monitor or `--position -16000,-16000 --no-focus --audio-driver Dummy`, `always_on_top=false`). | Harness flags `"empty_image_headless_renderer"` and JSON verification asserts PNG size `> 0`. |
| 2026-02 | Automated QA clicks reset the developer's campaign save progress. | Set `persist = false` on all Save autoloads before loading the target scene. | `_disable_persistence()` executes on startup in `offscreen_shots.gd`. |
| 2026-04 | QA screenshot script called `main.start_level()` directly and unit tests called `Sim.slide()`, hiding a P0 bug where `MOUSE_FILTER_STOP` on `MarginContainer`/`VBoxContainer` blocked 100% of mouse/touch moves while arrow keys worked. | Audit `pointer_eating_containers == []`, assert SHA-256 visual frame change after every `root.push_input()` tap/click/swipe, and require a pure-pointer E2E level clear test (`tests/test_e2e_input.gd`). | Upgraded `offscreen_shots.gd` + `ui_and_actor_asset_audit.py` + `tests/test_e2e_input.gd`. |
