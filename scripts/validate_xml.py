#!/usr/bin/env python3
"""Validate translated Android XML resources against source.json placeholders & escaping."""

import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Match printf format specifiers like %s, %d, %1$s, %2$02d, %.1f, %1$.2f (ignore literal %%)
FMT_RE = re.compile(r"%(?:(\d+)\$)?[-#+0,(]*\d*(?:\.\d+)?[sdfoxXeEgGcbu]")


def extract_placeholders(text):
    if not text:
        return []
    # Remove escaped %%
    cleaned = text.replace("%%", "")
    return sorted(m.group(0) for m in FMT_RE.finditer(cleaned))


def validate_package(pkg_dir, values_dir="values-en-rAU"):
    src_path = os.path.join(pkg_dir, "source.json")
    val_path = os.path.join(pkg_dir, values_dir)
    if not os.path.isfile(src_path):
        return [f"Missing source.json in {pkg_dir}"]
    with open(src_path, encoding="utf-8") as f:
        src = json.load(f)

    errors = []
    stats = {"strings": 0, "plurals": 0, "arrays": 0}

    strings_xml = os.path.join(val_path, "strings.xml")
    if os.path.isfile(strings_xml):
        try:
            tree = ET.parse(strings_xml)
            root = tree.getroot()
            seen = set()
            for elem in root.findall("string"):
                name = elem.attrib.get("name")
                if not name:
                    errors.append(f"{strings_xml}: <string> without name")
                    continue
                if name in seen:
                    errors.append(f"{strings_xml}: duplicate string '{name}'")
                seen.add(name)
                text = "".join(elem.itertext())
                if name in src["strings"]:
                    en_ph = extract_placeholders(src["strings"][name]["en"])
                    ku_ph = extract_placeholders(text)
                    if en_ph != ku_ph:
                        errors.append(
                            f"{strings_xml}: placeholder mismatch for '{name}': en={en_ph} vs ku={ku_ph}"
                        )
                stats["strings"] += 1
        except ET.ParseError as e:
            errors.append(f"{strings_xml}: XML parse error: {e}")

    plurals_xml = os.path.join(val_path, "plurals.xml")
    if os.path.isfile(plurals_xml):
        try:
            tree = ET.parse(plurals_xml)
            root = tree.getroot()
            for elem in root.findall("plurals"):
                name = elem.attrib.get("name")
                items = {it.attrib.get("quantity"): "".join(it.itertext()) for it in elem.findall("item")}
                if "other" not in items:
                    errors.append(f"{plurals_xml}: plural '{name}' missing 'other' quantity")
                if name in src["plurals"]:
                    en_other = src["plurals"][name]["en"].get("other", "")
                    en_ph = extract_placeholders(en_other)
                    for q, val in items.items():
                        ku_ph = extract_placeholders(val)
                        if en_ph and ku_ph != en_ph:
                            errors.append(
                                f"{plurals_xml}: placeholder mismatch for '{name}[{q}]': en={en_ph} vs ku={ku_ph}"
                            )
                stats["plurals"] += 1
        except ET.ParseError as e:
            errors.append(f"{plurals_xml}: XML parse error: {e}")

    arrays_xml = os.path.join(val_path, "arrays.xml")
    if os.path.isfile(arrays_xml):
        try:
            tree = ET.parse(arrays_xml)
            root = tree.getroot()
            for elem in root.findall("string-array"):
                name = elem.attrib.get("name")
                items = ["".join(it.itertext()) for it in elem.findall("item")]
                if name in src["arrays"]:
                    en_len = len(src["arrays"][name]["en"])
                    if len(items) != en_len:
                        errors.append(
                            f"{arrays_xml}: array '{name}' length mismatch: en={en_len} vs ku={len(items)}"
                        )
                stats["arrays"] += 1
        except ET.ParseError as e:
            errors.append(f"{arrays_xml}: XML parse error: {e}")

    return errors, stats


def main():
    parser = argparse.ArgumentParser(description="Validate Kurmanji XML translations")
    parser.add_argument("--values-dir", default="values-en-rAU")
    parser.add_argument("--packages", nargs="*")
    args = parser.parse_args()

    trans_root = os.path.join(PROJECT_ROOT, "translations")
    all_errors = []
    for key in sorted(os.listdir(trans_root)):
        if args.packages and key not in args.packages:
            continue
        pkg_dir = os.path.join(trans_root, key)
        if not os.path.isdir(pkg_dir):
            continue
        val_dir = os.path.join(pkg_dir, args.values_dir)
        if not os.path.isdir(val_dir):
            print(f"[EMPTY] {key:20s} (no {args.values_dir} yet)")
            continue
        res = validate_package(pkg_dir, args.values_dir)
        if isinstance(res, list):
            all_errors.extend(res)
        else:
            errs, stats = res
            all_errors.extend(errs)
            status = "OK" if not errs else f"FAIL ({len(errs)} errors)"
            print(
                f"[{status:16s}] {key:20s}: {stats['strings']:5d} strings, {stats['plurals']:3d} plurals, {stats['arrays']:3d} arrays"
            )

    if all_errors:
        print("\nValidation errors:")
        for e in all_errors[:50]:
            print("  -", e)
        if len(all_errors) > 50:
            print(f"  ... and {len(all_errors) - 50} more errors")
        sys.exit(1)
    print("\nAll validated XML files passed!")


if __name__ == "__main__":
    main()
