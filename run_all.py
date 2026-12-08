"""
Unified single-run end-to-end workflow for HyperOS 3 Kurmanji localization.

Executes all remaining translation groups sequentially (Phase 2 remaining 19 pkgs in
5-package groups + Phase 3 13 pkgs in 5-package groups) using at most 3 parallel flash
agents per wave, anchored on the compact glossary_ku.json, checkpointing master_tm_ku.json
after every wave and materializing translated_ku.json after every group.

Once all translation groups finish, automatically runs Phase 4 packaging & verification:
  1. scripts/json_to_xml.py
  2. scripts/validate_xml.py
  3. scripts/build_overlays.py
  4. scripts/build_review_page.py
  5. scripts/repack_rom.py --verify
"""

import json
import os
import re
import subprocess
import sys

PROJECT_ROOT = "/home/darkozof/hyperos3-kurmanji"
TRANS_ROOT = os.path.join(PROJECT_ROOT, "translations")
MASTER_TM_PATH = os.path.join(TRANS_ROOT, "master_tm_ku.json")
GLOSSARY_PATH = os.path.join(PROJECT_ROOT, "config/glossary_ku.json")
PACKAGES_ALL_PATH = os.path.join(PROJECT_ROOT, "config/packages_all.json")

BATCH_SIZE = int(args.get("batch_size", 100))
WAVE_SIZE = max(1, min(int(args.get("wave_size", 3)), 3))
MODEL_TIER = args.get("model", "flash")

GROUPS = [
    ("Faz 2 Grup 2 (5 paket)", [
        "misettings", "notification_center", "miui_aod", "miui_wallpaper", "theme_manager",
    ]),
    ("Faz 2 Grup 3 (5 paket)", [
        "personal_assistant", "teleservice", "telecom", "hyper_phone", "miui_bluetooth",
    ]),
    ("Faz 2 Grup 4 (5 paket)", [
        "mi_share", "mirror", "milink_service", "miui_wifi_dialog", "xiaomi_account",
    ]),
    ("Faz 2 Grup 5 (4 paket)", [
        "cloud_service", "cloud_backup", "updater", "settings_intelligence",
    ]),
    ("Faz 3 Grup 1 (5 paket)", [
        "camera", "gallery", "media_editor", "deskclock", "contacts",
    ]),
    ("Faz 3 Grup 2 (5 paket)", [
        "mms", "file_explorer", "notes", "calendar", "weather",
    ]),
    ("Faz 3 Grup 3 (3 paket)", [
        "calculator", "screen_recorder", "screenshot",
    ]),
]

FMT_RE = re.compile(r"%(?:(\d+)\$)?[-#+0,(]*\d*(?:\.\d+)?[sdfoxXeEgGcbu]")


def placeholders(text):
    return sorted(m.group(0) for m in FMT_RE.finditer((text or "").replace("%%", "")))


def is_latin_kurmanji(text):
    for ch in text:
        if "\u0600" <= ch <= "\u06FF" or "\u0750" <= ch <= "\u077F":
            return False
    return True


def pair_key(en, tr):
    return f"{en}\u241f{tr}"


with open(GLOSSARY_PATH, encoding="utf-8") as f:
    glossary = json.load(f)["terms"]
glossary_low = {k.lower(): v for k, v in glossary.items()}
CORE_GLOSSARY_TEXT = json.dumps(glossary, ensure_ascii=False)

with open(PACKAGES_ALL_PATH, encoding="utf-8") as f:
    packages_all_cfg = json.load(f)
ALL_PACKAGE_KEYS = [p["key"] for plist in packages_all_cfg.values() for p in plist]

if os.path.isfile(MASTER_TM_PATH):
    with open(MASTER_TM_PATH, encoding="utf-8") as f:
        master_tm = json.load(f)
else:
    master_tm = {"strings": {}, "plurals": {}, "arrays": {}}


