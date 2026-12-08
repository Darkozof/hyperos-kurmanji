#!/usr/bin/env python3
"""
Repack mi_ext_a with Kurmanji RRO overlays, rebuild super.img.0..N, verify integrity,
and assemble a ready-to-flash Xiaomi.eu HyperOS 3 Kurmanji ROM folder.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MKFS_EROFS = os.path.join(PROJECT_ROOT, "tools/erofs/usr/bin/mkfs.erofs")
FSCK_EROFS = os.path.join(PROJECT_ROOT, "tools/erofs/usr/bin/fsck.erofs")
LPMAKE_PY = os.path.join(PROJECT_ROOT, "scripts/lpmake_py.py")
LP_TOOL = os.path.join(PROJECT_ROOT, "scripts/lp_tool.py")


def patch_flash_scripts(rom_dir, num_chunks):
    """Update super.img.0..N lines in fastboot scripts and TWRP updater-script."""
    # Linux / macOS scripts
    for fn in (
        "linux_install_and_format_data.sh",
        "linux_install_upgrade.sh",
        "macos_install_and_format_data.sh",
        "macos_install_upgrade.sh",
    ):
        path = os.path.join(rom_dir, fn)
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
        new_lines = []
        inserted = False
        for line in lines:
            if "$fastboot flash super images/super.img." in line:
                if not inserted:
                    for i in range(num_chunks):
                        new_lines.append(f"$fastboot flash super images/super.img.{i}\n")
                    inserted = True
            else:
                new_lines.append(line)
        with open(path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)

    # Windows .bat scripts
    for fn in ("windows_install_and_format_data.bat", "windows_install_upgrade.bat"):
        path = os.path.join(rom_dir, fn)
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
        new_lines = []
        inserted = False
        for line in lines:
            if "flash super images\\super.img." in line or "flash super images/super.img." in line:
                if not inserted:
                    m = re.match(r"^(.*flash super images[\\/])super\.img\.\d+(.*)$", line.rstrip("\r\n"))
                    prefix = m.group(1) if m else "bin\\windows\\fastboot.exe flash super images\\super.img."
                    suffix = m.group(2) if m else ""
                    for i in range(num_chunks):
                        new_lines.append(f"{prefix}super.img.{i}{suffix}\r\n")
                    inserted = True
            else:
                new_lines.append(line)
        with open(path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)

    # TWRP updater-script
    upd_path = os.path.join(rom_dir, "META-INF/com/google/android/updater-script")
    if os.path.isfile(upd_path):
        with open(upd_path, encoding="utf-8") as f:
            lines = f.readlines()
        new_lines = []
        skip_next_progress = False
        inserted = False
        for line in lines:
            if 'package_unsparse_file("images/super.img.' in line:
                skip_next_progress = True
                if not inserted:
                    for i in range(num_chunks):
                        prog = (i + 1) / num_chunks
                        new_lines.append(f'package_unsparse_file("images/super.img.{i}", "/dev/block/bootdevice/by-name/super");\n')
                        new_lines.append(f"set_progress({prog:.6f});\n")
                    inserted = True
                continue
            if skip_next_progress and line.strip().startswith("set_progress("):
                skip_next_progress = False
                continue
            new_lines.append(line)
        with open(upd_path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)


def main():
    parser = argparse.ArgumentParser(description="Repack HyperOS 3 ROM with Kurmanji overlays")
    parser.add_argument("--overlays-dir", default=os.path.join(PROJECT_ROOT, "dist/overlays"))
    parser.add_argument("--out-rom-dir", default=os.path.join(PROJECT_ROOT, "dist/annibale_kurmanji"))
    parser.add_argument("--verify", action="store_true", help="Round-trip verify sparse super chunks with simg2img")
    args = parser.parse_args()

    with open(os.path.join(PROJECT_ROOT, "config/locale_config.json"), encoding="utf-8") as f:
        loc_cfg = json.load(f)

    apks = sorted(fn for fn in os.listdir(args.overlays_dir) if fn.endswith(".apk"))
    if not apks:
        print("No overlay APKs found to package!", file=sys.stderr)
        sys.exit(1)

    # 1. Stage mi_ext_a directory with our Kurmanji RRO overlays
    orig_mi_ext_dir = os.path.join(loc_cfg["extracted_dir"], "mi_ext_a")
    stage_mi_ext = os.path.join(PROJECT_ROOT, "work/mi_ext_a_stage")
    if os.path.exists(stage_mi_ext):
        shutil.rmtree(stage_mi_ext)
    shutil.copytree(orig_mi_ext_dir, stage_mi_ext, symlinks=True)

    overlay_dst = os.path.join(stage_mi_ext, "product/overlay")
    os.makedirs(overlay_dst, exist_ok=True)
    for fn in apks:
        dst = os.path.join(overlay_dst, fn)
        shutil.copy2(os.path.join(args.overlays_dir, fn), dst)
        os.chmod(dst, 0o644)
    print(f"Staged {len(apks)} overlay APK(s) in {overlay_dst}")

    # 2. Rebuild mi_ext_a_kurmanji.img with mkfs.erofs (exact UUID, timestamp, SELinux contexts)
    new_mi_ext_img = os.path.join(PROJECT_ROOT, "work/mi_ext_a_kurmanji.img")
    if os.path.exists(new_mi_ext_img):
        os.remove(new_mi_ext_img)
    file_contexts = os.path.join(PROJECT_ROOT, "config/mi_ext_file_contexts")
    subprocess.run(
        [
            MKFS_EROFS,
            "-zlz4hc,9",
            "-T", str(loc_cfg["mi_ext_timestamp"]),
            "-U", loc_cfg["mi_ext_uuid"],
            "--all-root",
            "--mount-point=/mi_ext",
            f"--file-contexts={file_contexts}",
            new_mi_ext_img,
            stage_mi_ext,
        ],
        check=True,
    )
    # Verify EROFS image integrity with fsck.erofs
    subprocess.run([FSCK_EROFS, new_mi_ext_img], check=True)
    print(f"[OK] Built & verified {new_mi_ext_img} ({os.path.getsize(new_mi_ext_img) / (1024*1024):.2f} MiB)")

    # 3. Update mi_ext_a inside super.raw.img -> super_kurmanji.raw.img
    src_super = os.path.join(PROJECT_ROOT, "work/super.raw.img")
    dst_super = os.path.join(PROJECT_ROOT, "work/super_kurmanji.raw.img")
    subprocess.run(
        [sys.executable, LPMAKE_PY, "update-mi-ext", src_super, dst_super, new_mi_ext_img],
        check=True,
    )

    # 4. Prepare output ROM directory (copy non-super images & flash scripts)
    src_rom = loc_cfg["source_rom_dir"]
    out_rom = args.out_rom_dir
    os.makedirs(os.path.join(out_rom, "images"), exist_ok=True)
    for item in os.listdir(src_rom):
        s_path = os.path.join(src_rom, item)
        d_path = os.path.join(out_rom, item)
        if item == "images":
            for img in os.listdir(s_path):
                if img.startswith("super.img."):
                    continue
                si = os.path.join(s_path, img)
                di = os.path.join(d_path, img)
                if not os.path.exists(di):
                    shutil.copy2(si, di)
        else:
            if os.path.isdir(s_path):
                if os.path.exists(d_path):
                    shutil.rmtree(d_path)
                shutil.copytree(s_path, d_path, symlinks=True)
            else:
                shutil.copy2(s_path, d_path)

    # 5. Split super_kurmanji.raw.img into sparse super.img.0..N + fast mi_ext_a patch
    out_images = os.path.join(out_rom, "images")
    subprocess.run(
        [sys.executable, LPMAKE_PY, "split", dst_super, out_images],
        check=True,
    )
    patch_sparse_path = os.path.join(out_images, "super_kurmanji_patch.img")
    subprocess.run(
        [sys.executable, LPMAKE_PY, "patch-sparse", dst_super, patch_sparse_path],
        check=True,
    )
    chunks = sorted(
        (fn for fn in os.listdir(out_images) if fn.startswith("super.img.")),
        key=lambda x: int(x.rsplit(".", 1)[1]),
    )
    patch_flash_scripts(out_rom, len(chunks))
    print(f"[OK] Updated flash scripts for {len(chunks)} super.img chunks + fast patch in {out_rom}")

    # 6. Optional round-trip verification via simg2img + lp_tool + checksums
    if args.verify:
        verify_raw = os.path.join(PROJECT_ROOT, "work/verify_roundtrip.raw.img")
        chunk_paths = [os.path.join(out_images, c) for c in chunks]
        print("Running round-trip simg2img verification...")
        subprocess.run(["simg2img", *chunk_paths, verify_raw], check=True)
        # Verify LP checksums and exact match of active bytes
        subprocess.run([sys.executable, LPMAKE_PY, "verify", verify_raw], check=True)
        subprocess.run([sys.executable, LP_TOOL, verify_raw], check=True)
        os.remove(verify_raw)
        print("[OK] Round-trip sparse super verification PASSED!")


if __name__ == "__main__":
    main()
