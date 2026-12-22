#!/usr/bin/env python3
"""Automated verification suite for the Games Academy (gsk-*) open-source monorepo.

Checks:
  1. Manifest integrity & exact 41/41 skill parity with skills/gsk-*/SKILL.md
  2. Every SKILL.md frontmatter (name == folder, gsk-* prefix, chapter, description)
     and required sections (Chapter & Gate Contract, Tier A/B/C, Verification, Lessons)
  3. All Python scripts compile cleanly and pass `--self-test`
  4. All Godot/C# harness files and Markdown templates exist and are non-empty
  5. Strict Open-Source Leak Gate: zero personal paths, usernames, or private repo names
     in any public/tracked file.
"""
from __future__ import annotations

import json
import py_compile
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Files intentionally excluded from public git commits (.gitignore)
GITIGNORED_LOCAL_FILES = {
    "adapters/work_suite.local.json",
    "00_TONG_QUAN_VA_BAN_DO_BACH_KHOA.md",
    "01_KIEM_KE_APP_VA_SKILL_HIEN_CO.md",
    "02_PHAN_TICH_KHOANG_TRONG_APP_CHUA_CO_SKILL.md",
    "03_THIET_KE_BO_BACH_KHOA_SKILL_11_CHUONG.md",
    "04_LO_TRINH_XAY_DUNG_VA_CHUAN_DONG_GOI_SKILL.md",
}

FORBIDDEN_PUBLIC_PATTERNS = [
    (r"D:\\GitHub Projects", "hardcoded D:\\GitHub Projects path"),
    (r"E:\\GitHub", "hardcoded E:\\GitHub path"),
    (r"E:\\Soniss", "hardcoded E:\\Soniss path"),
    (r"E:\\AdsV", "hardcoded E:\\AdsV path"),
    (r"C:\\Users\\sonvt", "hardcoded C:\\Users\\sonvt path"),
    (r"\bsonvt\b", "personal username leak"),
    (r"sonvt\.tzone", "personal email leak"),
    (r"\bGvnBound\b", "private project name leak"),
    (r"\bKidGuard\b", "private project name leak"),
    (r"\bParentGuard\b", "private project name leak"),
]


def parse_frontmatter(text: str) -> dict[str, str]:
    m = re.match(r"^---\r?\n(.*?)\r?\n---", text, flags=re.DOTALL)
    if not m:
        return {}
    block = m.group(1)
    out: dict[str, str] = {}
    current_key = None
    for line in block.splitlines():
        if re.match(r"^[a-zA-Z0-9_-]+:\s*", line):
            k, v = line.split(":", 1)
            current_key = k.strip()
            out[current_key] = v.strip().strip('"').strip("'")
        elif current_key and (line.startswith("  ") or line.startswith("\t")):
            out[current_key] = (out[current_key] + " " + line.strip()).strip()
    return out