def save_master():
    tmp = MASTER_TM_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(master_tm, f, ensure_ascii=False, indent=2)
    os.replace(tmp, MASTER_TM_PATH)


STR_SCHEMA = {
    "type": "object",
    "properties": {
        "translations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "ku": {"type": "string"},
                },
                "required": ["id", "ku"],
            },
        }
    },
    "required": ["translations"],
}

PLURAL_SCHEMA = {
    "type": "object",
    "properties": {
        "plurals": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "one": {"type": "string"},
                    "other": {"type": "string"},
                },
                "required": ["id", "one", "other"],
            },
        }
    },
    "required": ["plurals"],
}

ARRAY_SCHEMA = {
    "type": "object",
    "properties": {
        "arrays": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "items": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["id", "items"],
            },
        }
    },
    "required": ["arrays"],
}


def make_string_prompt(label, batch_idx, chunk):
    items_payload = [
        {"id": idx, "en": info["en"], "tr": info["tr"]}
        for idx, (pk, info) in enumerate(chunk)
    ]
    return (
        f"Translate Android/HyperOS 3 UI string batch ({label} #{batch_idx}) into standard, natural Kurmanji Kurdish (Kurdî - Kurmancî, Hawar Latin alphabet).\n\n"
        "METHOD (FAST & CONSISTENT):\n"
        "- Translate directly using English ('en'), Xiaomi Turkish ('tr'), and the compact Kurmanji glossary below.\n"
        "- Do NOT perform web searches, external lookups, or file reads. Call `finish` immediately with the completed JSON.\n"
        "- Only apply extra terminological care for genuinely ambiguous technical terms or new HyperOS 3 features; keep everyday UI strings crisp, natural, and consistent with the glossary.\n\n"
        "STRICT RULES:\n"
        "1. Preserve ALL placeholders EXACTLY as in 'en': %s, %d, %1$s, %2$d, %.1f, %%, \\n, {0,number,integer}, HTML tags. Never drop, translate, or alter any placeholder.\n"
        "2. Keep brand/tech terms unchanged: Wi-Fi, Bluetooth, NFC, VPN, SIM, PIN, GPS, 5G, 4G, USB, HyperOS, Xiaomi, Redmi, Mi, Android, Google, SMS, MMS, URL, IP, DNS, HDR, AI, Game Turbo, Mi Share.\n"
        "3. Keep date/time format patterns like 'EEEE MM/dd' or 'HH:mm' as valid Java SimpleDateFormat patterns — never translate pattern letters.\n"
        "4. Use Hawar Latin script ONLY (never Arabic/Sorani script).\n"
        "5. Return EVERY id from 0 to N-1 via finish.\n\n"
        f"COMPACT GLOSSARY:\n{CORE_GLOSSARY_TEXT}\n\n"
        f"ITEMS TO TRANSLATE ({len(items_payload)}):\n"
        f"{json.dumps(items_payload, ensure_ascii=False)}"
    )


def make_plural_prompt(label, b_idx, p_chunk):
    payload = [
        {"id": i, "pkg": pkg, "name": name, "en": en, "tr": tr}
        for i, (pkg, name, en, tr) in enumerate(p_chunk)
    ]
    return (
        f"Translate Android plurals batch ({label} #{b_idx}) into standard Kurmanji Kurdish (Hawar Latin alphabet).\n"
        "Do NOT call any tools other than `finish`. Translate directly using EN, TR, and the glossary.\n"
        "Kurmanji uses quantities 'one' (1) and 'other' (0, 2, 3...).\n"
        "Preserve ALL placeholders (%d, %1$d, %s, etc.) EXACTLY as in 'en.other' (and 'en.one' if present).\n"
        f"COMPACT GLOSSARY:\n{CORE_GLOSSARY_TEXT}\n\n"
        f"PLURALS:\n{json.dumps(payload, ensure_ascii=False)}"
    )


