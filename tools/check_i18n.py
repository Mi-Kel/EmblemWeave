#!/usr/bin/env python3
"""Check the EmblemWeave launcher's translation catalogs against its source.

The English source strings are the keys. This scans every tr("...") / text("...")
call, normalizes Rust line continuations, and reports keys that a catalog does
not translate. It also reports strings passed directly to common egui text APIs,
because those bypass translation entirely.

Usage:
    python tools/check_i18n.py             # report, exit 0
    python tools/check_i18n.py --strict    # exit 1 on gaps
    python tools/check_i18n.py --json      # machine-readable report

Placeholders in a translation must be a subset of the source's placeholders: a
translation may reorder them, but adding one is always a bug and dropping one
loses information.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_DIR = os.path.join(ROOT, "apps", "emblemweave", "src")
CATALOG_DIR = os.path.join(ROOT, "apps", "emblemweave", "assets", "i18n")
LANGUAGES = ["de", "es", "fr", "it", "ja", "pt", "ru", "tr", "zh"]

CONTINUATION = re.compile(r"\\\r?\n[ \t]*")
TRANSLATED = re.compile(r'\b(?:tr|text)\(\s*"((?:[^"\\]|\\.)*)"', re.S)
DIRECT_UI = re.compile(
    r'(?:ui\.label|ui\.button|ui\.heading|Button::new|Label::new|selected_text|'
    r'on_hover_text|on_disabled_hover_text|hint_text)\(\s*"((?:[^"\\]|\\.)*)"',
    re.S,
)
PLACEHOLDER = re.compile(r"\{[^{}]*\}|%%|%[-+0-9.#]*[sdifuxX]")


def normalize(text: str) -> str:
    return CONTINUATION.sub("", text)


def unescape(text: str) -> str:
    """Decode the Rust escapes that appear in catalog keys and UI strings."""
    text = normalize(text)
    try:
        return json.loads('"' + text + '"')
    except json.JSONDecodeError:
        # Rust accepts escapes JSON does not (\\' is the common one). Keep the
        # literal instead of failing the whole check.
        return text.replace("\\'", "'")


def rust_sources() -> list[str]:
    return sorted(glob.glob(os.path.join(SOURCE_DIR, "**", "*.rs"), recursive=True))


def scan() -> tuple[set[str], dict[str, set[str]], set[str]]:
    keys: set[str] = set()
    where: dict[str, set[str]] = {}
    direct: set[str] = set()
    for path in rust_sources():
        if path.endswith(os.sep + "i18n.rs"):
            continue
        rel = os.path.relpath(path, ROOT)
        text = open(path, encoding="utf-8").read()
        for match in TRANSLATED.finditer(text):
            value = unescape(match.group(1))
            keys.add(value)
            where.setdefault(value, set()).add(rel)
        for match in DIRECT_UI.finditer(text):
            value = unescape(match.group(1))
            if value and not value.isspace():
                direct.add(value)
                where.setdefault(value, set()).add(rel)
    return keys, where, direct


def load_catalog(language: str) -> dict[str, str]:
    path = os.path.join(CATALOG_DIR, f"{language}.json")
    raw = json.load(open(path, encoding="utf-8"))
    return {normalize(key): normalize(value) for key, value in raw.items()}


def placeholders(text: str) -> Counter:
    # %d inside a format spec is one placeholder; the regex already treats it so.
    return Counter(PLACEHOLDER.findall(text))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="fail on any gap")
    parser.add_argument("--json", action="store_true", help="print JSON only")
    parser.add_argument("--limit", type=int, default=40, help="reported examples per section")
    args = parser.parse_args()

    keys, where, direct = scan()
    catalogs = {language: load_catalog(language) for language in LANGUAGES}
    report: dict[str, object] = {
        "source_keys": len(keys),
        "direct_ui_strings": len(direct),
        "languages": {},
    }

    missing_any: set[str] = set()
    placeholder_gaps = 0
    for language, catalog in catalogs.items():
        missing = sorted(key for key in keys if key not in catalog)
        missing_any.update(missing)
        mismatched = []
        for key, translated in catalog.items():
            if key not in keys:
                continue
            source_ph = placeholders(key)
            translated_ph = placeholders(translated)
            if source_ph != translated_ph:
                mismatched.append((key, translated, source_ph, translated_ph))
        placeholder_gaps += len(mismatched)
        report["languages"][language] = {
            "entries": len(catalog),
            "missing": len(missing),
            "placeholder_mismatches": len(mismatched),
        }
        if not args.json:
            print(
                f"{language}: {len(catalog)} entries, {len(missing)} missing, "
                f"{len(mismatched)} placeholder mismatch(es)"
            )
            for key in missing[: args.limit]:
                print(f"  missing: {key!r}  ({', '.join(sorted(where.get(key, [])))})")
            for key, translated, source_ph, translated_ph in mismatched[: args.limit]:
                print(f"  placeholders: {key!r} -> {translated!r} ({source_ph} != {translated_ph})")

    if not args.json:
        print(f"\n{len(keys)} source keys scanned; {len(missing_any)} missing from at least one catalog")
        print(f"{len(direct)} strings are passed to a UI API without tr()/text():")
        for value in sorted(direct)[: args.limit]:
            print(f"  direct: {value!r}  ({', '.join(sorted(where.get(value, [])))})")
        if len(direct) > args.limit:
            print(f"  ... {len(direct) - args.limit} more")
        if placeholder_gaps:
            print(f"{placeholder_gaps} translation placeholder set(s) differ from the source")
    else:
        report["missing_union"] = sorted(missing_any)
        report["direct_ui"] = sorted(direct)
        print(json.dumps(report, ensure_ascii=False, indent=2))

    return 1 if args.strict and (missing_any or direct or placeholder_gaps) else 0


if __name__ == "__main__":
    sys.exit(main())
