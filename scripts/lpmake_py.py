#!/usr/bin/env python3
"""
Pure-Python spec-exact Android liblp super.img updater & sparse chunk splitter.

Preserves all unmodified partitions bit-for-bit, updates mi_ext_a (or any trailing
or full partition set) with valid SHA-256 primary+backup LP metadata, and splits
into Android sparse images (super.img.0 .. super.img.N) compatible with fastboot
and TWRP package_unsparse_file.
"""

import argparse
import hashlib
import os
import struct
import sys

LP_METADATA_GEOMETRY_MAGIC = 0x616C4467
LP_METADATA_HEADER_MAGIC = 0x414C5030
LP_METADATA_GEOMETRY_OFFSET = 4096
LP_METADATA_GEOMETRY_BACKUP_OFFSET = 8192
LP_METADATA_PRIMARY_OFFSET = 12288
SECTOR_SIZE = 512

# Android sparse image constants
SPARSE_HEADER_MAGIC = 0xED26FF3A
SPARSE_MAJOR = 1
SPARSE_MINOR = 0
SPARSE_HEADER_SIZE = 28
SPARSE_CHUNK_HEADER_SIZE = 12
CHUNK_TYPE_RAW = 0xCAC1
CHUNK_TYPE_FILL = 0xCAC2
CHUNK_TYPE_DONT_CARE = 0xCAC3
BLOCK_SIZE = 4096


def verify_super_checksums(super_path):
    """Verify primary & backup geometry and all metadata slot SHA-256 checksums."""
    with open(super_path, "rb") as f:
        for label, off in [("primary_geom", LP_METADATA_GEOMETRY_OFFSET), ("backup_geom", LP_METADATA_GEOMETRY_BACKUP_OFFSET)]:
            f.seek(off)
            geom = bytearray(f.read(52))
            magic, struct_size = struct.unpack_from("<II", geom, 0)
            assert magic == LP_METADATA_GEOMETRY_MAGIC, f"{label}: bad magic 0x{magic:x}"
            stored_csum = bytes(geom[8:40])
            geom_zero = bytearray(geom)
            geom_zero[8:40] = b"\x00" * 32
            calc_csum = hashlib.sha256(geom_zero).digest()
            assert stored_csum == calc_csum, f"{label}: checksum mismatch"
            max_size, slot_count, logical_blk = struct.unpack_from("<III", geom, 40)

        for is_backup in (False, True):
            for slot in range(slot_count):
                slot_idx = (slot_count + slot) if is_backup else slot
                off = LP_METADATA_PRIMARY_OFFSET + slot_idx * max_size
                f.seek(off)
                hdr_fixed = f.read(128)
                magic = struct.unpack_from("<I", hdr_fixed, 0)[0]
                if magic == 0:
                    continue
                assert magic == LP_METADATA_HEADER_MAGIC, f"slot {slot_idx}: bad magic 0x{magic:x}"
                header_size = struct.unpack_from("<I", hdr_fixed, 8)[0]
                stored_hdr_csum = hdr_fixed[12:44]
                tables_size = struct.unpack_from("<I", hdr_fixed, 44)[0]
                stored_tbl_csum = hdr_fixed[48:80]

                f.seek(off)
                full_hdr = bytearray(f.read(header_size))
                tables = f.read(tables_size)

                calc_tbl_csum = hashlib.sha256(tables).digest()
                assert stored_tbl_csum == calc_tbl_csum, f"slot {slot_idx}: tables checksum mismatch"

                hdr_zero = bytearray(full_hdr)
                hdr_zero[12:44] = b"\x00" * 32
                calc_hdr_csum = hashlib.sha256(hdr_zero).digest()
                assert stored_hdr_csum == calc_hdr_csum, f"slot {slot_idx}: header checksum mismatch"

    print(f"[OK] Verified all LP geometry & metadata SHA-256 checksums in {super_path}")


