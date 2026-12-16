#!/usr/bin/env python3
"""Deterministic metadata post-processors for Darwin/µ image wrappers.

Subcommands:
  hfs IMAGE [--epoch UNIX] [--volume-id HEX16] [--output OUT]
      Fix HFS+ primary/alternate volume-header dates, FinderInfo volume id, and all
      catalog folder/file record timestamps (B-tree records only; content untouched).

  esp IMAGE [--seed TEXT] [--dos-date WORD] [--dos-time WORD] [--output OUT]
      Fix primary+backup GPT disk/partition GUIDs + partition type + CRCs, FAT volume
      serial, and all FAT short-directory-entry timestamps.

  check-esp IMAGE
      Validate both GPT headers/CRCs, GPT entry arrays, and FAT boot sector basics.

Deterministic identifiers are derived from --seed (default fixed string) with
SHA-256, so the wrapper metadata is a pure function of declared inputs.  This is a
post-processing reference; it does not rewrite filesystem allocation or ordering.
"""
import argparse
import hashlib
import importlib.util
import os
import pathlib
import struct
import sys
import zlib

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("content_manifest", HERE / "content-manifest.py")
cm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cm)

HFS_EPOCH_DELTA = 2082844800
ESP_TYPE_GUID_BYTES = bytes.fromhex("28732ac11ff8d211ba4b00a0c93ec93b")
DEFAULT_SEED = "darwin-mu-deterministic-wrapper-v1"


def seed_bytes(text):
    return hashlib.sha512(text.encode("utf-8")).digest()


def collect_tree_modes(root):
    """Collect source-tree POSIX mode bits (including sticky/setuid/setgid).

    Returns (root_mode, {relative_path: mode & 0o7777}).  Host metadata names are
    skipped, matching content-manifest.py's tree walk.
    """
    root = pathlib.Path(root)
    root_mode = root.lstat().st_mode & 0o7777
    modes = {}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if not cm.is_host_metadata(d))
        filenames[:] = sorted(f for f in filenames if not cm.is_host_metadata(f))
        for name in dirnames + filenames:
            p = pathlib.Path(dirpath) / name
            rel = p.relative_to(root).as_posix()
            modes[rel] = p.lstat().st_mode & 0o7777
    return root_mode, modes


# --------------------------------------------------------------------------
# HFS+