def make_array_prompt(label, b_idx, a_chunk):
    payload = [
        {"id": i, "pkg": pkg, "name": name, "count": len(en), "en": en, "tr": tr}
        for i, (pkg, name, en, tr) in enumerate(a_chunk)
    ]
    return (
        f"Translate Android string-arrays batch ({label} #{b_idx}) into standard Kurmanji Kurdish (Hawar Latin alphabet).\n"
        "Do NOT call any tools other than `finish`. Translate directly using EN, TR, and the glossary.\n"
        "CRITICAL: Each translated 'items' list MUST have the EXACT same length ('count') as 'en'!\n"
        "Follow the compact glossary and official CLDR Kurmanji months/days.\n"
        f"COMPACT GLOSSARY:\n{CORE_GLOSSARY_TEXT}\n\n"
        f"ARRAYS:\n{json.dumps(payload, ensure_ascii=False)}"
    )


async def run_wave_safe(wave_items, build_agent_fn, empty_res):
    """Run a wave of <=3 agents in parallel; if any fails, fall back sequentially per item."""
    try:
        return await parallel(list(enumerate(wave_items)), build_agent_fn)
    except Exception as exc:
        log(f"[WARN] Wave parallel error ({exc}); retrying wave items sequentially...")
        out = []
        for idx, item in enumerate(wave_items):
            try:
                res = await build_agent_fn((idx, item))
                out.append(res)
            except Exception as inner_exc:
                log(f"[WARN] Sequential retry failed for item {idx}: {inner_exc}")
                out.append(empty_res)
        return out


def materialize_packages(pkg_keys):
    for pkg in pkg_keys:
        sp = os.path.join(TRANS_ROOT, pkg, "source.json")
        if not os.path.isfile(sp):
            continue
        with open(sp, encoding="utf-8") as f:
            src = json.load(f)
        out = {"strings": {}, "plurals": {}, "arrays": {}}
        for name, item in src["strings"].items():
            pk = pair_key(item["en"], item["tr"])
            if pk in master_tm["strings"]:
                out["strings"][name] = master_tm["strings"][pk]
        for name in src["plurals"]:
            pkey = f"{pkg}::{name}"
            if pkey in master_tm["plurals"]:
                out["plurals"][name] = master_tm["plurals"][pkey]
        for name in src["arrays"]:
            akey = f"{pkg}::{name}"
            if akey in master_tm["arrays"]:
                out["arrays"][name] = master_tm["arrays"][akey]
        out_path = os.path.join(TRANS_ROOT, pkg, "translated_ku.json")
        tmp_path = out_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, out_path)
        log(
            f"  [{pkg:22s}] strings={len(out['strings'])}/{len(src['strings'])}, "
            f"plurals={len(out['plurals'])}/{len(src['plurals'])}, "
            f"arrays={len(out['arrays'])}/{len(src['arrays'])}"
        )


grand_str_acc = 0
grand_str_rej = 0
grand_pl_acc = 0
grand_ar_acc = 0

