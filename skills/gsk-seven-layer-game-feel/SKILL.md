---
name: gsk-seven-layer-game-feel
chapter: "05_integration_qa_polish"
description: >-
  Elevates core gameplay actions to AAA tactile polish using a structured
  7-Layer Game Feel and VFX stack (Anticipation, Eased Travel, Stacked Impact
  with hit-stop and squared-trauma FastNoiseLite camera shake, Target Reaction,
  Aftermath, Pitch-Varied Audio Sync, and Ghost-Bar UI Feedback) paired with
  lightweight gl_compatibility canvas_item shader recipes. Activate when
  gameplay mechanics work cleanly and need punchy visual, audio, and kinetic
  juice. Do not use before greybox mechanics work (Chapter 02) or for heavy
  post-process HDR blooms that break mobile 60 FPS (Chapter 06).
---

# Seven-Layer AAA Game Feel & `gl_compatibility` VFX Polish

## Chapter & Gate Contract

- **Chapter:** `05_integration_qa_polish`
- **Required Inputs:**
  - Verified gameplay loop with assets bound (`gsk-safe-asset-binding`) and clean UI/UX (`gsk-offscreen-visual-tap-qa`, `gsk-blind-playtest-and-soak`).
  - Core action list (attacks, jumps, card plays, tile matches, collects, level clear, defeat) and SFX assets (`audio_manifest.json`).
- **Required Outputs (Exit Gate):**
  - Every primary player verb implements all 7 tactile layers (or explicit documented omissions for subtle UI actions).
  - Reusable `gl_compatibility` `canvas_item` shaders (`hit_flash.gdshader`, `dissolve.gdshader`, `scrolling_aura.gdshader`, `feathered_glow.gdshader`) compiled cleanly with zero GLES3/WebGL errors.
  - Before/after impact-frame screenshots in `qa/shots/feel_*` and a user-facing `reduced_motion` accessibility toggle that scales camera shake and full-screen flashes safely.

## 3-Tier Execution Adapter

Resolve the active engine and tooling environment first:

```bash
python adapters/detect_env.py --json
```

- **Tier A (Local Studio Work Suite):** Combines `godot_console` offscreen impact-frame capture (`scripts/godot_headless_harness/offscreen_shots.gd`), local SFX/foley generators for pitch-layered impact thumps, and live `F7` `VfxTestScreen` tuning inside the project.
- **Tier B (Standard CLI / Open Toolchain):** Uses standard `godot` / `godot4` on `PATH` with built-in `GPUParticles2D`/`CPUParticles2D`, `FastNoiseLite`, `Tween`, and open-source GLSL `canvas_item` shaders.
- **Tier C (Zero-Dependency / Web HTML5 Fallback):** Implements the identical 7-layer timing model via Canvas2D/WebGL2 shaders, Web Audio API detuned oscillators/playbackRate jitter (`0.92–1.08`), and CSS/JS spring eases without engine plugins.

## Step-by-Step Procedure

### 1. Implement the 7-Layer Game Feel Stack on Every Core Verb

Audit each primary action against all 7 layers in exact temporal order:

| Layer | Timing Window | Concrete Implementation |
|---|---|---|
| **1. Anticipation** | `0.10–0.25s` before release | Wind-up pullback (`Tween.TRANS_BACK`, `EASE_IN`), charge glow tint, brief squash `(1.12, 0.88)` before launch, telegraphing intent clearly. |
| **2. Eased Travel + Trail** | Flight / dash duration | Non-linear easing (`TRANS_EXPO` or `TRANS_QUAD`), slight stretch along velocity vector, ribbon/line trail (`Line2D` or ghost afterimages fading over `0.15s`). |
| **3. Impact Stack** | Exact collision frame `t = 0` | Stack all 6 micro-signals on the **same frame**: (a) `1–2` frame white-hot impact flash, (b) `40–120ms` hit-stop (`Engine.time_scale = 0.05` or local freeze timer for crisp heavy hits), (c) squared-trauma `FastNoiseLite` camera shake, (d) expanding shockwave ring, (e) directional spark burst along hit normal, (f) additive fake-light glow sprite (`smoothstep` radial falloff, zero heavy `WorldEnvironment` HDR). |
| **4. Target Reaction** | `0.00–0.25s` post-impact | `hit_flash` white shader pulse (`0.08–0.12s`), directional knockback impulse, elastic squash-and-stretch recovery `(0.82, 1.22) -> (1.0, 1.0)`. |
| **5. Aftermath** | `0.25–1.50s` decay | Lingering smoke wisps, ground scorch/crater decal (pooled & capped), floating embers, settled debris so the world remembers the hit. |
| **6. Audio Sync** | Exact collision frame `t = 0` | Fire impact SFX on the exact hit frame with random pitch variation `±5–10%` (`randf_range(0.92, 1.08)`) to eliminate machine-gun fatigue, layered with a low-end `60–110 Hz` sub-thump for heavy hits. |
| **7. UI Feedback** | `0.00–0.65s` post-impact | Floating damage/score pop numbers (scale-punch `1.35 -> 1.0`, arc upward, critical hits tinted + larger), plus **Ghost HP Bar** (instant drop on primary bar, `0.35s` delayed white/amber catch-up drain on secondary bar). |

