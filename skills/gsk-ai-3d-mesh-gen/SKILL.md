---
name: gsk-ai-3d-mesh-gen
chapter: "04_assets_and_audio"
description: >-
  Generates game-ready 3D base meshes (.glb) from concept art, vector game frames
  styled via image generation (e.g., Tier A AnyImageSet / Tier B cloud image APIs),
  or text prompts across local GPU engines (Hunyuan3D-2.1 and MIT-licensed TRELLIS),
  cloud 3D APIs (Meshy, Tripo), and procedural/CC0 fallbacks. Enforces user engine
  preference, regional license compliance tagging, and automated watertight,
  manifold, and Hausdorff geometry quality gates. Use when turning 2D concepts or
  in-game vector silhouettes into raw 3D meshes; do not use for retopology, baking,
  or skeletal rigging (delegate those to gsk-blender-retopo-normal-bake and
  gsk-3d-rig-and-motion).
---

# AI 3D Mesh Generation & Quality Gates (`gsk-ai-3d-mesh-gen`)

## Chapter & Gate Contract

- **Chapter:** `04_assets_and_audio` (3D Asset Acquisition)
- **Required Inputs:**
  - **Source A (Direct Concept Art):** Approved orthographic or 3/4 concept art PNG (clean isolated subject, transparent or uniform neutral background, uncropped silhouette), OR
  - **Source B (Vector Frame → Style-Locked Image Pipeline):** An exported in-game vector/silhouette frame (`SVG` or rasterized orthographic/3/4 outline PNG from the target game) paired with the game's graphic style (`art/originals/style_anchor.png` + `docs/ART_BIBLE.md` / `docs/BRIEF_FAST_TRACK.md` style rules), synthesized into a style-locked 2D concept image via the `image_gen` worker (Tier A `AnyImageSet` / Tier B cloud image API) before 3D mesh generation, OR
  - **Source C (Structured Spec):** A prop specification from the project Art Bible.
  - Optional user-requested 3D engine override (e.g., `Meshy` or `Hunyuan3D-2.1` or `TRELLIS`).
  - Target release regions list (e.g., `["GLOBAL"]` or explicit ISO country/region codes) and per-asset triangle budget tier (`hero_6k`, `prop_4k`, `scene_modular`).
- **Required Outputs:**
  - When using **Source B (Vector Frame)**: preserved vector frame `<asset_dir>/vector_frames/<asset_id>_frame.png` + immutable style-locked concept render `<asset_dir>/concepts/<asset_id>_concept.png` (copied from `image_gen` output without modifying its default output directory).
  - Raw generated mesh saved unmodified at `<asset_dir>/raw/<asset_id>_raw.glb`.
  - License & provenance sidecar `<asset_dir>/raw/<asset_id>.license.json` recording `engine`, `license`, `blocked_regions`, `source_concept`, `source_vector_frame` (if applicable), and `seed`.
  - Automated geometry inspection report `<asset_dir>/raw/<asset_id>_qa.json` confirming watertightness, loose-shell count, non-manifold edge count, and Hausdorff error bounds at `20k` and `5k` decimation checks.
- **Downstream Handoff:** Passes verified raw `.glb` + license manifest to `gsk-blender-retopo-normal-bake`.

## 3-Tier Execution Adapter

Resolve the active tiers for both 2D concept synthesis (when starting from in-game vector frames) and 3D mesh generation:

```bash
python adapters/detect_env.py --capability image_gen --json
python adapters/detect_env.py --capability mesh_3d --json
```

| Tier | Provider / Engine | VRAM & Cost | License & Regional Rules | When to Select |
|---|---|---|---|---|
| **Tier A (Global Safe)** | Local `TRELLIS` (`trellis_cli` / Python) | ~8–12 GB VRAM, \$0 | **MIT License — globally safe** (`blocked_regions: []`) | Default for worldwide commercial releases (EU, UK, KR included). |
| **Tier A (High Fidelity, Restricted)** | Local `Hunyuan3D-2.1` (`hunyuan3d_dir`) | ~9 GB shape / ~14 GB PBR VRAM, \$0 | **RESTRICTED: prohibited in EU, UK, KR** — MUST tag `blocked_regions: ["EU", "UK", "KR"]` | High-detail watertight solids (8/8 watertight, 0 non-manifold) ONLY when target distribution excludes EU/UK/KR or when replacing before regional release. |
| **Tier B (Cloud API / Browser)** | `Meshy` / `Tripo` (`MESHY_API_KEY` or `TRIPO_API_KEY`) + browser `.glb` extractor | Cloud credits, 0 local VRAM | Commercial per provider ToS (`blocked_regions: []`) | No local CUDA GPU available, or rapid stylized organic concepting. |
| **Tier C (Offline Zero-GPU)** | Blender procedural kitbash + CC0 libraries (Quaternius, KayKit) | 0 GPU, \$0 | **CC0 / Public Domain** (`blocked_regions: []`) | Strict offline machines, greybox prototypes, or modular architecture kits. |

