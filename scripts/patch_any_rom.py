#!/usr/bin/env python3
"""
Universal HyperOS Kurmanji ROM Patcher (Root-Free / Fastboot)

Takes ANY Xiaomi / Redmi / POCO HyperOS (Android 13-16) fastboot ROM directory,
automatically inspects its super.img LP partition table, extracts its mi_ext_a
(or mi_ext) EROFS partition with exact UUID/metadata, injects all 42 universal
Kurmanji RRO overlay APKs (minSdk 33 / Android 13+), relocates or updates mi_ext
safely without touching any other partition (system/product/vendor/odm remain
bit-for-bit original), and produces a device-specific fast sparse patch
(images/super_kurmanji_patch.img) + Linux/macOS/Windows flash scripts.
"""

import argparse
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, SCRIPT_DIR)

import lp_tool
import lpmake_py

EROFS_BIN = os.path.join(PROJECT_ROOT, "tools/erofs/usr/bin")
MKFS_EROFS = os.path.join(EROFS_BIN, "mkfs.erofs")
FSCK_EROFS = os.path.join(EROFS_BIN, "fsck.erofs")
DUMP_EROFS = os.path.join(EROFS_BIN, "dump.erofs")
FILE_CONTEXTS = os.path.join(PROJECT_ROOT, "config/mi_ext_file_contexts")
FALLBACK_BIN_DIR = os.path.join(PROJECT_ROOT, "dist/annibale_kurmanji/bin")

SECTOR_SIZE = 512
BLOCK_SIZE = 4096
SPARSE_MAGIC = 0xED26FF3A


def is_sparse_file(path):
    with open(path, "rb") as f:
        hdr = f.read(4)
    return len(hdr) == 4 and struct.unpack("<I", hdr)[0] == SPARSE_MAGIC


def find_super_inputs(rom_dir):
    """Locate super.img.0..N or single super.img inside a fastboot ROM directory."""
    candidates = [os.path.join(rom_dir, "images"), rom_dir]
    for d in candidates:
        if not os.path.isdir(d):
            continue
        chunks = [
            fn for fn in os.listdir(d)
            if re.fullmatch(r"super\.img\.\d+", fn)
        ]
        if chunks:
            chunks.sort(key=lambda x: int(x.rsplit(".", 1)[1]))
            return [os.path.join(d, c) for c in chunks]
        single = os.path.join(d, "super.img")
        if os.path.isfile(single):
            return [single]
    raise FileNotFoundError(
        f"No super.img or super.img.0..N found under {rom_dir} (or {rom_dir}/images)"
    )


def detect_device_codename(rom_dir):
    """Auto-detect Xiaomi device codename from fastboot flash scripts in rom_dir."""
    script_names = [
        "linux_install_upgrade.sh",
        "linux_install_and_format_data.sh",
        "flash_all.sh",
        "flash_all_except_storage.sh",
        "windows_install_upgrade.bat",
        "flash_all.bat",
    ]
    patterns = [
        re.compile(r'\[ "\$device" != "([a-zA-Z0-9_]+)" \]'),
        re.compile(r'product:\s*([a-zA-Z0-9_]+)'),
        re.compile(r'grep -q ["\']?product:\s*([a-zA-Z0-9_]+)'),
        re.compile(r'findstr /i ["\']product:([a-zA-Z0-9_]+)["\']'),
        re.compile(r'Compatible devices:\s*([a-zA-Z0-9_]+)'),
    ]
    for fn in script_names:
        p = os.path.join(rom_dir, fn)
        if not os.path.isfile(p):
            continue
        txt = open(p, encoding="utf-8", errors="ignore").read()
        for pat in patterns:
            m = pat.search(txt)
            if m:
                return m.group(1)
    return None


def read_erofs_uuid(img_path):
    res = subprocess.run([DUMP_EROFS, "-s", img_path], check=True, capture_output=True, text=True)
    m = re.search(r"Filesystem UUID:\s*([0-9a-fA-F-]+)", res.stdout)
    return m.group(1) if m else None


