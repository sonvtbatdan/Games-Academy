# Games Academy — Fast Dispatch Reference (`FAST_DISPATCH.md`)

> **1-Page Routing Matrix** synced 1:1 with `profiles.json`. Pick **1 profile**, load only **3–5 skills per active phase** (`1–2` skills per parallel worker), and auto-skip irrelevant chapters.

---

## 1. The 5 Game Profiles (3–5 Active Skills / Phase)

### Profile 1: `2d_mobile_puzzle` — 2D Mobile Puzzle / Casual (Godot 4.8)
- **Allow Abstract Assets:** `true` *(clean geometric/vector pieces permitted alongside stylized 9-slice UI)*
- **Auto-Skip (11):** `gsk-desktop-companion-win32`, `gsk-combat-economy-item-balancer`, `gsk-live-crucible-studio`, `gsk-even-pixel-and-palette`, `gsk-sprite-stacking-3d`, `gsk-ai-3d-mesh-gen`, `gsk-blender-retopo-normal-bake`, `gsk-3d-rig-and-motion`, `gsk-frustum-culling-pruner`, `gsk-3d-reuse-lod-and-gltf-pack`, `gsk-server-authoritative-pentest`

| Phase | Active Skills (`<= 5`) |
|---|---|
| `phase_1_design` | `gsk-router`, `gsk-idea-teardown`, `gsk-world-lexicon-art-bible`, `gsk-systems-ledger-blueprint` |
| `phase_2_core` | `gsk-wave-orchestrator`, `gsk-engine-scaffold`, `gsk-headless-sim-core`, `gsk-atomic-save`, `gsk-responsive-ui-shell` |
| `phase_3_gameplay` | `gsk-solver-level-gen`, `gsk-bot-balance-arena`, `gsk-headless-sim-core` |
| `phase_4_assets` | `gsk-vram-scheduler`, `gsk-batch-image-sheets`, `gsk-cutout-defringe-watermark`, `gsk-spritesheet-ui-and-vfx`, `gsk-game-audio-sfx-bgm-voice` |
| `phase_5_qa_polish` | `gsk-safe-asset-binding`, `gsk-offscreen-visual-tap-qa`, `gsk-blind-playtest-and-soak`, `gsk-seven-layer-game-feel`, `gsk-qa-autofix-gate` |
| `phase_6_opt_ship` | `gsk-orphan-vram-and-audio-diet`, `gsk-runtime-60fps-and-binary-strip`, `gsk-pck-encrypt-and-gdmaim`, `gsk-i18n-a11y-ai-compliance`, `gsk-monetize-export-liveops` |

---

### Profile 2: `2d_pixel_action` — 2D Pixel-Art Action / Roguelite (Godot 4.8)
- **Allow Abstract Assets:** `false` *(strict even-pixel grid, locked palette, multi-frame sprite sheets mandatory)*
- **Auto-Skip (9):** `gsk-desktop-companion-win32`, `gsk-solver-level-gen`, `gsk-sprite-stacking-3d`, `gsk-ai-3d-mesh-gen`, `gsk-blender-retopo-normal-bake`, `gsk-3d-rig-and-motion`, `gsk-frustum-culling-pruner`, `gsk-3d-reuse-lod-and-gltf-pack`, `gsk-server-authoritative-pentest`

| Phase | Active Skills (`<= 5`) |
|---|---|
| `phase_1_design` | `gsk-router`, `gsk-idea-teardown`, `gsk-world-lexicon-art-bible`, `gsk-systems-ledger-blueprint` |
| `phase_2_core` | `gsk-wave-orchestrator`, `gsk-engine-scaffold`, `gsk-headless-sim-core`, `gsk-atomic-save`, `gsk-responsive-ui-shell` |
| `phase_3_gameplay` | `gsk-bot-balance-arena`, `gsk-combat-economy-item-balancer`, `gsk-live-crucible-studio` |
| `phase_4_assets` | `gsk-vram-scheduler`, `gsk-batch-image-sheets`, `gsk-even-pixel-and-palette`, `gsk-spritesheet-ui-and-vfx`, `gsk-game-audio-sfx-bgm-voice` |
| `phase_5_qa_polish` | `gsk-safe-asset-binding`, `gsk-offscreen-visual-tap-qa`, `gsk-blind-playtest-and-soak`, `gsk-seven-layer-game-feel`, `gsk-qa-autofix-gate` |
| `phase_6_opt_ship` | `gsk-orphan-vram-and-audio-diet`, `gsk-runtime-60fps-and-binary-strip`, `gsk-client-anticheat-save-hmac`, `gsk-i18n-a11y-ai-compliance`, `gsk-monetize-export-liveops` |

