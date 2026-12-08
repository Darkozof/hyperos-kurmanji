#!/usr/bin/env python3
"""
Resumable batch Kurmanji (Kurmancî) translator for HyperOS 3 Android resources.

Supports:
  - Glossary exact-match prefill (zero API cost)
  - Gemini REST API (GEMINI_API_KEY env var)
  - OpenAI-compatible / Ollama REST API (OPENAI_API_KEY + optional OPENAI_BASE_URL)

Saves checkpoints after every batch to translations/<pkg>/translated_ku.json so
interrupted runs resume cleanly.
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FMT_RE = re.compile(r"%(?:(\d+)\$)?[-#+ 0,(]*\d*(?:\.\d+)?[a-zA-Z]")

SYSTEM_PROMPT = """You are a senior Android/HyperOS localization linguist specializing in standard Kurmanji Kurdish (Kurdî - Kurmancî, Hawar Latin alphabet: a, b, c, ç, d, e, ê, f, g, h, i, î, j, k, l, m, n, o, p, q, r, s, ş, t, u, û, v, w, x, y, z).

Translate the given Android/HyperOS UI strings into natural, concise, idiomatic Kurmanji Kurdish.
You are provided BOTH the English source ("en") and Xiaomi's official Turkish translation ("tr") as context.

STRICT RULES:
1. Preserve ALL format placeholders EXACTLY as they appear in "en": %s, %d, %1$s, %2$d, %.1f, %%, \\n, etc. Never translate, drop, reorder indices, or add spaces inside placeholders.
2. Preserve brand/protocol names as-is: Wi-Fi, Bluetooth, NFC, VPN, SIM, PIN, GPS, 5G, USB, HyperOS, Xiaomi, Redmi, Mi, Android, Google, SMS, MMS.
3. Keep UI labels short and punchy (suitable for phone buttons, menus, and toggles).
4. Strictly follow the provided terminology glossary whenever a term matches.
5. Return ONLY a valid JSON object mapping each input key to its translated Kurmanji string (no markdown fences, no commentary).
"""


def placeholders(text):
    return sorted(m.group(0) for m in FMT_RE.finditer((text or "").replace("%%", "")))


def load_glossary():
    path = os.path.join(PROJECT_ROOT, "config/glossary_ku.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)["terms"]


def call_gemini(api_key, model, prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.15,
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    text = body["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(text)


def call_openai(api_key, base_url, model, prompt):
    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.15,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
    }
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    text = body["choices"][0]["message"]["content"]
    return json.loads(text)


def translate_package(key, provider, model, batch_size, base_url=None, dry_run=False):
    pkg_dir = os.path.join(PROJECT_ROOT, "translations", key)
    src_path = os.path.join(pkg_dir, "source.json")
    out_path = os.path.join(pkg_dir, "translated_ku.json")
    with open(src_path, encoding="utf-8") as f:
        src = json.load(f)

    if os.path.isfile(out_path):
        with open(out_path, encoding="utf-8") as f:
            tr = json.load(f)
    else:
        tr = {"strings": {}, "plurals": {}, "arrays": {}}

    glossary = load_glossary()
    glossary_lower = {k.lower(): v for k, v in glossary.items()}

    # Prefill exact glossary matches
    prefilled = 0
    for name, item in src["strings"].items():
        if name in tr["strings"]:
            continue
        en = item["en"].strip()
        if en in glossary:
            tr["strings"][name] = glossary[en]
            prefilled += 1
        elif en.lower() in glossary_lower and not placeholders(en):
            val = glossary_lower[en.lower()]
            if en[0].islower():
                val = val[0].lower() + val[1:]
            tr["strings"][name] = val
            prefilled += 1

    if prefilled:
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(tr, f, ensure_ascii=False, indent=2)
        print(f"[{key}] Prefilled {prefilled} glossary exact matches")

    todo = [(k, v) for k, v in src["strings"].items() if k not in tr["strings"]]
    print(f"[{key}] Remaining strings: {len(todo)} / {len(src['strings'])}")
    if dry_run or not todo:
        return

    api_key = os.environ.get("GEMINI_API_KEY") if provider == "gemini" else os.environ.get("OPENAI_API_KEY", "")
    if provider == "gemini" and not api_key:
        print("ERROR: Set GEMINI_API_KEY environment variable.", file=sys.stderr)
        sys.exit(1)

    glossary_hint = json.dumps(glossary, ensure_ascii=False)
    for i in range(0, len(todo), batch_size):
        chunk = todo[i : i + batch_size]
        batch_input = {k: v for k, v in chunk}
        prompt = (
            f"Glossary (use consistently):\n{glossary_hint}\n\n"
            f"Translate this JSON object's entries to Kurmanji Kurdish (return JSON {{key: kurmanji_string}}):\n"
            f"{json.dumps(batch_input, ensure_ascii=False)}"
        )
        for attempt in range(3):
            try:
                if provider == "gemini":
                    res = call_gemini(api_key, model, prompt)
                else:
                    res = call_openai(api_key, base_url or "https://api.openai.com/v1", model, prompt)
                accepted = 0
                for k, v in chunk:
                    if k in res and isinstance(res[k], str) and res[k].strip():
                        if placeholders(v["en"]) == placeholders(res[k]):
                            tr["strings"][k] = res[k].strip()
                            accepted += 1
                with open(out_path, "w", encoding="utf-8") as f:
                    json.dump(tr, f, ensure_ascii=False, indent=2)
                print(f"  [{key}] Batch {i // batch_size + 1}: +{accepted}/{len(chunk)} (total {len(tr['strings'])}/{len(src['strings'])})")
                break
            except Exception as e:
                print(f"  [{key}] Batch error (attempt {attempt + 1}/3): {e}", file=sys.stderr)
                time.sleep(3 * (attempt + 1))


def main():
    parser = argparse.ArgumentParser(description="Translate extracted Android resources to Kurmanji")
    parser.add_argument("--packages", nargs="+", required=True)
    parser.add_argument("--provider", choices=["gemini", "openai"], default="gemini")
    parser.add_argument("--model", default="gemini-2.5-flash")
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--batch-size", type=int, default=60)
    parser.add_argument("--dry-run", action="store_true", help="Only prefill glossary matches and show counts")
    args = parser.parse_args()

    for pkg in args.packages:
        translate_package(pkg, args.provider, args.model, args.batch_size, args.base_url, args.dry_run)


if __name__ == "__main__":
    main()