def update_mi_ext_universal(src_super_path, dst_super_path, part_name, new_part_img_path):
    """
    Replace `part_name` (e.g. mi_ext_a or mi_ext) inside super.raw.img without
    modifying a single byte of any other partition.
    - If `part_name` is already trailing: replaces in-place at its exact start sector.
    - If `part_name` is NOT trailing: relocates its extent to aligned trailing free
      space after all other partitions, keeping all other partitions untouched.
    """
    new_size = os.path.getsize(new_part_img_path)
    if new_size % SECTOR_SIZE != 0:
        raise ValueError(f"{new_part_img_path} size ({new_size}) is not 512-byte aligned")
    new_sectors = new_size // SECTOR_SIZE

    with open(src_super_path, "rb") as f:
        f.seek(lpmake_py.LP_METADATA_GEOMETRY_OFFSET)
        geom = f.read(52)
        magic, _, _, max_size, slot_count, logical_blk = struct.unpack("<II32sIII", geom)
        assert magic == lpmake_py.LP_METADATA_GEOMETRY_MAGIC

        f.seek(lpmake_py.LP_METADATA_PRIMARY_OFFSET)
        hdr_fixed = f.read(128)
        (
            h_magic, _, _, header_size,
            _, tables_size, _,
            p_off, p_num, p_sz,
            e_off, e_num, e_sz,
            g_off, g_num, g_sz,
            b_off, b_num, b_sz,
        ) = struct.unpack("<IHHI32sI32s12I", hdr_fixed)
        assert h_magic == lpmake_py.LP_METADATA_HEADER_MAGIC

        f.seek(lpmake_py.LP_METADATA_PRIMARY_OFFSET)
        full_hdr = bytearray(f.read(header_size))
        tables = bytearray(f.read(tables_size))

    # Block device alignment (in sectors)
    first_sec, align_bytes, _, bd_size, _, _ = struct.unpack_from("<QIIQ36sI", tables, b_off)
    align_sectors = max(BLOCK_SIZE // SECTOR_SIZE, (align_bytes or 1048576) // SECTOR_SIZE)
    super_total_bytes = os.path.getsize(src_super_path)

    # Parse groups & partition extents
    groups = []
    for i in range(g_num):
        base = g_off + i * g_sz
        gname, gflags, gmax = struct.unpack_from("<36sIQ", tables, base)
        groups.append({"name": gname.split(b"\x00", 1)[0].decode(), "max_size": gmax, "used_bytes": 0})

    target_ext_idx = None
    target_start_sec = None
    target_old_bytes = 0
    target_grp_idx = None
    max_other_end_sec = first_sec

    for i in range(p_num):
        p_base = p_off + i * p_sz
        raw_name, attrs, first_ext, num_ext, grp_idx = struct.unpack_from("<36sIIII", tables, p_base)
        pname = raw_name.split(b"\x00", 1)[0].decode("utf-8")
        p_bytes = 0
        for j in range(num_ext):
            e_base = e_off + (first_ext + j) * e_sz
            n_sec, t_type, t_data, _ = struct.unpack_from("<QIQI", tables, e_base)
            p_bytes += n_sec * SECTOR_SIZE
            if pname != part_name and t_type == 0:
                max_other_end_sec = max(max_other_end_sec, t_data + n_sec)

        if grp_idx < len(groups):
            groups[grp_idx]["used_bytes"] += p_bytes

        if pname == part_name:
            if num_ext != 1:
                raise ValueError(f"Expected 1 extent for {part_name}, found {num_ext}")
            target_ext_idx = first_ext
            target_old_bytes = p_bytes
            target_grp_idx = grp_idx
            e_base = e_off + first_ext * e_sz
            _, t_type, t_data, _ = struct.unpack_from("<QIQI", tables, e_base)
            assert t_type == 0
            target_start_sec = t_data

    if target_ext_idx is None:
        raise ValueError(f"Partition '{part_name}' not found in super.img")

    # Verify dynamic partition group quota
    grp = groups[target_grp_idx]
    new_group_bytes = grp["used_bytes"] - target_old_bytes + new_size
    if grp["max_size"] > 0 and new_group_bytes > grp["max_size"]:
        raise ValueError(
            f"Group '{grp['name']}' limit exceeded: {new_group_bytes} > {grp['max_size']}"
        )

    # Choose placement: in-place if trailing, otherwise aligned trailing free space
    if target_start_sec >= max_other_end_sec:
        new_start_sec = target_start_sec
        relocated = False
    else:
        rem = max_other_end_sec % align_sectors
        new_start_sec = max_other_end_sec if rem == 0 else (max_other_end_sec + align_sectors - rem)
        relocated = True

    end_byte = (new_start_sec + new_sectors) * SECTOR_SIZE
    max_super = min(super_total_bytes, bd_size) if bd_size else super_total_bytes
    if end_byte > max_super:
        raise ValueError(f"New {part_name} exceeds super capacity ({end_byte} > {max_super})")

    # Update extent (num_sectors & target_data)
    e_base = e_off + target_ext_idx * e_sz
    struct.pack_into("<Q", tables, e_base, new_sectors)
    struct.pack_into("<Q", tables, e_base + 12, new_start_sec)

    # Recompute SHA-256 checksums
    full_hdr[48:80] = hashlib.sha256(tables).digest()
    full_hdr[12:44] = b"\x00" * 32
    full_hdr[12:44] = hashlib.sha256(full_hdr).digest()
    new_slot_blob = bytes(full_hdr) + bytes(tables)
    assert len(new_slot_blob) <= max_size

    mode_str = "relocated to trailing free space" if relocated else "in-place"
    print(
        f"[LP] Updating {part_name} ({mode_str}) at sector {new_start_sec} "
        f"({new_size / (1024*1024):.2f} MiB, group={grp['name']})"
    )

    # Copy super and patch metadata + new mi_ext extent
    chunk = 8 * 1024 * 1024
    with open(src_super_path, "rb") as src, open(dst_super_path, "wb") as dst:
        # Only need to copy up to max(new_start_sec, max_other_end_sec)
        copy_limit = max(new_start_sec, max_other_end_sec) * SECTOR_SIZE
        remaining = copy_limit
        while remaining > 0:
            buf = src.read(min(chunk, remaining))
            if not buf:
                break
            dst.write(buf)
            remaining -= len(buf)

        dst.seek(new_start_sec * SECTOR_SIZE)
        with open(new_part_img_path, "rb") as pfile:
            while True:
                buf = pfile.read(chunk)
                if not buf:
                    break
                dst.write(buf)

        dst.truncate(super_total_bytes)

        # Patch all active primary & backup LP metadata slots
        with open(src_super_path, "rb") as check_src:
            for is_backup in (False, True):
                for slot in range(slot_count):
                    slot_idx = (slot_count + slot) if is_backup else slot
                    off = lpmake_py.LP_METADATA_PRIMARY_OFFSET + slot_idx * max_size
                    check_src.seek(off)
                    if struct.unpack("<I", check_src.read(4))[0] == lpmake_py.LP_METADATA_HEADER_MAGIC:
                        dst.seek(off)
                        dst.write(new_slot_blob)
                        pad = max_size - len(new_slot_blob)
                        if pad > 0:
                            dst.write(b"\x00" * pad)

    lpmake_py.verify_super_checksums(dst_super_path)

    # Return block ranges needed for fast sparse patch
    meta_end_blk = (
        lpmake_py.LP_METADATA_PRIMARY_OFFSET + 2 * slot_count * max_size + BLOCK_SIZE - 1
    ) // BLOCK_SIZE
    mi_start_blk = (new_start_sec * SECTOR_SIZE) // BLOCK_SIZE
    mi_end_blk = ((new_start_sec + new_sectors) * SECTOR_SIZE + BLOCK_SIZE - 1) // BLOCK_SIZE
    return meta_end_blk, mi_start_blk, mi_end_blk


def verify_sparse_patch_sha256(patch_path, mi_img_path):
    """Verify sparse patch header and bit-for-bit SHA-256 match of embedded mi_ext payload."""
    mi_bytes = open(mi_img_path, "rb").read()
    mi_sha = hashlib.sha256(mi_bytes).hexdigest()

    with open(patch_path, "rb") as f:
        hdr = f.read(28)
        magic, _, _, _, _, _, _, nchunks, _ = struct.unpack("<IHHHHIIII", hdr)
        assert magic == SPARSE_MAGIC, "Bad sparse magic"
        raw_chunks = []
        blk = 0
        for _ in range(nchunks):
            ctype, _, cblks, tsz = struct.unpack("<HHII", f.read(12))
            data_len = tsz - 12
            if ctype == lpmake_py.CHUNK_TYPE_RAW:
                data = f.read(data_len)
                raw_chunks.append((blk, cblks, data))
            else:
                f.seek(data_len, 1)
            blk += cblks

    embedded_mi = b"".join(d for b, _, d in raw_chunks if b > 0)[: len(mi_bytes)]
    got_sha = hashlib.sha256(embedded_mi).hexdigest()
    assert got_sha == mi_sha, f"mi_ext SHA-256 mismatch: {got_sha} != {mi_sha}"
    print(f"[OK] Sparse patch verified bit-for-bit (chunks={nchunks}, mi_ext SHA-256={got_sha[:16]}...)")


def write_flash_scripts(out_dir, device_name, is_ab, patch_mb):
    """Write safe device-locked Linux, macOS, and Windows fastboot flash scripts."""
    slot_line_sh = "$fastboot set_active a\n" if is_ab else ""
    slot_line_bat = "%fastboot% set_active a\r\n" if is_ab else ""

    if device_name:
        dev_check_sh = (
            f'if [ "$device" != "{device_name}" ]; then '
            f'echo "HATA: Bu yama yalnizca {device_name} icindir (bagli cihaz: $device)!"; exit 1; fi\n'
        )
        dev_check_bat = (
            f'echo Uyumlu cihaz: {device_name}\r\n'
            f'%fastboot% getvar product 2>&1 | findstr /i "product: {device_name}" >nul || '
            f'(echo HATA: Bu yama yalnizca {device_name} icindir! & pause & exit /b 1)\r\n'
        )
    else:
        dev_check_sh = 'echo "Uyari: Cihaz kod adi otomatik algilanamadi, devam ediliyor..."\n'
        dev_check_bat = ""

    for plat, fb_rel in [("linux", "bin/linux/fastboot"), ("macos", "bin/macos/fastboot")]:
        sh_path = os.path.join(out_dir, f"{plat}_install_kurmanji_patch.sh")
        script = (
            "#!/bin/sh\n"
            'cd "$(dirname "$0")"\n'
            f"fastboot={fb_rel}\n"
            'if [ ! -f "$fastboot" ]; then fastboot=$(command -v fastboot || true); fi\n'
            'if [ -z "$fastboot" ]; then echo "fastboot bulunamadi."; exit 1; fi\n'
            'chmod +x "$fastboot" 2>/dev/null || true\n'
            'echo "Fastboot cihazi bekleniyor..."\n'
            'device=$($fastboot getvar product 2>&1 | grep -oE "product:\\s*\\S+" | awk "{print \\$2}")\n'
            'if [ -z "$device" ]; then echo "Cihaz algilanamadi."; exit 1; fi\n'
            'echo "Algilanan cihaz: $device"\n'
            f"{dev_check_sh}"
            f'echo "Kurmanci dil yamasi (~{patch_mb:.0f} MiB, 42 paket) yaziliyor — verileriniz korunur..."\n'
            f"{slot_line_sh}"
            "$fastboot flash super images/super_kurmanji_patch.img\n"
            "$fastboot reboot\n"
            'echo "Tamamlandi! Telefon acilinca Ayarlar -> Diller -> Kurdi (Kurmanci) secin."\n'
        )
        with open(sh_path, "w", encoding="utf-8") as f:
            f.write(script)
        os.chmod(sh_path, 0o755)

    bat_path = os.path.join(out_dir, "windows_install_kurmanji_patch.bat")
    bat = (
        "@echo off\r\n"
        'cd /d "%~dp0"\r\n'
        "set fastboot=bin\\windows\\fastboot.exe\r\n"
        "echo Fastboot cihazi bekleniyor...\r\n"
        f"{dev_check_bat}"
        f"echo Kurmanci dil yamasi (~{patch_mb:.0f} MiB, 42 paket) yaziliyor...\r\n"
        f"{slot_line_bat}"
        "%fastboot% flash super images\\super_kurmanji_patch.img\r\n"
        "%fastboot% reboot\r\n"
        "echo Tamamlandi! Telefon acilinca Ayarlar -^> Diller -^> Kurdi (Kurmanci) secin.\r\n"
        "pause\r\n"
    )
    with open(bat_path, "w", encoding="utf-8") as f:
        f.write(bat)


def main():
    parser = argparse.ArgumentParser(
        description="Universal HyperOS Kurmanji ROM Patcher (works with any Xiaomi/Redmi/POCO HyperOS fastboot ROM)"
    )
    parser.add_argument("--rom-dir", required=True, help="Target device extracted fastboot ROM directory")
    parser.add_argument("--out-dir", required=True, help="Output directory for device-specific Kurmanji patch")
    parser.add_argument(
        "--overlays-dir",
        default=os.path.join(PROJECT_ROOT, "dist/overlays"),
        help="Directory containing KurmanjiOverlay_*.apk files",
    )
    parser.add_argument("--device", default=None, help="Override target device codename (auto-detected if omitted)")
    parser.add_argument("--raw-super", default=None, help="Optional pre-unsparsed super.raw.img to skip simg2img")
    parser.add_argument("--full-rom", action="store_true", help="Also split full super.img.0..N chunks")
    args = parser.parse_args()

    rom_dir = os.path.abspath(args.rom_dir)
    out_dir = os.path.abspath(args.out_dir)
    overlays_dir = os.path.abspath(args.overlays_dir)

    apks = sorted(fn for fn in os.listdir(overlays_dir) if fn.endswith(".apk"))
    if not apks:
        print(f"ERROR: No overlay APKs found in {overlays_dir}", file=sys.stderr)
        sys.exit(1)

    device_name = args.device or detect_device_codename(rom_dir)
    print(f"Target ROM    : {rom_dir}")
    print(f"Target Device : {device_name or '(auto-detect failed; check disabled)'}")
    print(f"Overlay APKs  : {len(apks)} from {overlays_dir}")

    os.makedirs(os.path.join(out_dir, "images"), exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="kurmanji_patch_") as tmpdir:
        # 1. Obtain raw super.img
        if args.raw_super:
            raw_super = os.path.abspath(args.raw_super)
            print(f"[1/6] Using provided raw super: {raw_super}")
        else:
            super_inputs = find_super_inputs(rom_dir)
            if len(super_inputs) == 1 and not is_sparse_file(super_inputs[0]):
                raw_super = super_inputs[0]
                print(f"[1/6] Using single raw super.img: {raw_super}")
            else:
                raw_super = os.path.join(tmpdir, "super.raw.img")
                print(f"[1/6] Unsparsing {len(super_inputs)} super file(s) with simg2img...")
                subprocess.run(["simg2img", *super_inputs, raw_super], check=True)

        # 2. Inspect LP metadata & locate mi_ext_a / mi_ext
        info = lp_tool.parse_super(raw_super)
        mi_part = None
        for candidate in ("mi_ext_a", "mi_ext"):
            for p in info["partitions"]:
                if p["name"] == candidate and p["size_bytes"] > 0:
                    mi_part = p
                    break
            if mi_part:
                break
        if not mi_part:
            names = [p["name"] for p in info["partitions"] if p["size_bytes"] > 0]
            raise RuntimeError(f"Neither mi_ext_a nor mi_ext found in super.img! Non-empty partitions: {names}")

        part_name = mi_part["name"]
        is_ab = part_name.endswith("_a")
        if mi_part["fs_type"] != "erofs":
            raise RuntimeError(f"Unsupported {part_name} filesystem '{mi_part['fs_type']}' (expected erofs)")

        print(f"[2/6] Found {part_name} ({mi_part['size_bytes'] / (1024*1024):.2f} MiB, fs=erofs)")
        part_dir = os.path.join(tmpdir, "parts")
        lp_tool.extract_partitions(raw_super, part_dir, [part_name])
        orig_mi_img = os.path.join(part_dir, f"{part_name}.img")

        # 3. Extract EROFS contents & read original UUID
        orig_uuid = read_erofs_uuid(orig_mi_img)
        stage_dir = os.path.join(tmpdir, "mi_ext_stage")
        print(f"[3/6] Extracting {part_name} EROFS (UUID={orig_uuid})...")
        subprocess.run(
            [FSCK_EROFS, f"--extract={stage_dir}", "--no-preserve", orig_mi_img],
            check=True,
            capture_output=True,
            text=True,
        )

        # Stage all 42 Kurmanji overlay APKs
        ov_dst = os.path.join(stage_dir, "product/overlay")
        os.makedirs(ov_dst, exist_ok=True)
        for fn in apks:
            dst = os.path.join(ov_dst, fn)
            shutil.copy2(os.path.join(overlays_dir, fn), dst)
            os.chmod(dst, 0o644)
        print(f"      Injected {len(apks)} Kurmanji RRO overlay APKs into product/overlay/")

        # 4. Rebuild EROFS image & verify
        new_mi_img = os.path.join(tmpdir, f"{part_name}_kurmanji.img")
        mkfs_cmd = [
            MKFS_EROFS,
            "-zlz4hc,9",
            "-T", "1230768000",
            "--all-root",
            "--mount-point=/mi_ext",
            f"--file-contexts={FILE_CONTEXTS}",
        ]
        if orig_uuid:
            mkfs_cmd.extend(["-U", orig_uuid])
        mkfs_cmd.extend([new_mi_img, stage_dir])
        print(f"[4/6] Rebuilding {part_name} EROFS image...")
        subprocess.run(mkfs_cmd, check=True, capture_output=True, text=True)
        subprocess.run([FSCK_EROFS, new_mi_img], check=True, capture_output=True, text=True)
        print(f"      Verified {part_name} EROFS ({os.path.getsize(new_mi_img) / (1024*1024):.2f} MiB)")

        # 5. Update super LP metadata & write fast sparse patch
        patched_raw_super = os.path.join(tmpdir, "super_kurmanji.raw.img")
        print("[5/6] Updating super LP metadata (all other partitions remain bit-for-bit untouched)...")
        meta_end_blk, mi_start_blk, mi_end_blk = update_mi_ext_universal(
            raw_super, patched_raw_super, part_name, new_mi_img
        )

        out_patch = os.path.join(out_dir, "images/super_kurmanji_patch.img")
        n_chunks = lpmake_py.write_sparse_ranges(
            patched_raw_super,
            out_patch,
            [(0, meta_end_blk), (mi_start_blk, mi_end_blk)],
        )
        patch_mb = os.path.getsize(out_patch) / (1024 * 1024)
        print(f"[6/6] Wrote {out_patch} ({patch_mb:.2f} MiB, {n_chunks} sparse chunks)")
        verify_sparse_patch_sha256(out_patch, new_mi_img)

        if args.full_rom:
            print("Splitting full super.img.0..N chunks (--full-rom)...")
            lpmake_py.split_raw_to_sparse_chunks(patched_raw_super, os.path.join(out_dir, "images"))

    # Copy fastboot binaries & generate safe flash scripts
    src_bin = os.path.join(rom_dir, "bin")
    if not os.path.isdir(src_bin) and os.path.isdir(FALLBACK_BIN_DIR):
        src_bin = FALLBACK_BIN_DIR
    if os.path.isdir(src_bin):
        dst_bin = os.path.join(out_dir, "bin")
        if os.path.exists(dst_bin):
            shutil.rmtree(dst_bin)
        shutil.copytree(src_bin, dst_bin, symlinks=True)

    write_flash_scripts(out_dir, device_name, is_ab, patch_mb)
    print(f"\n[DONE] Device-specific Kurmanji patch ready in: {out_dir}")
    print(f"       Flash on {device_name or 'target device'}:")
    print(f"         Linux : sh {out_dir}/linux_install_kurmanji_patch.sh")
    print(f"         Win   : {out_dir}\\windows_install_kurmanji_patch.bat")


if __name__ == "__main__":
    main()
