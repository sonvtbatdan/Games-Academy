---
name: gsk-responsive-ui-shell
chapter: "02_core_framework"
description: Builds a code-first responsive UI/HUD shell supporting 16:9 desktop (1280x720) and 9:16 portrait mobile (1080x1920 or 360x640 integer-scale), enforcing set_anchors_and_offsets_preset, safe-area framing, unified action-boundary input routing across keyboard/mouse/touch/gamepad, and the First-2-Minutes Playable Greybox vertical-slice checkpoint. Use during Chapter 02 right after the headless simulation core is verified.
---

# Code-First Responsive UI Shell & Greybox Slice (`gsk-responsive-ui-shell`)

## Chapter & Gate Contract

- **Chapter:** `02_core_framework` (Architecture & Vertical Slice).
- **Entry Prerequisites:** Working deterministic `SimWorld` (`gsk-headless-sim-core`) and `SaveService` with `persist = false` support (`gsk-atomic-save`).
- **Exit Gate:** The **First-2-Minutes Playable Greybox** completes the full loop (`Title/Start -> Core Gameplay Verb -> Win/Loss Resolution -> Retry/Next`) using crisp procedural shapes, passes automated E2E smoke & tap tests with zero overlapping/clipped controls at both `1280x720` (16:9 desktop) and `1080x1920` / `360x640` (9:16 portrait mobile), and routes every input through a single action boundary.

## 3-Tier Execution Adapter

Resolve the runtime environment before building and capturing layout checks:

```bash
python adapters/detect_env.py --capability godot --json
```

| Tier | Detection Result | UI Construction & Layout Verification Strategy |
|---|---|---|
| **Tier A** | `provider: "work_suite_godot"` | Runs code-first Godot 4.8+ UI scripts and safe off-screen dual-aspect layout/tap verification (secondary monitor or `--position -16000,-16000 --no-focus --audio-driver Dummy --no-persist`, `always_on_top=false`) via local console & GUI binaries. |
| **Tier B** | `provider: "path_godot"` | Executes the same Godot headless/offscreen UI smoke & bounds-overlap verifier via `PATH` Godot (or Unity UIToolkit / CanvasScaler equivalent). |
| **Tier C** | `provider: "web_html5_fallback"` | Implements responsive CSS Grid / Viewport (`dvh`/`svh` + `env(safe-area-inset-*)`) + Canvas2D HUD with Playwright/headless viewport assertions at `1280x720` and `390x844`. |

## Step-by-Step Procedure

### 1. Construct All UI Hierarchies in Code (`scripts/view/ui/`)

Avoid sprawling visual `.tscn` UI scenes that break during parallel agent edits or silently drop font/theme overrides. Build HUD panels, modals, buttons, and overlays programmatically via helper factories (`UiKit.make_panel()`, `UiKit.make_button()`, `UiKit.make_label()`) bound to a central `Theme` resource.

### 2. Enforce `set_anchors_and_offsets_preset` (Eliminate the 0x0 Tap-Eater Bug)

In Godot 4, calling `ctrl.set_anchors_preset(Control.PRESET_FULL_RECT)` updates anchor ratios **without** resetting offsets—leaving programmatically instantiated `Control` containers at `0x0` size or misaligned bounding boxes that silently intercept or miss pointer/touch events.

Always enforce these three layout laws:
1. **MANDATORY:** Call `ctrl.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)` (never bare `set_anchors_preset`) whenever sizing any fullscreen overlay, container, or safe-area wrapper.
2. **Mouse Filter Discipline (Eliminate the Godot 4 `_unhandled_input` Pointer-Eater Trap):**
   - In Godot 4, `MarginContainer`, `VBoxContainer`, `HBoxContainer`, `GridContainer`, `CenterContainer`, `PanelContainer`, and plain `Control` nodes default to `MOUSE_FILTER_STOP`. Because GUI hit-testing runs **before** `_unhandled_input()`, any full-screen layout container left at `MOUSE_FILTER_STOP` silently swallows **100% of mouse clicks, mouse drags, and touch swipes** while letting `InputEventKey` (arrow keys) pass through — creating the classic fatal bug where *"keyboard arrows work, clicks/taps do nothing"*.
   - **MANDATORY:** Set `mouse_filter = Control.MOUSE_FILTER_IGNORE` on **every** non-interactive layout container (`MarginContainer`, `VBoxContainer`, `HBoxContainer`, `CenterContainer`, `GridContainer`, HUD `PanelContainer`, `Label`, decorative `TextureRect`). In Godot 4, `MOUSE_FILTER_IGNORE` on a parent container never blocks clickable child `Button`s!
   - **MANDATORY:** Handle interactive playfield clicks/taps/swipes inside `PlayfieldControl._gui_input(event)` (with `PlayfieldControl.mouse_filter = Control.MOUSE_FILTER_STOP`), **NEVER** inside `Control._unhandled_input(event)` for pointer events.
