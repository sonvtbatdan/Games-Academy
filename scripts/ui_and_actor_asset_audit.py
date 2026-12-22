#!/usr/bin/env python3
"""Games Academy UI Skinning, Animated Character & Pointer-Trap Auditor.

Enforces three hard production gates before Chapter 05 sign-off:
  1. UI 9-Slice Texture & Icon Binding:
     - Rejects shipped UI themes that rely solely on StyleBoxFlat with zero
       StyleBoxTexture / NinePatchRect bindings.
     - Requires >= 4 UI texture assets under assets/ui/ and >= 4 icons under
       assets/ui/icons/ (PNG or SVG).
  2. Animated Character Fidelity (Anti-Static-Actor Gate):
     - Requires either:
         (a) A rigged & animated glTF 2.0 binary (.glb) under assets/models/
             containing >= 1 skin AND >= 4 animations in its glTF JSON chunk, OR
         (b) A multi-frame 2D sprite-sheet atlas under assets/atlases/*.json
             declaring >= 4 clips and >= 16 total frames backed by an existing PNG.
  3. Godot Pointer-Trap Static Lint:
     - Flags Control scripts that handle mouse/touch pointer events inside
       _unhandled_input() without _gui_input() (which silently breaks clicks/taps
       when parent MarginContainer/VBoxContainer nodes keep MOUSE_FILTER_STOP).

Usage:
  python scripts/ui_and_actor_asset_audit.py --root <game_dir> [--allow-abstract | --no-actor] [--json]
  python scripts/ui_and_actor_asset_audit.py --self-test
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
import tempfile
from pathlib import Path
from typing import Any

UI_IMG_EXTS = {".png", ".webp", ".svg"}
CODE_EXTS = {".gd", ".ts", ".js", ".cs"}
POINTER_EVENT_TOKENS = (
    "InputEventMouseButton",
    "InputEventMouseMotion",
    "InputEventScreenTouch",
    "InputEventScreenDrag",
)


def inspect_glb_rig_and_anims(glb_path: Path) -> dict[str, Any]:
    """Read glTF 2.0 binary JSON chunk (stdlib-only) and return skin/animation counts."""
    raw = glb_path.read_bytes()
    if len(raw) < 20 or raw[:4] != b"glTF":
        return {"valid": False, "error": "not_glb_header"}
    _version, _length = struct.unpack_from("<II", raw, 4)
    chunk_len, chunk_type = struct.unpack_from("<II", raw, 12)
    if chunk_type != 0x4E4F534A or 20 + chunk_len > len(raw):
        return {"valid": False, "error": "missing_json_chunk"}
    try:
        doc = json.loads(raw[20 : 20 + chunk_len].decode("utf-8"))
    except Exception as exc:
        return {"valid": False, "error": f"bad_json:{exc}"}
    skins = doc.get("skins", [])
    anims = doc.get("animations", [])
    anim_names = [str(a.get("name", f"anim_{i}")) for i, a in enumerate(anims)]
    return {
        "valid": True,
        "skins": len(skins),
        "animations": len(anims),
        "animation_names": anim_names,
    }


def inspect_atlas_json(atlas_json_path: Path, project_root: Path) -> dict[str, Any]:
    """Inspect a 2D sprite-sheet atlas manifest for clip/frame count and backing PNG."""
    try:
        doc = json.loads(atlas_json_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"valid": False, "error": f"bad_json:{exc}"}
    anims = doc.get("animations", {})
    if not isinstance(anims, dict) or not anims:
        return {"valid": False, "error": "missing_animations_dict"}
    total_frames = 0
    for clip in anims.values():
        if isinstance(clip, dict):
            total_frames += int(clip.get("frames", 0))
    tex_rel = str(doc.get("texture", "")).replace("res://", "").lstrip("/")
    tex_candidates = [
        project_root / tex_rel if tex_rel else atlas_json_path.with_suffix(".png"),
        atlas_json_path.with_suffix(".png"),
    ]
    png_exists = any(c.is_file() and c.stat().st_size > 0 for c in tex_candidates)
    return {
        "valid": png_exists and total_frames > 0,
        "clips": len(anims),
        "total_frames": total_frames,
        "png_exists": png_exists,
    }


def _extract_gd_func_body(text: str, func_name: str) -> str:
    m = re.search(rf"^func\s+{re.escape(func_name)}\s*\([^\n]*\)\s*(?:->[^\n:]*)?:", text, flags=re.MULTILINE)
    if not m:
        return ""
    start = m.end()
    next_fn = re.search(r"^(?:static\s+)?func\s+", text[start:], flags=re.MULTILINE)
    end = start + next_fn.start() if next_fn else len(text)
    return text[start:end]


def _detect_abstract_mode(root: Path, cli_allow_abstract: bool) -> tuple[bool, str]:
    if cli_allow_abstract:
        return True, "cli_flag"
    for rel in ("docs/requirements.json", "docs/project_charter.json"):
        cfg_path = root / rel
        if not cfg_path.is_file():
            continue
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        actor_mode = str(data.get("actor_mode", "")).strip().lower()
        if (
            actor_mode in {"abstract", "none", "no_actor"}
            or bool(data.get("no_actor", False))
            or bool(data.get("allow_abstract", False))
            or bool(data.get("allow_abstract_assets", False))
        ):
            return True, rel
    return False, ""


def audit_project(root: Path, allow_abstract: bool = False) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    is_abstract, abstract_reason = _detect_abstract_mode(root, allow_abstract)

    scripts_dir = root / "scripts"
    code_files: list[Path] = []
    if scripts_dir.is_dir():
        code_files = sorted(p for p in scripts_dir.rglob("*") if p.is_file() and p.suffix.lower() in CODE_EXTS)

    # 1. UI 9-Slice Texture & Icon Binding Audit
    stylebox_flat_files: list[str] = []
    stylebox_tex_files: list[str] = []
    pointer_trap_files: list[str] = []

    for cf in code_files:
        rel = cf.relative_to(root).as_posix()
        txt = cf.read_text(encoding="utf-8", errors="replace")
        if "StyleBoxFlat" in txt:
            stylebox_flat_files.append(rel)
        if "StyleBoxTexture" in txt or "NinePatchRect" in txt:
            stylebox_tex_files.append(rel)

        # 3. Godot Pointer-Trap Static Lint
        if cf.suffix.lower() == ".gd" and re.search(r"^\s*extends\s+(Control|MarginContainer|PanelContainer|BoxContainer|VBoxContainer|HBoxContainer|CenterContainer|CanvasLayer)", txt, flags=re.MULTILINE):
            unhandled_body = _extract_gd_func_body(txt, "_unhandled_input")
            if unhandled_body and any(tok in unhandled_body for tok in POINTER_EVENT_TOKENS):
                if "func _gui_input(" not in txt:
                    pointer_trap_files.append(rel)

    if stylebox_flat_files and not stylebox_tex_files:
        errors.append({
            "category": "ui_code_only_stylebox_flat",
            "detail": f"UI scripts use StyleBoxFlat ({stylebox_flat_files}) with zero StyleBoxTexture/NinePatchRect 9-slice asset bindings.",
        })

    ui_dir = root / "assets" / "ui"
    icons_dir = ui_dir / "icons"
    ui_textures = [
        p for p in (ui_dir.rglob("*") if ui_dir.is_dir() else [])
        if p.is_file() and p.suffix.lower() in UI_IMG_EXTS and p.stat().st_size > 0 and icons_dir not in p.parents
    ]
    ui_icons = [
        p for p in (icons_dir.rglob("*") if icons_dir.is_dir() else [])
        if p.is_file() and p.suffix.lower() in UI_IMG_EXTS and p.stat().st_size > 0
    ]

    if len(ui_textures) < 4:
        errors.append({
            "category": "missing_ui_9slice_assets",
            "detail": f"Expected >= 4 9-slice UI button/panel textures under assets/ui/, found {len(ui_textures)}.",
        })
    if len(ui_icons) < 4:
        errors.append({
            "category": "missing_ui_icons",
            "detail": f"Expected >= 4 icon assets under assets/ui/icons/, found {len(ui_icons)}.",
        })

    # 2. Animated Character Fidelity (3D Rigged GLB OR 2D Multi-Frame Sprite Atlas)
    models_dir = root / "assets" / "models"
    rigged_3d_models: list[dict[str, Any]] = []
    if models_dir.is_dir():
        for glb in sorted(models_dir.rglob("*.glb")):
            info = inspect_glb_rig_and_anims(glb)
            if info.get("valid") and info.get("skins", 0) >= 1 and info.get("animations", 0) >= 4:
                info["path"] = glb.relative_to(root).as_posix()
                rigged_3d_models.append(info)

    atlases_dir = root / "assets" / "atlases"
    animated_atlases: list[dict[str, Any]] = []
    if atlases_dir.is_dir():
        for aj in sorted(atlases_dir.rglob("*.json")):
            info = inspect_atlas_json(aj, root)
            if info.get("valid") and info.get("clips", 0) >= 4 and info.get("total_frames", 0) >= 16:
                info["path"] = aj.relative_to(root).as_posix()
                animated_atlases.append(info)

    if not rigged_3d_models and not animated_atlases:
        if is_abstract:
            warnings.append({
                "category": "abstract_actor_mode_bypass",
                "detail": f"Animated actor requirement bypassed ({abstract_reason}); valid for abstract/puzzle/card/board titles.",
            })
        else:
            errors.append({
                "category": "static_character_no_animation",
                "detail": "Found neither a rigged animated 3D .glb (>=1 skin, >=4 clips under assets/models/) nor a multi-frame 2D sprite atlas (>=4 clips, >=16 frames under assets/atlases/).",
            })

    for trap in pointer_trap_files:
        errors.append({
            "category": "godot_pointer_unhandled_input_trap",
            "detail": f"{trap} handles mouse/touch events inside _unhandled_input() on a Control without _gui_input(); parent MOUSE_FILTER_STOP containers can silently eat clicks/taps.",
        })

    return {
        "ok": len(errors) == 0,
        "root": str(root),
        "abstract_actor_mode": is_abstract,
        "abstract_actor_reason": abstract_reason,
        "ui_textures_count": len(ui_textures),
        "ui_icons_count": len(ui_icons),
        "stylebox_texture_scripts": stylebox_tex_files,
        "rigged_3d_models": rigged_3d_models,
        "animated_atlases": animated_atlases,
        "pointer_trap_files": pointer_trap_files,
        "error_count": len(errors),
        "errors": errors,
        "warnings": warnings,
    }


def _build_minimal_rigged_glb(path: Path) -> None:
    gltf = {
        "asset": {"version": "2.0"},
        "skins": [{"joints": [0]}],
        "animations": [
            {"name": "idle", "channels": [], "samplers": []},
            {"name": "run", "channels": [], "samplers": []},
            {"name": "jump", "channels": [], "samplers": []},
            {"name": "victory", "channels": [], "samplers": []},
        ],
    }
    json_bytes = json.dumps(gltf).encode("utf-8")
    pad = (4 - (len(json_bytes) % 4)) % 4
    json_bytes += b" " * pad
    total_len = 12 + 8 + len(json_bytes)
    header = struct.pack("<4sII", b"glTF", 2, total_len)
    chunk_hdr = struct.pack("<II", len(json_bytes), 0x4E4F534A)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + chunk_hdr + json_bytes)


def run_self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="gsk_ui_actor_audit_") as tmp:
        base = Path(tmp)

        # Fixture 1: Failing greybox project (StyleBoxFlat only, no animated actor, _unhandled_input trap)
        bad = base / "bad_game"
        (bad / "scripts" / "ui").mkdir(parents=True)
        (bad / "scripts" / "ui" / "theme.gd").write_text("extends RefCounted\nfunc f(): var s := StyleBoxFlat.new()\n", encoding="utf-8")
        (bad / "scripts" / "ui" / "board.gd").write_text(
            "extends Control\nfunc _unhandled_input(event):\n\tif event is InputEventMouseButton:\n\t\tpass\n",
            encoding="utf-8",
        )
        res_bad = audit_project(bad)
        cats_bad = {e["category"] for e in res_bad["errors"]}
        required_bad = {
            "ui_code_only_stylebox_flat",
            "missing_ui_9slice_assets",
            "missing_ui_icons",
            "static_character_no_animation",
            "godot_pointer_unhandled_input_trap",
        }
        assert not res_bad["ok"] and required_bad.issubset(cats_bad), f"Expected failures {required_bad}, got {cats_bad}"

        # Fixture 2: Passing production project (StyleBoxTexture + UI assets + rigged GLB + _gui_input)
        good = base / "good_game"
        (good / "scripts" / "ui").mkdir(parents=True)
        (good / "scripts" / "ui" / "theme.gd").write_text(
            "extends RefCounted\nfunc f(): var s := StyleBoxTexture.new()\n",
            encoding="utf-8",
        )
        (good / "scripts" / "ui" / "board.gd").write_text(
            "extends Control\nfunc _gui_input(event):\n\tif event is InputEventMouseButton:\n\t\tpass\n",
            encoding="utf-8",
        )
        (good / "assets" / "ui" / "icons").mkdir(parents=True)
        for name in ("btn_normal.png", "btn_hover.png", "btn_pressed.png", "panel_9s.png"):
            (good / "assets" / "ui" / name).write_bytes(b"PNGDATA")
        for name in ("ic_play.svg", "ic_undo.svg", "ic_hint.svg", "ic_retry.svg"):
            (good / "assets" / "ui" / "icons" / name).write_text('<svg viewBox="0 0 64 64"></svg>', encoding="utf-8")
        _build_minimal_rigged_glb(good / "assets" / "models" / "hero.glb")
        res_good = audit_project(good)
        assert res_good["ok"], f"Expected passing audit, got {res_good}"

        # Fixture 3: Abstract puzzle/card game (UI skinned, no character actor)
        abstract_game = base / "abstract_puzzle"
        (abstract_game / "scripts" / "ui").mkdir(parents=True)
        (abstract_game / "scripts" / "ui" / "theme.gd").write_text(
            "extends RefCounted\nfunc f(): var s := StyleBoxTexture.new()\n",
            encoding="utf-8",
        )
        (abstract_game / "scripts" / "ui" / "board.gd").write_text(
            "extends Control\nfunc _gui_input(event):\n\tif event is InputEventMouseButton:\n\t\tpass\n",
            encoding="utf-8",
        )
        (abstract_game / "assets" / "ui" / "icons").mkdir(parents=True)
        for name in ("btn_normal.png", "btn_hover.png", "btn_pressed.png", "panel_9s.png"):
            (abstract_game / "assets" / "ui" / name).write_bytes(b"PNGDATA")
        for name in ("ic_play.svg", "ic_undo.svg", "ic_hint.svg", "ic_retry.svg"):
            (abstract_game / "assets" / "ui" / "icons" / name).write_text('<svg viewBox="0 0 64 64"></svg>', encoding="utf-8")

        # Without flag or requirements.json it must still catch missing actor
        res_abs_strict = audit_project(abstract_game)
        assert not res_abs_strict["ok"], "Expected strict audit to fail without actor or abstract flag"
        assert {e["category"] for e in res_abs_strict["errors"]} == {"static_character_no_animation"}

        # With --allow-abstract / --no-actor CLI flag it must PASS
        res_abs_flag = audit_project(abstract_game, allow_abstract=True)
        assert res_abs_flag["ok"] and res_abs_flag["abstract_actor_mode"], f"Expected abstract flag PASS, got {res_abs_flag}"

        # With docs/requirements.json {"actor_mode": "abstract"} it must auto-detect and PASS
        (abstract_game / "docs").mkdir(parents=True)
        (abstract_game / "docs" / "requirements.json").write_text(
            json.dumps({"actor_mode": "abstract"}),
            encoding="utf-8",
        )
        res_abs_req = audit_project(abstract_game)
        assert res_abs_req["ok"] and res_abs_req["abstract_actor_reason"] == "docs/requirements.json", res_abs_req

        # With docs/requirements.json {"no_actor": true} it must also auto-detect and PASS
        (abstract_game / "docs" / "requirements.json").write_text(
            json.dumps({"no_actor": True}),
            encoding="utf-8",
        )
        res_abs_no_actor = audit_project(abstract_game)
        assert res_abs_no_actor["ok"] and res_abs_no_actor["abstract_actor_reason"] == "docs/requirements.json", res_abs_no_actor

    print(json.dumps({"ok": True, "self_test": "PASS", "checked_fixtures": 3}))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit UI 9-slice skinning, animated actors, and Godot pointer traps.")
    parser.add_argument("--root", type=str, default=".", help="Game project root directory.")
    parser.add_argument(
        "--allow-abstract",
        "--no-actor",
        dest="allow_abstract",
        action="store_true",
        help="Allow abstract/puzzle/card/board projects without rigged 3D or animated 2D character actors.",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    parser.add_argument("--self-test", action="store_true", help="Run built-in fixture verification.")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()

    report = audit_project(Path(args.root).resolve(), allow_abstract=args.allow_abstract)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
