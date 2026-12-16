#!/usr/bin/env python3
"""Deterministic GPT + FAT16 ESP image builder (reference, no host mounts).

Geometry matches the existing 64,000,000-byte darwin-mu image:
  LBA size 512, total 125000 sectors, protective MBR,
  primary GPT LBA1, backup GPT LBA124999, entries at LBA2 and LBA124967,
  ESP partition LBA40..124959 (124920 sectors), FAT16 (512B sectors, 4 spc,
  1 reserved, 2 FATs, 122 sectors/FAT, 512 root entries).

All volatile metadata is computed from --seed with SHA-512 (same derivation as
determinize.py), and all DOS timestamps are fixed.  Content is only the three
payload files under EFI/BOOT; no AppleDouble, .fseventsd, deleted entries, or
host timestamps can enter the image.
"""
import argparse
import hashlib
import pathlib
import struct
import sys
import zlib

ESP_TYPE_GUID = bytes.fromhex("28732ac11ff8d211ba4b00a0c93ec93b")
DEFAULT_SEED = "darwin-mu-deterministic-wrapper-v1"
BOOT_TAIL = bytes.fromhex(
    "fa31c08ed0bc007cfb8ed8e800005e83c619bb0700fcac84c07406b40ecd10ebf530e4cd16cd190d0a"
    "4e6f6e2d73797374656d206469736b0d0a507265737320616e79206b657920746f207265626f6f740d0a"
) + b"\x00" * 365

IMAGE_BYTES = 64_000_000
SECTOR = 512
TOTAL_SECTORS = IMAGE_BYTES // SECTOR  # 125000
PART_START_LBA = 40
PART_SECTORS = 124920
PART_LAST_LBA = PART_START_LBA + PART_SECTORS - 1  # 124959
BPS = 512
SPC = 4
RESERVED = 1
NFATS = 2
ROOT_ENTRIES = 512
FATSZ = 122  # sectors per FAT
ROOT_SECS = (ROOT_ENTRIES * 32 + BPS - 1) // BPS  # 32
DATA_START_SEC = RESERVED + NFATS * FATSZ + ROOT_SECS  # 277
CLUSTER_SIZE = SPC * BPS  # 2048
CLUSTER_COUNT = (PART_SECTORS - DATA_START_SEC) // SPC  # 31160
DOS_DATE = 0x0021  # 1980-01-01
DOS_TIME = 0x0000


def seed_bytes(text):
    return hashlib.sha512(text.encode("utf-8")).digest()


def lfn_checksum(short11):
    s = 0
    for c in short11:
        s = (((s & 1) << 7) + (s >> 1) + c) & 0xFF
    return s


def make_short_entry(name8, ext3, attr, cluster, size, date=DOS_DATE, time=DOS_TIME, first=0):
    raw = (name8.ljust(8)[:8].encode("ascii") + ext3.ljust(3)[:3].encode("ascii"))
    if first:
        raw = bytes([first]) + raw[1:]
    e = bytearray(32)
    e[0:11] = raw
    e[11] = attr
    e[12] = 0
    e[13] = 0
    struct.pack_into("<HHH", e, 14, time, date, date)  # create time/date, access date
    struct.pack_into("<H", e, 20, (cluster >> 16) & 0xFFFF)  # FAT32 compat (0 for FAT16)
    struct.pack_into("<HH", e, 22, time, date)  # write time/date
    struct.pack_into("<H", e, 26, cluster & 0xFFFF)
    struct.pack_into("<I", e, 28, size)
    return bytes(e)


def make_lfn_entries(long_name, short11):
    units = list(long_name.encode("utf-16-le"))
    chars = [long_name[i] for i in range(len(long_name))]
    # Build UTF-16 code units (BMP only names used here).
    u16 = []
    for ch in long_name:
        enc = ch.encode("utf-16-le")
        u16.append(enc[0] | (enc[1] << 8))
    u16.append(0)  # terminator
    while len(u16) % 13:
        u16.append(0xFFFF)
    chunks = [u16[i:i + 13] for i in range(0, len(u16), 13)]
    checksum = lfn_checksum(short11)
    out = []
    for idx, chunk in enumerate(chunks, start=1):
        e = bytearray(32)
        seq = idx | (0x40 if idx == len(chunks) else 0)
        e[0] = seq
        e[1:11] = b"".join(struct.pack("<H", cp) for cp in chunk[0:5])
        e[11] = 0x0F
        e[12] = 0
        e[13] = checksum
        e[14:26] = b"".join(struct.pack("<H", cp) for cp in chunk[5:11])
        e[26:28] = b"\0\0"
        e[28:32] = b"".join(struct.pack("<H", cp) for cp in chunk[11:13])
        out.append(bytes(e))
    return list(reversed(out))