> **GPU Scheduling Rule:** Every Tier A local inference run MUST be wrapped in `vram_guard.py` so local LLM servers release VRAM and concurrent GPU jobs serialize cleanly:
> ```bash
> python adapters/vram_guard.py --unload-ollama --run <generator_command>
> ```

## Step-by-Step Procedure

1. **Ask Production Tier (Draft vs Production) & Validate Regions:**
   - Query `python adapters/detect_env.py --capability mesh_3d --json` (and `--capability image_gen --json` when synthesizing concept art from vector frames).
   - **Mandatory User Choice (unless already stated):** Ask the user whether they want:
     - **Draft / Cost-Saving Mode (`Hunyuan3D-2.1`, local GPU, \$0):** Fast local iteration and greybox/draft validation. Warn explicitly about regional restrictions and ALWAYS tag `blocked_regions: ["EU", "UK", "KR"]` in `.license.json` (must replace with MIT `TRELLIS` or `Meshy` before shipping to `EU`/`UK`/`KR`/`GLOBAL`).
     - **Production / Game Asset Mode (`Meshy`, cloud MCP/API, paid credits):** Production-grade game-ready topology using **Game Asset** mode (`ai_model`: `meshy-t2.5` or `meshy-t2` with `target_polycount` matching the asset budget).
     - *(Alternative Global-Safe Local Option: `TRELLIS` MIT, \$0, `blocked_regions: []` — use when local zero-cost global compliance is requested.)*
   - Never silently generate with a region-restricted model without writing `blocked_regions: ["EU", "UK", "KR"]` to the license sidecar.

2. **Prepare the Concept Image (Direct Concept OR Vector Frame → `ImageSet` Style Synthesis):**
   - **Path 2A — Vector Frame → Style-Locked Concept (preferred when matching exact in-game vector proportions):**
     1. **Export Vector Frame from Game:** Export the target asset's clean vector silhouette / structural layout frame from the game (`.svg` rasterized to `1024x1024` or `1536x1536` PNG with subject filling ~75–85% of the frame) and save to `<asset_dir>/vector_frames/<asset_id>_frame.png`.
     2. **Combine Frame + Game Graphic Style:** Pair `<asset_id>_frame.png` with the game's locked graphic style (`art/originals/style_anchor.png` + material, palette, and lighting descriptors from `docs/ART_BIBLE.md` / `docs/BRIEF_FAST_TRACK.md`). Write a copyright-safe prompt starting with `"Generate an image."` (< 2500 chars) instructing the image generator to strictly preserve the vector frame's exact silhouette/proportions while rendering it in the game's 3D-ready graphic style (orthographic/3/4 view, neutral even lighting, zero cast floor shadows, isolated on transparent/uniform neutral background).
     3. **Run `image_gen` (`AnyImageSet` Tier A / Cloud API Tier B):**
        - *Tier A (`AnyImageSet` headless batch):* Run `"<config.python>" "<config.entry>" --batch work/batch_specs/<asset_id>_3d_concept.json --background` with explicit `"accounts"` and `"ref_images": ["<vector_frame>", "<style_anchor>"]`. Never override or delete from `config.default_output_dir`; copy the rendered full-size PNG to `<asset_dir>/concepts/<asset_id>_concept.png` (and run watermark/background cleanup via `gsk-cutout-defringe-watermark` if needed before 3D feed).
        - *Tier B (Cloud Image API):* Submit the vector frame + style anchor + prompt to the configured cloud image API and save full-size PNG to `<asset_dir>/concepts/<asset_id>_concept.png`.
     4. **Feed to Step 3:** Pass `<asset_dir>/concepts/<asset_id>_concept.png` directly into the chosen 3D mesh generator (`Meshy`, `Hunyuan3D-2.1`, or `TRELLIS`).
   - **Path 2B — Existing Concept Art:**
     - Ensure the subject fills ~75–85% of a square `1024x1024` or `1536x1536` frame with neutral lighting (no harsh cast shadows or floor reflections that confuse depth estimation).
     - For symmetric characters or armor, prefer front-facing A-pose or slight 3/4 view; avoid overlapping limbs that cause fused geometry during marching-cubes extraction.