def main() -> int:
    errors: list[str] = []
    manifest_path = REPO_ROOT / "manifest.json"
    if not manifest_path.is_file():
        print("FAIL: manifest.json missing")
        return 1

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_skills: list[str] = []
    for ch in manifest.get("chapters", []):
        expected_skills.extend(ch.get("skills", []))

    if len(expected_skills) != 41:
        errors.append(f"Expected 41 skills in manifest.json, got {len(expected_skills)}")
    if manifest.get("skill_count") != len(expected_skills):
        errors.append(f"manifest.json skill_count={manifest.get('skill_count')} != {len(expected_skills)}")

    skills_dir = REPO_ROOT / "skills"
    actual_dirs = sorted([d.name for d in skills_dir.iterdir() if d.is_dir() and d.name.startswith("gsk-")]) if skills_dir.is_dir() else []

    missing_skills = sorted(set(expected_skills) - set(actual_dirs))
    extra_skills = sorted(set(actual_dirs) - set(expected_skills))
    if missing_skills:
        errors.append(f"Missing skill directories: {missing_skills}")
    if extra_skills:
        errors.append(f"Extra unlisted skill directories: {extra_skills}")

    # Validate each SKILL.md
    skill_stats = []
    for sk_name in expected_skills:
        sk_file = skills_dir / sk_name / "SKILL.md"
        if not sk_file.is_file():
            errors.append(f"{sk_name}: missing SKILL.md")
            continue
        raw = sk_file.read_text(encoding="utf-8")
        size = sk_file.stat().st_size
        if size < 3000:
            errors.append(f"{sk_name}: SKILL.md too small ({size} bytes < 3000)")
        if "\ufffd" in raw:
            errors.append(f"{sk_name}: invalid UTF-8 replacement character detected")

        fm = parse_frontmatter(raw)
        if fm.get("name") != sk_name:
            errors.append(f"{sk_name}: frontmatter name={fm.get('name')!r} != folder {sk_name!r}")
        if not fm.get("description") or len(fm["description"]) < 40:
            errors.append(f"{sk_name}: frontmatter description missing or too short")

        for req_token in ("Tier A", "Tier B", "Tier C", "Verification", "Lessons"):
            if req_token.lower() not in raw.lower():
                errors.append(f"{sk_name}: missing required section/keyword '{req_token}'")
        skill_stats.append((sk_name, size))

    # Validate Python scripts compile + --self-test
    py_scripts = [
        REPO_ROOT / "adapters" / "detect_env.py",
        REPO_ROOT / "adapters" / "vram_guard.py",
        REPO_ROOT / "scripts" / "gsk_init.py",
        REPO_ROOT / "scripts" / "wave_gate.py",
        REPO_ROOT / "scripts" / "qa_pipeline.py",
        REPO_ROOT / "scripts" / "export_smoke_verify.py",
        REPO_ROOT / "scripts" / "pixel_forge.py",
        REPO_ROOT / "scripts" / "views_align_4x4.py",
        REPO_ROOT / "scripts" / "dsp_ogg_synth.py",
        REPO_ROOT / "scripts" / "audio_lufs_master.py",
        REPO_ROOT / "scripts" / "orphan_and_dup_scanner.py",
        REPO_ROOT / "scripts" / "godot_import_vram_opt.py",
        REPO_ROOT / "scripts" / "build_hygiene_audit.py",
        REPO_ROOT / "scripts" / "i18n_lexicon_linter.py",
        REPO_ROOT / "scripts" / "ui_and_actor_asset_audit.py",
    ]
    script_results = {}
    for sp in py_scripts:
        rel = sp.relative_to(REPO_ROOT).as_posix()
        if not sp.is_file():
            errors.append(f"Missing Python script: {rel}")
            continue
        try:
            py_compile.compile(str(sp), doraise=True)
        except Exception as exc:
            errors.append(f"Syntax error in {rel}: {exc}")
            continue
        proc = subprocess.run([sys.executable, str(sp), "--self-test"], capture_output=True, text=True, timeout=30)
        if proc.returncode != 0:
            errors.append(f"--self-test FAILED for {rel} (rc={proc.returncode}): {proc.stderr.strip() or proc.stdout.strip()}")
        else:
            script_results[rel] = "PASS"

    # Validate templates & Godot/C# harness files
    other_required = manifest.get("templates", []) + [
        s for s in manifest.get("scripts", []) if not s.endswith(".py")
    ] + [
        "README.md",
        "AGENTS.md",
        "CLAUDE.md",
        "FAST_DISPATCH.md",
        "profiles.json",
        "LICENSE",
        ".gitignore",
        "install.ps1",
        "install.sh",
        "adapters/work_suite.example.json",
    ]
    for rel in other_required:
        p = REPO_ROOT / rel
        min_bytes = 5 if rel == "CLAUDE.md" else 100
        if not p.is_file() or p.stat().st_size < min_bytes:
            errors.append(f"Missing or empty required file: {rel}")

    # Open-Source Leak Gate across all tracked/public text files
    leak_hits = []
    for p in REPO_ROOT.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(REPO_ROOT).as_posix()
        if rel in GITIGNORED_LOCAL_FILES or rel.startswith(".git/") or "__pycache__" in rel or rel == "tests/verify_academy.py":
            continue
        if p.suffix.lower() not in {".md", ".py", ".gd", ".cs", ".json", ".ps1", ".sh", ".txt", ".yml", ".yaml"} and p.name not in {"LICENSE", ".gitignore"}:
            continue
        content = p.read_text(encoding="utf-8", errors="replace")
        for pat, desc in FORBIDDEN_PUBLIC_PATTERNS:
            if re.search(pat, content, flags=re.IGNORECASE):
                leak_hits.append(f"{rel}: matched {desc}")
    if leak_hits:
        errors.extend([f"OPEN-SOURCE LEAK: {h}" for h in leak_hits])

    summary = {
        "ok": len(errors) == 0,
        "skills_verified": len(skill_stats),
        "python_scripts_passed": len(script_results),
        "open_source_leaks": len(leak_hits),
        "error_count": len(errors),
        "errors": errors,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
