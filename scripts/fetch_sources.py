#!/usr/bin/env python3
"""
Download & cross-compare 7 independent open-source Kurmanji (ku) localization sources:
  1. Unicode CLDR (ku.xml)
  2. GNOME Control Center (po/ku.po) — OS Settings terminology
  3. GNOME Shell (po/ku.po)          — SystemUI / Lock screen / Notifications
  4. GNOME GTK (po/ku.po)            — Core OS UI controls
  5. Mozilla Firefox (ku mobile/toolkit)
  6. Wikipedia Android (values-ku/strings.xml)
  7. VLC Android (values-ku/strings.xml)

Builds a consensus Multi-Source Translation Memory (config/tm_multisource.json)
by ranking candidate Kurmanji translations by how many independent sources agree.
"""

import collections
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES_DIR = os.path.join(PROJECT_ROOT, "work/l10n_sources")

ANDROID_XML_SOURCES = [
    {
        "id": "wikipedia_android",
        "name": "Wikipedia Android",
        "en": "https://raw.githubusercontent.com/wikimedia/apps-android-wikipedia/main/app/src/main/res/values/strings.xml",
        "ku": "https://raw.githubusercontent.com/wikimedia/apps-android-wikipedia/main/app/src/main/res/values-ku/strings.xml",
    },
    {
        "id": "vlc_android",
        "name": "VLC Android",
        "en": "https://code.videolan.org/videolan/vlc-android/-/raw/master/application/resources/src/main/res/values/strings.xml",
        "ku": "https://code.videolan.org/videolan/vlc-android/-/raw/master/application/resources/src/main/res/values-ku/strings.xml",
    },
]

PO_SOURCES = [
    {
        "id": "gnome_control_center",
        "name": "GNOME Control Center (Settings)",
        "url": "https://raw.githubusercontent.com/GNOME/gnome-control-center/main/po/ku.po",
    },
    {
        "id": "gnome_shell",
        "name": "GNOME Shell (SystemUI)",
        "url": "https://raw.githubusercontent.com/GNOME/gnome-shell/main/po/ku.po",
    },
    {
        "id": "gnome_gtk",
        "name": "GNOME GTK (Core UI)",
        "url": "https://raw.githubusercontent.com/GNOME/gtk/main/po/ku.po",
    },
    {
        "id": "gnome_nautilus",
        "name": "GNOME Files (Nautilus)",
        "url": "https://raw.githubusercontent.com/GNOME/nautilus/main/po/ku.po",
    },
]

FIREFOX_FTL_FILES = [
    "browser/browser/preferences/preferences.ftl",
    "browser/browser/browser.ftl",
    "toolkit/toolkit/global/commonDialog.ftl",
    "toolkit/toolkit/global/textActions.ftl",
    "mobile/android/android-components/components/browser/menu/src/main/res/values-ku/strings.xml",
]


