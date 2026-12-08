#!/usr/bin/env python3
"""Extract translatable Android strings (including multiline), plurals, and string-arrays via aapt2."""

import argparse
import json
import os
import re
import subprocess
import sys

import shutil

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def find_aapt2():
    candidates = [
        os.path.join(PROJECT_ROOT, "tools/build-tools/android-16/aapt2"),
        os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\build-tools\35.0.0\aapt2.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\build-tools\34.0.0\aapt2.exe"),
        shutil.which("aapt2"),
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    raise FileNotFoundError("aapt2 not found in tools/ or Android SDK build-tools")


AAPT2 = find_aapt2()

RES_HEADER_RE = re.compile(r"^\s*resource\s+0x[0-9a-fA-F]+\s+(string|plurals|array)/(\S+)")
CONFIG_STR_START_RE = re.compile(r'^\s*\(([^)]*)\)\s+(?:\(styled string\)\s+)?"(.*)$')
CONFIG_PLURAL_RE = re.compile(r"^\s*\(([^)]*)\)\s+\(plurals\)\s+size=(\d+)")
PLURAL_ITEM_RE = re.compile(r'^\s*(zero|one|two|few|many|other)="(.*)"\s*$')
CONFIG_ARRAY_RE = re.compile(r"^\s*\(([^)]*)\)\s+\(array\)\s+size=(\d+)")
KEEP_CFGS = ("", "en", "en-rGB", "en-rUS", "tr", "tr-rTR", "de", "de-rDE", "fr", "fr-rFR")

TECH_VALUE_RE = re.compile(r"^(https?://|com\.|org\.|android\.|miui\.|v?\d+(\.\d+)*$|/system/|/product/|#[0-9a-fA-F]{6,8}$|[A-Z0-9_.-]{3,}$)")


def unescape_aapt2_str(s):
    out = []
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "\\" and i + 1 < n:
            nxt = s[i + 1]
            if nxt == "n":
                out.append("\n")
                i += 2
                continue
            elif nxt == "t":
                out.append("\t")
                i += 2
                continue
            elif nxt == '"':
                out.append('"')
                i += 2
                continue
            elif nxt == "\\":
                out.append("\\")
                i += 2
                continue
            elif nxt == "'":
                out.append("'")
                i += 2
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def ends_with_unescaped_quote(s):
    if not s.endswith('"'):
        return False
    # Count trailing backslashes before the final quote
    bs = 0
    i = len(s) - 2
    while i >= 0 and s[i] == "\\":
        bs += 1
        i -= 1
    return (bs % 2) == 0


def parse_array_items(raw_block):
    raw = raw_block.strip()
    if not (raw.startswith("[") and raw.endswith("]")):
        return None
    inner = raw[1:-1].strip()
    if not inner:
        return []
    items = []
    i = 0
    n = len(inner)
    while i < n:
        while i < n and inner[i] in " \t\r\n,":
            i += 1
        if i >= n:
            break
        if inner[i] != '"':
            return None
        i += 1
        buf = []
        while i < n:
            if inner[i] == "\\" and i + 1 < n:
                buf.append(inner[i])
                buf.append(inner[i + 1])
                i += 2
            elif inner[i] == '"':
                i += 1
                break
            else:
                buf.append(inner[i])
                i += 1
        items.append(unescape_aapt2_str("".join(buf)))
    return items


def looks_like_ui_english(name, text):
    if not text or len(text) < 2 or len(text) > 500:
        return False
    if name.startswith(("config_", "abc_", "m3_", "material_", "androidx_", "common_google_")):
        return False
    if name.isupper() and "_" in name:
        return False
    t = text.strip()
    if TECH_VALUE_RE.match(t):
        return False
    # Must contain at least one lowercase ASCII letter (filters out codes/symbols/CJK-only)
    if not any("a" <= c <= "z" for c in t):
        return False
    return True


def dump_apk_resources(apk_path, include_unlocalized_en=False):
    proc = subprocess.run(
        [AAPT2, "dump", "resources", apk_path],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    lines = proc.stdout.splitlines()

    strings = {}
    plurals = {}
    arrays = {}

    cur_type = None
    cur_name = None
    cur_data = None
    mode = None  # "plural" | "array" | "ml_string"
    cur_cfg = None
    buf = []

    def flush_mode():
        nonlocal mode, buf, cur_cfg
        if mode == "array" and cur_data is not None and cur_cfg is not None:
            parsed = parse_array_items(" ".join(buf))
            if parsed is not None:
                cur_data[cur_cfg] = parsed
        elif mode == "ml_string" and cur_data is not None and cur_cfg is not None:
            joined = "\n".join(buf)
            if ends_with_unescaped_quote(joined):
                joined = joined[:-1]
            if cur_cfg in KEEP_CFGS:
                cur_data[cur_cfg] = unescape_aapt2_str(joined)
        mode = None
        buf = []
        cur_cfg = None

    for line in lines:
        if mode == "ml_string":
            if ends_with_unescaped_quote(line.rstrip()):
                buf.append(line.rstrip())
                flush_mode()
            else:
                buf.append(line)
            continue

        m = RES_HEADER_RE.match(line)
        if m:
            flush_mode()
            cur_type, cur_name = m.group(1), m.group(2)
            if cur_type == "string":
                cur_data = strings.setdefault(cur_name, {})
            elif cur_type == "plurals":
                cur_data = plurals.setdefault(cur_name, {})
            else:
                cur_data = arrays.setdefault(cur_name, {})
            continue

        if line.startswith("    resource "):
            flush_mode()
            cur_type = cur_name = cur_data = None
            continue

        if cur_type is None:
            continue

        if cur_type == "string":
            ms = CONFIG_STR_START_RE.match(line)
            if ms:
                cfg, rest = ms.group(1), ms.group(2)
                rstrip_rest = rest.rstrip()
                if ends_with_unescaped_quote(rstrip_rest):
                    if cfg in KEEP_CFGS:
                        cur_data[cfg] = unescape_aapt2_str(rstrip_rest[:-1])
                else:
                    mode = "ml_string"
                    cur_cfg = cfg
                    buf = [rest]

        elif cur_type == "plurals":
            mp = CONFIG_PLURAL_RE.match(line)
            if mp:
                cfg = mp.group(1)
                if cfg in KEEP_CFGS:
                    cur_cfg = cfg
                    cur_data.setdefault(cfg, {})
                    mode = "plural"
                else:
                    mode = None
                    cur_cfg = None
                continue
            if mode == "plural" and cur_cfg is not None:
                mi = PLURAL_ITEM_RE.match(line)
                if mi:
                    cur_data[cur_cfg][mi.group(1)] = unescape_aapt2_str(mi.group(2))

        elif cur_type == "array":
            ma = CONFIG_ARRAY_RE.match(line)
            if ma:
                flush_mode()
                cfg = ma.group(1)
                if cfg in KEEP_CFGS:
                    cur_cfg = cfg
                    mode = "array"
                    buf = []
                continue
            if mode == "array":
                buf.append(line.strip())
                if line.rstrip().endswith("]"):
                    flush_mode()

    flush_mode()

    trans_strings = {}
    for name, cfgs in strings.items():
        en = cfgs.get("") or cfgs.get("en-rUS") or cfgs.get("en-rGB") or cfgs.get("en")
        tr = cfgs.get("tr") or cfgs.get("tr-rTR")
        has_l10n = any(k in cfgs for k in ("tr", "tr-rTR", "de", "de-rDE", "fr", "fr-rFR"))
        if not en or not en.strip():
            continue
        if has_l10n:
            if name.startswith("config_") and not tr:
                continue
            trans_strings[name] = {"en": en, "tr": tr or ""}
        elif include_unlocalized_en and looks_like_ui_english(name, en):
            trans_strings[name] = {"en": en, "tr": ""}

    trans_plurals = {}
    for name, cfgs in plurals.items():
        en = cfgs.get("") or cfgs.get("en-rUS") or cfgs.get("en-rGB") or cfgs.get("en")
        tr = cfgs.get("tr") or cfgs.get("tr-rTR")
        has_l10n = any(k in cfgs for k in ("tr", "tr-rTR", "de", "de-rDE", "fr", "fr-rFR"))
        if not en or not has_l10n:
            continue
        trans_plurals[name] = {"en": en, "tr": tr or {}}

    trans_arrays = {}
    for name, cfgs in arrays.items():
        en = cfgs.get("") or cfgs.get("en-rUS") or cfgs.get("en-rGB") or cfgs.get("en")
        tr = cfgs.get("tr") or cfgs.get("tr-rTR")
        has_l10n = any(k in cfgs for k in ("tr", "tr-rTR", "de", "de-rDE", "fr", "fr-rFR"))
        if not en or not has_l10n:
            continue
        cmp_val = tr or cfgs.get("de") or cfgs.get("fr")
        if cmp_val == en:
            continue
        trans_arrays[name] = {"en": en, "tr": tr or []}

    special = {}
    for sname in ("special_locale_codes", "special_locale_names", "special_locale_codes_global", "special_locale_names_global"):
        if sname in arrays and "" in arrays[sname]:
            special[sname] = arrays[sname][""]

    return {
        "strings": trans_strings,
        "plurals": trans_plurals,
        "arrays": trans_arrays,
        "special_locales": special,
    }


def load_packages(cfg_path, phases=None):
    with open(cfg_path, encoding="utf-8") as f:
        cfg = json.load(f)
    pkgs = []
    for ph, plist in cfg.items():
        if phases and ph not in phases:
            continue
        for p in plist:
            p = dict(p)
            p["phase"] = ph
            pkgs.append(p)
    return pkgs


def main():
    parser = argparse.ArgumentParser(description="Extract translatable resources from configured APKs")
    parser.add_argument("--config", default=os.path.join(PROJECT_ROOT, "config/packages_all.json"))
    parser.add_argument("--phases", nargs="*", help="Subset of phases (phase1_core, phase2_settings_modules, phase3_apps)")
    parser.add_argument("--packages", nargs="*", help="Optional subset of package keys")
    args = parser.parse_args()

    with open(os.path.join(PROJECT_ROOT, "config/locale_config.json"), encoding="utf-8") as f:
        loc_cfg = json.load(f)

    extracted_root = loc_cfg["extracted_dir"]
    trans_root = os.path.join(PROJECT_ROOT, "translations")
    os.makedirs(trans_root, exist_ok=True)

    pkgs = load_packages(args.config, args.phases)
    total_s = total_p = total_a = 0
    for pkg in pkgs:
        key = pkg["key"]
        if args.packages and key not in args.packages:
            continue
        apk_path = pkg["apk_path"]
        if not os.path.isfile(apk_path):
            apk_path = os.path.join(PROJECT_ROOT, pkg["apk_path"])
        if not os.path.isfile(apk_path):
            apk_path = os.path.join(extracted_root, pkg["apk_path"])
        if not os.path.isfile(apk_path):
            print(f"[SKIP] Missing APK: {apk_path}", file=sys.stderr)
            continue
        data = dump_apk_resources(apk_path, include_unlocalized_en=pkg.get("include_unlocalized_en", False))
        data["meta"] = {
            "key": key,
            "phase": pkg["phase"],
            "label": pkg["label"],
            "target_package": pkg["target_package"],
            "apk_path": pkg["apk_path"],
        }
        out_dir = os.path.join(trans_root, key)
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "source.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        ns, np, na = len(data["strings"]), len(data["plurals"]), len(data["arrays"])
        total_s += ns
        total_p += np
        total_a += na
        print(f"[{pkg['phase'][:6]}] {key:22s} ({pkg['target_package']:32s}): {ns:5d} s, {np:3d} p, {na:3d} a")

    print(f"\nTOTAL translatable: {total_s} strings, {total_p} plurals, {total_a} arrays")


if __name__ == "__main__":
    main()
