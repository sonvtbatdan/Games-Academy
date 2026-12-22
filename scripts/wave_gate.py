#!/usr/bin/env python3
"""Games Academy Wave Ownership & Checkpoint Gate (Python 3.10+ stdlib only).

Parses the Ownership table in `docs/CONTRACT.md`, inspects changed files (from
`--changed-files` or `git status --porcelain`), detects out-of-scope edits,
writes an `mtime` checkpoint to `qa/wave_status.json`, and returns JSON + exit
code 0 (PASS) or 1 (violation).

Usage:
  python scripts/wave_gate.py --target <game_dir> --wave W1 [--agent Agent-Sim] [--contract docs/CONTRACT.md] [--changed-files a.gd,b.gd]
  python scripts/wave_gate.py --self-test
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def _norm_rel(path_str: str) -> str:
    cleaned = path_str.strip().strip('"').strip("'").replace("\\", "/")
    if cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned.lstrip("/")


def _glob_to_regex(pattern: str) -> re.Pattern[str]:
    pat = _norm_rel(pattern)
    regex_parts: List[str] = ["^"]
    i = 0
    n = len(pat)
    while i < n:
        if pat[i : i + 3] == "**/":
            regex_parts.append("(?:.*/)?")
            i += 3
        elif pat[i : i + 2] == "**":
            regex_parts.append(".*")
            i += 2
        elif pat[i] == "*":
            regex_parts.append("[^/]*")
            i += 1
        elif pat[i] == "?":
            regex_parts.append("[^/]")
            i += 1
        else:
            regex_parts.append(re.escape(pat[i]))
            i += 1
    regex_parts.append("$")
    return re.compile("".join(regex_parts), flags=re.IGNORECASE)


def _matches_any(rel_path: str, globs: List[str]) -> bool:
    norm = _norm_rel(rel_path)
    for g in globs:
        if _glob_to_regex(g).match(norm):
            return True
    return False


def _split_globs(cell: str) -> List[str]:
    raw_items = re.split(r"[,;]", cell)
    out: List[str] = []
    for item in raw_items:
        tok = item.strip().strip("`").strip()
        if not tok or tok.lower() in {"none", "n/a", "-"}:
            continue
        if " " in tok and "/" not in tok and "*" not in tok:
            continue
        out.append(_norm_rel(tok))
    return out


def parse_ownership_contract(contract_path: Path) -> Dict[str, Dict[str, Any]]:
    """Parse Markdown ownership table (`| Agent | Allowed Globs | Forbidden / Shared |` or template variant)."""
    text = contract_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    agents: Dict[str, Dict[str, Any]] = {}

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("|") and "|" in line[1:]:
            headers = [c.strip().lower() for c in line.strip("|").split("|")]
            if len(headers) >= 2 and "agent" in headers[0] and any(
                k in headers[1] for k in ("allowed", "glob", "write", "path", "owned")
            ):
                col2_is_forbidden = len(headers) >= 3 and any(
                    k in headers[2] for k in ("forbidden", "blocked", "deny")
                )
                i += 1
                # Skip separator row like |---|---|---|
                if i < len(lines) and re.match(r"^\|\s*:?-{2,}", lines[i].strip()):
                    i += 1
                while i < len(lines):
                    row = lines[i].strip()
                    if not row.startswith("|"):
                        break
                    cells = [c.strip() for c in row.strip("|").split("|")]
                    if len(cells) >= 2:
                        agent_name = cells[0].strip("`").strip()
                        if agent_name:
                            allowed = _split_globs(cells[1])
                            forbidden = _split_globs(cells[2]) if (col2_is_forbidden and len(cells) >= 3) else []
                            agents[agent_name] = {
                                "name": agent_name,
                                "allowed_globs": allowed,
                                "forbidden_globs": forbidden,
                            }
                    i += 1
                continue
        i += 1
    return agents


def _get_git_changed_files(target: Path) -> Tuple[List[str], str]:
    try:
        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(target),
            capture_output=True,
            text=True,
            timeout=15,
        )
    except Exception as exc:
        return [], f"git_unavailable:{exc}"

    if proc.returncode != 0:
        return [], "not_a_git_repo"

    changed: List[str] = []
    for raw_line in proc.stdout.splitlines():
        if len(raw_line) < 4:
            continue
        entry = raw_line[3:].strip()
        if " -> " in entry:
            entry = entry.split(" -> ", 1)[1].strip()
        norm = _norm_rel(entry)
        if norm:
            changed.append(norm)
    return sorted(set(changed)), "git_status"


def _collect_mtimes(target: Path, rel_paths: List[str]) -> Dict[str, Optional[int]]:
    mtimes: Dict[str, Optional[int]] = {}
    for rel in rel_paths:
        p = target / rel
        if p.is_file():
            try:
                mtimes[rel] = p.stat().st_mtime_ns
            except OSError:
                mtimes[rel] = None
        else:
            mtimes[rel] = None
    return mtimes


def run_wave_gate(
    target: Path,
    wave: str,
    agent: Optional[str] = None,
    contract: Optional[Path] = None,
    changed_files: Optional[List[str]] = None,
) -> Dict[str, Any]:
    target_root = target.resolve()
    if not target_root.is_dir():
        return {"ok": False, "wave": wave, "error": f"Target directory does not exist: {target_root}"}

    contract_path = contract.resolve() if contract else (target_root / "docs" / "CONTRACT.md")
    if not contract_path.is_file():
        return {"ok": False, "wave": wave, "error": f"Contract file not found: {contract_path}"}

    ownership = parse_ownership_contract(contract_path)
    if not ownership:
        return {
            "ok": False,
            "wave": wave,
            "contract": str(contract_path),
            "error": "No valid Ownership table (`| Agent | Allowed Globs | ... |`) found in contract.",
        }

    if changed_files is not None:
        files = sorted({_norm_rel(f) for f in changed_files if _norm_rel(f)})
        change_source = "cli_changed_files"
    else:
        files, change_source = _get_git_changed_files(target_root)

    # Ignore the gate's own status checkpoint file
    filtered_files = [f for f in files if f.lower() != "qa/wave_status.json"]

    in_scope: List[Dict[str, Any]] = []
    out_of_scope: List[Dict[str, Any]] = []
    resolved_agent: Optional[str] = None

    if agent:
        lookup = {k.lower(): k for k in ownership.keys()}
        key = lookup.get(agent.strip().lower())
        if not key:
            return {
                "ok": False,
                "wave": wave,
                "agent": agent,
                "known_agents": sorted(ownership.keys()),
                "error": f"Agent '{agent}' not found in {contract_path.name}.",
            }
        resolved_agent = key
        rules = ownership[key]
        allowed = rules["allowed_globs"]
        forbidden = rules["forbidden_globs"]
        for f in filtered_files:
            if _matches_any(f, forbidden):
                out_of_scope.append({
                    "file": f,
                    "agent": key,
                    "reason": "matched_forbidden_glob",
                })
            elif _matches_any(f, allowed):
                in_scope.append({"file": f, "owner": key})
            else:
                out_of_scope.append({
                    "file": f,
                    "agent": key,
                    "reason": "outside_allowed_globs",
                    "allowed_globs": allowed,
                })
    else:
        for f in filtered_files:
            owners = [name for name, rules in ownership.items() if _matches_any(f, rules["allowed_globs"])]
            if owners:
                in_scope.append({"file": f, "owners": owners})
            else:
                out_of_scope.append({
                    "file": f,
                    "reason": "unowned_by_any_agent_in_contract",
                })

    ok = len(out_of_scope) == 0
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    file_mtimes = _collect_mtimes(target_root, filtered_files)

    # Write / update qa/wave_status.json checkpoint
    status_path = target_root / "qa" / "wave_status.json"
    status_path.parent.mkdir(parents=True, exist_ok=True)
    history: Dict[str, Any] = {}
    if status_path.is_file():
        try:
            loaded = json.loads(status_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                history = loaded
        except Exception:
            history = {}

    waves_map = history.get("waves", {})
    if not isinstance(waves_map, dict):
        waves_map = {}

    checkpoint_entry = {
        "wave": wave,
        "agent": resolved_agent,
        "ok": ok,
        "timestamp_utc": now_utc,
        "change_source": change_source,
        "changed_count": len(filtered_files),
        "out_of_scope_count": len(out_of_scope),
        "file_mtimes": file_mtimes,
    }
    waves_map[wave] = checkpoint_entry
    history["last_wave"] = wave
    history["updated_utc"] = now_utc
    history["waves"] = waves_map
    status_path.write_text(json.dumps(history, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return {
        "ok": ok,
        "wave": wave,
        "agent": resolved_agent,
        "target": str(target_root),
        "contract": str(contract_path),
        "change_source": change_source,
        "changed_files": filtered_files,
        "in_scope": in_scope,
        "out_of_scope": out_of_scope,
        "out_of_scope_count": len(out_of_scope),
        "wave_status_file": str(status_path),
    }


def _self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="gsk_wave_gate_test_") as tmp:
        root = Path(tmp)
        (root / "docs").mkdir(parents=True)
        (root / "scripts" / "sim").mkdir(parents=True)
        (root / "scripts" / "view").mkdir(parents=True)
        (root / "scripts" / "sim" / "board.gd").write_text("extends RefCounted\n", encoding="utf-8")
        (root / "scripts" / "view" / "hud.gd").write_text("extends Control\n", encoding="utf-8")

        contract_md = root / "docs" / "CONTRACT.md"
        contract_md.write_text(
            "# Contract\n\n"
            "| Agent | Allowed Globs | Forbidden / Shared |\n"
            "|---|---|---|\n"
            "| `Agent-Sim` | `scripts/sim/**`, `tests/test_sim*.gd` | `scripts/view/**` |\n"
            "| `Agent-UI` | `scripts/view/**`, `data/locales/**` | `scripts/sim/**` |\n",
            encoding="utf-8",
        )

        # Case 1: In-scope edit PASSES and writes mtime checkpoint
        res_ok = run_wave_gate(root, "W2", agent="Agent-Sim", changed_files=["scripts/sim/board.gd"])
        assert res_ok["ok"] is True and res_ok["out_of_scope_count"] == 0, res_ok
        status_data = json.loads((root / "qa" / "wave_status.json").read_text(encoding="utf-8"))
        assert status_data["waves"]["W2"]["ok"] is True
        assert isinstance(status_data["waves"]["W2"]["file_mtimes"]["scripts/sim/board.gd"], int)

        # Case 2: Out-of-scope edit FAILS
        res_bad = run_wave_gate(
            root,
            "W2",
            agent="Agent-Sim",
            changed_files=["scripts/sim/board.gd", "scripts/view/hud.gd"],
        )
        assert res_bad["ok"] is False and res_bad["out_of_scope_count"] == 1, res_bad
        assert res_bad["out_of_scope"][0]["file"] == "scripts/view/hud.gd"

        # Case 3: Template-style table headers also parse cleanly
        alt_contract = root / "docs" / "ALT_CONTRACT.md"
        alt_contract.write_text(
            "| Agent Role | Exclusive Write Paths | Read-Only Dependencies |\n"
            "|---|---|---|\n"
            "| `Agent-UI` | `scripts/view/**` | `scripts/sim/**` |\n",
            encoding="utf-8",
        )
        res_alt = run_wave_gate(root, "W3", agent="Agent-UI", contract=alt_contract, changed_files=["scripts/view/hud.gd"])
        assert res_alt["ok"] is True, res_alt

    print(json.dumps({"ok": True, "self_test": "PASS", "cases_verified": 3}))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Enforce multi-agent wave file ownership from docs/CONTRACT.md.")
    parser.add_argument("--target", help="Target game project directory")
    parser.add_argument("--wave", default="W1", help="Wave identifier (e.g. W1..W5)")
    parser.add_argument("--agent", default=None, help="Agent name from docs/CONTRACT.md (optional)")
    parser.add_argument("--contract", default=None, help="Override path to CONTRACT.md")
    parser.add_argument("--changed-files", default=None, help="Comma-separated list of changed relative file paths")
    parser.add_argument("--json", action="store_true", help="Emit compact JSON output")
    parser.add_argument("--self-test", action="store_true", help="Run built-in verification test")
    args = parser.parse_args()

    if args.self_test:
        return _self_test()

    if not args.target:
        parser.error("--target is required unless --self-test is specified.")

    changed_list: Optional[List[str]] = None
    if args.changed_files is not None:
        changed_list = [p.strip() for p in args.changed_files.split(",") if p.strip()]

    contract_path = Path(args.contract) if args.contract else None
    report = run_wave_gate(
        target=Path(args.target),
        wave=args.wave,
        agent=args.agent,
        contract=contract_path,
        changed_files=changed_list,
    )
    print(json.dumps(report, indent=None if args.json else 2, ensure_ascii=False))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
