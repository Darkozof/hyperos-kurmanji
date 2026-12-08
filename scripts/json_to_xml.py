#!/usr/bin/env python3
"""Convert translations/<pkg>/translated_ku.json into valid Android XML files (values-en-rAU)."""

import argparse
import json
import os
import re
import sys
import xml.sax.saxutils as saxutils

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FMT_RE = re.compile(r"%(?:(\d+)\$)?[-#+0,(]*\d*(?:\.\d+)?[sdfoxXeEgGcbu]")


def extract_placeholders(text):
    if not text:
        return []
    cleaned = text.replace("%%", "")
    return sorted(m.group(0) for m in FMT_RE.finditer(cleaned))


XML_INVALID_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufffe\uffff]")


def android_escape(text):
    """Escape plain UTF-8 string into valid Android <string> / <item> content."""
    s = XML_INVALID_RE.sub("", text)
    s = s.replace("\\", "\\\\")
    s = s.replace("\n", "\\n").replace("\t", "\\t").replace("\r", "")
    s = s.replace("'", "\\'").replace('"', '\\"')
    # Leading @ or ? would be interpreted as resource reference by aapt2 unless escaped
    if s.startswith("@") or s.startswith("?"):
        s = "\\" + s
    # XML entity escaping (&, <, >)
    s = saxutils.escape(s)
    # Preserve leading/trailing whitespace by wrapping in quotes if needed
    if s and (s[0] == " " or s[-1] == " "):
        s = f'"{s}"'
    return s


def needs_formatted_false(text):
    """Match aapt2's rule: if >=2 non-escaped '%' specifiers exist and any is non-positional, mark formatted='false'."""
    cleaned = text.replace("%%", "")
    specs = list(re.finditer(r"%(?:(\d+)\$)?[^\s%]", cleaned))
    if len(specs) <= 1:
        return False
    return any(m.group(1) is None for m in specs)


def convert_package(pkg_dir, values_dir="values-en-rAU", strict=False):
    src_path = os.path.join(pkg_dir, "source.json")
    tr_path = os.path.join(pkg_dir, "translated_ku.json")
    if not os.path.isfile(tr_path):
        return None

    with open(src_path, encoding="utf-8") as f:
        src = json.load(f)
    with open(tr_path, encoding="utf-8") as f:
        tr = json.load(f)

    out_dir = os.path.join(pkg_dir, values_dir)
    os.makedirs(out_dir, exist_ok=True)

    skipped = []
    counts = {"strings": 0, "plurals": 0, "arrays": 0}

    # 1. strings.xml
    tr_strings = tr.get("strings", {})
    if tr_strings:
        lines = ['<?xml version="1.0" encoding="utf-8"?>', "<resources>"]
        for name, val in tr_strings.items():
            if not isinstance(val, str) or not val.strip():
                continue
            if name not in src["strings"]:
                continue
            en_text = src["strings"][name]["en"]
            if extract_placeholders(en_text) != extract_placeholders(val):
                skipped.append(f"string/{name}: placeholder mismatch (en={extract_placeholders(en_text)} vs ku={extract_placeholders(val)})")
                if strict:
                    continue
                continue
            extra = ' formatted="false"' if needs_formatted_false(val) else ""
            lines.append(f'    <string name="{name}"{extra}>{android_escape(val)}</string>')
            counts["strings"] += 1
        lines.append("</resources>")
        with open(os.path.join(out_dir, "strings.xml"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    # 2. plurals.xml
    tr_plurals = tr.get("plurals", {})
    if tr_plurals:
        lines = ['<?xml version="1.0" encoding="utf-8"?>', "<resources>"]
        for name, qmap in tr_plurals.items():
            if not isinstance(qmap, dict) or "other" not in qmap:
                continue
            if name not in src["plurals"]:
                continue
            en_other = src["plurals"][name]["en"].get("other", "")
            en_ph = extract_placeholders(en_other)
            valid_q = {}
            bad = False
            for q in ("zero", "one", "two", "few", "many", "other"):
                if q in qmap and isinstance(qmap[q], str) and qmap[q].strip():
                    if en_ph and extract_placeholders(qmap[q]) != en_ph:
                        skipped.append(f"plurals/{name}[{q}]: placeholder mismatch")
                        bad = True
                        break
                    valid_q[q] = qmap[q]
            if bad or "other" not in valid_q:
                continue
            lines.append(f'    <plurals name="{name}">')
            for q, v in valid_q.items():
                lines.append(f'        <item quantity="{q}">{android_escape(v)}</item>')
            lines.append("    </plurals>")
            counts["plurals"] += 1
        lines.append("</resources>")
        with open(os.path.join(out_dir, "plurals.xml"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    # 3. arrays.xml
    tr_arrays = tr.get("arrays", {})
    if tr_arrays:
        lines = ['<?xml version="1.0" encoding="utf-8"?>', "<resources>"]
        for name, items in tr_arrays.items():
            if not isinstance(items, list) or name not in src["arrays"]:
                continue
            if len(items) != len(src["arrays"][name]["en"]):
                skipped.append(f"array/{name}: length mismatch ({len(items)} vs {len(src['arrays'][name]['en'])})")
                continue
            lines.append(f'    <string-array name="{name}">')
            for it in items:
                lines.append(f"        <item>{android_escape(str(it))}</item>")
            lines.append("    </string-array>")
            counts["arrays"] += 1
        lines.append("</resources>")
        with open(os.path.join(out_dir, "arrays.xml"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    return counts, skipped


def main():
    parser = argparse.ArgumentParser(description="Generate Android XMLs from translated_ku.json")
    parser.add_argument("--values-dir", default="values-en-rAU")
    parser.add_argument("--packages", nargs="*")
    args = parser.parse_args()

    trans_root = os.path.join(PROJECT_ROOT, "translations")
    for key in sorted(os.listdir(trans_root)):
        if args.packages and key not in args.packages:
            continue
        pkg_dir = os.path.join(trans_root, key)
        if not os.path.isdir(pkg_dir):
            continue
        res = convert_package(pkg_dir, args.values_dir)
        if res is None:
            continue
        counts, skipped = res
        print(
            f"[XML] {key:20s}: {counts['strings']:5d} strings, {counts['plurals']:3d} plurals, {counts['arrays']:3d} arrays (skipped={len(skipped)})"
        )
        for s in skipped[:10]:
            print("   !", s)


if __name__ == "__main__":
    main()
