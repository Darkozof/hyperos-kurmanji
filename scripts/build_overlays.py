#!/usr/bin/env python3
"""Build, zipalign, and sign Kurmanji static RRO overlay APKs for HyperOS 3 (Android 16)."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import xml.sax.saxutils as saxutils

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def find_sdk_tool(name):
    is_win = os.name == "nt"
    exts = [".exe", ".bat", ".cmd", ""] if is_win else [""]
    search_dirs = [
        os.path.join(PROJECT_ROOT, "tools/build-tools/android-16"),
        os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\build-tools\35.0.0"),
        os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\build-tools\34.0.0"),
    ]
    for d in search_dirs:
        if not d or not os.path.isdir(d):
            continue
        for ext in exts:
            p = os.path.join(d, name + ext)
            if os.path.isfile(p):
                return p
    found = shutil.which(name)
    if found:
        return found
    raise FileNotFoundError(f"Tool '{name}' not found in tools/ or Android SDK build-tools")


AAPT2 = find_sdk_tool("aapt2")
ZIPALIGN = find_sdk_tool("zipalign")
APKSIGNER = find_sdk_tool("apksigner")
JRE_BIN = os.path.join(PROJECT_ROOT, "tools/jre21/bin")
KEYSTORE = os.path.join(PROJECT_ROOT, "keys/kurmanji_overlay.jks")
KEY_ALIAS = "kurmanji_rro"
KEY_PASS = "kurmanji2026"


def tool_env():
    env = os.environ.copy()
    if os.path.isdir(JRE_BIN):
        sep = ";" if os.name == "nt" else ":"
        env["PATH"] = f"{JRE_BIN}{sep}{env.get('PATH', '')}"
    return env


def ensure_keystore():
    os.makedirs(os.path.dirname(KEYSTORE), exist_ok=True)
    if os.path.isfile(KEYSTORE):
        return
    print(f"Generating signing keystore -> {KEYSTORE}")
    subprocess.run(
        [
            os.path.join(JRE_BIN, "keytool"),
            "-genkeypair",
            "-v",
            "-keystore", KEYSTORE,
            "-storepass", KEY_PASS,
            "-keypass", KEY_PASS,
            "-alias", KEY_ALIAS,
            "-keyalg", "RSA",
            "-keysize", "2048",
            "-validity", "10000",
            "-dname", "CN=HyperOS3 Kurmanji, OU=Localization, O=Kurmanji, L=Amed, C=TR",
        ],
        check=True,
        capture_output=True,
        text=True,
    )


def xml_escape_android(text):
    """Escape text safely for Android string-array items."""
    s = saxutils.escape(text)
    s = s.replace("\\", "\\\\").replace("'", "\\'").replace('"', '\\"').replace("\n", "\\n")
    return s


def write_special_locale_xml(out_xml_path, codes_name, names_name, orig_codes, orig_names, add_codes, add_label, include_codes=True):
    codes = list(orig_codes)
    names = list(orig_names)
    if isinstance(add_codes, str):
        add_codes = [add_codes]
    for add_code in add_codes:
        if add_code in codes:
            idx = codes.index(add_code)
            names[idx] = add_label
        else:
            codes.append(add_code)
            names.append(add_label)

    lines = ['<?xml version="1.0" encoding="utf-8"?>', "<resources>"]
    if include_codes:
        lines.append(f'    <string-array name="{codes_name}">')
        for c in codes:
            lines.append(f"        <item>{xml_escape_android(c)}</item>")
        lines.append("    </string-array>")
    lines.append(f'    <string-array name="{names_name}">')
    for n in names:
        lines.append(f"        <item>{xml_escape_android(n)}</item>")
    lines.append("    </string-array>")
    lines.append("</resources>")
    os.makedirs(os.path.dirname(out_xml_path), exist_ok=True)
    with open(out_xml_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def build_single_overlay(pkg, loc_cfg, framework_res_apk, out_dir, min_sdk=33):
    key = pkg["key"]
    target_pkg = pkg["target_package"]
    overlay_pkg = f"{loc_cfg['overlay_package_prefix']}.{key}"
    values_dir = loc_cfg["android_values_dir"]
    priority = loc_cfg["overlay_priority"]

    trans_pkg_dir = os.path.join(PROJECT_ROOT, "translations", key)
    src_json_path = os.path.join(trans_pkg_dir, "source.json")
    src_values_dir = os.path.join(trans_pkg_dir, values_dir)

    has_special_fw = pkg.get("inject_special_locale_framework", False)
    has_special_set = pkg.get("inject_special_locale_settings", False)
    has_translations = os.path.isdir(src_values_dir) and any(
        fn.endswith(".xml") for fn in os.listdir(src_values_dir)
    )

    if not has_translations and not has_special_fw and not has_special_set:
        print(f"[SKIP] {key:20s}: no translations or locale overrides found")
        return None

    stage_dir = os.path.join(PROJECT_ROOT, "work/overlay_build", key)
    if os.path.exists(stage_dir):
        shutil.rmtree(stage_dir)
    res_dir = os.path.join(stage_dir, "res")
    os.makedirs(res_dir, exist_ok=True)

    # Copy translated XMLs
    if has_translations:
        dst_val_dir = os.path.join(res_dir, values_dir)
        os.makedirs(dst_val_dir, exist_ok=True)
        for fn in sorted(os.listdir(src_values_dir)):
            if fn.endswith(".xml"):
                shutil.copy2(os.path.join(src_values_dir, fn), os.path.join(dst_val_dir, fn))

    # For framework-res, also emit trigger resources so AssetManager.getLocales() registers ku-TR & ku-Latn-TR
    trigger_dirs = loc_cfg.get("framework_trigger_values_dirs") or []
    if loc_cfg.get("framework_trigger_values_dir"):
        trigger_dirs.append(loc_cfg["framework_trigger_values_dir"])
    if has_special_fw:
        for tdir in trigger_dirs:
            if tdir and tdir != values_dir:
                trig_path = os.path.join(res_dir, tdir, "kurmanji_locale_trigger.xml")
                os.makedirs(os.path.dirname(trig_path), exist_ok=True)
                with open(trig_path, "w", encoding="utf-8") as f:
                    f.write('<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    <string name="ok">Temam</string>\n</resources>\n')

    # Inject special_locale_codes / special_locale_names localized per UI language
    add_codes = loc_cfg.get("extra_special_locale_codes") or [loc_cfg["override_locale_code"]]
    localized_labels = loc_cfg.get("display_names_by_values_dir") or {"values": loc_cfg["display_name"]}
    if (has_special_fw or has_special_set) and os.path.isfile(src_json_path):
        with open(src_json_path, encoding="utf-8") as f:
            src_data = json.load(f)
        special = src_data.get("special_locales", {})
        if has_special_fw and "special_locale_codes" in special and "special_locale_names" in special:
            for vdir, lbl in localized_labels.items():
                write_special_locale_xml(
                    os.path.join(res_dir, vdir, "special_locales.xml"),
                    "special_locale_codes",
                    "special_locale_names",
                    special["special_locale_codes"],
                    special["special_locale_names"],
                    add_codes,
                    lbl,
                    include_codes=(vdir == "values"),
                )
        if has_special_set and "special_locale_codes_global" in special and "special_locale_names_global" in special:
            for vdir, lbl in localized_labels.items():
                write_special_locale_xml(
                    os.path.join(res_dir, vdir, "special_locales_global.xml"),
                    "special_locale_codes_global",
                    "special_locale_names_global",
                    special["special_locale_codes_global"],
                    special["special_locale_names_global"],
                    add_codes,
                    lbl,
                    include_codes=(vdir == "values"),
                )

    manifest_path = os.path.join(stage_dir, "AndroidManifest.xml")
    manifest_xml = f'''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{overlay_pkg}"
    android:versionCode="1"
    android:versionName="1.0">
    <application android:hasCode="false" android:extractNativeLibs="false" />
    <overlay
        android:targetPackage="{target_pkg}"
        android:isStatic="true"
        android:priority="{priority}" />
</manifest>
'''
    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write(manifest_xml)

    compiled_zip = os.path.join(stage_dir, "compiled.flata")
    unsigned_apk = os.path.join(stage_dir, "unsigned.apk")
    aligned_apk = os.path.join(stage_dir, "aligned.apk")
    os.makedirs(out_dir, exist_ok=True)
    final_apk = os.path.join(out_dir, f"KurmanjiOverlay_{key}.apk")

    # 1. aapt2 compile
    subprocess.run(
        [AAPT2, "compile", "--dir", res_dir, "-o", compiled_zip],
        check=True,
    )

    # 2. aapt2 link
    subprocess.run(
        [
            AAPT2, "link",
            "-I", framework_res_apk,
            "--manifest", manifest_path,
            "--min-sdk-version", str(min_sdk),
            "--target-sdk-version", "36",
            "--no-resource-deduping",
            "--no-resource-removal",
            "-o", unsigned_apk,
            compiled_zip,
        ],
        check=True,
    )

    # 3. zipalign -p 4
    subprocess.run(
        [ZIPALIGN, "-f", "-p", "4", unsigned_apk, aligned_apk],
        check=True,
    )

    # 4. apksigner sign (v2 + v3)
    subprocess.run(
        [
            APKSIGNER, "sign",
            "--ks", KEYSTORE,
            "--ks-key-alias", KEY_ALIAS,
            "--ks-pass", f"pass:{KEY_PASS}",
            "--key-pass", f"pass:{KEY_PASS}",
            "--v1-signing-enabled", "true",
            "--v2-signing-enabled", "true",
            "--v3-signing-enabled", "true",
            "--out", final_apk,
            aligned_apk,
        ],
        env=tool_env(),
        check=True,
    )

    sz_kb = os.path.getsize(final_apk) / 1024
    print(f"[BUILT] {os.path.basename(final_apk):36s} -> target={target_pkg:24s} ({sz_kb:.1f} KiB)")
    return final_apk


def main():
    parser = argparse.ArgumentParser(description="Compile and sign Kurmanji RRO overlays")
    parser.add_argument("--config", default=os.path.join(PROJECT_ROOT, "config/packages_all.json"))
    parser.add_argument("--packages", nargs="*")
    parser.add_argument("--out-dir", default=os.path.join(PROJECT_ROOT, "dist/overlays"))
    parser.add_argument("--min-sdk", type=int, default=33, help="Minimum Android API level (default: 33 / Android 13+)")
    parser.add_argument("--framework-res", default=None, help="Path to framework-res.apk")
    args = parser.parse_args()

    ensure_keystore()
    with open(os.path.join(PROJECT_ROOT, "config/locale_config.json"), encoding="utf-8") as f:
        loc_cfg = json.load(f)
    with open(args.config, encoding="utf-8") as f:
        pkg_cfg = json.load(f)

    fw_candidates = [
        args.framework_res,
        os.path.join(PROJECT_ROOT, "work/hyperos4_apks/framework_res.apk"),
        os.path.join(PROJECT_ROOT, "work/hyperos4_apks/framework-res.apk"),
        os.path.join(loc_cfg["extracted_dir"], "system_a/system/framework/framework-res.apk"),
    ]
    framework_res_apk = next((p for p in fw_candidates if p and os.path.isfile(p)), None)
    if not framework_res_apk:
        raise FileNotFoundError("framework-res.apk not found")
    built = []
    for phase_pkgs in pkg_cfg.values():
        for pkg in phase_pkgs:
            if args.packages and pkg["key"] not in args.packages:
                continue
            apk = build_single_overlay(pkg, loc_cfg, framework_res_apk, args.out_dir, min_sdk=args.min_sdk)
            if apk:
                built.append(apk)
    print(f"\nBuilt {len(built)} overlay APK(s) in {args.out_dir}")


if __name__ == "__main__":
    main()