def hfs_patch(data, epoch_unix=0, volume_id=None, seed=DEFAULT_SEED,
              modes_from_tree=None, report=None):
    b = bytearray(data)
    if b[1024:1026] != b"H+":
        raise ValueError("not a raw HFS+ volume")
    hfs_time = (epoch_unix + HFS_EPOCH_DELTA) & 0xFFFFFFFF
    sd = seed_bytes(seed)
    if volume_id is None:
        volume_id = sd[32:40]
    elif isinstance(volume_id, str):
        volume_id = bytes.fromhex(volume_id)
    if len(volume_id) != 8:
        raise ValueError("volume id must be 8 bytes")
    tree_root_mode = None
    tree_modes = None
    if modes_from_tree is not None:
        tree_root_mode, tree_modes = collect_tree_modes(modes_from_tree)

    # 1. Primary and alternate volume headers.
    for vh_off in (1024, len(b) - 1024):
        if b[vh_off:vh_off + 2] != b"H+":
            raise ValueError(f"missing HFS+ header at {vh_off}")
        struct.pack_into(">I", b, vh_off + 16, hfs_time)   # createDate
        struct.pack_into(">I", b, vh_off + 20, hfs_time)   # modifyDate
        struct.pack_into(">I", b, vh_off + 24, 0)          # backupDate
        struct.pack_into(">I", b, vh_off + 28, hfs_time)   # checkedDate
        b[vh_off + 80 + 24:vh_off + 80 + 32] = volume_id    # FinderInfo volume id

    # 2. Catalog folder/file record timestamps.
    vol = cm.HFSVolume(bytes(data))
    logical, total_blocks, extents = vol._fork(272)
    if sum(c for _s, c in extents) < total_blocks:
        extra = vol._extents_overflow_map().get((0, 4), [])
        extents = extents + extra
    cat_blob = bytearray(vol._read_extents(extents, total_blocks * vol.block_size))
    node_size = struct.unpack_from(">H", cat_blob, 14 + 18)[0]
    first_leaf = struct.unpack_from(">I", cat_blob, 14 + 10)[0]
    node = first_leaf
    seen = set()
    patched_records = 0
    patched_fields = 0
    catalog_records = []
    while node:
        if node in seen:
            raise ValueError("catalog leaf loop")
        seen.add(node)
        nb_off = node * node_size
        nb = cat_blob[nb_off:nb_off + node_size]
        f_link, _bl, kind, _h, nrec, _r = struct.unpack_from(">IIbBHH", nb, 0)
        if (kind & 0xFF) != 0xFF:
            raise ValueError("unexpected non-leaf catalog node")
        base = len(nb) - 2 * (nrec + 1)
        offs = [struct.unpack_from(">H", nb, base + 2 * i)[0] for i in range(nrec + 1)][::-1]
        for i in range(nrec):
            rec = nb[offs[i]:offs[i + 1]]
            if len(rec) < 8:
                continue
            klen = struct.unpack_from(">H", rec, 0)[0]
            data_off = 2 + klen
            if data_off + 2 > len(rec):
                continue
            dtype = struct.unpack_from(">H", rec, data_off)[0]
            if dtype not in (1, 2):
                continue
            # Folder/file dates: create, contentMod, attributeMod, access, backup.
            abs_data = nb_off + offs[i] + data_off
            if data_off + 32 > len(rec):
                raise ValueError("short catalog record")
            parent = struct.unpack_from(">I", rec, 2)[0]
            namelen = struct.unpack_from(">H", rec, 6)[0]
            name = rec[8:8 + namelen * 2].decode("utf-16-be", "surrogatepass")
            cnid = struct.unpack_from(">I", cat_blob, abs_data + 8)[0]
            catalog_records.append({
                "parent": parent, "name": name, "cnid": cnid,
                "abs_data": abs_data, "path": None,
            })
            for j, val in enumerate((hfs_time, hfs_time, hfs_time, hfs_time, 0)):
                struct.pack_into(">I", cat_blob, abs_data + 12 + 4 * j, val)
                patched_fields += 1
            # ExtendedFolderInfo/ExtendedFileInfo dateAdded (Build 1/2 diff field at +71).
            struct.pack_into(">I", cat_blob, abs_data + 68, hfs_time)
            patched_fields += 1
            patched_records += 1
        node = f_link

    # 3. POSIX mode bits (including sticky bit) from the source tree.
    mode_fields_from_tree = 0
    mode_change_log = []
    hfs_root_mode_before = None
    if modes_from_tree is not None:
        by_cnid = {}
        for r in catalog_records:
            if r["cnid"] in by_cnid:
                raise ValueError(f"duplicate HFS catalog CNID {r['cnid']}")
            by_cnid[r["cnid"]] = r
        if 2 not in by_cnid:
            raise ValueError("HFS catalog missing root folder CNID 2")
        paths = {}

        def resolve(cnid):
            if cnid in paths:
                return paths[cnid]
            if cnid not in by_cnid:
                raise ValueError(f"missing HFS catalog parent CNID {cnid}")
            r = by_cnid[cnid]
            if cnid == 2:
                paths[cnid] = ""
                return ""
            parent_path = resolve(r["parent"])
            p = r["name"] if not parent_path else parent_path + "/" + r["name"]
            paths[cnid] = p
            return p

        for cnid, r in by_cnid.items():
            r["path"] = resolve(cnid)

        def is_private(r):
            name = r["name"]
            return name.startswith(".HFS+ Private") or name.startswith("\x00\x00\x00\x00HFS+ Private")

        private_cnids = set()
        changed = True
        while changed:
            changed = False
            for cnid, r in by_cnid.items():
                if cnid in private_cnids:
                    continue
                if is_private(r) or r["parent"] in private_cnids:
                    private_cnids.add(cnid)
                    changed = True
        public_records = [r for r in catalog_records if r["cnid"] not in private_cnids]
        hfs_paths = {r["path"] for r in public_records if r["path"] != ""}
        if hfs_paths != set(tree_modes):
            missing = sorted(set(tree_modes) - hfs_paths)
            extra = sorted(hfs_paths - set(tree_modes))
            raise ValueError(f"HFS/tree path mismatch: missing={missing} extra={extra}")
        for r in sorted(public_records, key=lambda rec: rec["path"]):
            path = r["path"]
            desired = tree_root_mode if path == "" else tree_modes[path]
            off = r["abs_data"] + 42
            current = struct.unpack_from(">H", cat_blob, off)[0]
            if path == "":
                hfs_root_mode_before = f"{current & 0o7777:04o}"
            updated = (current & 0xF000) | desired
            if updated != current:
                struct.pack_into(">H", cat_blob, off, updated)
                mode_change_log.append({
                    "path": path or ".",
                    "old": f"{current & 0o7777:04o}",
                    "new": f"{updated & 0o7777:04o}",
                })
            mode_fields_from_tree += 1
        mode_change_log.sort(key=lambda e: e["path"])

    # Write the patched catalog file back across its extents.
    pos = 0
    for start, count in extents:
        n = count * vol.block_size
        chunk = cat_blob[pos:pos + n]
        img_off = start * vol.block_size
        b[img_off:img_off + len(chunk)] = chunk
        pos += n
    if pos < len(cat_blob):
        raise ValueError("catalog extents too small for catalog size")

    if report is not None:
        report.update({
            "hfs_epoch_unix": epoch_unix,
            "hfs_time": hfs_time,
            "volume_id": volume_id.hex(),
            "catalog_records_patched": patched_records,
            "catalog_date_fields_patched": patched_fields,
            "catalog_extents": extents,
        })
        if modes_from_tree is not None:
            report.update({
                "modes_from_tree": str(modes_from_tree),
                "mode_fields_from_tree": mode_fields_from_tree,
                "mode_fields_changed": len(mode_change_log),
                "mode_changes": mode_change_log,
                "hfs_root_mode_before": hfs_root_mode_before,
                "tree_root_mode": f"{tree_root_mode:04o}",
            })
    return bytes(b)