def build_fat16(payloads):
    """payloads: list of (name, bytes).  Returns (partition_bytes, fat_meta)."""
    # Allocate clusters: directory clusters first, then file payloads.
    next_cluster = 2
    dir_clusters = {}
    fat_entries = [0] * (CLUSTER_COUNT + 2)
    fat_entries[0] = 0xFFF0
    fat_entries[1] = 0xFFFF

    def alloc_chain(n):
        nonlocal next_cluster
        if n <= 0:
            return 0
        start = next_cluster
        for i in range(n):
            fat_entries[start + i] = (start + i + 1) if i + 1 < n else 0xFFFF
        next_cluster += n
        return start

    root_cluster = alloc_chain(1)  # cluster 2 used for EFI dir (not root dir)
    # Actually root dir is fixed area; allocate EFI (1), BOOT (1), then files.
    efi_cluster = root_cluster
    boot_cluster = alloc_chain(1)
    file_info = []
    for name, data in payloads:
        n = max(1, (len(data) + CLUSTER_SIZE - 1) // CLUSTER_SIZE)
        start = alloc_chain(n)
        file_info.append((name, data, start, n))

    if next_cluster - 1 > CLUSTER_COUNT:
        raise ValueError("payload does not fit in FAT16 volume")

    part = bytearray((PART_SECTORS) * BPS)
    # --- Boot sector ---
    b = bytearray(512)
    b[0:3] = bytes.fromhex("eb3c90")
    b[3:11] = b"BSD  4.4"
    struct.pack_into("<H", b, 11, BPS)
    b[13] = SPC
    struct.pack_into("<H", b, 14, RESERVED)
    b[16] = NFATS
    struct.pack_into("<H", b, 17, ROOT_ENTRIES)
    struct.pack_into("<H", b, 19, 0)
    b[21] = 0xF0
    struct.pack_into("<H", b, 22, FATSZ)
    struct.pack_into("<H", b, 24, 32)
    struct.pack_into("<H", b, 26, 16)
    struct.pack_into("<I", b, 28, 0)
    struct.pack_into("<I", b, 32, PART_SECTORS)
    struct.pack_into("<I", b, 36, 0)
    b[36] = 0
    b[37] = 0
    b[38] = 0x29
    b[39:43] = struct.pack("<I", struct.unpack_from("<I", seed_bytes(DEFAULT_SEED), 40)[0])
    b[43:54] = b"EFI        "[:11]
    b[54:62] = b"FAT16   "[:8]
    b[62:62 + len(BOOT_TAIL)] = BOOT_TAIL[:510 - 62]
    b[510:512] = b"\x55\xaa"
    part[0:512] = b

    # --- FAT copies ---
    fat_bytes = bytearray(FATSZ * BPS)
    for i, v in enumerate(fat_entries):
        struct.pack_into("<H", fat_bytes, i * 2, v & 0xFFFF)
    for copy in range(NFATS):
        off = (RESERVED + copy * FATSZ) * BPS
        part[off:off + len(fat_bytes)] = fat_bytes

    # --- Directories ---
    root_off = (RESERVED + NFATS * FATSZ) * BPS
    root = bytearray(ROOT_SECS * BPS)
    entries = []
    entries.append(make_short_entry("EFI", "", 0x08, 0, 0))  # volume label
    entries.append(make_short_entry("EFI", "", 0x10, efi_cluster, 0))
    root[0:32 * len(entries)] = b"".join(entries)
    part[root_off:root_off + len(root)] = root

    def cluster_off(c):
        return (DATA_START_SEC + (c - 2) * SPC) * BPS

    # EFI directory
    efi_dir = bytearray(CLUSTER_SIZE)
    ents = [
        make_short_entry(".", "", 0x10, efi_cluster, 0),
        make_short_entry("..", "", 0x10, 0, 0),
        make_short_entry("BOOT", "", 0x10, boot_cluster, 0),
    ]
    efi_dir[0:32 * len(ents)] = b"".join(ents)
    part[cluster_off(efi_cluster):cluster_off(efi_cluster) + CLUSTER_SIZE] = efi_dir

    # BOOT directory with short + LFN entries
    boot_entries = [
        make_short_entry(".", "", 0x10, boot_cluster, 0),
        make_short_entry("..", "", 0x10, efi_cluster, 0),
    ]
    for name, data, start, n in file_info:
        base = name.upper()
        if "." in base:
            stem, ext = base.rsplit(".", 1)
        else:
            stem, ext = base, ""
        fit83 = len(stem) <= 8 and len(ext) <= 3 and base == base.upper()
        if fit83:
            boot_entries.append(make_short_entry(stem, ext, 0x20, start, len(data)))
        else:
            # Deterministic 8.3 alias: first 6 chars ~1, first 3 of extension.
            short_stem = (stem[:6] + "~1")[:8]
            short_ext = ext[:3]
            short11 = (short_stem.ljust(8) + short_ext.ljust(3)).encode("ascii")
            boot_entries.extend(make_lfn_entries(name, short11))
            boot_entries.append(make_short_entry(short_stem, short_ext, 0x20, start, len(data)))
    boot = bytearray(CLUSTER_SIZE)
    blob = b"".join(boot_entries)
    if len(blob) > CLUSTER_SIZE:
        raise ValueError("BOOT directory does not fit one cluster")
    boot[0:len(blob)] = blob
    part[cluster_off(boot_cluster):cluster_off(boot_cluster) + CLUSTER_SIZE] = boot

    # File payloads
    for name, data, start, n in file_info:
        off = cluster_off(start)
        part[off:off + len(data)] = data

    meta = {"efi_cluster": efi_cluster, "boot_cluster": boot_cluster, "files": [
        {"name": name, "cluster": start, "clusters": n, "size": len(data)} for name, data, start, n in file_info
    ]}
    return bytes(part), meta


def build_image(efi_path, kernel_path, hfs_path, seed=DEFAULT_SEED):
    payloads = [
        ("BOOTAA64.EFI", pathlib.Path(efi_path).read_bytes()),
        ("KERNEL.MACHO", pathlib.Path(kernel_path).read_bytes()),
        ("ROOT.HFS", pathlib.Path(hfs_path).read_bytes()),
    ]
    part, meta = build_fat16(payloads)
    sd = seed_bytes(seed)
    disk_guid = sd[0:16]
    part_guid = sd[16:32]

    image = bytearray(IMAGE_BYTES)
    # Protective MBR (matches existing layout).
    mbr = bytearray(512)
    mbr[446:462] = bytes.fromhex("00feffffeefeffff01000000") + struct.pack("<I", TOTAL_SECTORS - 1)
    mbr[510:512] = b"\x55\xaa"
    image[0:512] = mbr

    def make_gpt_header(my_lba, alt_lba, entries_lba):
        entries = bytearray(128 * 128)
        e = bytearray(128)
        e[0:16] = ESP_TYPE_GUID
        e[16:32] = part_guid
        struct.pack_into("<QQ", e, 32, PART_START_LBA, PART_LAST_LBA)
        struct.pack_into("<Q", e, 48, 0)  # attributes
        # name is empty (UTF-16LE zeroes)
        entries[0:128] = e
        ecrc = zlib.crc32(bytes(entries)) & 0xFFFFFFFF
        image[entries_lba * 512:entries_lba * 512 + len(entries)] = entries
        hdr = bytearray(92)
        hdr[0:8] = b"EFI PART"
        struct.pack_into("<I", hdr, 8, 0x00010000)
        struct.pack_into("<I", hdr, 12, 92)
        struct.pack_into("<I", hdr, 16, 0)  # crc placeholder
        struct.pack_into("<I", hdr, 20, 0)
        struct.pack_into("<Q", hdr, 24, my_lba)
        struct.pack_into("<Q", hdr, 32, alt_lba)
        struct.pack_into("<Q", hdr, 40, 34)
        struct.pack_into("<Q", hdr, 48, 124966)
        hdr[56:72] = disk_guid
        struct.pack_into("<Q", hdr, 72, entries_lba)
        struct.pack_into("<I", hdr, 80, 128)
        struct.pack_into("<I", hdr, 84, 128)
        struct.pack_into("<I", hdr, 88, ecrc)
        struct.pack_into("<I", hdr, 16, zlib.crc32(bytes(hdr)) & 0xFFFFFFFF)
        image[my_lba * 512:my_lba * 512 + 92] = hdr
        return len(entries)

    backup_lba = TOTAL_SECTORS - 1  # 124999
    backup_entries_lba = backup_lba - 32  # 124967
    make_gpt_header(1, backup_lba, 2)
    make_gpt_header(backup_lba, 1, backup_entries_lba)

    # ESP partition content
    part_off = PART_START_LBA * 512
    image[part_off:part_off + len(part)] = part
    meta.update({
        "image_bytes": len(image),
        "partition_start_lba": PART_START_LBA,
        "partition_last_lba": PART_LAST_LBA,
        "disk_guid": disk_guid.hex(),
        "part_guid": part_guid.hex(),
        "fat_serial": f"{struct.unpack_from('<I', image, part_off + 39)[0]:08x}",
    })
    return bytes(image), meta


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--efi", required=True)
    ap.add_argument("--kernel", required=True)
    ap.add_argument("--hfs", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--seed", default=DEFAULT_SEED)
    args = ap.parse_args()
    data, meta = build_image(args.efi, args.kernel, args.hfs, seed=args.seed)
    pathlib.Path(args.output).write_bytes(data)
    import json
    print(json.dumps(meta, sort_keys=True))


if __name__ == "__main__":
    main()