### 2. Wire Squared-Trauma `FastNoiseLite` Camera Shake
1. Never use pure `randf()` jitter (creates harsh high-frequency vibration). Use continuous 1D/2D `FastNoiseLite` sampled over elapsed time with **squared trauma** so small hits feel subtle and mega hits feel seismic:

```gdscript
# Squared-trauma camera shake: offset = max_offset * (trauma ^ 2) * noise(t)
var trauma: float = 0.0
var shake_time: float = 0.0
var max_offset := Vector2(18.0, 14.0)
var max_roll_rad := 0.04
var noise := FastNoiseLite.new()

func add_trauma(amount: float) -> void:
	if Settings.reduced_motion:
		amount *= 0.2
	trauma = clampf(trauma + amount, 0.0, 1.0)

func _update_shake(delta: float, cam: Camera2D) -> void:
	if trauma <= 0.001:
		cam.offset = Vector2.ZERO
		cam.rotation = 0.0
		return
	shake_time += delta * 28.0
	trauma = maxf(0.0, trauma - delta * 2.2)
	var shake := trauma * trauma
	cam.offset.x = max_offset.x * shake * noise.get_noise_2d(1.0, shake_time)
	cam.offset.y = max_offset.y * shake * noise.get_noise_2d(17.0, shake_time)
	cam.rotation = max_roll_rad * shake * noise.get_noise_2d(37.0, shake_time)
```

### 3. Author `gl_compatibility` `canvas_item` Shader Recipes
Avoid expensive full-screen HDR glow passes on mobile/web. Use shared static `ShaderMaterial` instances (set per-instance overrides via `instance uniform` or pooled materials) across these 4 battle-tested GLES3/WebGL-safe shaders:

1. **Hit-Flash (`hit_flash.gdshader`)** — instant white/gold silhouette flash without swapping textures:
```glsl
shader_type canvas_item;
uniform float flash_amount : hint_range(0.0, 1.0) = 0.0;
uniform vec4 flash_color : source_color = vec4(1.0, 0.98, 0.92, 1.0);
void fragment() {
    vec4 tex = texture(TEXTURE, UV) * COLOR;
    COLOR = vec4(mix(tex.rgb, flash_color.rgb, flash_amount), tex.a);
}
```

2. **Edge-Burn Dissolve (`dissolve.gdshader`)** — clean enemy defeat / card burn transition using a small tileable noise texture:
```glsl
shader_type canvas_item;
uniform sampler2D noise_tex : repeat_enable;
uniform float progress : hint_range(0.0, 1.0) = 0.0;
uniform float edge_width : hint_range(0.01, 0.25) = 0.08;
uniform vec4 burn_color : source_color = vec4(1.0, 0.45, 0.1, 1.0);
void fragment() {
    vec4 tex = texture(TEXTURE, UV) * COLOR;
    float n = texture(noise_tex, UV).r;
    float alpha_mask = smoothstep(progress - 0.01, progress + 0.01, n);
    float edge = smoothstep(progress, progress + edge_width, n);
    vec3 col = mix(burn_color.rgb * 1.4, tex.rgb, edge);
    COLOR = vec4(col, tex.a * alpha_mask);
}
```

