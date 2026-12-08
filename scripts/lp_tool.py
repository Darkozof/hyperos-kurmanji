#!/usr/bin/env python3
"""Inspect and unpack Android dynamic super.img (liblp) partitions."""

import argparse
import json
import os
import struct
import sys

LP_METADATA_GEOMETRY_MAGIC = 0x616C4467
LP_METADATA_HEADER_MAGIC = 0x414C5030
LP_METADATA_GEOMETRY_OFFSET = 4096
LP_METADATA_PRIMARY_OFFSET = 12288
SECTOR_SIZE = 512


def detect_fs(f, offset):
    """Detect filesystem type at byte offset."""
    f.seek(offset)
    head = f.read(2048)
    if len(head) < 1100:
        return "empty/short"
    if head[:4] == b"hsqs":
        return "squashfs"
    erofs_magic = struct.unpack_from("<I", head, 1024)[0]
    if erofs_magic == 0xE0F5E1E2:
        return "erofs"
    if erofs_magic == 0xF2F52010:
        return "f2fs"
    ext_magic = struct.unpack_from("<H", head, 1080)[0]
    if ext_magic == 0xEF53:
        return "ext4"
    if all(b == 0 for b in head[:1024]):
        return "zero/empty"
    return f"unknown(0x{erofs_magic:08x})"


def parse_super(path):
    with open(path, "rb") as f:
        f.seek(LP_METADATA_GEOMETRY_OFFSET)
        geom = f.read(52)
        magic, struct_size, checksum, max_size, slot_count, logical_block_size = struct.unpack(
            "<II32sIII", geom
        )
        if magic != LP_METADATA_GEOMETRY_MAGIC:
            raise ValueError(f"Invalid LP geometry magic: 0x{magic:08x}")

        f.seek(LP_METADATA_PRIMARY_OFFSET)
        hdr_fixed = f.read(128)
        (
            h_magic,
            major_ver,
            minor_ver,
            header_size,
            hdr_csum,
            tables_size,
            tbl_csum,
            p_off, p_num, p_sz,
            e_off, e_num, e_sz,
            g_off, g_num, g_sz,
            b_off, b_num, b_sz,
        ) = struct.unpack("<IHHI32sI32s12I", hdr_fixed)

        if h_magic != LP_METADATA_HEADER_MAGIC:
            raise ValueError(f"Invalid LP header magic: 0x{h_magic:08x}")

        tables_start = LP_METADATA_PRIMARY_OFFSET + header_size
        f.seek(tables_start)
        tables = f.read(tables_size)

        groups = []
        for i in range(g_num):
            base = g_off + i * g_sz
            name, flags, max_sz = struct.unpack_from("<36sIQ", tables, base)
            groups.append({
                "index": i,
                "name": name.split(b"\x00", 1)[0].decode("utf-8", errors="replace"),
                "flags": flags,
                "maximum_size": max_sz,
            })

        block_devices = []
        for i in range(b_num):
            base = b_off + i * b_sz
            first_sec, align, align_off, size, pname, flags = struct.unpack_from("<QIIQ36sI", tables, base)
            block_devices.append({
                "index": i,
                "partition_name": pname.split(b"\x00", 1)[0].decode("utf-8", errors="replace"),
                "first_logical_sector": first_sec,
                "alignment": align,
                "alignment_offset": align_off,
                "size": size,
                "flags": flags,
            })

        extents = []
        for i in range(e_num):
            base = e_off + i * e_sz
            num_sectors, target_type, target_data, target_source = struct.unpack_from("<QIQI", tables, base)
            extents.append({
                "num_sectors": num_sectors,
                "target_type": target_type,
                "target_data": target_data,
                "target_source": target_source,
            })

        partitions = []
        for i in range(p_num):
            base = p_off + i * p_sz
            name, attrs, first_ext, num_ext, grp_idx = struct.unpack_from("<36sIIII", tables, base)
            pname = name.split(b"\x00", 1)[0].decode("utf-8", errors="replace")
            p_exts = extents[first_ext : first_ext + num_ext]
            total_bytes = sum(e["num_sectors"] * SECTOR_SIZE for e in p_exts)
            fs_type = "empty"
            if p_exts and p_exts[0]["target_type"] == 0:
                fs_type = detect_fs(f, p_exts[0]["target_data"] * SECTOR_SIZE)
            partitions.append({
                "name": pname,
                "attributes": attrs,
                "group": groups[grp_idx]["name"] if grp_idx < len(groups) else str(grp_idx),
                "group_index": grp_idx,
                "size_bytes": total_bytes,
                "fs_type": fs_type,
                "extents": p_exts,
            })

        return {
            "geometry": {
                "metadata_max_size": max_size,
                "metadata_slot_count": slot_count,
                "logical_block_size": logical_block_size,
            },
            "header": {
                "major_version": major_ver,
                "minor_version": minor_ver,
                "header_size": header_size,
            },
            "block_devices": block_devices,
            "groups": groups,
            "partitions": partitions,
        }


