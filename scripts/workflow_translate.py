"""
Quota-safe parallel Kurmanji translation workflow for HyperOS 3 packages.

Reads extracted EN+TR strings/plurals/arrays for the requested packages, deduplicates
unique (en, tr) pairs against master_tm_ku.json, fans out in small concurrent waves
(maximum 3 parallel flash agents), anchors terminology on the compact glossary_ku.json,
strictly validates placeholders & Latin Hawar script, and checkpoints every wave to disk.
"""

import json
import os
import re

PROJECT_ROOT = WORKSPACES[0] if WORKSPACES else os.getcwd()
TRANS_ROOT = os.path.join(PROJECT_ROOT, "translations")
MASTER_TM_PATH = os.path.join(TRANS_ROOT, "master_tm_ku.json")
GLOSSARY_PATH = os.path.join(PROJECT_ROOT, "config/glossary_ku.json")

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

packages = args.get("packages", [
    "miuisystem", "framework_ext_res", "systemui_plugin", "miui_home", "framework_res", "systemui", "settings"
])
batch_size = int(args.get("batch_size", 100))
wave_size = max(1, min(int(args.get("wave_size", 3)), 3))
model_tier = args.get("model", "flash")

with open(GLOSSARY_PATH, encoding="utf-8") as f:
    glossary = json.load(f)["terms"]
glossary_low = {k.lower(): v for k, v in glossary.items()}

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

phase("Collect & Deduplicate")
pkg_sources = {}
todo_strings = {}  # pk -> {"en": en, "tr": tr, "tm_hint": ...}
todo_plurals = []  # (pkg, name, en_dict, tr_dict)
todo_arrays = []   # (pkg, name, en_list, tr_list)

# Build EN-only & resource-name fallback indices so already-translated EN strings aren't re-translated
en_only_tm = {}
for k, v in master_tm["strings"].items():
    en_part = k.split("\u241f", 1)[0]
    if en_part and en_part not in en_only_tm and isinstance(v, str) and v.strip():
        en_only_tm[en_part] = v

plural_by_name = {}
for k, v in master_tm["plurals"].items():
    rname = k.split("::", 1)[-1]
    if rname not in plural_by_name:
        plural_by_name[rname] = v

array_by_name = {}
for k, v in master_tm["arrays"].items():
    rname = k.split("::", 1)[-1]
    if rname not in array_by_name:
        array_by_name[rname] = v

prefilled_gl = 0
for pkg in packages:
    sp = os.path.join(TRANS_ROOT, pkg, "source.json")
    if not os.path.isfile(sp):
        continue
    with open(sp, encoding="utf-8") as f:
        src = json.load(f)
    pkg_sources[pkg] = src

    for name, item in src["strings"].items():
        en, tr = item["en"], item["tr"]
        pk = pair_key(en, tr)
        if pk in master_tm["strings"]:
            continue
        if en in en_only_tm and placeholders(en) == placeholders(en_only_tm[en]):
            master_tm["strings"][pk] = en_only_tm[en]
            prefilled_gl += 1
            continue
        en_s = en.strip()
        # Exact glossary match (zero ambiguity)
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
            if name in plural_by_name:
                master_tm["plurals"][pkey] = plural_by_name[name]
                prefilled_gl += 1
            else:
                todo_plurals.append((pkg, name, item["en"], item["tr"]))

    for name, item in src["arrays"].items():
        akey = f"{pkg}::{name}"
        if akey not in master_tm["arrays"]:
            if name in array_by_name and len(array_by_name[name]) == len(item["en"]):
                master_tm["arrays"][akey] = array_by_name[name]
                prefilled_gl += 1
            else:
                todo_arrays.append((pkg, name, item["en"], item["tr"]))

if prefilled_gl:
    save_master()

log(f"Packages: {', '.join(packages)}")
log(f"Prefilled glossary matches: {prefilled_gl}")
log(f"Remaining unique strings: {len(todo_strings)} | plurals: {len(todo_plurals)} | arrays: {len(todo_arrays)}")

# Core glossary compact reference included in every prompt
CORE_GLOSSARY_TEXT = json.dumps(glossary, ensure_ascii=False)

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