---

### Profile 3: `25d_sprite_stack` — 2.5D Sprite-Stacking / Isometric Diorama (Godot 4.8)
- **Allow Abstract Assets:** `false` *(Nyquist 4x4 aligned views & layered sprite stacks required)*
- **Auto-Skip (8):** `gsk-desktop-companion-win32`, `gsk-solver-level-gen`, `gsk-ai-3d-mesh-gen`, `gsk-blender-retopo-normal-bake`, `gsk-3d-rig-and-motion`, `gsk-3d-reuse-lod-and-gltf-pack`, `gsk-server-authoritative-pentest`, `gsk-community-seeding-and-mod`

| Phase | Active Skills (`<= 5`) |
|---|---|
| `phase_1_design` | `gsk-router`, `gsk-idea-teardown`, `gsk-world-lexicon-art-bible`, `gsk-systems-ledger-blueprint` |
| `phase_2_core` | `gsk-wave-orchestrator`, `gsk-engine-scaffold`, `gsk-headless-sim-core`, `gsk-atomic-save`, `gsk-responsive-ui-shell` |
| `phase_3_gameplay` | `gsk-bot-balance-arena`, `gsk-combat-economy-item-balancer`, `gsk-live-crucible-studio` |
| `phase_4_assets` | `gsk-vram-scheduler`, `gsk-batch-image-sheets`, `gsk-cutout-defringe-watermark`, `gsk-sprite-stacking-3d`, `gsk-game-audio-sfx-bgm-voice` |
| `phase_5_qa_polish` | `gsk-safe-asset-binding`, `gsk-offscreen-visual-tap-qa`, `gsk-blind-playtest-and-soak`, `gsk-seven-layer-game-feel`, `gsk-qa-autofix-gate` |
| `phase_6_opt_ship` | `gsk-frustum-culling-pruner`, `gsk-orphan-vram-and-audio-diet`, `gsk-runtime-60fps-and-binary-strip`, `gsk-pck-encrypt-and-gdmaim`, `gsk-monetize-export-liveops` |

---

### Profile 4: `3d_lowpoly_multi` — 3D Low-Poly Action / Multiplayer Arena (Godot 4.8)
- **Allow Abstract Assets:** `false` *(retopo `.glb`, rigged `Skeleton3D`, LOD1/LOD2 & MultiMesh mandatory)*
- **Auto-Skip (4):** `gsk-desktop-companion-win32`, `gsk-solver-level-gen`, `gsk-even-pixel-and-palette`, `gsk-sprite-stacking-3d` *(2D UI/concept skills remain available on demand for `ui_2d` and Vector→ImageSet 3D concepts)*

| Phase | Active Skills (`<= 5`) |
|---|---|
| `phase_1_design` | `gsk-router`, `gsk-idea-teardown`, `gsk-world-lexicon-art-bible`, `gsk-systems-ledger-blueprint` |
| `phase_2_core` | `gsk-wave-orchestrator`, `gsk-engine-scaffold`, `gsk-headless-sim-core`, `gsk-atomic-save`, `gsk-responsive-ui-shell` |
| `phase_3_gameplay` | `gsk-bot-balance-arena`, `gsk-combat-economy-item-balancer`, `gsk-live-crucible-studio` |
| `phase_4_assets` | `gsk-vram-scheduler`, `gsk-ai-3d-mesh-gen`, `gsk-blender-retopo-normal-bake`, `gsk-3d-rig-and-motion`, `gsk-game-audio-sfx-bgm-voice` |
| `phase_5_qa_polish` | `gsk-safe-asset-binding`, `gsk-offscreen-visual-tap-qa`, `gsk-blind-playtest-and-soak`, `gsk-seven-layer-game-feel`, `gsk-qa-autofix-gate` |
| `phase_6_opt_ship` | `gsk-frustum-culling-pruner`, `gsk-3d-reuse-lod-and-gltf-pack`, `gsk-runtime-60fps-and-binary-strip`, `gsk-server-authoritative-pentest`, `gsk-monetize-export-liveops` |

