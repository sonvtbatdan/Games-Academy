#!/usr/bin/env python3
"""Games Academy 3-Tier Environment & Capability Detector (stdlib-only).

Detects available tools across:
  - Tier A: Local Studio Work Suite (via GSK_WORK_SUITE_CONFIG or adapters/work_suite.local.json)
  - Tier B: Open CLI / MCP / Cloud APIs on PATH or environment variables
  - Tier C: Zero-dependency procedural Python / GDScript / CC0 fallbacks

Usage:
  python adapters/detect_env.py --json
  python adapters/detect_env.py --capability image_gen --json
  python adapters/detect_env.py --self-test
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, Optional

ADAPTER_DIR = Path(__file__).resolve().parent
REPO_ROOT = ADAPTER_DIR.parent


def _exists(path_str: Optional[str]) -> bool:
    if not path_str or "<" in path_str:
        return False
    return Path(path_str).exists()


def _load_local_config(config_path: Optional[str] = None) -> tuple[Dict[str, Any], Optional[str]]:
    if config_path is not None:
        cand = Path(config_path)
        if cand.is_file():
            try:
                data = json.loads(cand.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data, str(cand)
            except Exception:
                return {}, None
        return {}, None

    candidates = []
    env_cfg = os.environ.get("GSK_WORK_SUITE_CONFIG")
    if env_cfg:
        candidates.append(Path(env_cfg))
    candidates.append(ADAPTER_DIR / "work_suite.local.json")
    for cand in candidates:
        if cand.is_file():
            try:
                data = json.loads(cand.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data, str(cand)
            except Exception:
                continue
    return {}, None


def _has_py_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def _which_any(*names: str) -> Optional[str]:
    for n in names:
        hit = shutil.which(n)
        if hit:
            return hit
    return None


def _has_env_any(*keys: str) -> list[str]:
    return [k for k in keys if os.environ.get(k)]


def detect_all(config_path: Optional[str] = None) -> Dict[str, Any]:
    cfg, cfg_source = _load_local_config(config_path)

    # Probe standard PATH binaries
    path_bins = {
        "godot": _which_any("godot", "godot4", "godot_console", "Godot_v4.8-stable_win64_console.exe"),
        "blender": _which_any("blender"),
        "ffmpeg": _which_any("ffmpeg"),
        "ffprobe": _which_any("ffprobe"),
        "node": _which_any("node"),
        "gltf_transform": _which_any("gltf-transform"),
        "vtracer": _which_any("vtracer", "vtracer-cli"),
        "git": _which_any("git"),
        "gh": _which_any("gh"),
    }

    py_libs = {
        "PIL": _has_py_module("PIL"),
        "numpy": _has_py_module("numpy"),
        "scipy": _has_py_module("scipy"),
    }

    api_keys = {
        "image_cloud": _has_env_any("OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"),
        "mesh3d_cloud": _has_env_any("MESHY_API_KEY", "TRIPO_API_KEY"),
        "voice_cloud": _has_env_any("ELEVENLABS_API_KEY", "OPENAI_API_KEY"),
    }

    def _entry_ok(key: str, subkey: str = "entry") -> bool:
        val = cfg.get(key)
        if isinstance(val, str):
            return _exists(val)
        if isinstance(val, dict):
            return _exists(val.get(subkey)) or _exists(val.get("exe")) or _exists(val.get("dir"))
        return False

    capabilities: Dict[str, Dict[str, Any]] = {}

    # 1. Godot Engine
    if _exists(cfg.get("godot_console")):
        capabilities["godot"] = {"tier": "A", "provider": "work_suite_godot", "console": cfg["godot_console"], "gui": cfg.get("godot_gui")}
    elif path_bins["godot"]:
        capabilities["godot"] = {"tier": "B", "provider": "path_godot", "console": path_bins["godot"]}
    else:
        capabilities["godot"] = {"tier": "C", "provider": "web_html5_fallback", "note": "Install Godot 4.8+ or use Web HTML5/Three.js branch"}

    # 2. Image Generation
    if _entry_ok("anyimageset", "entry"):
        capabilities["image_gen"] = {"tier": "A", "provider": "anyimageset", "config": cfg["anyimageset"]}
    elif api_keys["image_cloud"]:
        capabilities["image_gen"] = {"tier": "B", "provider": "cloud_image_api", "env_keys": api_keys["image_cloud"]}
    else:
        capabilities["image_gen"] = {"tier": "C", "provider": "procedural_pil_and_cc0", "script": str(REPO_ROOT / "scripts" / "pixel_forge.py")}

    # 3. Cutout / Defringe / Watermark
    if _entry_ok("anypng", "entry") or _entry_ok("gemini_watermark", "exe"):
        capabilities["cutout"] = {
            "tier": "A",
            "provider": "anypng_and_watermark",
            "anypng": cfg.get("anypng") if _entry_ok("anypng", "entry") else None,
            "watermark": cfg.get("gemini_watermark") if _entry_ok("gemini_watermark", "exe") else None,
        }
    elif _which_any("rembg"):
        capabilities["cutout"] = {"tier": "B", "provider": "rembg_cli", "exe": _which_any("rembg")}
    else:
        capabilities["cutout"] = {"tier": "C", "provider": "python_chroma_floodfill", "script": str(REPO_ROOT / "scripts" / "pixel_forge.py")}

    # 4. Vector SVG
    if _entry_ok("anyvector", "exe"):
        capabilities["vector_svg"] = {"tier": "A", "provider": "anyvector_vtracer", "config": cfg["anyvector"]}
    elif path_bins["vtracer"]:
        capabilities["vector_svg"] = {"tier": "B", "provider": "vtracer_path", "exe": path_bins["vtracer"]}
    else:
        capabilities["vector_svg"] = {"tier": "C", "provider": "inline_svg_code"}

    # 5. Sprite Stacking
    if _exists(cfg.get("sprite_stacking_dir")):
        capabilities["sprite_stacking"] = {"tier": "A", "provider": "sprite_stacking_local", "dir": cfg["sprite_stacking_dir"]}
    else:
        capabilities["sprite_stacking"] = {"tier": "C", "provider": "builtin_align_and_slicer", "script": str(REPO_ROOT / "scripts" / "views_align_4x4.py")}

    # 6. 3D Mesh Generation (Hunyuan3D / TRELLIS / Cloud)
    has_hy = _exists(cfg.get("hunyuan3d_dir"))
    has_tr = _exists(cfg.get("trellis_cli"))
    if has_hy or has_tr:
        capabilities["mesh_3d"] = {
            "tier": "A",
            "provider": "local_3d_gen",
            "hunyuan3d_dir": cfg.get("hunyuan3d_dir") if has_hy else None,
            "hunyuan3d_blocked_regions": ["EU", "UK", "KR"],
            "trellis_cli": cfg.get("trellis_cli") if has_tr else None,
            "trellis_license": "MIT",
        }
    elif api_keys["mesh3d_cloud"]:
        capabilities["mesh_3d"] = {"tier": "B", "provider": "cloud_3d_api", "env_keys": api_keys["mesh3d_cloud"]}
    else:
        capabilities["mesh_3d"] = {"tier": "C", "provider": "blender_procedural_or_cc0"}

    # 7. Blender DCC
    if _exists(cfg.get("blender")):
        capabilities["blender"] = {"tier": "A", "provider": "blender_local", "exe": cfg["blender"]}
    elif path_bins["blender"]:
        capabilities["blender"] = {"tier": "B", "provider": "blender_path", "exe": path_bins["blender"]}
    else:
        capabilities["blender"] = {"tier": "C", "provider": "gltf_procedural_or_2d"}

    # 8. 3D Rigging & Animation
    if _entry_ok("anyrig", "entry"):
        capabilities["rig_3d"] = {"tier": "A", "provider": "anyrig", "config": cfg["anyrig"]}
    elif path_bins["blender"] or _exists(cfg.get("blender")):
        capabilities["rig_3d"] = {"tier": "B", "provider": "blender_rigify_bvh"}
    else:
        capabilities["rig_3d"] = {"tier": "C", "provider": "procedural_transform_anim"}

    # 9. SFX & Foley
    has_soniss = _exists(cfg.get("soniss_dir"))
    has_anysfx = _entry_ok("anysfx", "dir")
    if has_soniss or has_anysfx:
        capabilities["sfx"] = {
            "tier": "A",
            "provider": "soniss_and_anysfx",
            "soniss_dir": cfg.get("soniss_dir") if has_soniss else None,
            "anysfx": cfg.get("anysfx") if has_anysfx else None,
        }
    else:
        capabilities["sfx"] = {"tier": "C", "provider": "dsp_ogg_synth", "script": str(REPO_ROOT / "scripts" / "dsp_ogg_synth.py")}

    # 10. BGM Music
    if _entry_ok("anysong", "dir"):
        capabilities["bgm"] = {"tier": "A", "provider": "anysong_acestep", "config": cfg["anysong"]}
    else:
        capabilities["bgm"] = {"tier": "C", "provider": "dsp_ogg_synth_or_cc0", "script": str(REPO_ROOT / "scripts" / "dsp_ogg_synth.py")}

    # 11. Voice TTS & Lipsync
    if _entry_ok("readanybook", "entry"):
        capabilities["voice_tts"] = {"tier": "A", "provider": "readanybook_vieneu", "config": cfg["readanybook"]}
    elif api_keys["voice_cloud"]:
        capabilities["voice_tts"] = {"tier": "B", "provider": "cloud_voice_api", "env_keys": api_keys["voice_cloud"]}
    else:
        capabilities["voice_tts"] = {"tier": "C", "provider": "subtitles_and_synth_bleeps"}

    # 12. 3D glTF Optimization
    if path_bins["gltf_transform"]:
        capabilities["gltf_opt"] = {"tier": "B", "provider": "gltf_transform_cli", "exe": path_bins["gltf_transform"]}
    elif path_bins["node"]:
        capabilities["gltf_opt"] = {"tier": "B", "provider": "npx_gltf_transform", "cmd": "npx --yes @gltf-transform/cli"}
    else:
        capabilities["gltf_opt"] = {"tier": "C", "provider": "blender_decimate_export"}

    # 13. Ad Video & Trailer Production
    if _entry_ok("adsvid", "cwd"):
        capabilities["ad_video"] = {"tier": "A", "provider": "adsvid", "config": cfg["adsvid"]}
    elif path_bins["ffmpeg"] and path_bins["node"]:
        capabilities["ad_video"] = {"tier": "B", "provider": "remotion_and_ffmpeg", "ffmpeg": path_bins["ffmpeg"]}
    else:
        capabilities["ad_video"] = {"tier": "C", "provider": "ffmpeg_or_godot_capture"}

    # 14. Multi-platform Ad Vault & Publishing
    if _entry_ok("adsvault", "cwd"):
        capabilities["ad_publish"] = {"tier": "A", "provider": "adsvault", "config": cfg["adsvault"]}
    elif path_bins["gh"]:
        capabilities["ad_publish"] = {"tier": "B", "provider": "github_releases_manual", "gh": path_bins["gh"]}
    else:
        capabilities["ad_publish"] = {"tier": "C", "provider": "local_release_bundle"}

    # 15. Community Seeding & Moderation
    if _exists(cfg.get("groupposter_dir")) or _exists(cfg.get("anypage_dir")):
        capabilities["community_ops"] = {
            "tier": "A",
            "provider": "groupposter_and_anypage",
            "groupposter_dir": cfg.get("groupposter_dir") if _exists(cfg.get("groupposter_dir")) else None,
            "anypage_dir": cfg.get("anypage_dir") if _exists(cfg.get("anypage_dir")) else None,
            "idea2post": cfg.get("idea2post") if _entry_ok("idea2post", "entry") else None,
        }
    else:
        capabilities["community_ops"] = {"tier": "C", "provider": "markdown_content_pack"}

    # 16. Motion Reference (Image-to-Video)
    if _entry_ok("museset", "entry"):
        capabilities["motion_ref"] = {"tier": "A", "provider": "museset", "config": cfg["museset"]}
    else:
        capabilities["motion_ref"] = {"tier": "C", "provider": "pose_guide_keyframing"}

    tier_counts = {"A": 0, "B": 0, "C": 0}
    for cap in capabilities.values():
        tier_counts[cap["tier"]] += 1

    return {
        "ok": True,
        "platform": platform.system(),
        "python": sys.executable,
        "repo_root": str(REPO_ROOT),
        "work_suite_config_loaded": cfg_source is not None,
        "ollama_url": cfg.get("ollama_url", os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")),
        "tier_summary": tier_counts,
        "path_bins": path_bins,
        "python_libs": py_libs,
        "capabilities": capabilities,
    }


def _self_test() -> int:
    # Test 1: Fallback mode with nonexistent config must return valid Tier B/C JSON
    res_fallback = detect_all(config_path=str(ADAPTER_DIR / "__nonexistent__.json"))
    assert res_fallback["ok"] is True
    assert res_fallback["work_suite_config_loaded"] is False
    assert len(res_fallback["capabilities"]) == 16
    for cap_name, info in res_fallback["capabilities"].items():
        assert info["tier"] in ("B", "C"), f"Unexpected tier without local config: {cap_name}={info}"

    # Test 2: Default mode must run cleanly regardless of whether local config exists
    res_default = detect_all()
    assert res_default["ok"] is True
    assert sum(res_default["tier_summary"].values()) == 16
    print(json.dumps({"self_test": "PASS", "capabilities_checked": 16, "local_tier_summary": res_default["tier_summary"]}))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Detect Games Academy 3-Tier environment capabilities.")
    ap.add_argument("--json", action="store_true", help="Print JSON output")
    ap.add_argument("--capability", help="Query a single capability name")
    ap.add_argument("--config", help="Override work_suite JSON path")
    ap.add_argument("--self-test", action="store_true", help="Run built-in verification test")
    args = ap.parse_args()

    if args.self_test:
        return _self_test()

    report = detect_all(config_path=args.config)
    if args.capability:
        cap = report["capabilities"].get(args.capability)
        if cap is None:
            print(json.dumps({"ok": False, "error": f"Unknown capability: {args.capability}"}))
            return 2
        out = {"ok": True, "capability": args.capability, **cap}
        print(json.dumps(out, indent=2 if not args.json else None, ensure_ascii=False))
        return 0

    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        print(f"Games Academy Environment ({report['platform']})")
        print(f"Tier Summary: A={report['tier_summary']['A']}  B={report['tier_summary']['B']}  C={report['tier_summary']['C']}")
        for k, v in report["capabilities"].items():
            print(f"  - {k:16s} : Tier {v['tier']} ({v['provider']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