def make_string_prompt(batch_idx, chunk):
    items_payload = [
        {"id": idx, "en": info["en"], "tr": info["tr"]}
        for idx, (pk, info) in enumerate(chunk)
    ]
    return (
        f"Translate Android/HyperOS 4 UI string batch #{batch_idx} into standard, natural Kurmanji Kurdish (Kurdî - Kurmancî, Hawar Latin alphabet).\n\n"
        "METHOD (FAST & CONSISTENT):\n"
        "- Translate directly using English ('en'), Xiaomi Turkish ('tr'), and the compact Kurmanji glossary below.\n"
        "- Do NOT perform web searches, external lookups, or file reads. Call `finish` immediately with the completed JSON.\n"
        "- Only apply extra terminological care for genuinely ambiguous technical terms or new HyperOS 4 features; keep everyday UI strings crisp, natural, and consistent with the glossary.\n\n"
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

# Translate strings in concurrent waves
phase("Translate Strings")
all_todo_list = list(todo_strings.items())
batches = [all_todo_list[i : i + batch_size] for i in range(0, len(all_todo_list), batch_size)]
log(f"Total string batches: {len(batches)} (batch_size={batch_size}, wave_size={wave_size})")

accepted_total = 0
rejected_total = 0

async def run_safe_agent(prompt, schema, role, model):
    for attempt in range(2):
        try:
            return await agent(prompt, schema=schema, role=role if attempt == 0 else f"{role} (retry)", model=model)
        except Exception as e:
            log(f"[WARN] {role} attempt {attempt + 1} failed: {e}")
    return {}

for w_start in range(0, len(batches), wave_size):
    wave = batches[w_start : w_start + wave_size]
    wave_num = w_start // wave_size + 1
    total_waves = (len(batches) + wave_size - 1) // wave_size

    results = await parallel(
        list(enumerate(wave)),
        lambda pair: run_safe_agent(
            make_string_prompt(w_start + pair[0] + 1, pair[1]),
            schema=STR_SCHEMA,
            role=f"Translate batch {w_start + pair[0] + 1}/{len(batches)}",
            model=model_tier,
        ),
    )

    wave_acc = 0
    wave_rej = 0
    for chunk, res in zip(wave, results):
        by_id = {it["id"]: it["ku"].strip() for it in res.get("translations", []) if isinstance(it.get("ku"), str)}
        for idx, (pk, info) in enumerate(chunk):
            ku = by_id.get(idx, "")
            if ku and is_latin_kurmanji(ku) and placeholders(info["en"]) == placeholders(ku):
                master_tm["strings"][pk] = ku
                wave_acc += 1
            else:
                wave_rej += 1
    save_master()
    accepted_total += wave_acc
    rejected_total += wave_rej
    log(f"Wave {wave_num}/{total_waves}: +{wave_acc} accepted, {wave_rej} skipped | master_tm strings={len(master_tm['strings'])}")

# Translate plurals in waves
if todo_plurals:
    phase("Translate Plurals")
    p_batches = [todo_plurals[i : i + 50] for i in range(0, len(todo_plurals), 50)]

    def make_plural_prompt(b_idx, p_chunk):
        payload = [
            {"id": i, "pkg": pkg, "name": name, "en": en, "tr": tr}
            for i, (pkg, name, en, tr) in enumerate(p_chunk)
        ]
        return (
            f"Translate Android plurals batch #{b_idx} into standard Kurmanji Kurdish (Hawar Latin alphabet).\n"
            "Do NOT call any tools other than `finish`. Translate directly using EN, TR, and the glossary.\n"
            "Kurmanji uses quantities 'one' (1) and 'other' (0, 2, 3...).\n"
            "Preserve ALL placeholders (%d, %1$d, %s, etc.) EXACTLY as in 'en.other' (and 'en.one' if present).\n"
            f"COMPACT GLOSSARY:\n{CORE_GLOSSARY_TEXT}\n\n"
            f"PLURALS:\n{json.dumps(payload, ensure_ascii=False)}"
        )

    p_acc = 0
    for pw in range(0, len(p_batches), wave_size):
        p_wave = p_batches[pw : pw + wave_size]
        p_results = await parallel(
            list(enumerate(p_wave)),
            lambda pair: run_safe_agent(
                make_plural_prompt(pw + pair[0] + 1, pair[1]),
                schema=PLURAL_SCHEMA,
                role=f"Translate plurals {pw + pair[0] + 1}/{len(p_batches)}",
                model=model_tier,
            ),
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
    log(f"Plurals accepted: +{p_acc}/{len(todo_plurals)}")

# Translate arrays in waves
if todo_arrays:
    phase("Translate Arrays")
    a_batches = [todo_arrays[i : i + 30] for i in range(0, len(todo_arrays), 30)]

    def make_array_prompt(b_idx, a_chunk):
        payload = [
            {"id": i, "pkg": pkg, "name": name, "count": len(en), "en": en, "tr": tr}
            for i, (pkg, name, en, tr) in enumerate(a_chunk)
        ]
        return (
            f"Translate Android string-arrays batch #{b_idx} into standard Kurmanji Kurdish (Hawar Latin alphabet).\n"
            "Do NOT call any tools other than `finish`. Translate directly using EN, TR, and the glossary.\n"
            "CRITICAL: Each translated 'items' list MUST have the EXACT same length ('count') as 'en'!\n"
            "Follow the compact glossary and official CLDR Kurmanji months/days.\n"
            f"COMPACT GLOSSARY:\n{CORE_GLOSSARY_TEXT}\n\n"
            f"ARRAYS:\n{json.dumps(payload, ensure_ascii=False)}"
        )

    a_acc = 0
    for aw in range(0, len(a_batches), wave_size):
        a_wave = a_batches[aw : aw + wave_size]
        a_results = await parallel(
            list(enumerate(a_wave)),
            lambda pair: run_safe_agent(
                make_array_prompt(aw + pair[0] + 1, pair[1]),
                schema=ARRAY_SCHEMA,
                role=f"Translate arrays {aw + pair[0] + 1}/{len(a_batches)}",
                model=model_tier,
            ),
        )
        for a_chunk, res in zip(a_wave, a_results):
            by_id = {it["id"]: it.get("items", []) for it in res.get("arrays", [])}
            for idx, (pkg, name, en, tr) in enumerate(a_chunk):
                items = by_id.get(idx)
                if isinstance(items, list) and len(items) == len(en) and all(isinstance(x, str) and is_latin_kurmanji(x) for x in items):
                    master_tm["arrays"][f"{pkg}::{name}"] = [x.strip() for x in items]
                    a_acc += 1
        save_master()
    log(f"Arrays accepted: +{a_acc}/{len(todo_arrays)}")

# Materialize per-package translated_ku.json
phase("Materialize Per-Package JSONs")
for pkg, src in pkg_sources.items():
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
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    log(
        f"[{pkg:20s}] strings={len(out['strings'])}/{len(src['strings'])}, "
        f"plurals={len(out['plurals'])}/{len(src['plurals'])}, "
        f"arrays={len(out['arrays'])}/{len(src['arrays'])}"
    )

print(f"DONE: accepted={accepted_total}, rejected={rejected_total}")
