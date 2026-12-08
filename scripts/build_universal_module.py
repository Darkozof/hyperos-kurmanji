#!/usr/bin/env python3
"""
Build a universal systemless Magisk / KernelSU / APatch module ZIP containing
all signed Kurmanji static RRO overlay APKs (Android 13-16 / HyperOS 1-4).
"""

import argparse
import os
import zipfile

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def build_module_zip(overlays_dir, out_zip, version="1.0", version_code=100):
    apks = sorted(fn for fn in os.listdir(overlays_dir) if fn.endswith(".apk"))
    if not apks:
        raise FileNotFoundError(f"No overlay APKs found in {overlays_dir}")

    module_prop = (
        "id=hyperos_kurmanji_universal\n"
        "name=HyperOS Kurmanji Language Pack (Kurdi - Kurmanci)\n"
        f"version=v{version}\n"
        f"versionCode={version_code}\n"
        "author=Darkozof & HyperOS Kurmanji Project\n"
        f"description=Systemless static RRO Kurmanji Kurdish (Hawar Latin) localization ({len(apks)} HyperOS 4 packages, standalone universal ku-001 locale). Select 'Kurdî (Kurmancî)' in Settings > Languages.\n"
    )

    update_binary = """#!/sbin/sh
#################
# Initialization
#################
umask 022
ui_print() { echo "$1"; }
require_new_magisk() {
  ui_print "*******************************"
  ui_print " Please install Magisk v20.4+! "
  ui_print "*******************************"
  exit 1
}
OUTFD=$2
ZIPFILE=$3
mount /data 2>/dev/null
[ -f /data/adb/magisk/util_functions.sh ] || require_new_magisk
. /data/adb/magisk/util_functions.sh
[ $MAGISK_VER_CODE -lt 20400 ] && require_new_magisk
install_module
exit 0
"""

    updater_script = "#MAGISK\n"

    customize_sh = f"""# HyperOS Kurmanji Universal RRO Module Installer
SKIPUNZIP=0

API=$(getprop ro.build.version.sdk)
DEVICE=$(getprop ro.product.device)
MODEL=$(getprop ro.product.model)
OS_VER=$(getprop ro.mi.os.version.name)

ui_print "=============================================="
ui_print "  HyperOS Kurmanci Dil Paketi (v{version})"
ui_print "  Kurdî (Kurmancî) — {len(apks)} RRO Overlay APK"
ui_print "=============================================="
ui_print "- Cihaz   : $MODEL ($DEVICE)"
ui_print "- Android : API $API"
[ -n "$OS_VER" ] && ui_print "- HyperOS : $OS_VER"

if [ -n "$API" ] && [ "$API" -lt 33 ]; then
  abort "! Bu modul Android 13 (API 33) ve uzeri gerektirir (mevcut API: $API)."
fi

ui_print "- {len(apks)} adet Kurmanci RRO overlay izinleri ayarlaniyor..."
set_perm_recursive "$MODPATH/system/product/overlay" 0 0 0755 0644

ui_print ""
ui_print "Kurulum tamamlandi!"
ui_print "1. Cihazi yeniden baslatin."
ui_print "2. Ayarlar -> Ek ayarlar -> Diller -> Kurdî (Kurmancî) secin."
ui_print "=============================================="
"""

    post_fs_data_sh = """#!/system/bin/sh
MODDIR=${0%/*}

# Clear stale resource overlay cache on version upgrades
MARKER="$MODDIR/.installed_v"
CUR_VER=$(grep '^versionCode=' "$MODDIR/module.prop" | cut -d= -f2)
PREV_VER=""
[ -f "$MARKER" ] && PREV_VER=$(cat "$MARKER" 2>/dev/null)
if [ "$CUR_VER" != "$PREV_VER" ]; then
  rm -f /data/resource-cache/*KurmanjiOverlay* 2>/dev/null || true
  echo "$CUR_VER" > "$MARKER"
fi

# Standalone magic-mount fallback for KernelSU-Next without a metamodule
SRC="$MODDIR/product/overlay"
[ -d "$SRC" ] || SRC="$MODDIR/system/product/overlay"
if [ -d "$SRC" ] && [ ! -f /product/overlay/KurmanjiOverlay_framework_res.apk ]; then
  BB=""
  for c in /data/adb/ksu/bin/busybox /data/adb/ap/bin/busybox /data/adb/magisk/busybox; do
    [ -x "$c" ] && BB="$c" && break
  done
  chcon -R u:object_r:system_file:s0 "$SRC" 2>/dev/null || true
  ORIG="/dev/.kurmanji_orig_ov"
  mkdir -p "$ORIG"
  if mount --bind /product/overlay "$ORIG"; then
    [ -n "$BB" ] && "$BB" mount --make-rprivate "$ORIG" 2>/dev/null || mount --make-rprivate "$ORIG" 2>/dev/null || true
    if mount -t tmpfs -o mode=0755 tmpfs /product/overlay; then
      [ -n "$BB" ] && "$BB" mount --make-rprivate /product/overlay 2>/dev/null || mount --make-rprivate /product/overlay 2>/dev/null || true
      chcon u:object_r:system_file:s0 /product/overlay 2>/dev/null || true
      for item in "$ORIG"/*; do
        [ -e "$item" ] || continue
        base="${item##*/}"
        if [ -d "$item" ]; then
          mkdir -p "/product/overlay/$base"
          mount --rbind "$item" "/product/overlay/$base"
        else
          touch "/product/overlay/$base"
          mount --bind "$item" "/product/overlay/$base"
        fi
      done
      for apk in "$SRC"/*.apk; do
        [ -f "$apk" ] || continue
        base="${apk##*/}"
        touch "/product/overlay/$base"
        chcon u:object_r:system_file:s0 "/product/overlay/$base" 2>/dev/null || true
        mount --bind "$apk" "/product/overlay/$base"
      done
      mount -o remount,ro /product/overlay 2>/dev/null || true
    fi
    umount -l "$ORIG" 2>/dev/null || true
  fi
  rmdir "$ORIG" 2>/dev/null || true
fi
"""

    uninstall_sh = """#!/system/bin/sh
rm -f /data/resource-cache/*KurmanjiOverlay* 2>/dev/null || true
"""

    os.makedirs(os.path.dirname(os.path.abspath(out_zip)), exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        def add_text(arcname, text, mode=0o644):
            zi = zipfile.ZipInfo(arcname)
            zi.external_attr = (mode & 0xFFFF) << 16
            zf.writestr(zi, text.encode("utf-8"))

        add_text("module.prop", module_prop, 0o644)
        add_text("META-INF/com/google/android/update-binary", update_binary, 0o755)
        add_text("META-INF/com/google/android/updater-script", updater_script, 0o644)
        add_text("customize.sh", customize_sh, 0o644)
        add_text("post-fs-data.sh", post_fs_data_sh, 0o755)
        add_text("uninstall.sh", uninstall_sh, 0o755)

        for fn in apks:
            src_path = os.path.join(overlays_dir, fn)
            # Store APK uncompressed inside module ZIP for fast install & zero recompression overhead
            zf.write(src_path, f"system/product/overlay/{fn}", compress_type=zipfile.ZIP_STORED)

    sz_mb = os.path.getsize(out_zip) / (1024 * 1024)
    print(f"[OK] Built universal Magisk/KSU/APatch module -> {out_zip} ({sz_mb:.2f} MiB, {len(apks)} APKs)")


def main():
    parser = argparse.ArgumentParser(description="Build universal Magisk/KernelSU/APatch Kurmanji module ZIP")
    parser.add_argument("--overlays-dir", default=os.path.join(PROJECT_ROOT, "dist/overlays"))
    parser.add_argument("--version", default="1.0")
    parser.add_argument("--version-code", type=int, default=100)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    out_zip = args.out or os.path.join(
        PROJECT_ROOT, f"dist/HyperOS_Kurmanji_Universal_v{args.version}.zip"
    )
    build_module_zip(args.overlays_dir, out_zip, version=args.version, version_code=args.version_code)


if __name__ == "__main__":
    main()
