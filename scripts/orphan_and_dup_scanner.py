#!/usr/bin/env python3
"""Games Academy Orphan Asset & Exact SHA-256 Duplicate Scanner (stdlib-only).

Scans a game project to detect:
  1. Unreferenced (orphan) asset files in the assets directory.
  2. Exact byte-for-byte duplicate assets grouped by SHA-256 hash.

Safety guarantee:
  This tool is strictly READ-ONLY. It NEVER deletes, moves, or mutates project files.
  Review its JSON report before moving confirmed orphans to the OS recycle bin or
  consolidating duplicate references.

Usage:
  python scripts/orphan_and_dup_scanner.py --root . --json
  python scripts/orphan_and_dup_scanner.py --root ./my_game --assets-dir assets --code-dirs scripts scenes data --json
  python scripts/orphan_and_dup_scanner.py --self-test
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Set, Tuple

CODE_EXTENSIONS: Set[str] = {
    ".gd",
    ".tscn",
    ".tres",
    ".json",
    ".js",
    ".ts",
    ".html",
    ".css",
    ".cfg",
    ".godot",
}

ASSET_EXTENSIONS: Set[str] = {
    ".png",
    ".webp",
    ".jpg",
    ".jpeg",
    ".bmp",
    ".svg",
    ".ogg",
    ".wav",
    ".mp3",
    ".glb",
    ".gltf",
    ".obj",
    ".fbx",
    ".ttf",
    ".otf",
    ".woff2",
    ".gdshader",
    ".shader",
}

IGNORED_DIRS: Set[str] = {
    ".git",
    ".godot",
    ".import",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "build",
    "dist",
    "export",
}

# Extracts quoted paths or bare path-like tokens ending with a known asset extension.
STRING_LITERAL_RE = re.compile(r"""["']([^"'\r\n]{2,260})["']""")
EXT_GROUP = "|".join(re.escape(ext.lstrip(".")) for ext in sorted(ASSET_EXTENSIONS))
PATH_TOKEN_RE = re.compile(
    rf"""([A-Za-z0-9_./\\-]+\.(?:{EXT_GROUP}))\b""",
    re.IGNORECASE,
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _iter_files(base: Path, allowed_exts: Set[str]) -> Iterable[Path]:
    if not base.exists():
        return
    for root, dirs, files in os.walk(base):
        dirs[:] = sorted(d for d in dirs if d not in IGNORED_DIRS and not d.startswith("."))
        for fname in sorted(files):
            p = Path(root) / fname
            if p.suffix.lower() in allowed_exts:
                yield p


def _normalize_ref(token: str) -> str:
    cleaned = token.strip().replace("\\", "/")
    if cleaned.startswith("res://"):
        cleaned = cleaned[6:]
    elif cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned.lstrip("/").lower()


def build_reference_index(
    project_root: Path,
    code_dirs: List[str] | None = None,
) -> Tuple[Set[str], Set[str], int]:
    """Build sets of referenced relative paths and basenames from code/scene/data files."""
    referenced_paths: Set[str] = set()
    referenced_names: Set[str] = set()
    scanned_code_files = 0

    search_roots: List[Path] = []
    if code_dirs:
        for d in code_dirs:
            cand = (project_root / d).resolve()
            if cand.exists():
                search_roots.append(cand)
        # Also include root-level config files (e.g. project.godot, manifest.json)
        for root_file in project_root.iterdir():
            if root_file.is_file() and root_file.suffix.lower() in CODE_EXTENSIONS:
                search_roots.append(root_file)
    else:
        search_roots.append(project_root.resolve())

    seen_files: Set[Path] = set()
    for target in search_roots:
        file_iter = [target] if target.is_file() else _iter_files(target, CODE_EXTENSIONS)
        for path in file_iter:
            resolved = path.resolve()
            if resolved in seen_files:
                continue
            seen_files.add(resolved)
            scanned_code_files += 1
            try:
                text = resolved.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue

            for match in STRING_LITERAL_RE.findall(text):
                norm = _normalize_ref(match)
                if not norm:
                    continue
                referenced_paths.add(norm)
                referenced_names.add(Path(norm).name)

            for match in PATH_TOKEN_RE.findall(text):
                norm = _normalize_ref(match)
                if not norm:
                    continue
                referenced_paths.add(norm)
                referenced_names.add(Path(norm).name)

    return referenced_paths, referenced_names, scanned_code_files


def _is_referenced(
    rel_posix: str,
    rel_from_assets: str,
    basename: str,
    stem: str,
    referenced_paths: Set[str],
    referenced_names: Set[str],
) -> bool:
    rel_low = rel_posix.lower()
    sub_low = rel_from_assets.lower()
    name_low = basename.lower()
    stem_low = stem.lower()

    if rel_low in referenced_paths or sub_low in referenced_paths:
        return True
    if name_low in referenced_names:
        return True
    # Support manifest/code keys that omit the extension (e.g. Art.tex("hero_idle"))
    if stem_low in referenced_paths or stem_low in referenced_names:
        return True
    # Suffix match for partial relative paths like "sprites/hero.png" inside "assets/sprites/hero.png"
    for ref in referenced_paths:
        if len(ref) >= 5 and (rel_low.endswith("/" + ref) or sub_low.endswith("/" + ref)):
            return True
    return False


def scan_project(
    root: Path,
    assets_dir: str = "assets",
    code_dirs: List[str] | None = None,
) -> Dict[str, Any]:
    project_root = root.resolve()
    assets_root = (project_root / assets_dir).resolve()

    if not project_root.is_dir():
        return {"ok": False, "error": f"Project root does not exist: {project_root}"}
    if not assets_root.is_dir():
        return {
            "ok": False,
            "error": f"Assets directory does not exist: {assets_root}",
            "root": str(project_root),
        }

    ref_paths, ref_names, scanned_code_files = build_reference_index(project_root, code_dirs)

    assets: List[Path] = list(_iter_files(assets_root, ASSET_EXTENSIONS))
    orphans: List[Dict[str, Any]] = []
    hash_groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    total_asset_bytes = 0

    for asset in assets:
        size = asset.stat().st_size
        total_asset_bytes += size
        rel_posix = asset.relative_to(project_root).as_posix()
        rel_assets = asset.relative_to(assets_root).as_posix()
        digest = _sha256_file(asset)

        entry = {
            "path": rel_posix,
            "size_bytes": size,
            "sha256": digest,
        }
        hash_groups[digest].append(entry)

        if not _is_referenced(
            rel_posix=rel_posix,
            rel_from_assets=rel_assets,
            basename=asset.name,
            stem=asset.stem,
            referenced_paths=ref_paths,
            referenced_names=ref_names,
        ):
            orphans.append(entry)

    duplicate_groups: List[Dict[str, Any]] = []
    wasted_dup_bytes = 0
    for digest, group in sorted(hash_groups.items()):
        if len(group) > 1:
            sorted_group = sorted(group, key=lambda item: (len(item["path"]), item["path"]))
            size_each = sorted_group[0]["size_bytes"]
            wasted = size_each * (len(sorted_group) - 1)
            wasted_dup_bytes += wasted
            duplicate_groups.append(
                {
                    "sha256": digest,
                    "count": len(sorted_group),
                    "size_bytes_each": size_each,
                    "wasted_bytes": wasted,
                    "canonical_keep": sorted_group[0]["path"],
                    "duplicates": [g["path"] for g in sorted_group[1:]],
                    "all_paths": [g["path"] for g in sorted_group],
                }
            )

    orphan_bytes = sum(item["size_bytes"] for item in orphans)

    return {
        "ok": True,
        "read_only": True,
        "root": str(project_root),
        "assets_dir": assets_dir,
        "scanned_code_files": scanned_code_files,
        "scanned_asset_files": len(assets),
        "total_asset_bytes": total_asset_bytes,
        "orphan_count": len(orphans),
        "orphan_bytes": orphan_bytes,
        "orphans": orphans,
        "duplicate_group_count": len(duplicate_groups),
        "duplicate_wasted_bytes": wasted_dup_bytes,
        "duplicate_groups": duplicate_groups,
    }


def _run_self_test() -> int:
    tmp_dir = Path(tempfile.mkdtemp(prefix="gsk_orphan_scan_test_"))
    try:
        assets = tmp_dir / "assets"
        scripts = tmp_dir / "scripts"
        scenes = tmp_dir / "scenes"
        (assets / "sprites").mkdir(parents=True)
        (assets / "audio").mkdir(parents=True)
        scripts.mkdir(parents=True)
        scenes.mkdir(parents=True)

        # Used asset + exact duplicate copy referenced elsewhere
        shared_bytes = b"\x89PNG\r\n\x1a\n" + b"HERO_PAYLOAD_DATA" * 16
        (assets / "sprites" / "hero.png").write_bytes(shared_bytes)
        (assets / "sprites" / "hero_copy.png").write_bytes(shared_bytes)

        # Truly unreferenced orphan asset
        orphan_bytes = b"\x89PNG\r\n\x1a\n" + b"UNUSED_ORPHAN_SPRITE" * 10
        (assets / "sprites" / "unused_legacy.png").write_bytes(orphan_bytes)

        # Referenced audio asset
        (assets / "audio" / "click.ogg").write_bytes(b"OggS" + b"\x00" * 32)

        # Code & scene references
        (scripts / "player.gd").write_text(
            'const HERO := preload("res://assets/sprites/hero.png")\n'
            'const UI_CLICK := "res://assets/audio/click.ogg"\n',
            encoding="utf-8",
        )
        (scenes / "hud.tscn").write_text(
            '[ext_resource type="Texture2D" path="res://assets/sprites/hero_copy.png" id="1"]\n',
            encoding="utf-8",
        )

        report = scan_project(tmp_dir, assets_dir="assets", code_dirs=["scripts", "scenes"])
        assert report["ok"] is True, report
        assert report["read_only"] is True
        assert report["scanned_asset_files"] == 4, report
        assert report["orphan_count"] == 1, report
        assert report["orphans"][0]["path"] == "assets/sprites/unused_legacy.png", report
        assert report["duplicate_group_count"] == 1, report
        assert report["duplicate_groups"][0]["count"] == 2, report
        # Verify scanner never deleted the orphan
        assert (assets / "sprites" / "unused_legacy.png").is_file()

        print(
            json.dumps(
                {
                    "self_test": "PASS",
                    "orphan_detected": report["orphans"][0]["path"],
                    "duplicate_group": report["duplicate_groups"][0]["all_paths"],
                    "read_only_verified": True,
                }
            )
        )
        return 0
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Read-only orphan asset and SHA-256 duplicate scanner for game projects."
    )
    parser.add_argument("--root", default=".", help="Project root directory (default: current dir)")
    parser.add_argument(
        "--assets-dir",
        default="assets",
        help="Assets directory relative to --root (default: assets)",
    )
    parser.add_argument(
        "--code-dirs",
        nargs="*",
        default=None,
        help="Optional code/scene/data subdirectories to scan for references (default: whole --root)",
    )
    parser.add_argument("--json", action="store_true", help="Emit compact JSON output")
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run built-in verification test on a temporary mock project",
    )
    args = parser.parse_args()

    if args.self_test:
        return _run_self_test()

    report = scan_project(Path(args.root), assets_dir=args.assets_dir, code_dirs=args.code_dirs)
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        if not report.get("ok"):
            print(f"ERROR: {report.get('error')}", file=sys.stderr)
            return 2
        print(f"Scanned {report['scanned_asset_files']} assets across {report['scanned_code_files']} code/data files.")
        print(f"Orphans: {report['orphan_count']} ({report['orphan_bytes']} bytes)")
        for item in report["orphans"]:
            print(f"  [ORPHAN] {item['path']} ({item['size_bytes']} B)")
        print(
            f"Duplicate groups: {report['duplicate_group_count']} "
            f"(wasted {report['duplicate_wasted_bytes']} bytes)"
        )
        for grp in report["duplicate_groups"]:
            print(f"  [DUP x{grp['count']}] keep={grp['canonical_keep']} dups={grp['duplicates']}")
    return 0 if report.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
