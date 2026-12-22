#!/usr/bin/env python3
"""Games Academy Build & Export Hygiene Auditor (Python 3.10+ stdlib only).

Scans a game build/export directory before public release or store submission:
  1. Forbidden directories (_Source, workplace, .git, .godot, raw_assets, etc.)
  2. Leaked source, backup, or secret files (.env, .blend, .bak, *.keystore, *.jks, *secret*, etc.)
  3. Hardcoded API key, private key, encryption key, or debug unlock patterns in text files
  4. Regional license conflicts in *manifest*.json (`blocked_regions` vs `--target-regions`)

Usage:
  python scripts/build_hygiene_audit.py --root build/release --target-regions US,EU,UK,JP --json
  python scripts/build_hygiene_audit.py --self-test
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

FORBIDDEN_DIRS: Set[str] = {
    "_source",
    "workplace",
    ".git",
    ".godot",
    ".vscode",
    ".idea",
    "raw_assets",
    "__pycache__",
    "profiles",
    "cookies",
}

FORBIDDEN_EXTENSIONS: Set[str] = {
    ".blend",
    ".blend1",
    ".bak",
    ".psd",
    ".kra",
    ".xcf",
    ".keystore",
    ".jks",
    ".p12",
    ".pfx",
    ".pem",
    ".key",
    ".session",
}

FORBIDDEN_FILENAME_PATTERNS: Tuple[str, ...] = (
    ".env",
    ".env.*",
    "*secret*",
    "*credentials*",
    "id_rsa",
    "id_ed25519",
    "*.sqlite-journal",
    "work_suite.local.json",
)

TEXT_SCAN_EXTENSIONS: Set[str] = {
    ".gd",
    ".cs",
    ".py",
    ".js",
    ".ts",
    ".mjs",
    ".cjs",
    ".json",
    ".cfg",
    ".ini",
    ".toml",
    ".yaml",
    ".yml",
    ".tres",
    ".tscn",
    ".xml",
    ".html",
    ".txt",
    ".md",
    ".sh",
    ".ps1",
    ".properties",
    ".gradle",
}

MAX_TEXT_SCAN_BYTES = 2 * 1024 * 1024  # 2 MiB safety cap per file

SECRET_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b")),
    ("openai_or_stripe_key", re.compile(r"\bsk-(?:live|test|proj)?-?[A-Za-z0-9]{20,}\b")),
    ("github_pat", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("private_key_block", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----")),
    (
        "godot_aes256_key_literal",
        re.compile(r"SCRIPT_AES256_ENCRYPTION_KEY\s*[:=]\s*['\"]?[0-9a-fA-F]{64}['\"]?"),
    ),
    (
        "debug_unlock_flag",
        re.compile(r"\b(?:DEBUG_UNLOCK_ALL|GOD_MODE_ENABLED|BYPASS_AUTH|SKIP_IAP_VERIFY)\s*[:=]\s*(?:true|1)\b", re.IGNORECASE),
    ),
)


def _normalize_regions(raw: Optional[str]) -> Set[str]:
    if not raw:
        return set()
    tokens = {part.strip().upper() for part in raw.split(",") if part.strip()}
    if "GLOBAL" in tokens or "WORLDWIDE" in tokens:
        tokens.update({"US", "EU", "UK", "KR", "JP", "CN", "SEA"})
    return tokens


def _match_filename(name: str) -> Optional[str]:
    lower = name.lower()
    for pat in FORBIDDEN_FILENAME_PATTERNS:
        if fnmatch.fnmatch(lower, pat):
            return pat
    _, ext = os.path.splitext(lower)
    if ext in FORBIDDEN_EXTENSIONS:
        return f"*{ext}"
    return None


def _collect_blocked_region_entries(data: Any, prefix: str = "") -> List[Tuple[str, List[str]]]:
    found: List[Tuple[str, List[str]]] = []
    if isinstance(data, dict):
        br = data.get("blocked_regions")
        if isinstance(br, list) and br:
            label = str(data.get("id") or data.get("path") or data.get("name") or prefix or "root")
            regions = [str(r).strip().upper() for r in br if str(r).strip()]
            if regions:
                found.append((label, regions))
        for key, val in data.items():
            if key == "blocked_regions":
                continue
            if isinstance(val, (dict, list)):
                child_prefix = f"{prefix}.{key}" if prefix else str(key)
                found.extend(_collect_blocked_region_entries(val, child_prefix))
    elif isinstance(data, list):
        for idx, item in enumerate(data):
            if isinstance(item, (dict, list)):
                found.extend(_collect_blocked_region_entries(item, f"{prefix}[{idx}]"))
    return found


def _scan_manifest_regions(
    manifest_path: Path, rel_path: str, target_regions: Set[str]
) -> List[Dict[str, Any]]:
    violations: List[Dict[str, Any]] = []
    if not target_regions:
        return violations
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        violations.append(
            {
                "category": "manifest_parse_error",
                "severity": "high",
                "path": rel_path,
                "detail": f"Invalid JSON in manifest: {exc}",
            }
        )
        return violations

    for asset_label, blocked in _collect_blocked_region_entries(payload):
        overlap = sorted(target_regions.intersection(blocked))
        if overlap:
            violations.append(
                {
                    "category": "regional_license_conflict",
                    "severity": "critical",
                    "path": rel_path,
                    "asset": asset_label,
                    "blocked_regions": blocked,
                    "conflicting_regions": overlap,
                    "detail": (
                        f"Asset '{asset_label}' is blocked in {overlap} "
                        f"(manifest blocked_regions={blocked})."
                    ),
                }
            )
    return violations


def _scan_text_secrets(file_path: Path, rel_path: str) -> List[Dict[str, Any]]:
    violations: List[Dict[str, Any]] = []
    try:
        size = file_path.stat().st_size
        if size == 0 or size > MAX_TEXT_SCAN_BYTES:
            return violations
        raw = file_path.read_bytes()
        if b"\x00" in raw[:4096]:
            return violations
        text = raw.decode("utf-8", errors="ignore")
    except OSError:
        return violations

    for line_no, line in enumerate(text.splitlines(), start=1):
        for rule_name, regex in SECRET_PATTERNS:
            if regex.search(line):
                violations.append(
                    {
                        "category": "secret_or_debug_pattern",
                        "severity": "critical",
                        "path": rel_path,
                        "line": line_no,
                        "rule": rule_name,
                        "detail": f"Matched forbidden pattern '{rule_name}' at line {line_no}.",
                    }
                )
    return violations


def audit_directory(root: Path, target_regions: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    root = root.resolve()
    if not root.exists() or not root.is_dir():
        return {
            "ok": False,
            "error": f"Root directory does not exist: {root}",
            "violations": [],
        }

    region_set = {r.strip().upper() for r in (target_regions or []) if r.strip()}
    violations: List[Dict[str, Any]] = []
    files_scanned = 0
    dirs_scanned = 0

    for current_dir, dirnames, filenames in os.walk(root):
        cur_path = Path(current_dir)
        dirs_scanned += 1

        kept_dirs: List[str] = []
        for dname in sorted(dirnames):
            rel_dir = (cur_path / dname).relative_to(root).as_posix()
            if dname.lower() in FORBIDDEN_DIRS:
                violations.append(
                    {
                        "category": "forbidden_directory",
                        "severity": "high",
                        "path": rel_dir,
                        "detail": f"Forbidden non-release directory '{dname}' present in export tree.",
                    }
                )
                # Prune descending into forbidden directory to avoid noise
                continue
            kept_dirs.append(dname)
        dirnames[:] = kept_dirs

        for fname in sorted(filenames):
            fpath = cur_path / fname
            rel_file = fpath.relative_to(root).as_posix()
            files_scanned += 1

            matched_pat = _match_filename(fname)
            if matched_pat:
                violations.append(
                    {
                        "category": "forbidden_file",
                        "severity": "critical",
                        "path": rel_file,
                        "pattern": matched_pat,
                        "detail": f"Forbidden source/backup/secret file matching '{matched_pat}'.",
                    }
                )

            if fnmatch.fnmatch(fname.lower(), "*manifest*.json"):
                violations.extend(_scan_manifest_regions(fpath, rel_file, region_set))

            ext = fpath.suffix.lower()
            if ext in TEXT_SCAN_EXTENSIONS or fname.lower().startswith(".env"):
                violations.extend(_scan_text_secrets(fpath, rel_file))

    summary_by_category: Dict[str, int] = {}
    for v in violations:
        cat = v["category"]
        summary_by_category[cat] = summary_by_category.get(cat, 0) + 1

    return {
        "ok": len(violations) == 0,
        "root": str(root),
        "target_regions": sorted(region_set),
        "dirs_scanned": dirs_scanned,
        "files_scanned": files_scanned,
        "violation_count": len(violations),
        "summary_by_category": summary_by_category,
        "violations": violations,
    }


def _self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="gsk_hygiene_test_") as tmp:
        tmp_path = Path(tmp)

        # Case 1: Clean release tree must PASS
        clean_dir = tmp_path / "clean_build"
        (clean_dir / "assets").mkdir(parents=True)
        (clean_dir / "game.pck").write_bytes(b"GDPC_ENCRYPTED_STUB")
        (clean_dir / "assets" / "manifest.json").write_text(
            json.dumps(
                {
                    "assets": [
                        {
                            "id": "hero_trellis",
                            "license": "MIT",
                            "blocked_regions": [],
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        (clean_dir / "assets" / "asset_manifest.json").write_text(
            json.dumps(
                {
                    "assets": [
                        {
                            "id": "ui_panel_9slice",
                            "license": "CC0",
                            "blocked_regions": [],
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        clean_report = audit_directory(clean_dir, ["US", "EU", "UK", "KR"])
        assert clean_report["ok"] is True, f"Expected clean build to pass: {clean_report}"
        assert clean_report["violation_count"] == 0

        # Case 2: Dirty release tree must detect all 4 violation categories (including asset_manifest.json & audio_manifest.json)
        dirty_dir = tmp_path / "dirty_build"
        (dirty_dir / "_Source").mkdir(parents=True)
        (dirty_dir / "_Source" / "raw.psd").write_bytes(b"PSD")
        (dirty_dir / "workplace").mkdir(parents=True)
        (dirty_dir / "assets").mkdir(parents=True)
        (dirty_dir / ".env").write_text("API_TOKEN=placeholder\n", encoding="utf-8")
        (dirty_dir / "release.keystore").write_bytes(b"KEYSTORE")
        (dirty_dir / "hero.blend").write_bytes(b"BLENDER")
        (dirty_dir / "config.gd").write_text(
            'const KEY = "AIzaSyA12345678901234567890123456789012"\n'
            "const DEBUG_UNLOCK_ALL = true\n",
            encoding="utf-8",
        )
        (dirty_dir / "assets" / "manifest.json").write_text(
            json.dumps(
                {
                    "assets": [
                        {
                            "id": "boss_restricted_3d",
                            "license": "Regional-Restricted",
                            "blocked_regions": ["EU", "UK", "KR"],
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        (dirty_dir / "assets" / "asset_manifest.json").write_text(
            json.dumps(
                {
                    "assets": [
                        {
                            "id": "npc_regional_mesh",
                            "license": "Regional-Restricted",
                            "blocked_regions": ["KR"],
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        (dirty_dir / "assets" / "audio_manifest.json").write_text(
            json.dumps(
                {
                    "tracks": [
                        {
                            "id": "bgm_restricted",
                            "blocked_regions": ["EU"],
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        dirty_report = audit_directory(dirty_dir, ["US", "EU", "KR"])
        assert dirty_report["ok"] is False, "Expected dirty build to fail"
        cats = dirty_report["summary_by_category"]
        assert cats.get("forbidden_directory", 0) >= 2, f"Missing forbidden_directory: {cats}"
        assert cats.get("forbidden_file", 0) >= 3, f"Missing forbidden_file: {cats}"
        assert cats.get("secret_or_debug_pattern", 0) >= 2, f"Missing secret_or_debug_pattern: {cats}"
        assert cats.get("regional_license_conflict", 0) == 3, f"Expected 3 regional_license_conflict hits across *manifest*.json: {cats}"

    print(
        json.dumps(
            {
                "self_test": "PASS",
                "clean_violations": clean_report["violation_count"],
                "dirty_violations_caught": dirty_report["violation_count"],
                "categories_verified": sorted(dirty_report["summary_by_category"].keys()),
            }
        )
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit a game build/export directory for leaked files, secrets, and regional license conflicts."
    )
    parser.add_argument("--root", help="Path to build/export directory to audit")
    parser.add_argument(
        "--target-regions",
        default="",
        help="Comma-separated ISO target regions (e.g. US,EU,UK,KR,JP or GLOBAL)",
    )
    parser.add_argument("--json", action="store_true", help="Output compact JSON report")
    parser.add_argument("--self-test", action="store_true", help="Run built-in verification test suite")
    args = parser.parse_args()

    if args.self_test:
        return _self_test()

    if not args.root:
        parser.error("--root is required unless --self-test is specified.")

    regions = _normalize_regions(args.target_regions)
    report = audit_directory(Path(args.root), regions)

    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        status = "PASS" if report["ok"] else "FAIL"
        print(f"Build Hygiene Audit: {status} ({report['violation_count']} violations)")
        print(f"Root: {report.get('root')} | Files scanned: {report.get('files_scanned', 0)}")
        for v in report.get("violations", []):
            print(f"  [{v['severity'].upper()}] ({v['category']}) {v['path']}: {v['detail']}")

    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