3. **Run 3D Generation (Guarded by `vram_guard.py`):**
   - **Tier A (`TRELLIS` — MIT):** Run shape + appearance extraction under `vram_guard.py --unload-ollama --run ...` using the `trellis_cli` path returned by `detect_env.py`, exporting `.glb` with embedded albedo/roughness/metallic textures.
   - **Tier A (`Hunyuan3D-2.1` — Non-EU/UK/KR only):** Execute two-stage generation: Stage 1 shape diffusion (~9 GB VRAM, watertight marching-cubes) followed by Stage 2 multiview PBR paint (~14 GB VRAM). Free VRAM between stages if running on 12–16 GB GPUs.
   - **Tier B (`Meshy` — Production Game Asset Mode via MCP or API):**
     - **Plan & Confirm Credits First:** Call `get_balance` to fetch live balance and price list. State the exact paid tool (`image_to_3d`, `text_to_3d_preview`/`refine`, or `texture_model`), `ai_model` (`meshy-t2.5` or `meshy-t2` with `target_polycount` for Game Asset smart topology), and credit cost (quote only numbers listed by `get_balance`; never guess unlisted prices), and **wait for explicit user confirmation** before any paid call.
     - **Local Image Upload (MCP):** Never upload images to third-party hosts. Call `create_upload` (`purpose: "image"`, format, exact byte size), PUT the file once to `upload_url` with exact `upload_headers`, then pass `upload_id` as `image_upload_id` into `image_to_3d` (with a fresh random UUIDv4 `request_id` per new generation; reuse `request_id` only on retry; check `list_tasks` before recreating after a timeout).
     - **Wait & Download:** Poll `get_task` until `SUCCEEDED`, call `download_model` in `.glb` format, save unmodified to `<asset_dir>/raw/<asset_id>_raw.glb`, and record the Meshy `task_id` in `.license.json`.
   - **Tier B (`Tripo` / Browser Fallback):** Submit image-to-3D job via REST API using `TRIPO_API_KEY`, poll until `SUCCEEDED`, and download `.glb` (or archive the task URL in `.license.json` if captured from a web studio UI).
   - **Tier C (Procedural / CC0):** Build clean primitive silhouettes in Blender headless (`bpy`) or pull verified CC0 base meshes from Quaternius / KayKit packs, keeping source attribution in `.license.json`.

4. **Write Mandatory License & Provenance Sidecar:**
   - Create `<asset_dir>/raw/<asset_id>.license.json`:
     ```json
     {
       "asset_id": "stone_obelisk_01",
       "engine": "TRELLIS",
       "license": "MIT",
       "blocked_regions": [],
       "source_vector_frame": "vector_frames/stone_obelisk_01_frame.png",
       "source_concept": "concepts/stone_obelisk_01_concept.png",
       "commercial_ok": true
     }
     ```
   - For `Hunyuan3D-2.1`, `"license"` MUST state `"Tencent-Hunyuan-Community-Restricted"` and `"blocked_regions"` MUST equal `["EU", "UK", "KR"]`.

5. **Run Automated Geometry & Hausdorff Quality Gate:**
   - Inspect the raw `.glb` using Blender headless (`bpy`) or `trimesh`/`pymeshlab` to measure:
     - **Watertightness:** open boundary edge count (`0` required for closed solid meshes; `Hunyuan3D-2.1` baseline is 8/8 watertight).
     - **Non-manifold edges:** MUST be `0` before baking or rigging.
     - **Loose shells:** count connected mesh components; auto-flag floating dust/fragments (`< 1%` total volume) for deletion in retopology.
     - **Decimation Fidelity (Hausdorff Error):** compute normalized Hausdorff distance (divided by bounding-box diagonal) on test decimations at `20,000` tris (bake cage / hero reference) and `5,000` tris (game LOD).

### Reference Quality-Gate Inspection Snippet (`pymeshlab`)

Use this minimal headless verification script to populate `<asset_id>_qa.json` before promoting a raw `.glb` to retopology:

