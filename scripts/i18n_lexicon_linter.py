#!/usr/bin/env python3
"""Games Academy I18n & Brand Lexicon Linter (Python 3.10+ stdlib only).

Validates localization JSON bundles before global launch:
  1. Key parity across all *.json locale files against the base locale
  2. Named {placeholder} token parity (prevents runtime formatting crashes)
  3. UI string length expansion ratio against --max-ratio (default 1.4x)
  4. Forbidden off-theme or placeholder terms loaded from --lexicon (JSON or Markdown)

Usage:
  python scripts/i18n_lexicon_linter.py --locales-dir locales --lexicon docs/lexicon.json --max-ratio 1.4 --json
  python scripts/i18n_lexicon_linter.py --self-test
"""
from __future__ import annotations

import argparse
import json
import re
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

PLACEHOLDER_RE = re.compile(r"(?<!\{)\{([A-Za-z0-9_.\-]+)(?::[^{}]+)?\}(?!\})")


def _flatten_strings(obj: Any, prefix: str = "") -> Dict[str, str]:
    flat: Dict[str, str] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            key_path = f"{prefix}.{k}" if prefix else str(k)
            if isinstance(v, dict):
                flat.update(_flatten_strings(v, key_path))
            elif isinstance(v, str):
                flat[key_path] = v
            else:
                flat[key_path] = str(v)
    return flat


def _extract_placeholders(text: str) -> List[str]:
    return sorted(PLACEHOLDER_RE.findall(text))


def _load_lexicon_terms(lexicon_path: Optional[Path]) -> Tuple[List[str], bool]:
    if not lexicon_path:
        return [], False
    if not lexicon_path.is_file():
        raise FileNotFoundError(f"Lexicon file not found: {lexicon_path}")

    raw = lexicon_path.read_text(encoding="utf-8")
    if lexicon_path.suffix.lower() == ".json":
        data = json.loads(raw)
        terms: List[str] = []
        case_sensitive = False
        if isinstance(data, list):
            terms = [str(t).strip() for t in data if str(t).strip()]
        elif isinstance(data, dict):
            case_sensitive = bool(data.get("case_sensitive", False))
            for key in ("forbidden_terms", "forbidden", "banned_terms", "banned"):
                val = data.get(key)
                if isinstance(val, list):
                    terms.extend(str(t).strip() for t in val if str(t).strip())
        return sorted(set(terms)), case_sensitive

    # Simple Markdown/text fallback: extract bullet items or `code` tokens under Forbidden sections
    terms = []
    for line in raw.splitlines():
        stripped = line.strip()
        if stripped.startswith(("-", "*")):
            item = stripped.lstrip("-* ").strip().strip("`")
            if item and not item.lower().startswith("term"):
                terms.append(item)
    return sorted(set(terms)), False


def _term_matches(text: str, term: str, case_sensitive: bool) -> bool:
    flags = 0 if case_sensitive else re.IGNORECASE
    escaped = re.escape(term)
    # Use word boundaries when the term begins/ends with word characters
    prefix = r"\b" if re.match(r"^\w", term) else ""
    suffix = r"\b" if re.search(r"\w$", term) else ""
    return re.search(f"{prefix}{escaped}{suffix}", text, flags) is not None