for group_label, group_pkgs in GROUPS:
    phase(group_label)
    todo_strings = {}
    todo_plurals = []
    todo_arrays = []
    prefilled_gl = 0

    for pkg in group_pkgs:
        sp = os.path.join(TRANS_ROOT, pkg, "source.json")
        if not os.path.isfile(sp):
            continue
        with open(sp, encoding="utf-8") as f:
            src = json.load(f)

        for name, item in src["strings"].items():
            en, tr = item["en"], item["tr"]
            pk = pair_key(en, tr)
            if pk in master_tm["strings"]:
                continue
            en_s = en.strip()
            if en_s in glossary and not placeholders(en_s):
                master_tm["strings"][pk] = glossary[en_s]
                prefilled_gl += 1
                continue
            if en_s.lower() in glossary_low and not placeholders(en_s):
                val = glossary_low[en_s.lower()]
                if en_s and en_s[0].islower():
                    val = val[0].lower() + val[1:]
                master_tm["strings"][pk] = val
                prefilled_gl += 1
                continue
            if pk not in todo_strings:
                todo_strings[pk] = {"en": en, "tr": tr}

        for name, item in src["plurals"].items():
            pkey = f"{pkg}::{name}"
            if pkey not in master_tm["plurals"]:
                todo_plurals.append((pkg, name, item["en"], item["tr"]))

        for name, item in src["arrays"].items():
            akey = f"{pkg}::{name}"
            if akey not in master_tm["arrays"]:
                todo_arrays.append((pkg, name, item["en"], item["tr"]))

    if prefilled_gl:
        save_master()

    log(
        f"{group_label} ({', '.join(group_pkgs)}): "
        f"prefilled={prefilled_gl} | strings={len(todo_strings)} | plurals={len(todo_plurals)} | arrays={len(todo_arrays)}"
    )

    # 1. Strings
    all_todo_list = list(todo_strings.items())
    batches = [all_todo_list[i : i + BATCH_SIZE] for i in range(0, len(all_todo_list), BATCH_SIZE)]
    total_waves = (len(batches) + WAVE_SIZE - 1) // WAVE_SIZE
    for w_start in range(0, len(batches), WAVE_SIZE):
        wave = batches[w_start : w_start + WAVE_SIZE]
        wave_num = w_start // WAVE_SIZE + 1

        results = await run_wave_safe(
            wave,
            lambda pair, ws=w_start, gl=group_label, tb=len(batches): agent(
                make_string_prompt(gl, ws + pair[0] + 1, pair[1]),
                schema=STR_SCHEMA,
                role=f"{gl} str {ws + pair[0] + 1}/{tb}",
                model=MODEL_TIER,
            ),
            {"translations": []},
        )

        wave_acc = 0
        wave_rej = 0
        for chunk, res in zip(wave, results):
            by_id = {
                it["id"]: it["ku"].strip()
                for it in res.get("translations", [])
                if isinstance(it.get("ku"), str)
            }
            for idx, (pk, info) in enumerate(chunk):
                ku = by_id.get(idx, "")
                if ku and is_latin_kurmanji(ku) and placeholders(info["en"]) == placeholders(ku):
                    master_tm["strings"][pk] = ku
                    wave_acc += 1
                else:
                    wave_rej += 1
        save_master()
        grand_str_acc += wave_acc
        grand_str_rej += wave_rej
        log(
            f"  [{group_label}] Wave {wave_num}/{total_waves}: "
            f"+{wave_acc} ok, {wave_rej} skip | master_tm={len(master_tm['strings'])}"
        )

    # 2. Plurals
    if todo_plurals:
        p_batches = [todo_plurals[i : i + 50] for i in range(0, len(todo_plurals), 50)]
        p_acc = 0
        for pw in range(0, len(p_batches), WAVE_SIZE):
            p_wave = p_batches[pw : pw + WAVE_SIZE]
            p_results = await run_wave_safe(
                p_wave,
                lambda pair, pstart=pw, gl=group_label, pb=len(p_batches): agent(
                    make_plural_prompt(gl, pstart + pair[0] + 1, pair[1]),
                    schema=PLURAL_SCHEMA,
                    role=f"{gl} pl {pstart + pair[0] + 1}/{pb}",
                    model=MODEL_TIER,
                ),
                {"plurals": []},
            )
            for p_chunk, res in zip(p_wave, p_results):
                by_id = {it["id"]: it for it in res.get("plurals", [])}
                for idx, (pkg, name, en, tr) in enumerate(p_chunk):
                    it = by_id.get(idx)
                    if not it:
                        continue
                    one_s = it.get("one", "").strip()
                    other_s = it.get("other", "").strip()
                    en_ph = placeholders(en.get("other", ""))
                    if other_s and is_latin_kurmanji(other_s) and (not en_ph or placeholders(other_s) == en_ph):
                        qmap = {"other": other_s}
                        if one_s and is_latin_kurmanji(one_s) and (not en_ph or placeholders(one_s) == en_ph):
                            qmap["one"] = one_s
                        master_tm["plurals"][f"{pkg}::{name}"] = qmap
                        p_acc += 1
            save_master()
        grand_pl_acc += p_acc
        log(f"  [{group_label}] Plurals accepted: +{p_acc}/{len(todo_plurals)}")

    # 3. Arrays
    if todo_arrays:
        a_batches = [todo_arrays[i : i + 30] for i in range(0, len(todo_arrays), 30)]
        a_acc = 0
        for aw in range(0, len(a_batches), WAVE_SIZE):
            a_wave = a_batches[aw : aw + WAVE_SIZE]
            a_results = await run_wave_safe(
                a_wave,
                lambda pair, astart=aw, gl=group_label, ab=len(a_batches): agent(
                    make_array_prompt(gl, astart + pair[0] + 1, pair[1]),
                    schema=ARRAY_SCHEMA,
                    role=f"{gl} arr {astart + pair[0] + 1}/{ab}",
                    model=MODEL_TIER,
                ),
                {"arrays": []},
            )
            for a_chunk, res in zip(a_wave, a_results):
                by_id = {it["id"]: it.get("items", []) for it in res.get("arrays", [])}
                for idx, (pkg, name, en, tr) in enumerate(a_chunk):
                    items = by_id.get(idx)
                    if (
                        isinstance(items, list)
                        and len(items) == len(en)
                        and all(isinstance(x, str) and is_latin_kurmanji(x) for x in items)
                    ):
                        master_tm["arrays"][f"{pkg}::{name}"] = [x.strip() for x in items]
                        a_acc += 1
            save_master()
        grand_ar_acc += a_acc
        log(f"  [{group_label}] Arrays accepted: +{a_acc}/{len(todo_arrays)}")

    materialize_packages(group_pkgs)

