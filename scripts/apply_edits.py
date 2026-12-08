#!/usr/bin/env python3
"""
Apply user edits from edits.json (exported from review_kurmanji.html) OR
global find-and-replace term overrides across all translated_ku.json files.
"""

import argparse
import json
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRANS_ROOT = os.path.join(PROJECT_ROOT, "translations")


def main():
    parser = argparse.ArgumentParser(description="Apply edits.json to translated_ku.json files")
    parser.add_argument("edits_json", help="Path to edits.json exported from review_kurmanji.html")
    args = parser.parse_args()

    with open(args.edits_json, encoding="utf-8") as f:
        edits = json.load(f)

    by_pkg = {}
    for rk, new_val in edits.items():
        pkg, rtype, name = rk.split("|", 2)
        by_pkg.setdefault(pkg, []).append((rtype, name, new_val))

    applied = 0
    for pkg, items in by_pkg.items():
        tr_path = os.path.join(TRANS_ROOT, pkg, "translated_ku.json")
        if not os.path.isfile(tr_path):
            continue
        with open(tr_path, encoding="utf-8") as f:
            tr = json.load(f)
        for rtype, name, new_val in items:
            if rtype == "string":
                tr["strings"][name] = new_val
                applied += 1
            elif rtype == "plural":
                tr["plurals"][name] = json.loads(new_val)
                applied += 1
            elif rtype == "array":
                tr["arrays"][name] = [x.strip() for x in new_val.split(" | ")]
                applied += 1
        with open(tr_path, "w", encoding="utf-8") as f:
            json.dump(tr, f, ensure_ascii=False, indent=2)
        print(f"Updated {pkg}: {len(items)} edit(s)")

    print(f"\nTotal edits applied: {applied}")
    print("Next steps:")
    print("  python3 scripts/json_to_xml.py && python3 scripts/validate_xml.py")
    print("  python3 scripts/build_overlays.py && python3 scripts/repack_rom.py --verify")


if __name__ == "__main__":
    main()