```python
import json, sys
import pymeshlab as ml

mesh_path = sys.argv[1]
ms = ml.MeshSet()
ms.load_new_mesh(mesh_path)
topo = ms.get_topological_measures()
geom = ms.get_geometric_measures()
diag = float(geom["bbox"].diagonal())

# Evaluate Hausdorff error at 20k and 5k target budgets without altering raw file
hausdorff = {}
for target in (20000, 5000):
    ms.set_current_mesh(0)
    ms.generate_copy_of_current_mesh()
    ms.meshing_decimation_quadric_edge_collapse(
        targetfacenum=target, preservenormal=True, preservetopology=True
    )
    h = ms.get_hausdorff_distance(sampledmesh=ms.current_mesh_id(), targetmesh=0)
    hausdorff[str(target)] = round(float(h["max"]) / max(diag, 1e-6), 6)

report = {
    "faces": int(topo["faces_number"]),
    "watertight": bool(topo["border_edges"] == 0),
    "border_edges": int(topo["border_edges"]),
    "non_manifold_edges": int(topo["non_two_manifold_edges"]),
    "loose_shells": int(topo["connected_components_number"]),
    "hausdorff_norm": hausdorff,
}
print(json.dumps(report, indent=2))
```

### Regional Compliance Pre-Flight Matrix

| Release Target | `TRELLIS` (MIT) | `Hunyuan3D-2.1` | `Meshy` / `Tripo` | CC0 / Procedural |
|---|---|---|---|---|
| Global (`US`, `EU`, `UK`, `KR`, `JP`, `APAC`) | ALLOWED | **BLOCKED** | ALLOWED (per paid plan) | ALLOWED |
| Non-Restricted Regions Only (excl. `EU`, `UK`, `KR`) | ALLOWED | ALLOWED (tagged) | ALLOWED (per paid plan) | ALLOWED |
| Open-Source MIT / CC0 Repo Distribution | ALLOWED | **BLOCKED** | Check provider ToS | ALLOWED |

## Verification Gate

An AI-generated raw mesh passes Chapter 04 Stage 1 ONLY when every check below returns `PASS`:

| Metric | Pass Threshold | Action on Failure |
|---|---|---|
| File integrity | `.glb` exists, size `> 10 KB`, loads in `trimesh` or `bpy` with `> 0` faces | Re-run generation with cleaned concept alpha |
| License sidecar | `.license.json` exists; `blocked_regions` matches engine policy and release regions | Regenerate with MIT `TRELLIS` or CC0 if blocked |
| Watertightness (solids) | `0` open boundary edges (unless intentionally single-sided foliage/cloth) | Flag for `Voxel Remesh` / hole-fill in retopo step |
| Non-manifold edges | `0` non-manifold edges | Repair via `pymeshlab` `repair_non_manifold_edges` or regenerate |
| Loose shells | `1` shell for monolithic props (or `0` micro-debris shells `< 1%` volume) | Strip micro-debris shells before baking |
| Hausdorff error @ `20k` tris | `<= 0.003` of bounding-box diagonal | Re-check thin geometry or raise hero budget |
| Hausdorff error @ `5k` tris | `<= 0.012` of bounding-box diagonal | Split asset into modular parts or rely on normal bake |

## Safety & Compliance Boundaries

- **Never omit regional license tags:** Shipping `Hunyuan3D-2.1` outputs into `EU`, `UK`, or `KR` violates model license terms. Enforce CI checks on `blocked_regions` before store packaging.
- **Never overwrite raw archives:** Keep `<asset_id>_raw.glb` immutable so normal-map baking always references full-resolution source geometry.
- **Never bypass `vram_guard.py`:** Running local 3D diffusion while Ollama or another CUDA worker holds VRAM triggers silent OOM crashes or corrupted partial textures.

## Lessons

| Date | Failure Mode Encountered | Prevention Rule | Enforcement Mechanism |
|---|---|---|---|
| 2025-11 | Raw `Hunyuan3D` meshes shipped into EU test builds without license audit | Tag every `Hunyuan3D-2.1` output with `blocked_regions: ["EU", "UK", "KR"]`; default global commercial builds to MIT `TRELLIS` | `.license.json` schema check in release CI |
| 2025-12 | Concept art with heavy floor drop-shadows generated a fused disc under character feet | Always feed clean isolated cutouts on transparent/neutral backgrounds with zero cast shadows | Concept pre-flight check in Step 2 |
| 2026-01 | Running PBR texture paint (~14 GB VRAM) while Ollama kept an LLM loaded caused CUDA OOM mid-run | Wrap every local 3D generation command in `python adapters/vram_guard.py --unload-ollama --run ...` | Mandatory adapter command wrapper |
| 2026-02 | Floating marching-cubes micro-islands broke auto-rigging bounding boxes and exploded UV islands | Measure connected component volumes in QA gate and strip debris shells `< 1%` volume before UV/rigging | Automated loose-shell check in QA script |