def update_trailing_partition_in_super(src_super_path, dst_super_path, part_name, new_part_img_path):
    """
    Copy src_super_path -> dst_super_path, replace the trailing partition (e.g. mi_ext_a)
    in-place at its exact starting sector, and update all LP metadata slots with valid
    SHA-256 checksums.
    """
    new_size = os.path.getsize(new_part_img_path)
    if new_size % SECTOR_SIZE != 0:
        raise ValueError(f"{new_part_img_path} size ({new_size}) is not 512-byte aligned")
    new_sectors = new_size // SECTOR_SIZE

    with open(src_super_path, "rb") as f:
        f.seek(LP_METADATA_GEOMETRY_OFFSET)
        geom = f.read(52)
        magic, struct_size, _, max_size, slot_count, _ = struct.unpack("<II32sIII", geom)
        assert magic == LP_METADATA_GEOMETRY_MAGIC

        f.seek(LP_METADATA_PRIMARY_OFFSET)
        hdr_fixed = f.read(128)
        (
            h_magic, major_ver, minor_ver, header_size,
            _, tables_size, _,
            p_off, p_num, p_sz,
            e_off, e_num, e_sz,
            g_off, g_num, g_sz,
            b_off, b_num, b_sz,
        ) = struct.unpack("<IHHI32sI32s12I", hdr_fixed)
        assert h_magic == LP_METADATA_HEADER_MAGIC

        f.seek(LP_METADATA_PRIMARY_OFFSET)
        full_hdr = bytearray(f.read(header_size))
        tables = bytearray(f.read(tables_size))

    # Locate target partition and confirm it is the last non-empty partition in super
    target_ext_idx = None
    target_start_sec = None
    max_other_end_sec = 0
    super_total_bytes = os.path.getsize(src_super_path)

    for i in range(p_num):
        p_base = p_off + i * p_sz
        raw_name, attrs, first_ext, num_ext, grp_idx = struct.unpack_from("<36sIIII", tables, p_base)
        pname = raw_name.split(b"\x00", 1)[0].decode("utf-8")
        if pname == part_name:
            if num_ext != 1:
                raise ValueError(f"Expected 1 extent for {part_name}, found {num_ext}")
            target_ext_idx = first_ext
            e_base = e_off + first_ext * e_sz
            old_secs, t_type, t_data, t_src = struct.unpack_from("<QIQI", tables, e_base)
            assert t_type == 0
            target_start_sec = t_data
        else:
            for j in range(num_ext):
                e_base = e_off + (first_ext + j) * e_sz
                n_sec, t_type, t_data, _ = struct.unpack_from("<QIQI", tables, e_base)
                if t_type == 0:
                    max_other_end_sec = max(max_other_end_sec, t_data + n_sec)

    if target_ext_idx is None:
        raise ValueError(f"Partition '{part_name}' not found in super")
    if target_start_sec < max_other_end_sec:
        raise ValueError(f"Partition '{part_name}' is not trailing (start={target_start_sec}, other_end={max_other_end_sec})")
    end_byte = (target_start_sec + new_sectors) * SECTOR_SIZE
    if end_byte > super_total_bytes:
        raise ValueError(f"New {part_name} exceeds super size ({end_byte} > {super_total_bytes})")

    # Update extent num_sectors
    e_base = e_off + target_ext_idx * e_sz
    struct.pack_into("<Q", tables, e_base, new_sectors)

    # Recompute tables_checksum & header_checksum
    new_tbl_csum = hashlib.sha256(tables).digest()
    full_hdr[48:80] = new_tbl_csum
    full_hdr[12:44] = b"\x00" * 32
    new_hdr_csum = hashlib.sha256(full_hdr).digest()
    full_hdr[12:44] = new_hdr_csum

    new_slot_blob = bytes(full_hdr) + bytes(tables)
    assert len(new_slot_blob) <= max_size

    # Copy original super up to target_start_sec * 512, write new partition, zero-pad to super_total_bytes
    prefix_bytes = target_start_sec * SECTOR_SIZE
    print(f"Building {dst_super_path} (replacing {part_name} at sector {target_start_sec}, {new_size / (1024*1024):.1f} MiB)...")
    chunk = 8 * 1024 * 1024
    with open(src_super_path, "rb") as src, open(dst_super_path, "wb") as dst:
        remaining = prefix_bytes
        while remaining > 0:
            buf = src.read(min(chunk, remaining))
            if not buf:
                raise IOError("Unexpected EOF reading src super")
            dst.write(buf)
            remaining -= len(buf)

        with open(new_part_img_path, "rb") as pfile:
            while True:
                buf = pfile.read(chunk)
                if not buf:
                    break
                dst.write(buf)

        # Truncate/extend to exact super_total_bytes (sparse trailing zeros)
        dst.truncate(super_total_bytes)

        # Patch all active primary & backup LP metadata slots
        with open(src_super_path, "rb") as check_src:
            for is_backup in (False, True):
                for slot in range(slot_count):
                    slot_idx = (slot_count + slot) if is_backup else slot
                    off = LP_METADATA_PRIMARY_OFFSET + slot_idx * max_size
                    check_src.seek(off)
                    if struct.unpack("<I", check_src.read(4))[0] == LP_METADATA_HEADER_MAGIC:
                        dst.seek(off)
                        dst.write(new_slot_blob)
                        # Zero remainder of slot
                        pad = max_size - len(new_slot_blob)
                        if pad > 0:
                            dst.write(b"\x00" * pad)

    verify_super_checksums(dst_super_path)