3. **Zero Overlap & Clipping:** Use `MarginContainer`, `VBoxContainer`, `HBoxContainer`, and `GridContainer` with `size_flags_horizontal` / `size_flags_vertical` rather than hardcoded pixel coordinates.

Canonical Godot 4 code-first safe-area shell pattern:

```gdscript
extends Control

var _safe_margin: MarginContainer
var _hud_root: BoxContainer

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE

	_safe_margin = MarginContainer.new()
	_safe_margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_safe_margin.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_safe_margin)

	_hud_root = VBoxContainer.new()
	_hud_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_hud_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_safe_margin.add_child(_hud_root)

	get_viewport().size_changed.connect(_reflow_layout)
	_reflow_layout()

func _reflow_layout() -> void:
	var vp: Vector2 = get_viewport_rect().size
	var safe: Rect2i = DisplayServer.get_display_safe_area()
	var scale_x: float = vp.x / maxf(1.0, float(DisplayServer.window_get_size().x))
	var scale_y: float = vp.y / maxf(1.0, float(DisplayServer.window_get_size().y))
	_safe_margin.add_theme_constant_override("margin_left", int(safe.position.x * scale_x) + 12)
	_safe_margin.add_theme_constant_override("margin_top", int(safe.position.y * scale_y) + 12)
	_safe_margin.add_theme_constant_override("margin_right", 12)
	_safe_margin.add_theme_constant_override("margin_bottom", 12)
```

### 3. Support Dual-Aspect Framing (`16:9` Desktop & `9:16` Portrait Mobile)

Configure viewport scaling in `project.godot` according to target art style:

| Target Style & Aspect | Base Resolution | Stretch Mode / Aspect / Scale | HUD Dock Behavior |
|---|---|---|---|
| **Desktop HD / 3D / Vector** | `1280x720` (`16:9`) | `canvas_items` / `expand` / `fractional` | Left/Right slim HUD rails + centered playfield |
| **Portrait Mobile HD / 3D** | `1080x1920` (`9:16`) | `canvas_items` / `expand` / `fractional` | Top compact status strip + bottom thumb action deck |
| **Even-Pixel Portrait Mobile** | `360x640` (`9:16`) | `viewport` / `expand` / `integer` | Strict integer pixel grid; zero fractional UI jitter |
| **Even-Pixel Desktop** | `640x360` (`16:9`) | `viewport` / `expand` / `integer` | Crisp 2x/3x integer scaling on 720p/1080p monitors |

Implement a responsive `SafeAreaFrame` listening to `get_viewport().size_changed`:
- Read `DisplayServer.get_display_safe_area()` on mobile devices to pad around notches, Dynamic Island, and bottom gesture bars.
- Compute `is_portrait := vp_size.y > vp_size.x` and dynamically switch container layout (e.g., side HUD dock on `16:9` desktop vs top status bar + bottom thumb-reachable action deck on `9:16` portrait).
- Guarantee touch targets are at least `48x48` logical dp (`>= 44px` on `360x640` scaled proportionally) with `>= 8px` inter-button spacing.

### 4. Route All Controls Through One Action Boundary

Never scatter `Input.is_key_pressed(KEY_SPACE)` or `event is InputEventScreenTouch` checks across gameplay views. Create `scripts/view/input_router.gd` as the sole translation layer from raw OS events to simulation commands:

```text
  Keyboard / Mouse / Touch / Gamepad
                 |
                 v
     InputRouter (scripts/view/input_router.gd)
        - Normalizes swipe/tap/click/key/stick into semantic actions
        - Debounces double-taps & respects modal/pause focus lock
        - Maps every action to SimWorld.cmd(action, args)
```

- Define semantic actions (`act_primary`, `act_secondary`, `act_undo`, `act_hint`, `ui_pause`, `ui_confirm`, `ui_cancel`) in `project.godot` `[input]`.
- **Prevent `emulate_touch_from_mouse` Double-Firing:** In Godot 4, set `pointing/emulate_mouse_from_touch=true` and `pointing/emulate_touch_from_mouse=false` in `project.godot` so mouse clicks on desktop and touch taps on Android/iOS/Web flow cleanly through one unified `InputEventMouseButton` + `InputEventMouseMotion` pipeline inside `_gui_input(event)` with zero duplicate event cancellation.
- **Dual Click/Tap-to-Move + Swipe Affordance Rule (Grid / Maze / Puzzle / Tactics Games):** NEVER implement swipe-only controls without click/tap-to-move. Support **both**: (1) **Swipe/Drag** (`>= 22–28px` commits direction immediately mid-drag), AND (2) **Single Click / Single Tap** on a tile or directional quadrant relative to the player character (plus subtle desktop hover direction indicator), alongside keyboard Arrows/WASD.
- Ensure 100% of core gameplay is playable one-handed on portrait mobile (tap/swipe) AND mouse-only or keyboard-only on desktop.
- Disable spellcheck (`spellcheck="false"` / `virtual_keyboard_enabled` tuned) on any non-prose input boxes.

