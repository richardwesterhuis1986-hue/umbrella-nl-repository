#!/usr/bin/env python3
"""Audit the completeness and safety of the Umbrella Dutch PO overrides."""

from __future__ import annotations

import argparse
import ast
import json
import re
from collections import Counter
from pathlib import Path

DEFAULT_PO = Path("upstream/omega/plugin.video.umbrella/resources/language/resource.language.nl_nl/strings.po")
OVERRIDES = Path(__file__).with_name("translation-overrides.json")


def parse_fields(block: str) -> dict[str, str]:
    lines = block.splitlines()
    out: dict[str, str] = {}
    i = 0
    while i < len(lines):
        match = re.match(r"^(msgctxt|msgid_plural|msgid|msgstr(?:\[\d+\])?)\s+(.*)$", lines[i])
        if not match:
            i += 1
            continue
        key, raw = match.group(1), match.group(2).strip()
        try:
            value = ast.literal_eval(raw)
        except (SyntaxError, ValueError):
            i += 1
            continue
        i += 1
        while i < len(lines) and lines[i].lstrip().startswith('"'):
            value += ast.literal_eval(lines[i].strip())
            i += 1
        out[key] = value
    return out


def placeholders(text: str) -> Counter:
    return Counter(re.findall(r"%(?:\d+\$)?[0-9.+\-#]*[sdif]", text))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--po", type=Path, default=DEFAULT_PO)
    parser.add_argument("--output", type=Path, default=Path("translation-audit.json"))
    args = parser.parse_args()

    po_text = args.po.read_text(encoding="utf-8-sig")
    overrides = json.loads(OVERRIDES.read_text(encoding="utf-8"))
    by_key = {(entry["context"], entry["msgid"]): entry["msgstr"] for entry in overrides}

    entries = {}
    for block in re.split(r"\n\s*\n", po_text):
        fields = parse_fields(block)
        if fields.get("msgid") and fields.get("msgctxt"):
            entries[(fields["msgctxt"], fields["msgid"])] = fields.get("msgstr", "")

    matching_overrides = 0
    missing_overrides = []
    already_translated = 0
    bad_placeholders = []
    applied_capable = 0

    for key, translation in by_key.items():
        current = entries.get(key)
        if current is None:
            missing_overrides.append({"context": key[0], "msgid": key[1]})
            continue
        matching_overrides += 1
        if current:
            already_translated += 1
        else:
            applied_capable += 1
        if placeholders(key[1]) != placeholders(translation):
            bad_placeholders.append({"context": key[0], "msgid": key[1], "msgstr": translation})

    untranslated = [
        {"context": context, "msgid": msgid}
        for (context, msgid), translation in entries.items()
        if not translation
    ]
    untranslated_without_override = [
        entry for entry in untranslated
        if (entry["context"], entry["msgid"]) not in by_key
    ]
    report = {
        "po_file": str(args.po),
        "po_entries": len(entries),
        "untranslated_entries": len(untranslated),
        "overrides": len(by_key),
        "matching_overrides": matching_overrides,
        "overrides_for_removed_or_changed_source": len(missing_overrides),
        "overrides_on_already_translated_entries": already_translated,
        "currently_applicable_overrides": applied_capable,
        "untranslated_entries_covered_by_overrides": sum(
            1 for entry in untranslated
            if (entry["context"], entry["msgid"]) in by_key
        ),
        "untranslated_entries_without_override": sum(
            1 for entry in untranslated
            if (entry["context"], entry["msgid"]) not in by_key
        ),
        "placeholder_mismatches": bad_placeholders,
        "untranslated_entries_sample": untranslated[:100],
        "untranslated_entries_without_override_sample": untranslated_without_override[:100],
        "stale_overrides_sample": missing_overrides[:100],
        "status": "ok" if not bad_placeholders else "failed",
    }
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if not k.endswith("_sample")}, indent=2, ensure_ascii=False))
    if bad_placeholders:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
