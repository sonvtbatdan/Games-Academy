#!/usr/bin/env python3
"""Godot 4 .import VRAM Compression & Mipmap Optimizer (stdlib-only).

Parses Godot 4 `.import` sidecar files for textures and upgrades large textures from:
  - `compress/mode=0` (Lossless RGBA8) -> `compress/mode=2` (VRAM Compressed: BPTC/S3TC desktop, ETC2/ASTC mobile/web)
  - `mipmaps/generate=false` -> `mipmaps/generate=true` for textures exceeding `--mipmap-px`

Icons, pixel-art whitelists, UI 9-slices, and cursor textures are skipped by default
to prevent block-compression artifacts on crisp UI edges.

Usage:
  python scripts/godot_import_vram_opt.py --root . --dry-run
  python scripts/godot_import_vram_opt.py --root . --min-px 512 --mipmap-px 1024 --apply
  python scripts/godot_import_vram_opt.py --self-test
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

IGNORED_DIRS = {".git", ".godot", "node_modules", "__pycache__", ".venv", "build", "dist"}

DEFAULT_SKIP_TOKENS = (
    "/ui/",
    "/hud/",
    "/icons/",
    "/cursors/",
    "/fonts/",
    "/pixel/",
    "icon",
    "9slice",
    "ninepatch",
    "cursor",
    "favicon",
    "lut",
)

SOURCE_FILE_RE = re.compile(r'^source_file="res://([^"]+)"$', re.MULTILINE)
IMPORTER_RE = re.compile(r'^importer="([^"]+)"$', re.MULTILINE)
COMPRESS_MODE_RE = re.compile(r"^(compress/mode=)(\d+)$", re.MULTILINE)
MIPMAPS_RE = re.compile(r"^(mipmaps/generate=)(true|false)$", re.MULTILINE)


def read_image_dimensions(path: Path) -> Optional[Tuple[int, int]]:
    """Read (width, height) from PNG, WebP, or JPEG headers using stdlib only."""
    try:
        with path.open("rb") as fh:
            head = fh.read(32)
            if len(head) < 24:
                return None

            # PNG: 8-byte signature + IHDR chunk (width, height at bytes 16..24)
            if head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
                w, h = struct.unpack(">II", head[16:24])
                return int(w), int(h)

            # WebP: RIFF....WEBP + VP8 / VP8L / VP8X
            if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
                chunk = head[12:16]
                if chunk == b"VP8X" and len(head) >= 30:
                    w = 1 + int.from_bytes(head[24:27], "little")
                    h = 1 + int.from_bytes(head[27:30], "little")
                    return w, h
                if chunk == b"VP8L" and len(head) >= 25:
                    bits = struct.unpack("<I", head[21:25])[0]
                    w = (bits & 0x3FFF) + 1
                    h = ((bits >> 14) & 0x3FFF) + 1
                    return w, h
                if chunk == b"VP8 " and len(head) >= 30:
                    w = struct.unpack("<H", head[26:28])[0] & 0x3FFF
                    h = struct.unpack("<H", head[28:30])[0] & 0x3FFF
                    return w, h

            # JPEG: scan SOF0..SOF2 markers
            if head[:2] == b"\xff\xd8":
                fh.seek(2)
                while True:
                    byte = fh.read(1)
                    if not byte:
                        return None
                    while byte != b"\xff":
                        byte = fh.read(1)
                        if not byte:
                            return None
                    marker = fh.read(1)
                    while marker == b"\xff":
                        marker = fh.read(1)
                    if not marker:
                        return None
                    m = marker[0]
                    if m in (0xC0, 0xC1, 0xC2, 0xC3):
                        seg = fh.read(7)
                        if len(seg) < 7:
                            return None
                        h, w = struct.unpack(">HH", seg[3:7])
                        return int(w), int(h)
                    length_bytes = fh.read(2)
                    if len(length_bytes) < 2:
                        return None
                    seg_len = struct.unpack(">H", length_bytes)[0]
                    if seg_len < 2:
                        return None
                    fh.seek(seg_len - 2, os.SEEK_CUR)
    except OSError:
        return None
    return None


def _is_whitelisted(rel_posix: str, extra_skip: List[str]) -> Optional[str]:
    norm = "/" + rel_posix.replace("\\", "/").lower().lstrip("/")
    for token in (*DEFAULT_SKIP_TOKENS, *(t.lower() for t in extra_skip)):
        if token and token in norm:
            return token
    return None


def _estimate_rgba8_bytes(w: int, h: int) -> int:
    return w * h * 4


def _process_import_file(
    import_path: Path,
    project_root: Path,
    min_px: int,
    mipmap_px: int,
    apply_changes: bool,
    extra_skip: List[str],
) -> Dict[str, Any]:
    rel_import = import_path.relative_to(project_root).as_posix()
    text = import_path.read_text(encoding="utf-8", errors="replace")

    imp_match = IMPORTER_RE.search(text)
    if not imp_match or imp_match.group(1) != "texture":
        return {"path": rel_import, "status": "skipped", "reason": "non_texture_importer"}

    src_match = SOURCE_FILE_RE.search(text)
    if not src_match:
        return {"path": rel_import, "status": "skipped", "reason": "missing_source_file"}

    src_rel = src_match.group(1)
    wl_hit = _is_whitelisted(src_rel, extra_skip)
    if wl_hit:
        return {
            "path": rel_import,
            "source": src_rel,
            "status": "skipped",
            "reason": f"whitelist:{wl_hit}",
        }

    src_path = project_root / src_rel
    dims = read_image_dimensions(src_path)
    if dims is None:
        return {
            "path": rel_import,
            "source": src_rel,
            "status": "skipped",
            "reason": "unreadable_dimensions",
        }

    w, h = dims
    max_dim = max(w, h)
    if max_dim < min_px:
        return {
            "path": rel_import,
            "source": src_rel,
            "dimensions": [w, h],
            "status": "skipped",
            "reason": f"below_min_px({max_dim}<{min_px})",
        }

    new_text = text
    changes: List[str] = []

    comp_match = COMPRESS_MODE_RE.search(new_text)
    current_mode = int(comp_match.group(2)) if comp_match else None
    if current_mode == 0:
        new_text = COMPRESS_MODE_RE.sub(r"\g<1>2", new_text, count=1)
        changes.append("compress/mode:0->2")

    mip_match = MIPMAPS_RE.search(new_text)
    if max_dim > mipmap_px and mip_match and mip_match.group(2) == "false":
        new_text = MIPMAPS_RE.sub(r"\g<1>true", new_text, count=1)
        changes.append("mipmaps/generate:false->true")

    if not changes:
        return {
            "path": rel_import,
            "source": src_rel,
            "dimensions": [w, h],
            "status": "unchanged",
        }

    # VRAM Compressed (BPTC/ETC2/ASTC) typically uses ~1 byte/pixel vs 4 bytes/pixel RGBA8 (~75% saved).
    est_before = _estimate_rgba8_bytes(w, h)
    est_saved = int(est_before * 0.75) if "compress/mode:0->2" in changes else 0

    if apply_changes:
        import_path.write_text(new_text, encoding="utf-8", newline="\n")

    return {
        "path": rel_import,
        "source": src_rel,
        "dimensions": [w, h],
        "status": "modified" if apply_changes else "would_modify",
        "changes": changes,
        "estimated_vram_saved_bytes": est_saved,
    }


def optimize_imports(
    root: Path,
    min_px: int = 512,
    mipmap_px: int = 1024,
    apply_changes: bool = False,
    extra_skip: Optional[List[str]] = None,
) -> Dict[str, Any]:
    project_root = root.resolve()
    if not project_root.is_dir():
        return {"ok": False, "error": f"Root directory not found: {project_root}"}

    skip_list = extra_skip or []
    results: List[Dict[str, Any]] = []
    for dirpath, dirs, files in os.walk(project_root):
        dirs[:] = sorted(d for d in dirs if d not in IGNORED_DIRS and not d.startswith("."))
        for fname in sorted(files):
            if fname.endswith(".import"):
                p = Path(dirpath) / fname
                results.append(
                    _process_import_file(
                        import_path=p,
                        project_root=project_root,
                        min_px=min_px,
                        mipmap_px=mipmap_px,
                        apply_changes=apply_changes,
                        extra_skip=skip_list,
                    )
                )

    modified = [r for r in results if r["status"] in ("modified", "would_modify")]
    skipped = [r for r in results if r["status"] == "skipped"]
    unchanged = [r for r in results if r["status"] == "unchanged"]
    total_saved = sum(r.get("estimated_vram_saved_bytes", 0) for r in modified)

    return {
        "ok": True,
        "mode": "apply" if apply_changes else "dry_run",
        "root": str(project_root),
        "min_px": min_px,
        "mipmap_px": mipmap_px,
        "scanned_imports": len(results),
        "changed_count": len(modified),
        "unchanged_count": len(unchanged),
        "skipped_count": len(skipped),
        "estimated_vram_saved_bytes": total_saved,
        "estimated_vram_saved_mb": round(total_saved / (1024 * 1024), 2),
        "changed": modified,
        "skipped": skipped,
    }


def _make_mock_png(width: int, height: int) -> bytes:
    """Create a minimal valid PNG header containing IHDR width/height."""
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    ihdr = struct.pack(">I", len(ihdr_data)) + b"IHDR" + ihdr_data + b"\x00\x00\x00\x00"
    return sig + ihdr


def _make_mock_import(res_rel: str, compress_mode: int = 0, mipmaps: str = "false") -> str:
    return (
        "[remap]\n\n"
        'importer="texture"\n'
        'type="CompressedTexture2D"\n\n'
        "[deps]\n\n"
        f'source_file="res://{res_rel}"\n\n'
        "[params]\n\n"
        f"compress/mode={compress_mode}\n"
        "compress/high_quality=false\n"
        f"mipmaps/generate={mipmaps}\n"
        "mipmaps/limit=-1\n"
    )


def _run_self_test() -> int:
    tmp_dir = Path(tempfile.mkdtemp(prefix="gsk_vram_opt_test_"))
    try:
        (tmp_dir / "assets" / "backgrounds").mkdir(parents=True)
        (tmp_dir / "assets" / "ui").mkdir(parents=True)

        # 1. Large 2048x1024 backdrop -> should upgrade compress/mode=2 AND mipmaps/generate=true
        bg_rel = "assets/backgrounds/arena_bg.png"
        (tmp_dir / bg_rel).write_bytes(_make_mock_png(2048, 1024))
        bg_imp = tmp_dir / (bg_rel + ".import")
        bg_imp.write_text(_make_mock_import(bg_rel, 0, "false"), encoding="utf-8")

        # 2. UI icon 1024x1024 -> should be skipped by UI whitelist
        ui_rel = "assets/ui/button_frame.png"
        (tmp_dir / ui_rel).write_bytes(_make_mock_png(1024, 1024))
        ui_imp = tmp_dir / (ui_rel + ".import")
        ui_imp.write_text(_make_mock_import(ui_rel, 0, "false"), encoding="utf-8")

        # Dry-run verification: must report 1 change and NOT mutate disk
        dry = optimize_imports(tmp_dir, min_px=512, mipmap_px=1024, apply_changes=False)
        assert dry["ok"] is True, dry
        assert dry["mode"] == "dry_run"
        assert dry["changed_count"] == 1, dry
        assert dry["skipped_count"] == 1, dry
        assert "compress/mode=0" in bg_imp.read_text(encoding="utf-8")

        # Apply verification: must mutate bg_imp and keep ui_imp untouched
        applied = optimize_imports(tmp_dir, min_px=512, mipmap_px=1024, apply_changes=True)
        assert applied["ok"] is True, applied
        assert applied["mode"] == "apply"
        assert applied["changed_count"] == 1, applied
        bg_after = bg_imp.read_text(encoding="utf-8")
        assert "compress/mode=2" in bg_after, bg_after
        assert "mipmaps/generate=true" in bg_after, bg_after
        assert "compress/mode=0" in ui_imp.read_text(encoding="utf-8")

        # Second apply must be idempotent (0 changes)
        second = optimize_imports(tmp_dir, min_px=512, mipmap_px=1024, apply_changes=True)
        assert second["changed_count"] == 0, second

        print(
            json.dumps(
                {
                    "self_test": "PASS",
                    "dry_run_changed": dry["changed_count"],
                    "apply_changed": applied["changed_count"],
                    "idempotent_recheck": second["changed_count"],
                    "estimated_vram_saved_mb": applied["estimated_vram_saved_mb"],
                }
            )
        )
        return 0
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Optimize Godot 4 .import files for VRAM compression and mipmaps."
    )
    parser.add_argument("--root", default=".", help="Godot project root directory")
    parser.add_argument(
        "--min-px",
        type=int,
        default=512,
        help="Minimum max(width, height) to enable VRAM compression (default: 512)",
    )
    parser.add_argument(
        "--mipmap-px",
        type=int,
        default=1024,
        help="Dimension threshold above which mipmaps/generate=true is enabled (default: 1024)",
    )
    parser.add_argument(
        "--exclude",
        nargs="*",
        default=[],
        help="Additional path substrings to whitelist/skip",
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--dry-run",
        action="store_true",
        help="Report planned .import changes without modifying files (default)",
    )
    mode_group.add_argument(
        "--apply",
        action="store_true",
        help="Write optimized compress/mode and mipmaps/generate values to .import files",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON summary")
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run built-in dry-run and apply verification test",
    )
    args = parser.parse_args()

    if args.self_test:
        return _run_self_test()

    report = optimize_imports(
        root=Path(args.root),
        min_px=args.min_px,
        mipmap_px=args.mipmap_px,
        apply_changes=bool(args.apply),
        extra_skip=args.exclude,
    )

    if args.json or not report.get("ok"):
        print(json.dumps(report, ensure_ascii=False))
    else:
        print(
            f"[{report['mode'].upper()}] Scanned {report['scanned_imports']} .import files | "
            f"Changed: {report['changed_count']} | Skipped: {report['skipped_count']} | "
            f"Est. VRAM saved: {report['estimated_vram_saved_mb']} MB"
        )
        for item in report["changed"]:
            print(f"  - {item['source']} ({item['dimensions'][0]}x{item['dimensions'][1]}): {', '.join(item['changes'])}")

    return 0 if report.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