# Re-materialize all 44 packages so shared strings newly translated in later phases propagate everywhere
phase("Tüm 44 Paketi Güncelle")
materialize_packages(ALL_PACKAGE_KEYS)

# Phase 4: XML generation, validation, RRO APK compilation, review page, and ROM repacking
phase("Faz 4: XML, RRO Derleme ve ROM Paketleme")
build_steps = [
    ("XML Üretimi (json_to_xml.py)", [sys.executable, os.path.join(PROJECT_ROOT, "scripts/json_to_xml.py")]),
    ("XML Doğrulama (validate_xml.py)", [sys.executable, os.path.join(PROJECT_ROOT, "scripts/validate_xml.py")]),
    ("RRO Overlay Derleme (build_overlays.py)", [sys.executable, os.path.join(PROJECT_ROOT, "scripts/build_overlays.py")]),
    ("İnceleme Paneli (build_review_page.py)", [sys.executable, os.path.join(PROJECT_ROOT, "scripts/build_review_page.py")]),
    ("ROM Paketleme & Doğrulama (repack_rom.py --verify)", [sys.executable, os.path.join(PROJECT_ROOT, "scripts/repack_rom.py"), "--verify"]),
]

for title, cmd in build_steps:
    log(f"Çalıştırılıyor: {title}")
    proc = subprocess.run(cmd, cwd=PROJECT_ROOT, capture_output=True, text=True)
    if proc.stdout:
        for line in proc.stdout.strip().splitlines()[-30:]:
            log(f"  {line}")
    if proc.returncode != 0:
        if proc.stderr:
            log(f"[ERR] {proc.stderr.strip()}")
        raise RuntimeError(f"{title} failed with exit code {proc.returncode}")
    log(f"[OK] {title}")

print(
    f"ALL DONE: new_strings={grand_str_acc} (skipped={grand_str_rej}), "
    f"new_plurals={grand_pl_acc}, new_arrays={grand_ar_acc}, "
    f"master_tm_strings={len(master_tm['strings'])}"
)