3. **Scrolling Aura (`scrolling_aura.gdshader`)** — UV-scrolled additive energy flow for buffs, portals, or charged weapons (`UV + vec2(TIME * speed_x, TIME * speed_y)` masked by radial `smoothstep`).
4. **Feathered Fake-Light Glow (`feathered_glow.gdshader`)** — `blend_add` radial bloom quad using `float r = length(UV - vec2(0.5)) * 2.0; float g = pow(1.0 - smoothstep(0.0, 1.0, r), 2.2);` — replaces costly `WorldEnvironment` HDR bloom at `< 0.1ms` GPU cost.

### 4. Tune on Dark & Bright Backdrops with Accessibility Guards
1. Test every impact stack inside the `F7` `VfxTestScreen` against both dark (`#12151e`) and bright (`#d8e2ec`) backgrounds to confirm silhouette readability and smooth feathered edges (zero rectangular quad seams).
2. Wire a global `reduced_motion` setting that clamps camera shake to `<= 20%`, converts full-screen white flashes into subtle vignette pulses, and keeps hit-stop durations crisp (`<= 40ms`).

## Verification Gate

```bash
# 1. Compile-check all .gdshader and gameplay VFX scripts headlessly (0 shader/script errors)
godot --headless --path . --quit-after 3

# 2. Capture impact-frame screenshots safely off-screen (secondary monitor or -16000,-16000, always_on_top=false) and inspect before/after clarity
godot --path . --position -16000,-16000 --no-focus --audio-driver Dummy \
  --script scripts/godot_headless_harness/offscreen_shots.gd -- \
  --scene=res://scenes/vfx_test.tscn --out=qa/shots/feel \
  --viewports=desktop_16x9:1280x720 --taps=TriggerHeavyHitButton --settle-frames=3
```

**PASS Criteria:**
- Every core gameplay verb checks off all 7 layers (Anticipation, Travel, Impact Stack, Target Reaction, Aftermath, Pitch-Varied Audio, UI Ghost/Pop Feedback).
- All `canvas_item` shaders compile with `0` errors under `gl_compatibility`.
- Impact-frame screenshots show clean feathered additive glows (no hard quad borders) and legible pop numbers.
- Audio triggers apply `±5–10%` pitch jitter and never clip (`<= -1 dBTP`).
- `reduced_motion = true` cleanly dampens shake and flash intensity without breaking hit-stop or gameplay timing.

## Safety Guardrails

- **Never freeze physics/audio permanently on hit-stop:** Always restore `Engine.time_scale = 1.0` inside an `ignore_time_scale = true` timer or `_exit_tree()` cleanup hook so scene transitions during hit-stop cannot lock the game in slow motion.
- **Cap simultaneous VFX instances:** Pool sparks, shockwaves, and damage numbers so multi-target AoE explosions never spike draw calls or blow the `16.6ms` 60 FPS frame budget.

## Lessons

| Date | Failure Mode Observed | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2025-10 | Transitioning scenes mid hit-stop left `Engine.time_scale = 0.05` stuck on the Victory screen. | Drive hit-stop with real-time timers (`ignore_time_scale = true`) and reset `time_scale = 1.0` in `_exit_tree()`. | Unit test triggers scene change during active hit-stop and asserts `Engine.time_scale == 1.0`. |
| 2025-11 | Enabling `WorldEnvironment` HDR Glow on `gl_compatibility` cut low-end mobile FPS from 60 to 28. | Replace full-screen HDR bloom with additive `feathered_glow.gdshader` quads (`smoothstep` radial falloff). | Chapter 06 `perf_probe.gd` verifies `< 16.6ms` frame time during peak VFX burst. |
| 2025-12 | Identical impact SFX played 5 times per second sounded robotic and harsh. | Randomize `pitch_scale` within `0.92–1.08` (`±5–10%`) and limit concurrent voices per sound ID. | Audio helper enforces pitch variance + voice polyphony cap. |
| 2026-01 | Raw `randf()` camera shake looked jittery and caused motion discomfort. | Use `FastNoiseLite` squared-trauma shake (`max * trauma^2 * noise(t)`) with a `reduced_motion` multiplier. | Visual & accessibility checklist verifies smooth noise shake + toggle response. |