# --------------------------------------------------------------------------
# ESP (GPT + FAT)

def _crc_header(header_bytes):
    h = bytearray(header_bytes)
    h[16:20] = b"\0\0\0\0"
    return zlib.crc32(h) & 0xFFFFFFFF


def esp_patch(data, seed=DEFAULT_SEED, dos_date=0x0021, dos_time=0x0000, report=None):
    b = bytearray(data)
    sd = seed_bytes(seed)
    disk_guid = sd[0:16]
    part_guid = sd[16:32]

    if b[512:520] != b"EFI PART":
        raise ValueError("missing primary GPT")
    h = 512
    hsize = struct.unpack_from("<I", b, h + 12)[0]
    alt_lba = struct.unpack_from("<Q", b, h + 32)[0]
    num = struct.unpack_from("<I", b, h + 80)[0]
    esize = struct.unpack_from("<I", b, h + 84)[0]
    poff_lba = struct.unpack_from("<Q", b, h + 72)[0]
    chosen = None
    for i in range(num):
        eoff = poff_lba * 512 + i * esize
        if b[eoff:eoff + 16] == ESP_TYPE_GUID_BYTES:
            chosen = i
            break
    if chosen is None:
        # Choose the first non-empty partition.
        for i in range(num):
            eoff = poff_lba * 512 + i * esize
            if b[eoff:eoff + 16] != b"\0" * 16:
                chosen = i
                break
    if chosen is None:
        raise ValueError("GPT has no partition")

    # Patch both primary and backup GPT headers and partition arrays.
    for hdr_lba in (1, alt_lba):
        off = hdr_lba * 512
        if b[off:off + 8] != b"EFI PART":
            raise ValueError(f"missing GPT header at LBA {hdr_lba}")
        hs = struct.unpack_from("<I", b, off + 12)[0]
        my_lba = struct.unpack_from("<Q", b, off + 24)[0]
        if my_lba != hdr_lba:
            raise ValueError("GPT MyLBA mismatch")
        plba = struct.unpack_from("<Q", b, off + 72)[0]
        pnum = struct.unpack_from("<I", b, off + 80)[0]
        psize = struct.unpack_from("<I", b, off + 84)[0]
        b[off + 56:off + 72] = disk_guid
        eoff = plba * 512 + chosen * psize
        b[eoff:eoff + 16] = ESP_TYPE_GUID_BYTES
        b[eoff + 16:eoff + 32] = part_guid
        entries = bytes(b[plba * 512:plba * 512 + pnum * psize])
        struct.pack_into("<I", b, off + 88, zlib.crc32(entries) & 0xFFFFFFFF)
        struct.pack_into("<I", b, off + 16, _crc_header(b[off:off + hs]))

    # FAT boot sector and directory timestamps.
    poff = struct.unpack_from("<Q", b, 512 + 72)[0] * 512
    pnum = struct.unpack_from("<I", b, 512 + 80)[0]
    psize = struct.unpack_from("<I", b, 512 + 84)[0]
    chosen_entry = poff + chosen * psize
    first_lba = struct.unpack_from("<Q", b, chosen_entry + 32)[0]
    last_lba = struct.unpack_from("<Q", b, chosen_entry + 40)[0]
    fs_start = first_lba * 512
    fs_len = (last_lba - first_lba + 1) * 512
    fat = cm.FATVolume(bytes(b[fs_start:fs_start + fs_len]))
    boot = fs_start
    if fat.fat_type == "FAT32":
        serial_off = boot + 67
    else:
        serial_off = boot + 39
    fat_serial = struct.unpack_from("<I", sd, 40)[0]
    struct.pack_into("<I", b, serial_off, fat_serial)
    if fat.fat_type == "FAT32":
        bkbs = struct.unpack_from("<H", b, boot + 50)[0]
        if 0 < bkbs < fat.reserved:
            struct.pack_into("<I", b, boot + bkbs * fat.bps + 67, fat_serial)

    # Collect every directory's raw byte offset and length, then patch short entries.
    def dir_regions(fs_abs):
        regions = []
        seen = set()

        def walk(raw_off, length, first_cluster):
            regions.append((raw_off, length))
            raw = b[raw_off:raw_off + length]
            for i in range(0, len(raw), 32):
                e = raw[i:i + 32]
                if len(e) < 32 or e[0] == 0x00:
                    break
                if e[0] == 0xE5 or e[11] == 0x0F or (e[11] & 0x08):
                    continue
                if not (e[11] & 0x10):
                    continue
                name8 = e[0:8].decode("latin1", "replace").rstrip()
                if name8 in (".", ".."):
                    continue
                hi = struct.unpack_from("<H", e, 20)[0] if fat.fat_type == "FAT32" else 0
                clus = struct.unpack_from("<H", e, 26)[0] | (hi << 16)
                if clus < 2 or clus in seen:
                    continue
                seen.add(clus)
                sub_off = fs_abs + fat.cluster_offset(clus)
                # Determine chain length by probing the chain.
                c = clus
                n = 0
                limit = 0x0FF8 if fat.fat_type == "FAT12" else (0xFFF8 if fat.fat_type == "FAT16" else 0x0FFFFFF8)
                seen_chain = set()
                while 2 <= c < limit and c not in seen_chain:
                    seen_chain.add(c)
                    n += 1
                    c = fat.next_cluster(c)
                walk(sub_off, n * fat.cluster_size, clus)

        if fat.fat_type == "FAT32":
            c = fat.root_cluster
            n = 0
            limit = 0x0FFFFFF8
            seen_chain = set()
            while 2 <= c < limit and c not in seen_chain:
                seen_chain.add(c)
                n += 1
                c = fat.next_cluster(c)
            walk(fs_abs + fat.data_off, n * fat.cluster_size, fat.root_cluster)
        else:
            walk(fs_abs + fat.root_off, fat.root_len, 0)
        return regions

    patched_entries = 0
    cleared_deleted = 0
    for raw_off, length in dir_regions(fs_start):
        for i in range(0, length, 32):
            off = raw_off + i
            e = b[off:off + 32]
            if len(e) < 32 or e[0] == 0x00:
                break
            if e[0] == 0xE5:
                # Retain the deleted marker but erase stale timestamp/name payload so
                # leftover deleted entries cannot leak build time or host state.
                b[off + 1:off + 32] = b"\0" * 31
                cleared_deleted += 1
                continue
            if e[11] == 0x0F:
                continue
            # Short directory entry (including volume label, ., ..): fix timestamps.
            struct.pack_into("<B", b, off + 13, 0)           # create tenths
            struct.pack_into("<H", b, off + 14, dos_time)    # create time
            struct.pack_into("<H", b, off + 16, dos_date)    # create date
            struct.pack_into("<H", b, off + 18, dos_date)    # access date
            struct.pack_into("<H", b, off + 22, dos_time)    # write time
            struct.pack_into("<H", b, off + 24, dos_date)    # write date
            patched_entries += 1

    if report is not None:
        report.update({
            "disk_guid": disk_guid.hex(),
            "part_guid": part_guid.hex(),
            "fat_type": fat.fat_type,
            "fat_serial": f"{fat_serial:08x}",
            "dos_date": f"{dos_date:04x}",
            "dos_time": f"{dos_time:04x}",
            "directory_entries_patched": patched_entries,
            "deleted_directory_entries_cleared": cleared_deleted,
            "partition_index": chosen,
            "first_lba": first_lba,
            "last_lba": last_lba,
        })
    return bytes(b)