def write_sparse_ranges(raw_super_path, out_path, raw_ranges, max_raw_chunk_blks=16384):
    """
    Write an Android sparse image covering full super total_blks, writing ONLY
    the specified sorted non-overlapping (start_blk, end_blk) RAW ranges split
    into <= 64 MiB (16384-block) RAW chunks for full fastboot compatibility,
    and DONT_CARE everywhere else.
    """
    total_size = os.path.getsize(raw_super_path)
    assert total_size % BLOCK_SIZE == 0
    total_blks = total_size // BLOCK_SIZE

    chunks = []
    pos = 0
    for s_blk, e_blk in raw_ranges:
        if s_blk > pos:
            chunks.append((CHUNK_TYPE_DONT_CARE, pos, s_blk - pos))
        cur = s_blk
        while cur < e_blk:
            n = min(max_raw_chunk_blks, e_blk - cur)
            chunks.append((CHUNK_TYPE_RAW, cur, n))
            cur += n
        pos = e_blk
    if pos < total_blks:
        chunks.append((CHUNK_TYPE_DONT_CARE, pos, total_blks - pos))

    copy_chunk = 8 * 1024 * 1024
    with open(raw_super_path, "rb") as src, open(out_path, "wb") as dst:
        dst.write(
            struct.pack(
                "<IHHHHIIII",
                SPARSE_HEADER_MAGIC,
                SPARSE_MAJOR,
                SPARSE_MINOR,
                SPARSE_HEADER_SIZE,
                SPARSE_CHUNK_HEADER_SIZE,
                BLOCK_SIZE,
                total_blks,
                len(chunks),
                0,
            )
        )
        for ctype, start_blk, cblks in chunks:
            payload_sz = (cblks * BLOCK_SIZE) if ctype == CHUNK_TYPE_RAW else 0
            dst.write(
                struct.pack(
                    "<HHII",
                    ctype,
                    0,
                    cblks,
                    SPARSE_CHUNK_HEADER_SIZE + payload_sz,
                )
            )
            if ctype == CHUNK_TYPE_RAW:
                src.seek(start_blk * BLOCK_SIZE)
                rem = payload_sz
                while rem > 0:
                    data = src.read(min(copy_chunk, rem))
                    dst.write(data)
                    rem -= len(data)
    return len(chunks)


def build_mi_ext_patch_sparse(raw_super_path, out_path):
    """Build a tiny (~103 MiB) fastboot-safe sparse patch updating ONLY LP metadata + mi_ext_a."""
    with open(raw_super_path, "rb") as f:
        f.seek(LP_METADATA_GEOMETRY_OFFSET)
        geom = f.read(52)
        _, _, _, max_size, slot_count, _ = struct.unpack("<II32sIII", geom)
        meta_end_blk = (LP_METADATA_PRIMARY_OFFSET + 2 * slot_count * max_size + BLOCK_SIZE - 1) // BLOCK_SIZE

        f.seek(LP_METADATA_PRIMARY_OFFSET)
        hdr = f.read(128)
        (_, _, _, header_size, _, tables_size, _,
         p_off, p_num, p_sz, e_off, e_num, e_sz, *_) = struct.unpack("<IHHI32sI32s12I", hdr)
        f.seek(LP_METADATA_PRIMARY_OFFSET + header_size)
        tables = f.read(tables_size)

    mi_start_blk = mi_end_blk = None
    for i in range(p_num):
        p_base = p_off + i * p_sz
        raw_name, _, first_ext, num_ext, _ = struct.unpack_from("<36sIIII", tables, p_base)
        if raw_name.split(b"\x00", 1)[0].decode() == "mi_ext_a":
            e_base = e_off + first_ext * e_sz
            n_sec, _, t_data, _ = struct.unpack_from("<QIQI", tables, e_base)
            mi_start_blk = (t_data * SECTOR_SIZE) // BLOCK_SIZE
            mi_end_blk = ((t_data + n_sec) * SECTOR_SIZE + BLOCK_SIZE - 1) // BLOCK_SIZE
            break
    assert mi_start_blk is not None, "mi_ext_a not found"

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    n_chunks = write_sparse_ranges(raw_super_path, out_path, [(0, meta_end_blk), (mi_start_blk, mi_end_blk)])
    sz_mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"[OK] Wrote fast sparse patch {out_path} ({sz_mb:.1f} MiB, {n_chunks} chunks, 64 MiB max RAW)")


