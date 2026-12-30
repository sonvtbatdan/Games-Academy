#!/usr/bin/env python3
"""Games Academy Project Initializer (Python 3.10+ stdlib only).

Scaffolds a new game project with the unified Games Academy folder topology,
`.gdignore` barriers, `.gsk_root` pointer, environment capability snapshot,
project charter, Fast-Track brief or full template docs, parallel multi-agent
`docs/CONTRACT.md`, and concise `AGENTS.md` + `CLAUDE.md`.

Usage:
  python scripts/gsk_init.py --target ./my_game --profile 2d_mobile_puzzle --title "My Puzzle" [--fast-track]
  python scripts/gsk_init.py --self-test
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent

VALID_PROFILES = (
    "2d_mobile_puzzle",
    "2d_pixel_action",
    "25d_sprite_stack",
    "3d_lowpoly_multi",
    "web_html5_casual",
)

DEFAULT_PROFILES: Dict[str, Dict[str, Any]] = {
    "2d_mobile_puzzle": {
        "engine": "godot-4.8",
        "actor_mode": "abstract",
        "viewport": "540x960",
        "orientation": "portrait",
        "target_fps": 60,
        "max_export_mb": 80,
        "recommended_skills": [
            "gsk-engine-scaffold",
            "gsk-headless-sim-core",
            "gsk-solver-level-gen",
            "gsk-responsive-ui-shell",
            "gsk-offscreen-visual-tap-qa",
            "gsk-qa-autofix-gate",
        ],
    },
    "2d_pixel_action": {
        "engine": "godot-4.8",
        "actor_mode": "sprite_atlas",
        "viewport": "640x360",
        "orientation": "landscape",
        "target_fps": 60,
        "max_export_mb": 100,
        "recommended_skills": [
            "gsk-engine-scaffold",
            "gsk-headless-sim-core",
            "gsk-even-pixel-and-palette",
            "gsk-spritesheet-ui-and-vfx",
            "gsk-seven-layer-game-feel",
            "gsk-qa-autofix-gate",
        ],
    },
    "25d_sprite_stack": {
        "engine": "godot-4.8",
        "actor_mode": "sprite_stack",
        "viewport": "1280x720",
        "orientation": "landscape",
        "target_fps": 60,
        "max_export_mb": 120,
        "recommended_skills": [
            "gsk-engine-scaffold",
            "gsk-headless-sim-core",
            "gsk-sprite-stacking-3d",
            "gsk-seven-layer-game-feel",
            "gsk-qa-autofix-gate",
        ],
    },
    "3d_lowpoly_multi": {
        "engine": "godot-4.8",
        "actor_mode": "rigged_3d",
        "viewport": "1280x720",
        "orientation": "landscape",
        "target_fps": 60,
        "max_export_mb": 150,
        "recommended_skills": [
            "gsk-engine-scaffold",
            "gsk-headless-sim-core",
            "gsk-ai-3d-mesh-gen",
            "gsk-blender-retopo-normal-bake",
            "gsk-3d-rig-and-motion",
            "gsk-frustum-culling-pruner",
            "gsk-qa-autofix-gate",
        ],
    },
    "web_html5_casual": {
        "engine": "web-html5-threejs",
        "actor_mode": "abstract",
        "viewport": "1280x720",
        "orientation": "responsive",
        "target_fps": 60,
        "max_export_mb": 25,
        "recommended_skills": [
            "gsk-engine-scaffold",
            "gsk-headless-sim-core",
            "gsk-responsive-ui-shell",
            "gsk-orphan-vram-and-audio-diet",
            "gsk-qa-autofix-gate",
        ],
    },
}

UNIFIED_DIRS: tuple[str, ...] = (
    "scripts/sim",
    "scripts/core",
    "scripts/services",
    "scripts/view",
    "scripts/view/ui",
    "scripts/vfx",
    "scripts/audio",
    "assets",
    "data/locales",
    "docs",
    "qa",
    "tests",
    "tools",
)

GDIGNORE_DIRS: tuple[str, ...] = (
    "tools",
    "qa",
    "docs",
    ".agents",
)

FULL_TRACK_TEMPLATES: tuple[tuple[str, str], ...] = (
    ("GDD.template.md", "docs/GDD.md"),
    ("SYSTEMS.template.md", "docs/SYSTEMS.md"),
    ("ART_BIBLE.template.md", "docs/ART_BIBLE.md"),
    ("BALANCE_LEDGER.template.md", "docs/BALANCE_LEDGER.md"),
    ("SECURITY_AUDIT.template.md", "docs/SECURITY_AUDIT.md"),
)


def _slugify(title: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", title.strip().lower()).strip("-")
    return slug or "untitled-game"


def _load_profile(profile_name: str) -> tuple[Dict[str, Any], str]:
    profiles_file = REPO_ROOT / "profiles.json"
    if profiles_file.is_file():
        try:
            raw = json.loads(profiles_file.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                pool = raw.get("profiles", raw)
                if isinstance(pool, dict) and profile_name in pool and isinstance(pool[profile_name], dict):
                    merged = dict(DEFAULT_PROFILES.get(profile_name, {}))
                    merged.update(pool[profile_name])
                    return merged, "profiles.json"
        except Exception:
            pass
    return dict(DEFAULT_PROFILES[profile_name]), "builtin_default"


def _detect_environment() -> Dict[str, Any]:
    detect_py = REPO_ROOT / "adapters" / "detect_env.py"
    if not detect_py.is_file():
        return {"ok": False, "error": "detect_env.py missing", "tier_summary": {"A": 0, "B": 0, "C": 0}}
    try:
        spec = importlib.util.spec_from_file_location("gsk_detect_env", str(detect_py))
        if spec is None or spec.loader is None:
            return {"ok": False, "error": "failed_to_load_detect_env"}
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.detect_all()
    except Exception as exc:
        return {"ok": False, "error": str(exc), "tier_summary": {"A": 0, "B": 0, "C": 0}}


def _render_fast_track_brief(title: str, profile: str, profile_cfg: Dict[str, Any]) -> str:
    tpl_path = REPO_ROOT / "templates" / "BRIEF_FAST_TRACK.template.md"
    if tpl_path.is_file():
        text = tpl_path.read_text(encoding="utf-8")
        text = text.replace("{{TITLE}}", title).replace("{{PROFILE}}", profile)
        text = text.replace("{{ENGINE}}", str(profile_cfg.get("engine", "godot-4.8")))
        text = text.replace("{{VIEWPORT}}", str(profile_cfg.get("viewport", "1280x720")))
        return text
    return (
        f"# Fast-Track Game Brief — {title}\n\n"
        f"- **Profile:** `{profile}`\n"
        f"- **Engine:** `{profile_cfg.get('engine', 'godot-4.8')}`\n"
        f"- **Viewport:** `{profile_cfg.get('viewport', '1280x720')}`\n"
        f"- **Actor Mode:** `{profile_cfg.get('actor_mode', 'abstract')}`\n"
        f"- **Target FPS / Max Export:** `{profile_cfg.get('target_fps', 60)} FPS` / `{profile_cfg.get('max_export_mb', 100)} MB`\n\n"
        "## 1. Core Loop (30-Second Pitch)\n"
        "- Input -> Action -> Feedback -> Progression -> Retry/Next.\n\n"
        "## 2. Scope Guardrails (Vertical Slice)\n"
        "- Mechanics locked to 1 primary rule + 1 twist.\n"
        "- All mutable gameplay state lives in `scripts/sim/` (zero scene-tree dependency).\n\n"
        "## 3. Definition of Done\n"
        "- `scripts/qa_pipeline.py --target . --levels L0,L1,L2,L3,L4` passes with 0 failures.\n"
    )


def _render_contract(title: str, profile: str) -> str:
    return (
        f"# Multi-Agent Parallel Execution Contract — {title}\n\n"
        f"> **Profile:** `{profile}` | **Rule:** Strict disjoint file ownership during active waves.\n"
        "> Validate before every wave merge with `python <gsk_root>/scripts/wave_gate.py --target . --wave W1 --agent <Agent>`.\n\n"
        "## 1. Wave Schedule & Blocking Gates\n"
        "| Wave | Focus | Blocking Gate |\n"
        "|---|---|---|\n"
        "| `W1` | Core scaffold, data schemas, event bus | `L0` static + data contracts PASS |\n"
        "| `W2` | Pure headless simulation + level/balance solver | `L1` unit & soak tests PASS |\n"
        "| `W3` | Modular UI views, VFX, audio & asset binding | `L2` offscreen visual/tap QA PASS |\n"
        "| `W4` | 60 FPS optimization, VRAM diet, security audit | `L3` perf + UI/actor audit PASS |\n"
        "| `W5` | Release export packaging & binary smoke test | `L4` hygiene + export smoke PASS |\n\n"
        "## 2. File Ownership Table\n"
        "| Agent | Allowed Globs | Forbidden / Shared |\n"
        "|---|---|---|\n"
        "| `Agent-Core` | `scripts/core/**`, `scripts/services/**`, `data/*.json`, `project.godot` | `scripts/sim/**`, `scripts/view/**`, `assets/**` |\n"
        "| `Agent-Sim` | `scripts/sim/**`, `tests/test_sim*.gd`, `data/*.json` | `scripts/view/**`, `scripts/vfx/**`, `assets/**` |\n"
        "| `Agent-UI` | `scripts/view/**`, `data/locales/**` | `scripts/sim/**`, `scripts/core/**` |\n"
        "| `Agent-Art` | `assets/**`, `scripts/vfx/**`, `scripts/audio/**`, `tools/**` | `scripts/sim/**`, `scripts/core/**` |\n"
        "| `Agent-QA` | `tests/**`, `qa/**`, `docs/QA*.md` | `scripts/sim/**`, `scripts/view/**`, `assets/**` |\n\n"
        "## 3. Shared Cross-System API (Frozen During Wave)\n"
        "- **Commands (UI -> Sim):** `Game.cmd(action_name: String, args: Dictionary) -> Dictionary`\n"
        "- **Events (Sim -> UI):** `Events.state_changed`, `Events.feedback_emitted`, `Events.run_ended`\n"
        "- **Test Isolation:** All QA/soak/screenshot harnesses MUST set `persist = false`.\n"
    )


def _render_agents_md(title: str, profile: str, fast_track: bool) -> str:
    mode_label = "Fast-Track" if fast_track else "Full Studio"
    return (
        f"# {title} — Agent Operating Guide\n\n"
        f"- **Profile:** `{profile}` ({mode_label})\n"
        "- **Games Academy Root:** see `.gsk_root` in this directory.\n"
        "- **Project Charter:** `docs/project_charter.json`\n"
        "- **Asset Classification:** `assets/asset_manifest.json`\n"
        "- **Ownership Contract:** `docs/CONTRACT.md`\n\n"
        "## Mandatory Rules\n"
        "1. Respect disjoint write ownership in `docs/CONTRACT.md`; verify every wave with `wave_gate.py`.\n"
        "2. Classify every asset in `assets/asset_manifest.json` on intake; route all `3d_*` assets through the 3D pipeline (`gsk-ai-3d-mesh-gen` -> `gsk-blender-retopo-normal-bake` -> `gsk-3d-rig-and-motion` for `3d_character`).\n"
        "3. Keep simulation deterministic and headless under `scripts/sim/`; keep UI/presentation in `scripts/view/`.\n"
        "4. Never open test/QA windows on the primary monitor; always run headless or off-screen (`--position -16000,-16000 --no-focus --audio-driver Dummy`).\n"
        "5. Run `qa_pipeline.py` before declaring any wave or release complete.\n"
    )


ASSET_PIPELINE_ROUTES: Dict[str, List[str]] = {
    "3d_character": [
        "gsk-ai-3d-mesh-gen",
        "gsk-blender-retopo-normal-bake",
        "gsk-3d-rig-and-motion",
    ],
    "3d_prop": [
        "gsk-ai-3d-mesh-gen",
        "gsk-blender-retopo-normal-bake",
    ],
    "3d_environment": [
        "gsk-ai-3d-mesh-gen",
        "gsk-blender-retopo-normal-bake",
        "gsk-3d-reuse-lod-and-gltf-pack",
    ],
    "25d_stack": [
        "gsk-batch-image-sheets",
        "gsk-cutout-defringe-watermark",
        "gsk-sprite-stacking-3d",
    ],
    "2d_character": [
        "gsk-batch-image-sheets",
        "gsk-cutout-defringe-watermark",
        "gsk-spritesheet-ui-and-vfx",
    ],
    "2d_environment": [
        "gsk-batch-image-sheets",
        "gsk-cutout-defringe-watermark",
    ],
    "ui_2d": [
        "gsk-batch-image-sheets",
        "gsk-cutout-defringe-watermark",
        "gsk-spritesheet-ui-and-vfx",
    ],
    "vfx": [
        "gsk-spritesheet-ui-and-vfx",
        "gsk-seven-layer-game-feel",
    ],
    "audio": [
        "gsk-game-audio-sfx-bgm-voice",
    ],
}


def _render_asset_manifest(title: str, profile: str, profile_cfg: Dict[str, Any]) -> Dict[str, Any]:
    actor_mode = str(profile_cfg.get("actor_mode", "abstract")).lower()
    starter_assets: List[Dict[str, Any]] = []
    if profile == "3d_lowpoly_multi" or actor_mode == "rigged_3d":
        starter_assets.extend([
            {
                "id": "hero_main",
                "category": "3d_character",
                "dimension": "3d",
                "rig_archetype": "humanoid",
                "clips": ["idle", "walk", "run", "hit", "victory"],
                "poly_budget": 6000,
                "status": "planned",
                "pipeline": list(ASSET_PIPELINE_ROUTES["3d_character"]),
            },
            {
                "id": "env_modular_kit",
                "category": "3d_environment",
                "dimension": "3d",
                "modular_grid_m": 1.0,
                "collision": "COL_",
                "status": "planned",
                "pipeline": list(ASSET_PIPELINE_ROUTES["3d_environment"]),
            },
        ])
    elif profile == "25d_sprite_stack":
        starter_assets.append({
            "id": "hero_main",
            "category": "25d_stack",
            "dimension": "2.5d",
            "status": "planned",
            "pipeline": list(ASSET_PIPELINE_ROUTES["25d_stack"]),
        })
    elif profile == "2d_pixel_action":
        starter_assets.append({
            "id": "hero_main",
            "category": "2d_character",
            "dimension": "2d",
            "min_frames": 24,
            "status": "planned",
            "pipeline": [
                "gsk-batch-image-sheets",
                "gsk-cutout-defringe-watermark",
                "gsk-even-pixel-and-palette",
                "gsk-spritesheet-ui-and-vfx",
            ],
        })
    starter_assets.extend([
        {
            "id": "ui_core_skin",
            "category": "ui_2d",
            "dimension": "2d",
            "spec": "9-slice 4-state buttons + panels + >=4 icons",
            "status": "planned",
            "pipeline": list(ASSET_PIPELINE_ROUTES["ui_2d"]),
        },
        {
            "id": "vfx_core_pack",
            "category": "vfx",
            "dimension": "vfx",
            "status": "planned",
            "pipeline": list(ASSET_PIPELINE_ROUTES["vfx"]),
        },
        {
            "id": "audio_core_pack",
            "category": "audio",
            "dimension": "audio",
            "cues": ["sfx_move", "sfx_hit", "sfx_win", "sfx_fail", "bgm_loop"],
            "status": "planned",
            "pipeline": list(ASSET_PIPELINE_ROUTES["audio"]),
        },
    ])
    return {
        "schema_version": 2,
        "title": title,
        "profile": profile,
        "pipeline_routes": ASSET_PIPELINE_ROUTES,
        "assets": starter_assets,
    }


def init_project(
    target: Path,
    profile: str,
    title: str,
    fast_track: bool = False,
) -> Dict[str, Any]:
    if profile not in VALID_PROFILES:
        return {
            "ok": False,
            "error": f"Unknown profile '{profile}'. Valid profiles: {list(VALID_PROFILES)}",
        }

    target_root = target.resolve()
    target_root.mkdir(parents=True, exist_ok=True)

    profile_cfg, profile_source = _load_profile(profile)
    env_info = _detect_environment()

    created_dirs: List[str] = []
    all_dirs: List[str] = list(UNIFIED_DIRS)
    for extra_d in profile_cfg.get("default_dirs", []):
        if isinstance(extra_d, str) and extra_d.strip() and extra_d not in all_dirs:
            all_dirs.append(extra_d.strip())
    for rel_dir in all_dirs:
        d = target_root / rel_dir
        d.mkdir(parents=True, exist_ok=True)
        created_dirs.append(rel_dir)

    gdignore_files: List[str] = []
    for rel_dir in GDIGNORE_DIRS:
        d = target_root / rel_dir
        d.mkdir(parents=True, exist_ok=True)
        gdi = d / ".gdignore"
        if not gdi.exists():
            gdi.write_text("", encoding="utf-8")
        gdignore_files.append(f"{rel_dir}/.gdignore")

    created_files: List[str] = []

    gsk_root_file = target_root / ".gsk_root"
    gsk_root_file.write_text(str(REPO_ROOT) + "\n", encoding="utf-8")
    created_files.append(".gsk_root")

    is_abstract_profile = bool(profile_cfg.get("allow_abstract_assets", False)) or (
        str(profile_cfg.get("actor_mode", "")).lower() in {"abstract", "none", "no_actor"}
    )
    charter = {
        "schema_version": "1.1.0",
        "title": title,
        "slug": _slugify(title),
        "profile": profile,
        "profile_source": profile_source,
        "fast_track": fast_track,
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "gsk_root": str(REPO_ROOT),
        "engine": profile_cfg.get("engine", "godot-4.8"),
        "actor_mode": "abstract" if is_abstract_profile else profile_cfg.get("actor_mode", "rigged_3d"),
        "no_actor": is_abstract_profile,
        "allow_abstract_assets": is_abstract_profile,
        "viewport": profile_cfg.get("viewport", "1280x720"),
        "target_fps": profile_cfg.get("target_fps", 60),
        "max_export_mb": profile_cfg.get("max_export_mb", 100),
        "profile_config": profile_cfg,
        "environment": {
            "platform": env_info.get("platform"),
            "tier_summary": env_info.get("tier_summary", {}),
            "godot_tier": env_info.get("capabilities", {}).get("godot", {}).get("tier"),
            "godot_provider": env_info.get("capabilities", {}).get("godot", {}).get("provider"),
        },
        "directories": created_dirs,
    }
    charter_path = target_root / "docs" / "project_charter.json"
    charter_path.write_text(json.dumps(charter, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    created_files.append("docs/project_charter.json")

    asset_manifest = _render_asset_manifest(title, profile, profile_cfg)
    manifest_path = target_root / "assets" / "asset_manifest.json"
    manifest_path.write_text(json.dumps(asset_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    created_files.append("assets/asset_manifest.json")

    if fast_track:
        brief_path = target_root / "docs" / "BRIEF.md"
        brief_path.write_text(_render_fast_track_brief(title, profile, profile_cfg), encoding="utf-8")
        created_files.append("docs/BRIEF.md")
    else:
        templates_dir = REPO_ROOT / "templates"
        for src_name, dst_rel in FULL_TRACK_TEMPLATES:
            src_file = templates_dir / src_name
            dst_file = target_root / dst_rel
            if src_file.is_file():
                dst_file.write_text(src_file.read_text(encoding="utf-8"), encoding="utf-8")
            else:
                dst_file.write_text(f"# {dst_file.stem} — {title}\n", encoding="utf-8")
            created_files.append(dst_rel)

    contract_path = target_root / "docs" / "CONTRACT.md"
    contract_path.write_text(_render_contract(title, profile), encoding="utf-8")
    created_files.append("docs/CONTRACT.md")

    agents_path = target_root / "AGENTS.md"
    agents_path.write_text(_render_agents_md(title, profile, fast_track), encoding="utf-8")
    created_files.append("AGENTS.md")

    claude_path = target_root / "CLAUDE.md"
    claude_path.write_text("@AGENTS.md\n", encoding="utf-8")
    created_files.append("CLAUDE.md")

    return {
        "ok": True,
        "target": str(target_root),
        "title": title,
        "profile": profile,
        "profile_source": profile_source,
        "fast_track": fast_track,
        "gsk_root": str(REPO_ROOT),
        "created_dirs": created_dirs,
        "gdignore_files": gdignore_files,
        "created_files": created_files,
        "tier_summary": env_info.get("tier_summary", {}),
    }


def _self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="gsk_init_test_") as tmp:
        base = Path(tmp)

        # Case 1: Fast-track mobile puzzle project
        ft_dir = base / "puzzle_ft"
        res_ft = init_project(ft_dir, "2d_mobile_puzzle", "Tile Spark", fast_track=True)
        assert res_ft["ok"] is True, res_ft
        for rel_d in UNIFIED_DIRS:
            assert (ft_dir / rel_d).is_dir(), f"Missing dir: {rel_d}"
        for rel_g in GDIGNORE_DIRS:
            assert (ft_dir / rel_g / ".gdignore").is_file(), f"Missing .gdignore in {rel_g}"
        assert (ft_dir / ".gsk_root").read_text(encoding="utf-8").strip() == str(REPO_ROOT)
        assert (ft_dir / "docs" / "BRIEF.md").is_file()
        assert (ft_dir / "docs" / "CONTRACT.md").is_file()
        assert "| Agent | Allowed Globs | Forbidden / Shared |" in (ft_dir / "docs" / "CONTRACT.md").read_text(encoding="utf-8")
        assert (ft_dir / "AGENTS.md").is_file()
        assert (ft_dir / "CLAUDE.md").read_text(encoding="utf-8").strip() == "@AGENTS.md"
        charter = json.loads((ft_dir / "docs" / "project_charter.json").read_text(encoding="utf-8"))
        assert charter["title"] == "Tile Spark" and charter["fast_track"] is True and charter["no_actor"] is True

        # Case 2: Full-track 3D project
        full_dir = base / "arena_3d"
        res_full = init_project(full_dir, "3d_lowpoly_multi", "Sky Forge Arena", fast_track=False)
        assert res_full["ok"] is True, res_full
        assert (full_dir / "docs" / "GDD.md").is_file()
        assert (full_dir / "docs" / "SYSTEMS.md").is_file()
        assert not (full_dir / "docs" / "BRIEF.md").exists()
        man_3d = json.loads((full_dir / "assets" / "asset_manifest.json").read_text(encoding="utf-8"))
        assert man_3d["pipeline_routes"]["3d_character"] == [
            "gsk-ai-3d-mesh-gen",
            "gsk-blender-retopo-normal-bake",
            "gsk-3d-rig-and-motion",
        ]
        cats_3d = {a["category"] for a in man_3d["assets"]}
        assert {"3d_character", "3d_environment", "ui_2d", "vfx", "audio"}.issubset(cats_3d)

    print(json.dumps({"ok": True, "self_test": "PASS", "profiles_tested": ["2d_mobile_puzzle", "3d_lowpoly_multi"]}))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize a Games Academy project scaffold.")
    parser.add_argument("--target", help="Target game directory to initialize")
    parser.add_argument("--profile", choices=VALID_PROFILES, help="Project archetype profile")
    parser.add_argument("--title", default="Untitled Game", help="Human-readable game title")
    parser.add_argument("--fast-track", action="store_true", help="Generate concise docs/BRIEF.md instead of full doc templates")
    parser.add_argument("--json", action="store_true", help="Emit compact JSON output")
    parser.add_argument("--self-test", action="store_true", help="Run built-in verification test")
    args = parser.parse_args()

    if args.self_test:
        return _self_test()

    if not args.target or not args.profile:
        parser.error("--target and --profile are required unless --self-test is specified.")

    report = init_project(
        target=Path(args.target),
        profile=args.profile,
        title=args.title,
        fast_track=args.fast_track,
    )
    print(json.dumps(report, indent=None if args.json else 2, ensure_ascii=False))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