def extract_partitions(super_path, out_dir, names=None):
    info = parse_super(super_path)
    os.makedirs(out_dir, exist_ok=True)
    chunk_size = 8 * 1024 * 1024
    with open(super_path, "rb") as src:
        for p in info["partitions"]:
            if names and p["name"] not in names:
                continue
            if p["size_bytes"] == 0:
                continue
            out_path = os.path.join(out_dir, f"{p['name']}.img")
            print(f"Extracting {p['name']} ({p['size_bytes'] / (1024*1024):.1f} MiB, {p['fs_type']}) -> {out_path}")
            with open(out_path, "wb") as dst:
                for ext in p["extents"]:
                    remaining = ext["num_sectors"] * SECTOR_SIZE
                    if ext["target_type"] == 0:  # LINEAR
                        src.seek(ext["target_data"] * SECTOR_SIZE)
                        while remaining > 0:
                            buf = src.read(min(chunk_size, remaining))
                            if not buf:
                                break
                            dst.write(buf)
                            remaining -= len(buf)
                    else:  # ZERO
                        zero_buf = b"\x00" * min(chunk_size, remaining)
                        while remaining > 0:
                            n = min(len(zero_buf), remaining)
                            dst.write(zero_buf[:n])
                            remaining -= n


def main():
    parser = argparse.ArgumentParser(description="Inspect and extract Android super.img partitions")
    parser.add_argument("super_img", help="Path to raw super.img")
    parser.add_argument("--json", dest="json_out", help="Write metadata JSON to path")
    parser.add_argument("--extract-dir", help="Directory to extract partitions into")
    parser.add_argument("--partitions", nargs="*", help="Specific partition names to extract")
    args = parser.parse_args()

    info = parse_super(args.super_img)
    print(f"Super geometry: max_size={info['geometry']['metadata_max_size']}, slots={info['geometry']['metadata_slot_count']}, block={info['geometry']['logical_block_size']}")
    for bd in info["block_devices"]:
        print(f"Block device: {bd['partition_name']} size={bd['size'] / (1024**3):.2f} GiB align={bd['alignment']}")
    for g in info["groups"]:
        print(f"Group: {g['name']} max={g['maximum_size'] / (1024**3):.2f} GiB flags={g['flags']}")
    print("\nPartitions:")
    for p in info["partitions"]:
        mb = p["size_bytes"] / (1024 * 1024)
        print(f"  {p['name']:24s} {mb:8.1f} MiB  fs={p['fs_type']:10s}  group={p['group']}  attrs=0x{p['attributes']:x}")

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(info, f, indent=2)
        print(f"\nSaved metadata JSON -> {args.json_out}")

    if args.extract_dir:
        extract_partitions(args.super_img, args.extract_dir, args.partitions)


if __name__ == "__main__":
    main()