def lint_locales(
    locales_dir: Path,
    lexicon_path: Optional[Path] = None,
    base_locale: str = "en",
    max_ratio: float = 1.4,
    min_base_len: int = 4,
) -> Dict[str, Any]:
    locales_dir = locales_dir.resolve()
    if not locales_dir.exists() or not locales_dir.is_dir():
        return {
            "ok": False,
            "error": f"Locales directory does not exist: {locales_dir}",
            "errors": [],
        }

    locale_files = sorted(locales_dir.glob("*.json"))
    if not locale_files:
        return {
            "ok": False,
            "error": f"No *.json locale files found in: {locales_dir}",
            "errors": [],
        }

    loaded: Dict[str, Dict[str, str]] = {}
    errors: List[Dict[str, Any]] = []

    for lf in locale_files:
        loc_name = lf.stem
        try:
            raw_data = json.loads(lf.read_text(encoding="utf-8"))
            if not isinstance(raw_data, dict):
                errors.append(
                    {
                        "category": "invalid_locale_json",
                        "locale": loc_name,
                        "detail": "Locale root must be a JSON object.",
                    }
                )
                continue
            loaded[loc_name] = _flatten_strings(raw_data)
        except Exception as exc:
            errors.append(
                {
                    "category": "invalid_locale_json",
                    "locale": loc_name,
                    "detail": f"JSON parse error: {exc}",
                }
            )

    if not loaded:
        return {
            "ok": False,
            "locales_dir": str(locales_dir),
            "error_count": len(errors),
            "errors": errors,
        }

    resolved_base = base_locale if base_locale in loaded else sorted(loaded.keys())[0]
    base_map = loaded[resolved_base]
    base_keys: Set[str] = set(base_map.keys())

    try:
        forbidden_terms, case_sensitive = _load_lexicon_terms(lexicon_path)
    except Exception as exc:
        return {
            "ok": False,
            "error": f"Failed to load lexicon: {exc}",
            "errors": errors,
        }

    # Check forbidden terms across ALL locales (including base locale)
    for loc_name, strings in loaded.items():
        for key, val in strings.items():
            for term in forbidden_terms:
                if _term_matches(val, term, case_sensitive):
                    errors.append(
                        {
                            "category": "forbidden_lexicon_term",
                            "locale": loc_name,
                            "key": key,
                            "term": term,
                            "value": val,
                            "detail": f"Forbidden term '{term}' found in {loc_name}:{key}.",
                        }
                    )

    # Compare every target locale against the base locale
    for loc_name, strings in loaded.items():
        if loc_name == resolved_base:
            continue
        loc_keys = set(strings.keys())

        for missing in sorted(base_keys - loc_keys):
            errors.append(
                {
                    "category": "missing_key",
                    "locale": loc_name,
                    "key": missing,
                    "detail": f"Locale '{loc_name}' is missing key '{missing}' present in '{resolved_base}'.",
                }
            )

        for extra in sorted(loc_keys - base_keys):
            errors.append(
                {
                    "category": "extra_key",
                    "locale": loc_name,
                    "key": extra,
                    "detail": f"Locale '{loc_name}' has orphan key '{extra}' absent from '{resolved_base}'.",
                }
            )

        for key in sorted(base_keys.intersection(loc_keys)):
            base_val = base_map[key]
            loc_val = strings[key]

            base_ph = _extract_placeholders(base_val)
            loc_ph = _extract_placeholders(loc_val)
            if base_ph != loc_ph:
                errors.append(
                    {
                        "category": "placeholder_mismatch",
                        "locale": loc_name,
                        "key": key,
                        "expected_placeholders": base_ph,
                        "actual_placeholders": loc_ph,
                        "detail": (
                            f"Placeholder mismatch in {loc_name}:{key} "
                            f"(expected {base_ph}, got {loc_ph})."
                        ),
                    }
                )

            if len(base_val) >= min_base_len:
                ratio = len(loc_val) / max(len(base_val), 1)
                if ratio > max_ratio:
                    errors.append(
                        {
                            "category": "length_overflow",
                            "locale": loc_name,
                            "key": key,
                            "base_len": len(base_val),
                            "actual_len": len(loc_val),
                            "ratio": round(ratio, 3),
                            "max_ratio": max_ratio,
                            "detail": (
                                f"UI string expansion {ratio:.2f}x exceeds max {max_ratio:.2f}x "
                                f"in {loc_name}:{key}."
                            ),
                        }
                    )

    summary_by_category: Dict[str, int] = {}
    for err in errors:
        cat = err["category"]
        summary_by_category[cat] = summary_by_category.get(cat, 0) + 1

    return {
        "ok": len(errors) == 0,
        "locales_dir": str(locales_dir),
        "base_locale": resolved_base,
        "locales_checked": sorted(loaded.keys()),
        "base_key_count": len(base_keys),
        "max_ratio": max_ratio,
        "forbidden_terms_loaded": len(forbidden_terms),
        "error_count": len(errors),
        "summary_by_category": summary_by_category,
        "errors": errors,
    }