def split_raw_to_sparse_chunks(raw_super_path, out_dir, max_raw_bytes=738_000_000):
    """
    Split a raw super.img into Xiaomi.eu-compatible multi-part Android sparse images
    (super.img.0, super.img.1, ...) with <= 64 MiB (16384-block) RAW chunks so
    fastboot can always download/resparse cleanly on any bootloader.
    """
    os.makedirs(out_dir, exist_ok=True)
    total_size = os.path.getsize(raw_super_path)
    assert total_size % BLOCK_SIZE == 0
    total_blks = total_size // BLOCK_SIZE

    # Align slice size to multiples of 16384 blocks (64 MiB) -> 11 * 64 MiB = 704 MiB per file
    slice_blks = max(16384, (max_raw_bytes // (16384 * BLOCK_SIZE)) * 16384)

    # Find last non-zero block so we don't emit useless all-zero trailing chunks
    last_nonzero_blk = 0
    buf_blks = 2048  # 8 MiB
    with open(raw_super_path, "rb") as f:
        blk = 0
        while blk < total_blks:
            n = min(buf_blks, total_blks - blk)
            data = f.read(n * BLOCK_SIZE)
            if any(data):
                for i in range(n - 1, -1, -1):
                    if any(data[i * BLOCK_SIZE : (i + 1) * BLOCK_SIZE]):
                        last_nonzero_blk = blk + i + 1
                        break
            blk += n

    print(f"Active data ends at block {last_nonzero_blk}/{total_blks} ({last_nonzero_blk * BLOCK_SIZE / (1024**3):.2f} GiB)")

    for fn in os.listdir(out_dir):
        if fn.startswith("super.img."):
            os.remove(os.path.join(out_dir, fn))

    created = []
    idx = 0
    cur_blk = 0
    while cur_blk < last_nonzero_blk:
        end_blk = min(cur_blk + slice_blks, last_nonzero_blk)
        out_path = os.path.join(out_dir, f"super.img.{idx}")
        n_chunks = write_sparse_ranges(raw_super_path, out_path, [(cur_blk, end_blk)])
        sz_mb = os.path.getsize(out_path) / (1024 * 1024)
        print(f"  Wrote super.img.{idx:<2d} ({sz_mb:6.1f} MiB, {n_chunks:2d} chunks, blocks {cur_blk}..{end_blk})")
        created.append(out_path)
        cur_blk = end_blk
        idx += 1

    return created


def main():
    parser = argparse.ArgumentParser(description="Verify/update super.img and split to sparse chunks")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ver = sub.add_parser("verify", help="Verify LP metadata SHA-256 checksums")
    p_ver.add_argument("super_img")

    p_upd = sub.add_parser("update-mi-ext", help="Replace mi_ext_a in super.raw.img")
    p_upd.add_argument("src_super")
    p_upd.add_argument("dst_super")
    p_upd.add_argument("mi_ext_img")

    p_spl = sub.add_parser("split", help="Split raw super.img into sparse super.img.0..N")
    p_spl.add_argument("raw_super")
    p_spl.add_argument("out_dir")
    p_spl.add_argument("--max-chunk-bytes", type=int, default=738_000_000)

    p_pat = sub.add_parser("patch-sparse", help="Build fast 103 MiB sparse patch (LP header + mi_ext_a only)")
    p_pat.add_argument("raw_super")
    p_pat.add_argument("out_sparse")

    args = parser.parse_args()
    if args.cmd == "verify":
        verify_super_checksums(args.super_img)
    elif args.cmd == "update-mi-ext":
        update_trailing_partition_in_super(args.src_super, args.dst_super, "mi_ext_a", args.mi_ext_img)
    elif args.cmd == "split":
        split_raw_to_sparse_chunks(args.raw_super, args.out_dir, args.max_chunk_bytes)
    elif args.cmd == "patch-sparse":
        build_mi_ext_patch_sparse(args.raw_super, args.out_sparse)


if __name__ == "__main__":
    main()