---

### Profile 5: `web_html5_casual` — Web HTML5 / Canvas2D / Three.js Instant Casual
- **Allow Abstract Assets:** `true` *(procedural Canvas2D/SVG/Three.js meshes & WebAudio synth permitted)*
- **Auto-Skip (13):** `gsk-desktop-companion-win32`, `gsk-live-crucible-studio`, `gsk-even-pixel-and-palette`, `gsk-sprite-stacking-3d`, `gsk-ai-3d-mesh-gen`, `gsk-blender-retopo-normal-bake`, `gsk-3d-rig-and-motion`, `gsk-frustum-culling-pruner`, `gsk-pck-encrypt-and-gdmaim`, `gsk-server-authoritative-pentest`, `gsk-ad-trailer-director-qc`, `gsk-ad-vault-multiplatform-pub`, `gsk-community-seeding-and-mod`

| Phase | Active Skills (`<= 5`) |
|---|---|
| `phase_1_design` | `gsk-router`, `gsk-idea-teardown`, `gsk-systems-ledger-blueprint` |
| `phase_2_core` | `gsk-wave-orchestrator`, `gsk-engine-scaffold`, `gsk-headless-sim-core`, `gsk-atomic-save`, `gsk-responsive-ui-shell` |
| `phase_3_gameplay` | `gsk-solver-level-gen`, `gsk-bot-balance-arena`, `gsk-combat-economy-item-balancer` |
| `phase_4_assets` | `gsk-batch-image-sheets`, `gsk-cutout-defringe-watermark`, `gsk-spritesheet-ui-and-vfx`, `gsk-game-audio-sfx-bgm-voice` |
| `phase_5_qa_polish` | `gsk-safe-asset-binding`, `gsk-offscreen-visual-tap-qa`, `gsk-seven-layer-game-feel`, `gsk-qa-autofix-gate` |
| `phase_6_opt_ship` | `gsk-orphan-vram-and-audio-diet`, `gsk-runtime-60fps-and-binary-strip`, `gsk-i18n-a11y-ai-compliance`, `gsk-monetize-export-liveops` |

---

## 2. Fast-Track Vertical Slice Mode (Skip Heavy Docs Early)

When the user asks for a **playable prototype / vertical slice / game jam** (or passes `--fast-track` to `scripts/gsk_init.py`):

1. **Wave 0/1 Compression:** Replace the 4 heavy documents (`GDD.md`, `SYSTEMS.md`, `ART_BIBLE.md`, `BALANCE_LEDGER.md`) with just **2 lightweight files**:
   - `docs/BRIEF_FAST_TRACK.md` (1 page from `templates/BRIEF_FAST_TRACK.template.md`)
   - `docs/CONTRACT.md` (from `templates/CONTRACT.template.md`, including the frozen **Mock Snapshot JSON**)
2. **Parallel Wave 2 + Wave 3 Unlock:** Because `docs/CONTRACT.md` locks `Game.cmd()`, `Events`, and the **Mock Snapshot JSON**, `Agent-Sim` (Wave 2) and `Agent-UI` / `Agent-VFX-Audio` (Wave 3) start **in parallel immediately** after Wave 1 passes `wave_gate.py`.
3. **Fast-Track Exit Gate:** Playable 2-minute loop passes `qa_pipeline.py --level L2` (`0` script warnings, deterministic sim, clean offscreen tap/visual check).
4. **Graduation Rule:** Before entering Chapter 04 paid/batch art production or Chapter 06 commercial launch, expand `docs/BRIEF_FAST_TRACK.md` into the full 4 documents (`GDD.md`, `SYSTEMS.md`, `ART_BIBLE.md`, `BALANCE_LEDGER.md`).