def _self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="gsk_i18n_test_") as tmp:
        tmp_path = Path(tmp)
        lexicon_file = tmp_path / "lexicon.json"
        lexicon_file.write_text(
            json.dumps({"forbidden_terms": ["TODO", "TBD", "CryptoCoin", "HP_RAW"]}),
            encoding="utf-8",
        )

        # Case 1: Valid multi-locale bundle must PASS
        valid_dir = tmp_path / "valid_locales"
        valid_dir.mkdir()
        (valid_dir / "en.json").write_text(
            json.dumps(
                {
                    "ui": {
                        "play": "Start Battle",
                        "wave": "Wave {current} of {total}",
                        "gold": "{player} earned {amount} gold",
                    }
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        (valid_dir / "vi.json").write_text(
            json.dumps(
                {
                    "ui": {
                        "play": "Bắt Đầu Trận",
                        "wave": "Đợt {current}/{total}",
                        "gold": "{player} nhận {amount} vàng",
                    }
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        valid_res = lint_locales(valid_dir, lexicon_file, max_ratio=1.4)
        assert valid_res["ok"] is True, f"Expected valid locales to pass: {valid_res}"
        assert valid_res["error_count"] == 0

        # Case 2: Failing bundle covering all 5 error categories
        bad_dir = tmp_path / "bad_locales"
        bad_dir.mkdir()
        (bad_dir / "en.json").write_text(
            json.dumps(
                {
                    "ui": {
                        "play": "Start",
                        "wave": "Wave {current} of {total}",
                        "shop": "Buy Sword",
                        "lore": "Ancient Shield",
                    }
                }
            ),
            encoding="utf-8",
        )
        (bad_dir / "de.json").write_text(
            json.dumps(
                {
                    "ui": {
                        "play": "Starten Sie jetzt sofort das extrem lange Gefecht",  # length_overflow
                        "wave": "Welle {welle} von {total}",  # placeholder_mismatch
                        # missing "shop" -> missing_key
                        "lore": "TODO Ancient CryptoCoin Shield",  # forbidden_lexicon_term
                        "orphan": "Unused string",  # extra_key
                    }
                }
            ),
            encoding="utf-8",
        )
        bad_res = lint_locales(bad_dir, lexicon_file, max_ratio=1.4)
        assert bad_res["ok"] is False, "Expected bad locales to fail"
        cats = bad_res["summary_by_category"]
        expected_cats = {
            "missing_key",
            "extra_key",
            "placeholder_mismatch",
            "length_overflow",
            "forbidden_lexicon_term",
        }
        assert expected_cats.issubset(set(cats.keys())), f"Missing categories: {expected_cats - set(cats.keys())}"

    print(
        json.dumps(
            {
                "self_test": "PASS",
                "valid_errors": valid_res["error_count"],
                "failing_errors_caught": bad_res["error_count"],
                "categories_verified": sorted(bad_res["summary_by_category"].keys()),
            }
        )
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Lint game localization JSON files for key parity, placeholders, expansion ratio, and lexicon compliance."
    )
    parser.add_argument("--locales-dir", help="Directory containing *.json locale files")
    parser.add_argument("--lexicon", help="Optional path to forbidden-terms lexicon (.json or .md)")
    parser.add_argument("--base-locale", default="en", help="Base locale filename stem (default: en)")
    parser.add_argument(
        "--max-ratio",
        type=float,
        default=1.4,
        help="Max allowed length expansion ratio vs base locale (default: 1.4)",
    )
    parser.add_argument("--json", action="store_true", help="Output compact JSON report")
    parser.add_argument("--self-test", action="store_true", help="Run built-in verification test suite")
    args = parser.parse_args()

    if args.self_test:
        return _self_test()

    if not args.locales_dir:
        parser.error("--locales-dir is required unless --self-test is specified.")

    lex_path = Path(args.lexicon) if args.lexicon else None
    report = lint_locales(
        locales_dir=Path(args.locales_dir),
        lexicon_path=lex_path,
        base_locale=args.base_locale,
        max_ratio=args.max_ratio,
    )

    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        status = "PASS" if report["ok"] else "FAIL"
        print(f"I18n Lexicon Linter: {status} ({report.get('error_count', 0)} errors)")
        for err in report.get("errors", []):
            print(f"  [{err['category']}] {err.get('locale', '?')}:{err.get('key', '*')} — {err['detail']}")

    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