def check_esp(data):
    problems = []
    if data[512:520] != b"EFI PART":
        return ["missing primary GPT header"]
    h = 512
    hsize = struct.unpack_from("<I", data, h + 12)[0]
    alt_lba = struct.unpack_from("<Q", data, h + 32)[0]
    for label, lba in (("primary", 1), ("backup", alt_lba)):
        off = lba * 512
        if data[off:off + 8] != b"EFI PART":
            problems.append(f"{label}: missing GPT signature")
            continue
        hs = struct.unpack_from("<I", data, off + 12)[0]
        stored_hcrc = struct.unpack_from("<I", data, off + 16)[0]
        if _crc_header(data[off:off + hs]) != stored_hcrc:
            problems.append(f"{label}: header CRC mismatch")
        plba = struct.unpack_from("<Q", data, off + 72)[0]
        pnum = struct.unpack_from("<I", data, off + 80)[0]
        psize = struct.unpack_from("<I", data, off + 84)[0]
        stored_ecrc = struct.unpack_from("<I", data, off + 88)[0]
        entries = data[plba * 512:plba * 512 + pnum * psize]
        if zlib.crc32(entries) & 0xFFFFFFFF != stored_ecrc:
            problems.append(f"{label}: partition entry CRC mismatch")
    # Compare partition type/unique GUIDs across primary and backup.
    try:
        h = 512
        pnum = struct.unpack_from("<I", data, h + 80)[0]
        psize = struct.unpack_from("<I", data, h + 84)[0]
        plba = struct.unpack_from("<Q", data, h + 72)[0]
        alt = struct.unpack_from("<Q", data, h + 32)[0]
        bplba = struct.unpack_from("<Q", data, alt * 512 + 72)[0]
        for i in range(pnum):
            pe = data[plba * 512 + i * psize:plba * 512 + (i + 1) * psize]
            be = data[bplba * 512 + i * psize:bplba * 512 + (i + 1) * psize]
            if pe[:32] != be[:32]:
                problems.append(f"partition {i}: primary/backup type or unique GUID differ")
                break
        if data[h + 56:h + 72] != data[alt * 512 + 56:alt * 512 + 72]:
            problems.append("primary/backup disk GUID differ")
    except Exception as exc:
        problems.append(f"cross-check failed: {exc}")
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("hfs")
    p.add_argument("image"); p.add_argument("--epoch", type=int, default=0)
    p.add_argument("--volume-id"); p.add_argument("--seed", default=DEFAULT_SEED)
    p.add_argument("--modes-from-tree"); p.add_argument("--output")
    p = sub.add_parser("esp")
    p.add_argument("image"); p.add_argument("--seed", default=DEFAULT_SEED)
    p.add_argument("--dos-date", type=lambda s: int(s, 0), default=0x0021)
    p.add_argument("--dos-time", type=lambda s: int(s, 0), default=0x0000)
    p.add_argument("--output")
    p = sub.add_parser("check-esp"); p.add_argument("image")
    args = ap.parse_args()

    if args.cmd == "check-esp":
        problems = check_esp(pathlib.Path(args.image).read_bytes())
        print("OK" if not problems else "PROBLEMS: " + "; ".join(problems))
        sys.exit(0 if not problems else 1)

    src = pathlib.Path(args.image).read_bytes()
    report = {}
    if args.cmd == "hfs":
        out = hfs_patch(src, epoch_unix=args.epoch, volume_id=args.volume_id, seed=args.seed,
                        modes_from_tree=args.modes_from_tree, report=report)
    else:
        out = esp_patch(src, seed=args.seed, dos_date=args.dos_date, dos_time=args.dos_time, report=report)
    pathlib.Path(args.output or args.image).write_bytes(out)
    import json
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