def download(url, dst):
    if os.path.isfile(dst) and os.path.getsize(dst) > 100:
        return os.path.getsize(dst)
    req = urllib.request.Request(url, headers={"User-Agent": "HyperOS3-Kurmanji-L10n/1.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        data = r.read()
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "wb") as f:
        f.write(data)
    return len(data)


def is_latin_kurmanji(text):
    for ch in text:
        if "\u0600" <= ch <= "\u06FF" or "\u0750" <= ch <= "\u077F":
            return False
    return True


def clean_ui_text(s):
    # Strip GNOME/GTK mnemonic underscores like _Cancel -> Cancel (but not snake_case)
    s = re.sub(r"(?<!\w)_([A-Za-zÇÊÎŞÛçêîşû])", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def parse_android_strings(xml_path):
    res = {}
    try:
        tree = ET.parse(xml_path)
        for el in tree.getroot().findall("string"):
            name = el.attrib.get("name")
            txt = "".join(el.itertext()).strip()
            if name and txt:
                txt = txt.replace("\\'", "'").replace('\\"', '"').replace("\\n", "\n")
                if txt.startswith('"') and txt.endswith('"') and len(txt) >= 2:
                    txt = txt[1:-1]
                res[name] = txt
    except Exception as e:
        print(f"  [WARN] parse_android_strings({xml_path}): {e}", file=sys.stderr)
    return res


def unescape_po(s):
    return s.replace('\\"', '"').replace("\\n", "\n").replace("\\t", "\t").replace("\\\\", "\\")


def parse_po_file(po_path):
    """Parse GNU gettext .po file into list of (msgid, msgstr) pairs (excluding fuzzy/obsolete)."""
    pairs = []
    with open(po_path, encoding="utf-8", errors="replace") as f:
        lines = f.readlines()

    fuzzy = False
    state = None
    msgid = []
    msgstr = []

    def flush():
        nonlocal fuzzy, state, msgid, msgstr
        if not fuzzy and msgid and msgstr:
            en = clean_ui_text(unescape_po("".join(msgid)))
            ku = clean_ui_text(unescape_po("".join(msgstr)))
            if en and ku and en != ku and is_latin_kurmanji(ku):
                # Skip long multi-paragraph help docs / credits
                if len(en) <= 120 and len(ku) <= 140 and "\n" not in en:
                    pairs.append((en, ku))
        fuzzy = False
        state = None
        msgid = []
        msgstr = []

    for raw in lines:
        line = raw.strip()
        if not line:
            flush()
            continue
        if line.startswith("#~"):
            continue
        if line.startswith("#,") and "fuzzy" in line:
            fuzzy = True
            continue
        if line.startswith("#"):
            continue
        if line.startswith("msgid "):
            flush()
            state = "id"
            m = re.match(r'^msgid\s+"(.*)"$', line)
            if m:
                msgid.append(m.group(1))
        elif line.startswith("msgstr "):
            state = "str"
            m = re.match(r'^msgstr\s+"(.*)"$', line)
            if m:
                msgstr.append(m.group(1))
        elif line.startswith("msgid_plural") or line.startswith("msgstr["):
            state = None
        elif line.startswith('"') and line.endswith('"'):
            inner = line[1:-1]
            if state == "id":
                msgid.append(inner)
            elif state == "str":
                msgstr.append(inner)
    flush()
    return pairs


def parse_ftl_file(ftl_path):
    """Parse simple key = value entries from Mozilla Fluent (.ftl) file."""
    res = {}
    with open(ftl_path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = re.match(r"^([a-zA-Z0-9_-]+)\s*=\s*(.+)$", line)
            if m:
                k, v = m.group(1), m.group(2).strip()
                if "{" not in v and len(v) <= 100:
                    res[k] = v
    return res


def parse_cldr_ku(cldr_path):
    """Extract authoritative Kurmanji months, days, and day periods from Unicode CLDR ku.xml."""
    out = {"months": [], "months_short": [], "days": {}, "days_short": {}}
    if not os.path.isfile(cldr_path):
        return out
    try:
        tree = ET.parse(cldr_path)
        root = tree.getroot()
        greg = root.find(".//calendar[@type='gregorian']")
        if greg is not None:
            m_wide = greg.find(".//monthContext[@type='format']/monthWidth[@type='wide']")
            if m_wide is not None:
                out["months"] = [el.text for el in m_wide.findall("month") if el.text]
            m_abbr = greg.find(".//monthContext[@type='format']/monthWidth[@type='abbreviated']")
            if m_abbr is not None:
                out["months_short"] = [el.text for el in m_abbr.findall("month") if el.text]
            d_wide = greg.find(".//dayContext[@type='format']/dayWidth[@type='wide']")
            if d_wide is not None:
                out["days"] = {el.attrib["type"]: el.text for el in d_wide.findall("day") if el.text}
            d_abbr = greg.find(".//dayContext[@type='format']/dayWidth[@type='abbreviated']")
            if d_abbr is not None:
                out["days_short"] = {el.attrib["type"]: el.text for el in d_abbr.findall("day") if el.text}
    except Exception as e:
        print(f"  [WARN] CLDR parse error: {e}", file=sys.stderr)
    return out


def main():
    os.makedirs(SOURCES_DIR, exist_ok=True)
    term_votes = collections.defaultdict(lambda: collections.defaultdict(list))
    active_sources = []

    # 1. Unicode CLDR ku.xml
    cldr_dst = os.path.join(SOURCES_DIR, "cldr_ku.xml")
    cldr_data = {}
    try:
        download("https://raw.githubusercontent.com/unicode-org/cldr/main/common/main/ku.xml", cldr_dst)
        cldr_data = parse_cldr_ku(cldr_dst)
        print(f"[OK]   Unicode CLDR ku.xml     : {len(cldr_data.get('months', []))} months, {len(cldr_data.get('days', {}))} days")
        active_sources.append("unicode_cldr")
    except Exception as e:
        print(f"[SKIP] Unicode CLDR: {e}")

    # 2. Android XML sources (Wikipedia, VLC)
    for src in ANDROID_XML_SOURCES:
        sid = src["id"]
        en_dst = os.path.join(SOURCES_DIR, f"{sid}_en.xml")
        ku_dst = os.path.join(SOURCES_DIR, f"{sid}_ku.xml")
        try:
            download(src["en"], en_dst)
            download(src["ku"], ku_dst)
        except Exception as e:
            print(f"[SKIP] {src['name']:30s}: {e}")
            continue
        en_map = parse_android_strings(en_dst)
        ku_map = parse_android_strings(ku_dst)
        kept = 0
        for k, ku_val in ku_map.items():
            if k in en_map:
                en_val = clean_ui_text(en_map[k])
                ku_val = clean_ui_text(ku_val)
                if en_val and ku_val and en_val != ku_val and is_latin_kurmanji(ku_val) and len(en_val) <= 120:
                    term_votes[en_val.lower()][ku_val].append(sid)
                    kept += 1
        print(f"[OK]   {src['name']:30s}: {kept:5d} pairs")
        if kept:
            active_sources.append(sid)

    # 3. GNOME .po sources (Control Center, Shell, GTK, Nautilus)
    for src in PO_SOURCES:
        sid = src["id"]
        dst = os.path.join(SOURCES_DIR, f"{sid}_ku.po")
        try:
            download(src["url"], dst)
        except Exception as e:
            print(f"[SKIP] {src['name']:30s}: {e}")
            continue
        pairs = parse_po_file(dst)
        for en_val, ku_val in pairs:
            term_votes[en_val.lower()][ku_val].append(sid)
        print(f"[OK]   {src['name']:30s}: {len(pairs):5d} pairs")
        if pairs:
            active_sources.append(sid)

    # 4. Mozilla Firefox FTL (compare en-US from firefox-l10n-source vs ku from firefox-l10n)
    ff_kept = 0
    for rel in [
        "browser/browser/preferences/preferences.ftl",
        "browser/browser/browser.ftl",
        "toolkit/toolkit/global/commonDialog.ftl",
        "toolkit/toolkit/global/textActions.ftl",
    ]:
        safe = rel.replace("/", "_")
        ku_dst = os.path.join(SOURCES_DIR, f"ff_ku_{safe}")
        en_dst = os.path.join(SOURCES_DIR, f"ff_en_{safe}")
        try:
            download(f"https://raw.githubusercontent.com/mozilla-l10n/firefox-l10n/main/ku/{rel}", ku_dst)
            download(f"https://raw.githubusercontent.com/mozilla-l10n/firefox-l10n-source/main/{rel}", en_dst)
            en_m = parse_ftl_file(en_dst)
            ku_m = parse_ftl_file(ku_dst)
            for k, ku_val in ku_m.items():
                if k in en_m:
                    en_val = clean_ui_text(en_m[k])
                    ku_val = clean_ui_text(ku_val)
                    if en_val and ku_val and en_val != ku_val and is_latin_kurmanji(ku_val):
                        term_votes[en_val.lower()][ku_val].append("mozilla_firefox")
                        ff_kept += 1
        except Exception:
            pass
    if ff_kept:
        print(f"[OK]   {'Mozilla Firefox (ku)':30s}: {ff_kept:5d} pairs")
        active_sources.append("mozilla_firefox")

    # Build consensus TM ranked by distinct source agreement
    consensus = {}
    multi_agreed = 0
    for en_low, votes in sorted(term_votes.items()):
        # Group case-insensitively while preserving best casing
        by_norm = collections.defaultdict(lambda: {"sources": set(), "forms": collections.Counter()})
        for ku_val, sids in votes.items():
            norm = ku_val.lower()
            by_norm[norm]["sources"].update(sids)
            by_norm[norm]["forms"][ku_val] += len(sids)
        ranked = sorted(
            (
                (info["forms"].most_common(1)[0][0], sorted(info["sources"]))
                for info in by_norm.values()
            ),
            key=lambda x: (len(x[1]), -len(x[0])),
            reverse=True,
        )
        best_ku, best_sids = ranked[0]
        if len(best_sids) >= 2:
            multi_agreed += 1
        consensus[en_low] = {
            "best": best_ku,
            "sources": best_sids,
            "alternatives": [{"ku": k, "sources": s} for k, s in ranked[1:4]],
        }

    out_path = os.path.join(PROJECT_ROOT, "config/tm_multisource.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "active_sources": active_sources,
                "cldr": cldr_data,
                "total_unique_en": len(consensus),
                "multi_source_agreed": multi_agreed,
                "entries": consensus,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    print(f"\n=== MULTI-SOURCE CONSENSUS SUMMARY ===")
    print(f"Active sources ({len(active_sources)}): {', '.join(active_sources)}")
    print(f"Total unique EN->KU pairs: {len(consensus)} | Agreed by >=2 sources: {multi_agreed}")
    print("\n=== KEY UI TERMS COMPARISON ===")
    probe = [
        "settings", "preferences", "cancel", "ok", "save", "delete", "remove", "edit",
        "search", "share", "copy", "paste", "cut", "open", "close", "back", "next",
        "notifications", "notification", "display", "screen", "sound", "battery", "power",
        "network", "wi-fi", "bluetooth", "privacy", "security", "password", "language",
        "keyboard", "storage", "memory", "files", "folder", "applications", "apps",
        "about", "help", "update", "download", "install", "uninstall", "restart", "power off",
        "lock", "unlock", "allow", "deny", "enable", "disable", "default", "details",
        "connected", "disconnected", "unknown", "none", "all", "clear", "accessibility",
        "date & time", "location", "volume", "brightness", "dark", "light", "silent",
    ]
    for p in probe:
        if p in consensus:
            e = consensus[p]
            alts = ", ".join(f"{a['ku']}({len(a['sources'])})" for a in e["alternatives"])
            print(f"  {p:16s} => {e['best']:24s} [{len(e['sources'])} src: {','.join(e['sources'])}]" + (f" | alts: {alts}" if alts else ""))


if __name__ == "__main__":
    main()