### 5. Build the First-2-Minutes Playable Greybox Checkpoint

Before commissioning a single production sprite, 3D mesh, or BGM track (Chapter 04), ship a complete **Greybox Vertical Slice** rendered purely with `ColorRect`, `_draw()` vector primitives, high-contrast color coding, and crisp diagnostic labels:
1. **Title / Start Screen:** Game title, 1-click `PLAY` button, optional difficulty/mode selector.
2. **Core Gameplay Verb:** Complete interactive loop wired directly to `SimWorld` (e.g., move/shoot/place/craft/solve) with immediate visual feedback (hit tint, floating number, progress bar, undo/hint if applicable).
3. **Pause & Settings Overlay:** `Resume`, `Restart`, audio mute toggles, safe exit.
4. **Win / Loss Resolution Screen:** Clear outcome reason (why the player won or lost), score/star/resource summary, and instant `RETRY` / `NEXT` action with zero dead ends.

### 6. Automate Bounds, Overlap, and End-to-End Tap Verification

Write `tests/smoke_flow.gd` that drives the live UI tree programmatically:
- Boots with `--no-persist` (`persist = false`).
- Verifies every visible `Button` has `size.x >= 44` and `size.y >= 44`, lies completely inside the viewport safe rect, and does not overlap sibling interactive buttons.
- Synthesizes real button presses / action inputs across `Title -> Play -> Win/Loss -> Retry` and asserts state transitions succeed without runtime errors.

## Verification Gate

Run both the static script verifier and the dual-aspect UI smoke check:

```bash
<godot_console> --headless --audio-driver Dummy --path <project_root> --script tests/smoke_flow.gd -- --no-persist
```

Mandatory pass criteria:
1. Full loop `Start -> Core Verb -> Win/Loss -> Retry` executes cleanly in `< 10s` with zero console errors or warnings.
2. Programmatic layout audit passes at both `1280x720` (16:9) and `1080x1920` (or `360x640`, 9:16) with `0` clipped controls, `0` `0x0`-sized interactive widgets, and `0` overlapping touch buttons.
3. Grep across `scripts/view/` confirms zero bare `.set_anchors_preset(` calls (only `.set_anchors_and_offsets_preset(`).
4. `SaveService` reports `0` disk writes during the smoke test (`persist = false`).

## Lessons

| Pitfall / Failure Mode | Root Cause | Concrete Guardrail |
|---|---|---|
| Mobile taps or mouse clicks fail silently on buttons inside a dynamic overlay | Code called `set_anchors_preset(PRESET_FULL_RECT)` leaving `size == Vector2(0, 0)` or wrong offsets. | Always call `set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)` and assert `btn.size.x > 0` in tests. |
| Invisible full-screen HUD layer eats clicks meant for the game board | Wrapper `Control`/`MarginContainer`/`VBoxContainer` defaulted to `MOUSE_FILTER_STOP`, swallowing mouse/touch before `_unhandled_input()`. | Set `mouse_filter = Control.MOUSE_FILTER_IGNORE` on all layout containers, handle playfield pointer input in `_gui_input()`, and verify `pointer_eating_containers == []` in `offscreen_shots.gd`. |
| Mobile/desktop puzzle controls fail on single click because code only triggers on `>= 36px` drag | Swipe-only gesture recognizer ignored stationary clicks/taps and `emulate_touch_from_mouse=true` double-fired events. | Support BOTH single-click/tap-to-move (relative to actor) and drag/swipe inside `_gui_input()`, and keep `emulate_touch_from_mouse=false` + `emulate_mouse_from_touch=true`. |
| Portrait HUD buttons collide with phone notches or Android gesture bar | Layout anchored directly to `0,0` / viewport bottom without safe-area padding. | Wrap root HUD in a `SafeAreaFrame` driven by `DisplayServer.get_display_safe_area()`. |
| Desktop keyboard shortcut fires while typing in a modal or during pause | Views polled `Input.is_key_pressed()` directly without checking UI state. | Route all gameplay inputs exclusively through `InputRouter` gated on active game state. |
| Team wastes days generating art before discovering the core loop isn't fun | Skipped Greybox milestone and jumped straight into Chapter 04 asset generation. | Enforce the First-2-Minutes Playable Greybox gate before unlocking Chapter 03/04. |
| Pixel art looks blurry or shimmering with uneven texel widths | Used `canvas_items` fractional scaling instead of integer viewport scaling. | Use `viewport` stretch + `scale_mode = "integer"` on `360x640` / `640x360` bases for pixel-art games. |
