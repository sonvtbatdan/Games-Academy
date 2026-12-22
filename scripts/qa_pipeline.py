#!/usr/bin/env python3
"""Games Academy Layered QA Pipeline Orchestrator (Python 3.10+ stdlib only).

Runs tiered verification gates (L0 -> L4), gracefully skipping tiers whose
optional engine/inputs are absent, scans Godot stderr for `SCRIPT ERROR`,
attributes every failure to a suggested owner with a fix hint, writes
`qa/master_qa_report.json`, and exits 0 (PASS) or 1 (FAIL).

Levels:
  - L0: Static (check_scripts.gd, check_data_contracts.gd, i18n_lexicon_linter.py)
  - L1: Headless sim/soak (soak_runner.gd)
  - L2: Offscreen visual/tap/overflow/overlap + stderr SCRIPT ERROR scan (offscreen_shots.gd)
  - L3: Perf 60fps/VRAM/orphan + asset audits (perf_probe.gd, orphan_and_dup_scanner.py, ui_and_actor_asset_audit.py)
  - L4: Hygiene & export smoke (build_hygiene_audit.py, export_smoke_verify.py)

Usage:
  python scripts/qa_pipeline.py --target <game_dir> [--levels L0,L1,L2,L3,L4] [--godot <path>] [--allow-abstract] [--max-fix-rounds 3]
  python scripts/qa_pipeline.py --self-test
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
HARNESS_DIR = REPO_ROOT / "scripts" / "godot_headless_harness"
SCRIPTS_DIR = REPO_ROOT / "scripts"

ALL_LEVELS = ("L0", "L1", "L2", "L3", "L4")

GODOT_ERROR_RE = re.compile(r"(SCRIPT ERROR|Parse Error|Invalid call|Null instance|ERROR:)", re.IGNORECASE)


def _detect_godot(cli_godot: Optional[str]) -> Optional[str]:
    if cli_godot:
        p = Path(cli_godot)
        if p.exists():
            return str(p)
        hit = shutil.which(cli_godot)
        if hit:
            return hit
        return None

    detect_py = REPO_ROOT / "adapters" / "detect_env.py"
    if detect_py.is_file():
        try:
            spec = importlib.util.spec_from_file_location("gsk_detect_env_qa", str(detect_py))
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                env = mod.detect_all()
                g = env.get("capabilities", {}).get("godot", {})
                cand = g.get("console") or g.get("gui")
                if cand and Path(cand).exists():
                    return str(cand)
        except Exception:
            pass

    for name in ("godot", "godot4", "godot_console"):
        hit = shutil.which(name)
        if hit:
            return hit
    return None


def _run_subprocess(cmd: List[str], cwd: Optional[Path] = None, timeout: int = 120) -> Tuple[int, str, str, bool]:
    kwargs: Dict[str, Any] = {
        "cwd": str(cwd) if cwd else None,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run(cmd, timeout=timeout, **kwargs)
        return proc.returncode, proc.stdout, proc.stderr, False
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout if isinstance(exc.stdout, str) else ""
        err = exc.stderr if isinstance(exc.stderr, str) else ""
        return 124, out, err + "\n[TIMEOUT]", True
    except Exception as exc:
        return 127, "", str(exc), False


def _extract_last_json(text: str) -> Optional[Dict[str, Any]]:
    for line in reversed(text.splitlines()):
        stripped = line.strip()
        if stripped.startswith("{") and stripped.endswith("}"):
            try:
                obj = json.loads(stripped)
                if isinstance(obj, dict):
                    return obj
            except Exception:
                continue
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    return None


def _scan_godot_stderr_errors(stderr_text: str) -> List[str]:
    hits: List[str] = []
    for line in stderr_text.splitlines():
        s = line.strip()
        if not s:
            continue
        if "SCRIPT ERROR" in s or "Parse Error" in s:
            hits.append(s[:240])
    return hits


def _suggest_owner_and_hint(check_name: str, file_path: str, detail: str) -> Tuple[str, str]:
    low_file = file_path.lower()
    low_detail = detail.lower()
    if check_name in {"soak_runner"} or low_file.startswith("scripts/sim"):
        return "Agent-Sim", "Fix leaked/unfreed nodes or simulation logic in scripts/sim/ and re-run L1 soak."
    if check_name in {"i18n_lexicon_linter"} or low_file.startswith("data/locales"):
        return "Agent-UI", "Sync missing/extra locale keys, placeholders, length ratios, and forbidden lexicon terms."
    if check_name in {"offscreen_shots"} or low_file.startswith("scripts/view") or low_file.startswith("scripts/ui"):
        return "Agent-UI", "Fix UI layout overflow, overlapping buttons, pointer filters, or missing visual transitions."
    if any(tok in low_detail for tok in ("styleboxflat", "pointer", "_unhandled_input", "mouse_filter")):
        return "Agent-UI", "Replace StyleBoxFlat with StyleBoxTexture/NinePatchRect and handle Control input in _gui_input()."
    if any(tok in low_detail for tok in ("missing_ui_9slice", "missing_ui_icons", "static_character", "asset_manifest")) or low_file.startswith("assets/"):
        return "Agent-Art", "Provide required 9-slice UI textures, icons, animated actor assets, or fix missing asset paths."
    if check_name in {"check_data_contracts"} or low_file.startswith("data/") or low_file.startswith("scripts/core"):
        return "Agent-Core", "Repair malformed JSON schemas or broken resource paths in data/ and scripts/core/."
    if check_name in {"perf_probe"}:
        return "Agent-Core", "Reduce per-frame draw calls/processing cost and free orphan nodes to hit >=60 FPS."
    if check_name in {"build_hygiene_audit", "export_smoke_verify"}:
        return "Agent-QA", "Strip forbidden files/secrets, resolve regional license blocks, and rebuild a fresh artifact."
    return "Agent-Core", f"Investigate failure reported by {check_name} and re-run qa_pipeline.py."


def _record_failure(
    failures: List[Dict[str, Any]],
    level: str,
    check_name: str,
    file_path: str,
    detail: str,
) -> None:
    owner, hint = _suggest_owner_and_hint(check_name, file_path, detail)
    failures.append({
        "level": level,
        "check": check_name,
        "file": file_path,
        "detail": detail,
        "suggested_owner": owner,
        "fix_hint": hint,
    })


def _summarize_level(checks: List[Dict[str, Any]]) -> str:
    if any(c["status"] == "fail" for c in checks):
        return "fail"
    if all(c["status"] == "skipped" for c in checks):
        return "skipped"
    return "pass"


def run_qa_pipeline(
    target: Path,
    levels: Optional[List[str]] = None,
    godot_bin: Optional[str] = None,
    allow_abstract: bool = False,
    max_fix_rounds: int = 3,
    export_artifact: Optional[Path] = None,
    scene: Optional[str] = None,
    target_regions: str = "",
    skip_export_launch: bool = False,
    soak_cycles: int = 20,
) -> Dict[str, Any]:
    target_root = target.resolve()
    if not target_root.is_dir():
        return {"ok": False, "error": f"Target directory does not exist: {target_root}"}

    selected = [lv.strip().upper() for lv in (levels or list(ALL_LEVELS)) if lv.strip().upper() in ALL_LEVELS]
    if not selected:
        selected = list(ALL_LEVELS)

    resolved_godot = _detect_godot(godot_bin)
    has_godot_proj = (target_root / "project.godot").is_file()
    failures: List[Dict[str, Any]] = []
    levels_report: Dict[str, Dict[str, Any]] = {}

    # Helper for Godot harnesses
    def run_godot_check(
        level: str,
        check_name: str,
        harness_file: str,
        user_args: List[str],
        headless: bool,
        timeout: int = 120,
    ) -> Dict[str, Any]:
        harness = HARNESS_DIR / harness_file
        if not harness.is_file():
            return {"name": check_name, "status": "skipped", "reason": f"harness_missing:{harness_file}"}
        if not resolved_godot:
            return {"name": check_name, "status": "skipped", "reason": "godot_binary_not_found"}
        if not has_godot_proj:
            return {"name": check_name, "status": "skipped", "reason": "no_project_godot"}

        cmd = [resolved_godot]
        if headless:
            cmd.append("--headless")
        else:
            cmd.extend(["--position", "-16000,-16000", "--no-focus", "--audio-driver", "Dummy"])
        cmd.extend(["--path", str(target_root), "--script", str(harness)])
        if user_args:
            cmd.append("--")
            cmd.extend(user_args)

        rc, out, err, timed_out = _run_subprocess(cmd, cwd=target_root, timeout=timeout)
        parsed = _extract_last_json(out)
        stderr_hits = _scan_godot_stderr_errors(err)
        ok = (rc == 0) and (not timed_out) and (parsed is None or bool(parsed.get("ok", True))) and len(stderr_hits) == 0

        if not ok:
            if timed_out:
                _record_failure(failures, level, check_name, str(harness_file), f"{check_name} timed out after {timeout}s")
            for hit in stderr_hits:
                _record_failure(failures, level, check_name, "stderr", hit)
            if parsed and not bool(parsed.get("ok", True)):
                _record_failure(
                    failures,
                    level,
                    check_name,
                    str(parsed.get("scene") or parsed.get("report_file") or harness_file),
                    json.dumps(parsed.get("errors") or parsed.get("violations") or parsed.get("failed_files") or parsed.get("error") or "harness_failed", ensure_ascii=False)[:300],
                )
            elif rc != 0 and not stderr_hits and not timed_out:
                _record_failure(failures, level, check_name, harness_file, f"Exited with code {rc}: {(err or out).strip()[:240]}")

        return {
            "name": check_name,
            "status": "pass" if ok else "fail",
            "returncode": rc,
            "stderr_script_errors": stderr_hits,
            "summary": parsed if parsed else None,
        }

    # L0: Static checks
    if "L0" in selected:
        l0_checks: List[Dict[str, Any]] = []
        l0_checks.append(run_godot_check("L0", "check_scripts", "check_scripts.gd", ["--allow-empty"], headless=True))
        l0_checks.append(run_godot_check("L0", "check_data_contracts", "check_data_contracts.gd", ["--out=qa/data_contracts.json"], headless=True))

        # i18n_lexicon_linter.py
        locales_dir = target_root / "data" / "locales"
        if not locales_dir.is_dir() or not list(locales_dir.glob("*.json")):
            alt_loc = target_root / "locales"
            if alt_loc.is_dir() and list(alt_loc.glob("*.json")):
                locales_dir = alt_loc
            else:
                locales_dir = None  # type: ignore[assignment]
        if locales_dir is None:
            l0_checks.append({"name": "i18n_lexicon_linter", "status": "skipped", "reason": "no_locale_json_files"})
        else:
            cmd = [sys.executable, str(SCRIPTS_DIR / "i18n_lexicon_linter.py"), "--locales-dir", str(locales_dir), "--json"]
            lex_cand = target_root / "docs" / "lexicon.json"
            if lex_cand.is_file():
                cmd.extend(["--lexicon", str(lex_cand)])
            rc, out, err, _ = _run_subprocess(cmd, cwd=target_root)
            parsed = _extract_last_json(out)
            ok = rc == 0 and (parsed is None or bool(parsed.get("ok", True)))
            if not ok:
                errs = (parsed or {}).get("errors", [])
                if errs:
                    for e in errs[:10]:
                        loc = e.get("locale", "locales")
                        _record_failure(failures, "L0", "i18n_lexicon_linter", f"data/locales/{loc}.json", str(e.get("detail", e)))
                else:
                    _record_failure(failures, "L0", "i18n_lexicon_linter", "data/locales", (err or out).strip()[:240])
            l0_checks.append({"name": "i18n_lexicon_linter", "status": "pass" if ok else "fail", "returncode": rc, "summary": parsed})
        levels_report["L0"] = {"status": _summarize_level(l0_checks), "checks": l0_checks}

    # L1: Headless sim / soak
    if "L1" in selected:
        l1_args = [f"--cycles={soak_cycles}", "--out=qa/soak_report.json"]
        if scene:
            l1_args.append(f"--scene={scene}")
        l1_checks = [run_godot_check("L1", "soak_runner", "soak_runner.gd", l1_args, headless=True, timeout=180)]
        levels_report["L1"] = {"status": _summarize_level(l1_checks), "checks": l1_checks}

    # L2: Offscreen visual / tap / overflow / overlap + stderr SCRIPT ERROR scan
    if "L2" in selected:
        l2_args = ["--out=qa/shots"]
        if scene:
            l2_args.append(f"--scene={scene}")
        l2_checks = [run_godot_check("L2", "offscreen_shots", "offscreen_shots.gd", l2_args, headless=False, timeout=180)]
        levels_report["L2"] = {"status": _summarize_level(l2_checks), "checks": l2_checks}

    # L3: Perf 60fps/VRAM/orphan + asset audits
    if "L3" in selected:
        l3_checks: List[Dict[str, Any]] = []
        perf_args = ["--out=qa/perf_report.json"]
        if scene:
            perf_args.append(f"--scenes=main:{scene}")
        l3_checks.append(run_godot_check("L3", "perf_probe", "perf_probe.gd", perf_args, headless=False, timeout=180))

        # orphan_and_dup_scanner.py
        if (target_root / "assets").is_dir():
            cmd = [sys.executable, str(SCRIPTS_DIR / "orphan_and_dup_scanner.py"), "--root", str(target_root), "--json"]
            rc, out, err, _ = _run_subprocess(cmd, cwd=target_root)
            parsed = _extract_last_json(out)
            ok = rc == 0 and (parsed is None or bool(parsed.get("ok", True)))
            if not ok:
                _record_failure(failures, "L3", "orphan_and_dup_scanner", "assets/", (err or out).strip()[:240])
            l3_checks.append({"name": "orphan_and_dup_scanner", "status": "pass" if ok else "fail", "returncode": rc, "summary": parsed})
        else:
            l3_checks.append({"name": "orphan_and_dup_scanner", "status": "skipped", "reason": "no_assets_dir"})

        # ui_and_actor_asset_audit.py
        cmd_ui = [sys.executable, str(SCRIPTS_DIR / "ui_and_actor_asset_audit.py"), "--root", str(target_root), "--json"]
        if allow_abstract:
            cmd_ui.append("--allow-abstract")
        rc, out, err, _ = _run_subprocess(cmd_ui, cwd=target_root)
        parsed = _extract_last_json(out)
        ok = rc == 0 and (parsed is None or bool(parsed.get("ok", True)))
        if not ok:
            errs = (parsed or {}).get("errors", [])
            if errs:
                for e in errs:
                    cat = str(e.get("category", "ui_actor_audit"))
                    detail = str(e.get("detail", ""))
                    fpath = "assets/ui/" if "ui_" in cat or "icon" in cat else ("assets/models/" if "actor" in cat or "character" in cat else "scripts/view/")
                    _record_failure(failures, "L3", "ui_and_actor_asset_audit", fpath, f"[{cat}] {detail}")
            else:
                _record_failure(failures, "L3", "ui_and_actor_asset_audit", "assets/", (err or out).strip()[:240])
        l3_checks.append({"name": "ui_and_actor_asset_audit", "status": "pass" if ok else "fail", "returncode": rc, "summary": parsed})
        levels_report["L3"] = {"status": _summarize_level(l3_checks), "checks": l3_checks}

    # L4: Hygiene & export smoke
    if "L4" in selected:
        l4_checks: List[Dict[str, Any]] = []
        hygiene_root: Optional[Path] = None
        if export_artifact:
            exp_p = export_artifact.resolve()
            hygiene_root = exp_p if exp_p.is_dir() else exp_p.parent
        else:
            for cand_name in ("export", "build", "dist"):
                if (target_root / cand_name).is_dir():
                    hygiene_root = target_root / cand_name
                    break
            if hygiene_root is None:
                hygiene_root = target_root

        cmd_hyg = [sys.executable, str(SCRIPTS_DIR / "build_hygiene_audit.py"), "--root", str(hygiene_root), "--json"]
        if target_regions:
            cmd_hyg.extend(["--target-regions", target_regions])
        rc, out, err, _ = _run_subprocess(cmd_hyg, cwd=target_root)
        parsed = _extract_last_json(out)
        ok = rc == 0 and (parsed is None or bool(parsed.get("ok", True)))
        if not ok:
            violations = (parsed or {}).get("violations", [])
            if violations:
                for v in violations[:15]:
                    _record_failure(failures, "L4", "build_hygiene_audit", str(v.get("path", hygiene_root)), str(v.get("detail", v)))
            else:
                _record_failure(failures, "L4", "build_hygiene_audit", str(hygiene_root), (err or out).strip()[:240])
        l4_checks.append({"name": "build_hygiene_audit", "status": "pass" if ok else "fail", "returncode": rc, "summary": parsed})

        if export_artifact:
            cmd_exp = [
                sys.executable,
                str(SCRIPTS_DIR / "export_smoke_verify.py"),
                "--artifact",
                str(export_artifact),
                "--source",
                str(target_root),
                "--json",
            ]
            if skip_export_launch:
                cmd_exp.append("--skip-launch")
            rc, out, err, _ = _run_subprocess(cmd_exp, cwd=target_root)
            parsed = _extract_last_json(out)
            ok = rc == 0 and (parsed is None or bool(parsed.get("ok", True)))
            if not ok:
                errs = (parsed or {}).get("errors", [])
                if errs:
                    for e in errs:
                        _record_failure(failures, "L4", "export_smoke_verify", str(export_artifact), str(e))
                else:
                    _record_failure(failures, "L4", "export_smoke_verify", str(export_artifact), (err or out).strip()[:240])
            l4_checks.append({"name": "export_smoke_verify", "status": "pass" if ok else "fail", "returncode": rc, "summary": parsed})
        else:
            l4_checks.append({"name": "export_smoke_verify", "status": "skipped", "reason": "no_export_artifact_provided"})

        levels_report["L4"] = {"status": _summarize_level(l4_checks), "checks": l4_checks}

    # Track recommended_autofix_round across consecutive runs
    report_path = target_root / "qa" / "master_qa_report.json"
    prev_round = 0
    if report_path.is_file():
        try:
            prev = json.loads(report_path.read_text(encoding="utf-8"))
            if isinstance(prev, dict) and not prev.get("ok", True):
                prev_round = int(prev.get("recommended_autofix_round", 0))
        except Exception:
            prev_round = 0

    overall_ok = len(failures) == 0
    recommended_round = 0 if overall_ok else min(max_fix_rounds, prev_round + 1)

    master_report = {
        "ok": overall_ok,
        "target": str(target_root),
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "godot_bin": resolved_godot,
        "levels_requested": selected,
        "max_fix_rounds": max_fix_rounds,
        "recommended_autofix_round": recommended_round,
        "autofix_exhausted": (not overall_ok) and (prev_round + 1 > max_fix_rounds),
        "failure_count": len(failures),
        "failures": failures,
        "levels": levels_report,
        "report_file": str(report_path),
    }

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(master_report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return master_report


def _self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="gsk_qa_pipeline_test_") as tmp:
        base = Path(tmp)

        # Fixture 1: Clean abstract puzzle project (no Godot required -> L1/L2 skip cleanly, L0/L3/L4 pass)
        clean = base / "clean_game"
        (clean / "data" / "locales").mkdir(parents=True)
        (clean / "data" / "locales" / "en.json").write_text(json.dumps({"ui": {"play": "Play"}}), encoding="utf-8")
        (clean / "data" / "locales" / "vi.json").write_text(json.dumps({"ui": {"play": "Chơi"}}), encoding="utf-8")
        (clean / "scripts" / "view").mkdir(parents=True)
        (clean / "scripts" / "view" / "theme.gd").write_text("extends RefCounted\nfunc f(): var s := StyleBoxTexture.new()\n", encoding="utf-8")
        (clean / "assets" / "ui" / "icons").mkdir(parents=True)
        for n in ("btn1.png", "btn2.png", "btn3.png", "panel.png"):
            (clean / "assets" / "ui" / n).write_bytes(b"PNG")
        for n in ("ic1.svg", "ic2.svg", "ic3.svg", "ic4.svg"):
            (clean / "assets" / "ui" / "icons" / n).write_text("<svg/>", encoding="utf-8")
        exp_dir = clean / "export"
        exp_dir.mkdir(parents=True)
        (exp_dir / "index.html").write_text("<html><body>OK</body></html>", encoding="utf-8")

        rep_clean = run_qa_pipeline(
            target=clean,
            levels=["L0", "L1", "L2", "L3", "L4"],
            godot_bin="__nonexistent_godot__",
            allow_abstract=True,
            export_artifact=exp_dir,
            skip_export_launch=True,
        )
        assert rep_clean["ok"] is True, rep_clean
        assert rep_clean["levels"]["L1"]["status"] == "skipped"
        assert rep_clean["levels"]["L2"]["status"] == "skipped"
        assert rep_clean["levels"]["L0"]["status"] == "pass"
        assert rep_clean["levels"]["L3"]["status"] == "pass"
        assert rep_clean["levels"]["L4"]["status"] == "pass"
        assert (clean / "qa" / "master_qa_report.json").is_file()

        # Fixture 2: Failing project catches i18n, UI, and hygiene failures with owner & fix_hint
        dirty = base / "dirty_game"
        (dirty / "data" / "locales").mkdir(parents=True)
        (dirty / "data" / "locales" / "en.json").write_text(json.dumps({"ui": {"play": "Play", "quit": "Quit"}}), encoding="utf-8")
        (dirty / "data" / "locales" / "vi.json").write_text(json.dumps({"ui": {"play": "Chơi"}}), encoding="utf-8")
        (dirty / "scripts" / "view").mkdir(parents=True)
        (dirty / "scripts" / "view" / "theme.gd").write_text("extends RefCounted\nfunc f(): var s := StyleBoxFlat.new()\n", encoding="utf-8")
        (dirty / "export").mkdir(parents=True)
        (dirty / "export" / ".env").write_text("SECRET=1\n", encoding="utf-8")

        rep_dirty = run_qa_pipeline(
            target=dirty,
            levels=["L0", "L3", "L4"],
            godot_bin="__nonexistent_godot__",
        )
        assert rep_dirty["ok"] is False and rep_dirty["failure_count"] >= 3, rep_dirty
        assert rep_dirty["recommended_autofix_round"] == 1
        for f in rep_dirty["failures"]:
            assert f.get("suggested_owner") and f.get("fix_hint") and "file" in f

    print(json.dumps({"ok": True, "self_test": "PASS", "clean_ok": True, "dirty_failures_caught": rep_dirty["failure_count"]}))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run layered Games Academy QA pipeline (L0-L4).")
    parser.add_argument("--target", help="Target game project directory")
    parser.add_argument("--levels", default="L0,L1,L2,L3,L4", help="Comma-separated QA levels to run (L0..L4)")
    parser.add_argument("--godot", default=None, help="Explicit path to Godot console/GUI binary")
    parser.add_argument("--allow-abstract", action="store_true", help="Pass --allow-abstract to UI/actor audit")
    parser.add_argument("--max-fix-rounds", type=int, default=3, help="Max autofix retry budget (default: 3)")
    parser.add_argument("--export-artifact", default=None, help="Optional exported binary or HTML5 dir for L4 verification")
    parser.add_argument("--scene", default=None, help="Optional res:// scene override for Godot harnesses")
    parser.add_argument("--target-regions", default="", help="Optional ISO regions for build hygiene license checks")
    parser.add_argument("--skip-export-launch", action="store_true", help="Skip live boot inside export_smoke_verify.py")
    parser.add_argument("--json", action="store_true", help="Emit compact JSON output")
    parser.add_argument("--self-test", action="store_true", help="Run built-in verification test")
    args = parser.parse_args()

    if args.self_test:
        return _self_test()

    if not args.target:
        parser.error("--target is required unless --self-test is specified.")

    report = run_qa_pipeline(
        target=Path(args.target),
        levels=args.levels.split(","),
        godot_bin=args.godot,
        allow_abstract=args.allow_abstract,
        max_fix_rounds=max(1, args.max_fix_rounds),
        export_artifact=Path(args.export_artifact) if args.export_artifact else None,
        scene=args.scene,
        target_regions=args.target_regions,
        skip_export_launch=args.skip_export_launch,
    )
    print(json.dumps(report, indent=None if args.json else 2, ensure_ascii=False))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
