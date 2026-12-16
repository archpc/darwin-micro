#!/usr/bin/env python3
"""Canonical content manifests for Darwin/µ research artifacts (schema v1).

Kind subcommands:
  tree DIR                 directory tree manifest
  file PATH                single-file manifest (--normalize none|pe-coff|macho)
  hfs IMAGE                HFS+ volume content manifest (pure Python catalog parser)
  efi DIR|IMAGE            EFI payload manifest (directory tree or ESP image)
  esp IMAGE                ESP image manifest (GPT partition + FAT contents)

Canonical document:
  {"schema":"darwin-mu.content-manifest.v1","kind":...,"entries":[...],"meta":{...}}
  * JSON UTF-8, object keys sorted, separators (',', ':'), no ASCII escaping, trailing '\n'.
  * entries sorted by 'path' (Unicode code point order == UTF-8 byte order).
  * digest = SHA-256 of the canonical document bytes.

Entry fields (always present unless noted):
  path     POSIX relative path, '/' separator, root omitted; single file uses "."
  type     "file" | "dir" | "link" | "hfs"
  mode     four-digit octal permissions for tree/hfs entries; "-" where filesystem has no POSIX mode
  size     logical payload size in bytes (0 for dirs/links)
  sha256   content SHA-256 hex for files; null for dirs/links; HFS content-manifest digest
           for type "hfs"; SHA-256 of normalized bytes when "normalize" is present
  target   symlink target (link entries only)
  normalize  optional canonicalization policy tag when bytes were normalized before hashing

Volatile metadata never enters the manifest: mtimes/ctimes, HFS volume header dates,
HFS FinderInfo/volume id, catalog timestamps, HFS+ private metadata directories,
FAT serial, FAT directory timestamps, GPT disk/partition GUIDs and CRCs, AppleDouble
" ._*" host metadata files, and absolute source paths.  Mach-O LC_UUID and embedded
code-signature blobs are zeroed under "macho"; PE/COFF TimeDateStamp and CheckSum are
zeroed under "pe-coff".  HFS images embedded in an EFI/ESP tree are represented by
their HFS content-manifest digest, not by their raw wrapper bytes.
"""
import argparse
import hashlib
import json
import os
import pathlib
import stat
import struct
import sys

SCHEMA = "darwin-mu.content-manifest.v1"
PE_POLICY = "pe-coff-timestamp0-checksum0"
MACHO_POLICY = "macho-ignore-uuid-codesignature"
HFS_POLICY = "hfs-content-manifest-v1"
HFS_EPOCH_DELTA = 2082844800  # seconds between 1904-01-01 and 1970-01-01
SKIP_BASENAMES = {".DS_Store", ".fseventsd", ".Spotlight-V100", ".Trashes", ".TemporaryItems"}
SKIP_PREFIXES = ("._",)


def is_host_metadata(name):
    return name in SKIP_BASENAMES or name.startswith(SKIP_PREFIXES)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def canonical_document(kind, entries, meta):
    entries = sorted(entries, key=lambda e: e["path"])
    doc = {"schema": SCHEMA, "kind": kind, "entries": entries, "meta": meta}
    blob = (json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
    return doc, blob, sha256_bytes(blob)


# --------------------------------------------------------------------------
# Binary normalizers

def normalize_pe(data):
    """Zero COFF TimeDateStamp and PE optional-header CheckSum; validate structure."""
    b = bytearray(data)
    if len(b) < 0x40 or b[0:2] != b"MZ":
        return data, False
    e = struct.unpack_from("<I", b, 0x3C)[0]
    if e + 24 > len(b) or b[e:e + 4] != b"PE\0\0":
        return data, False
    struct.pack_into("<I", b, e + 8, 0)
    opt = e + 24
    if opt + 68 <= len(b):
        magic = struct.unpack_from("<H", b, opt)[0]
        if magic in (0x10B, 0x20B):
            struct.pack_into("<I", b, opt + 64, 0)  # CheckSum
    return bytes(b), True


def normalize_macho(data):
    """Zero LC_UUID payload and drop/zero LC_CODE_SIGNATURE command + blob."""
    if len(data) < 32:
        return data, False
    magic = struct.unpack_from("<I", data, 0)[0]
    if magic == 0xFEEDFACF:
        header, ncmds_off, sizeof_off, cmd_off = 32, 16, 20, 32
    elif magic == 0xFEEDFACE:
        header, ncmds_off, sizeof_off, cmd_off = 28, 16, 20, 28
    else:
        return data, False
    b = bytearray(data)
    ncmds, sizeofcmds = struct.unpack_from("<II", b, ncmds_off)
    end_cmds = cmd_off + sizeofcmds
    if end_cmds > len(b):
        return data, False
    sig_off = None
    sig_size = None
    linkedit_filesize_off = None
    linkedit_fileoff = None
    off = cmd_off
    for _ in range(ncmds):
        if off + 8 > end_cmds:
            return data, False
        cmd, cmdsize = struct.unpack_from("<II", b, off)
        if cmdsize < 8 or off + cmdsize > end_cmds:
            return data, False
        if cmd == 0x1B and cmdsize >= 24:  # LC_UUID
            b[off + 8:off + 24] = b"\0" * 16
        elif cmd == 0x19 and cmdsize >= 72:  # LC_SEGMENT_64
            if bytes(b[off + 8:off + 24]).rstrip(b"\0") == b"__LINKEDIT":
                linkedit_fileoff = struct.unpack_from("<Q", b, off + 40)[0]
                linkedit_filesize_off = off + 48
        elif cmd == 0x1D and cmdsize >= 16:  # LC_CODE_SIGNATURE
            dataoff, datasize = struct.unpack_from("<II", b, off + 8)
            b[off + 8:off + 16] = b"\0" * 8
            b[off:off + 8] = b"\0" * 8
            sig_off, sig_size = dataoff, datasize
        off += cmdsize
    if sig_off is not None and sig_size and sig_off + sig_size <= len(b):
        # Ignore the signature blob and its effect on __LINKEDIT's filesize.
        if linkedit_filesize_off is not None and linkedit_fileoff is not None and sig_off >= linkedit_fileoff:
            struct.pack_into("<Q", b, linkedit_filesize_off, sig_off - linkedit_fileoff)
        # Exclude the signature blob entirely (truncate at blob start if it ends the file).
        if sig_off + sig_size == len(b):
            b = b[:sig_off]
        else:
            b[sig_off:sig_off + sig_size] = b"\0" * sig_size
    return bytes(b), True


def normalize_file_bytes(name, data, requested):
    """Return (type, size, sha256, normalize_tag_or_None, extra)."""
    extra = {}
    if requested == "pe-coff":
        norm, ok = normalize_pe(data)
        if not ok:
            raise ValueError(f"{name}: not a PE/COFF image")
        return "file", len(norm), sha256_bytes(norm), PE_POLICY, extra
    if requested == "macho":
        norm, ok = normalize_macho(data)
        if not ok:
            raise ValueError(f"{name}: not a thin Mach-O image")
        return "file", len(norm), sha256_bytes(norm), MACHO_POLICY, extra
    if requested != "auto":
        return "file", len(data), sha256_bytes(data), None, extra
    # auto: inspect magic/content
    if len(data) > 1026 and data[1024:1026] == b"H+":
        d, blob, digest = hfs_manifest_from_bytes(data)
        extra["hfs_entries"] = len(d["entries"])
        return "hfs", len(data), digest, HFS_POLICY, extra
    if data[:2] == b"MZ":
        norm, ok = normalize_pe(data)
        if ok:
            return "file", len(norm), sha256_bytes(norm), PE_POLICY, extra
    magic = struct.unpack_from("<I", data, 0)[0] if len(data) >= 4 else None
    if magic in (0xFEEDFACF, 0xFEEDFACE):
        norm, ok = normalize_macho(data)
        if ok:
            return "file", len(norm), sha256_bytes(norm), MACHO_POLICY, extra
    return "file", len(data), sha256_bytes(data), None, extra


# --------------------------------------------------------------------------
# HFS+ parser

class HFSVolume:
    def __init__(self, data):
        self.data = data
        if len(data) < 2048 or data[1024:1026] != b"H+":
            raise ValueError("not a raw HFS+ volume (no 'H+' at offset 1024)")
        self.vh = 1024
        self.block_size = struct.unpack_from(">I", data, self.vh + 40)[0]
        self.total_blocks = struct.unpack_from(">I", data, self.vh + 44)[0]
        self.volume_name = self._read_volume_name()
        self._extents_cache = {}

    def _fork(self, offset):
        logical = struct.unpack_from(">Q", self.data, self.vh + offset)[0]
        total_blocks = struct.unpack_from(">I", self.data, self.vh + offset + 12)[0]
        extents = []
        for i in range(8):
            start, count = struct.unpack_from(">II", self.data, self.vh + offset + 16 + i * 8)
            if count:
                extents.append((start, count))
        return logical, total_blocks, extents

    def _extents_overflow_map(self):
        """Parse the extents overflow B-tree and return {(forkType,fileID): [(start,count),...]}."""
        if hasattr(self, "_overflow"):
            return self._overflow
        logical, total_blocks, extents = self._fork(192)
        mapping = {}
        try:
            blob = self._read_extents(extents, total_blocks * self.block_size)
            node_size = struct.unpack_from(">H", blob, 14 + 18)[0]
            if node_size < 512 or node_size > len(blob):
                node_size = 4096
            first_leaf = struct.unpack_from(">I", blob, 14 + 10)[0]
            node = first_leaf
            visited = set()
            while node and node not in visited:
                visited.add(node)
                nb = blob[node * node_size:(node + 1) * node_size]
                if len(nb) < 14:
                    break
                f_link, _b_link, kind, _h, nrec, _r = struct.unpack_from(">IIbBHH", nb, 0)
                if (kind & 0xFF) != 0xFF:
                    break
                base = len(nb) - 2 * (nrec + 1)
                offs = [struct.unpack_from(">H", nb, base + 2 * i)[0] for i in range(nrec + 1)][::-1]
                for i in range(nrec):
                    rec = nb[offs[i]:offs[i + 1]]
                    if len(rec) < 12:
                        continue
                    klen = struct.unpack_from(">H", rec, 0)[0]
                    fork_type = rec[2]
                    file_id = struct.unpack_from(">I", rec, 4)[0]
                    for j in range(8):
                        s, c = struct.unpack_from(">II", rec, 2 + klen + j * 8)
                        if c:
                            mapping.setdefault((fork_type, file_id), []).append((s, c))
                node = f_link
        except Exception:
            mapping = {}
        self._overflow = mapping
        return mapping

    def _read_extents(self, extents, size):
        out = bytearray()
        for start, count in extents:
            off = start * self.block_size
            out += self.data[off:off + count * self.block_size]
        return bytes(out[:size])

    def read_fork(self, offset, file_id=None, fork_type=0):
        logical, total_blocks, extents = self._fork(offset)
        if sum(c for _s, c in extents) < total_blocks:
            overflow = self._extents_overflow_map()
            combined = list(extents)
            # The overflow tree is keyed by the starting logical block; append in order.
            extra = overflow.get((fork_type, file_id), [])
            combined.extend(extra)
            extents = combined
        return self._read_extents(extents, logical)

    def _read_volume_name(self):
        # Catalog root folder record holds the volume name; parsed later, but the
        # classic HFS+ volume name is also in the catalog root thread.  Read catalog
        # lazily by parsing only the root folder record.
        try:
            records = self._catalog_records()
            for rec in records:
                if rec["dtype"] == 1 and rec["parent"] == 1:
                    return rec["name"]
        except Exception:
            pass
        return ""

    def _catalog_records(self):
        if hasattr(self, "_records"):
            return self._records
        blob = self.read_fork(272, file_id=4, fork_type=0)
        node_size = struct.unpack_from(">H", blob, 14 + 18)[0]
        if node_size < 512 or node_size > len(blob):
            raise ValueError("invalid HFS+ catalog B-tree node size")
        first_leaf = struct.unpack_from(">I", blob, 14 + 10)[0]
        records = []
        node = first_leaf
        visited = set()
        while node:
            if node in visited:
                raise ValueError("loop in HFS+ catalog leaf chain")
            visited.add(node)
            nb = blob[node * node_size:(node + 1) * node_size]
            if len(nb) < 14:
                break
            f_link, _b_link, kind, _h, nrec, _r = struct.unpack_from(">IIbBHH", nb, 0)
            if (kind & 0xFF) != 0xFF:
                raise ValueError("unexpected non-leaf HFS+ catalog node")
            base = len(nb) - 2 * (nrec + 1)
            offs = [struct.unpack_from(">H", nb, base + 2 * i)[0] for i in range(nrec + 1)][::-1]
            for i in range(nrec):
                rec = nb[offs[i]:offs[i + 1]]
                if len(rec) < 8:
                    continue
                klen = struct.unpack_from(">H", rec, 0)[0]
                parent = struct.unpack_from(">I", rec, 2)[0]
                namelen = struct.unpack_from(">H", rec, 6)[0]
                name = rec[8:8 + namelen * 2].decode("utf-16-be", "surrogatepass")
                data_off = 2 + klen
                if data_off + 2 > len(rec):
                    continue
                dtype = struct.unpack_from(">H", rec, data_off)[0]
                entry = {"dtype": dtype, "parent": parent, "name": name, "data": rec[data_off:]}
                if dtype in (1, 2):
                    entry["cnid"] = struct.unpack_from(">I", rec, data_off + 8)[0]
                    entry["mode"] = struct.unpack_from(">H", rec, data_off + 42)[0]
                if dtype == 2:
                    df = rec[data_off + 88:data_off + 168]
                    logical = struct.unpack_from(">Q", df, 0)[0]
                    total_blocks = struct.unpack_from(">I", df, 12)[0]
                    extents = []
                    for j in range(8):
                        s, c = struct.unpack_from(">II", df, 16 + j * 8)
                        if c:
                            extents.append((s, c))
                    entry["data_fork"] = (logical, total_blocks, extents)
                records.append(entry)
            node = f_link
        self._records = records
        return records

    def manifest_entries(self):
        records = self._catalog_records()
        by_cnid = {}
        root = None
        for rec in records:
            if rec["dtype"] in (1, 2):
                by_cnid[rec["cnid"]] = rec
                if rec["dtype"] == 1 and rec["cnid"] == 2:
                    root = rec
        if root is None:
            raise ValueError("HFS+ catalog has no root folder (CNID 2)")

        def is_private(rec):
            name = rec["name"]
            return name.startswith(".HFS+ Private") or name.startswith("\x00\x00\x00\x00HFS+ Private")

        # Mark private metadata subtrees.
        private_cnids = set()
        changed = True
        while changed:
            changed = False
            for cnid, rec in by_cnid.items():
                if cnid in private_cnids:
                    continue
                if is_private(rec) or rec["parent"] in private_cnids:
                    private_cnids.add(cnid)
                    changed = True

        paths = {}

        def resolve(cnid):
            if cnid in paths:
                return paths[cnid]
            rec = by_cnid[cnid]
            if cnid == 2:
                paths[cnid] = ""
                return ""
            parent_path = resolve(rec["parent"])
            p = rec["name"] if not parent_path else parent_path + "/" + rec["name"]
            paths[cnid] = p
            return p

        entries = []
        for cnid, rec in by_cnid.items():
            if cnid == 2 or cnid in private_cnids:
                continue
            path = resolve(cnid)
            mode = f"{rec['mode'] & 0o7777:04o}"
            ftype = rec["mode"] & 0o170000
            if rec["dtype"] == 1:
                entries.append({"path": path, "type": "dir", "mode": mode, "size": 0, "sha256": None})
            else:
                logical, total_blocks, extents = rec["data_fork"]
                data = self._read_extents(extents, logical)
                if ftype == 0o120000:  # symlink
                    target = data.decode("utf-8", "surrogateescape")
                    entries.append({"path": path, "type": "link", "mode": mode, "size": 0,
                                    "sha256": None, "target": target})
                else:
                    entries.append({"path": path, "type": "file", "mode": mode,
                                    "size": len(data), "sha256": sha256_bytes(data)})
        return entries

    def manifest(self):
        entries = self.manifest_entries()
        meta = {"volume_name": self.volume_name}
        return canonical_document("hfs", entries, meta)


def hfs_manifest_from_bytes(data):
    return HFSVolume(data).manifest()


# --------------------------------------------------------------------------
# ESP (GPT + FAT) parser

def parse_gpt(data):
    if len(data) < 1024 or data[512:520] != b"EFI PART":
        raise ValueError("missing primary GPT header")
    h = 512
    hsize = struct.unpack_from("<I", data, h + 12)[0]
    disk_guid = data[h + 56:h + 72]
    poff = struct.unpack_from("<Q", data, h + 72)[0] * 512
    num = struct.unpack_from("<I", data, h + 80)[0]
    esize = struct.unpack_from("<I", data, h + 84)[0]
    parts = []
    for i in range(num):
        e = data[poff + i * esize:poff + (i + 1) * esize]
        if len(e) < esize or e[:16] == b"\0" * 16:
            continue
        type_guid = e[:16]
        uniq = e[16:32]
        first, last = struct.unpack_from("<QQ", e, 32)
        name = e[56:128].decode("utf-16-le", "ignore").rstrip("\0")
        parts.append({"index": i, "type_guid": fmt_guid(type_guid), "unique_guid": fmt_guid(uniq),
                      "first_lba": first, "last_lba": last, "name": name})
    return {"disk_guid": fmt_guid(disk_guid), "parts": parts}


def fmt_guid(raw):
    # GPT encodes the first three fields little-endian.
    d1, d2, d3 = struct.unpack_from("<IHH", raw, 0)
    rest = raw[8:16].hex().upper()
    return f"{d1:08X}-{d2:04X}-{d3:04X}-{rest[:4]}-{rest[4:]}"


class FATVolume:
    def __init__(self, data):
        # data starts at the first byte of the filesystem (partition start).
        self.data = data
        if len(data) < 512 or data[510:512] != b"\x55\xAA":
            raise ValueError("invalid FAT boot sector")
        b = data[:512]
        self.bps = struct.unpack_from("<H", b, 11)[0]
        self.spc = b[13]
        self.reserved = struct.unpack_from("<H", b, 14)[0]
        self.nfats = b[16]
        self.root_entries = struct.unpack_from("<H", b, 17)[0]
        self.total16 = struct.unpack_from("<H", b, 19)[0]
        self.media = b[21]
        self.fatsz16 = struct.unpack_from("<H", b, 22)[0]
        self.total32 = struct.unpack_from("<I", b, 32)[0]
        self.fatsz32 = struct.unpack_from("<I", b, 36)[0]
        self.total = self.total16 or self.total32
        self.fatsz = self.fatsz16 or self.fatsz32
        root_secs = (self.root_entries * 32 + self.bps - 1) // self.bps
        fat_bytes = self.fatsz * self.bps
        self.fat = data[self.reserved * self.bps:self.reserved * self.bps + fat_bytes]
        root_start_sec = self.reserved + self.nfats * self.fatsz
        self.root_off = root_start_sec * self.bps
        self.root_len = root_secs * self.bps
        data_start_sec = root_start_sec + root_secs
        self.data_off = data_start_sec * self.bps
        self.cluster_size = self.spc * self.bps
        data_sectors = self.total - data_start_sec
        self.cluster_count = data_sectors // self.spc
        if self.cluster_count == 0:
            raise ValueError("empty FAT volume")
        if self.cluster_count < 4085:
            self.fat_type = "FAT12"
        elif self.cluster_count < 65525:
            self.fat_type = "FAT16"
        else:
            self.fat_type = "FAT32"
        if self.fat_type == "FAT32":
            ext = b[36:90]
            self.root_cluster = struct.unpack_from("<I", ext, 8)[0]
            self.label = b[71:82].decode("latin1", "replace").rstrip()
            self.serial = struct.unpack_from("<I", b, 67)[0]
        else:
            self.root_cluster = 0
            self.label = b[43:54].decode("latin1", "replace").rstrip()
            self.serial = struct.unpack_from("<I", b, 39)[0]

    def next_cluster(self, c):
        if self.fat_type == "FAT12":
            off = c + c // 2
            v = struct.unpack_from("<H", self.fat, off)[0]
            return (v >> 4) if (c & 1) else (v & 0x0FFF)
        if self.fat_type == "FAT16":
            return struct.unpack_from("<H", self.fat, c * 2)[0]
        return struct.unpack_from("<I", self.fat, c * 4)[0] & 0x0FFFFFFF

    def cluster_offset(self, c):
        return self.data_off + (c - 2) * self.cluster_size

    def read_cluster_chain(self, start, size):
        if start < 2:
            return b""
        out = bytearray()
        c = start
        seen = set()
        limit = 0x0FF8 if self.fat_type == "FAT12" else (0xFFF8 if self.fat_type == "FAT16" else 0x0FFFFFF8)
        while 2 <= c < limit:
            if c in seen:
                raise ValueError("FAT cluster loop")
            seen.add(c)
            off = self.cluster_offset(c)
            out += self.data[off:off + self.cluster_size]
            if size and len(out) >= size:
                break
            c = self.next_cluster(c)
            if len(seen) > self.cluster_count + 2:
                raise ValueError("FAT cluster chain too long")
        return bytes(out[:size] if size else out)

    def _parse_dir(self, raw, prefix):
        entries = []
        lfn_parts = []
        for i in range(0, len(raw), 32):
            e = raw[i:i + 32]
            if len(e) < 32:
                break
            if e[0] == 0x00:
                break
            if e[0] == 0xE5:
                lfn_parts = []
                continue
            attr = e[11]
            if attr == 0x0F:
                lfn_parts.append(e)
                continue
            if attr & 0x08:
                lfn_parts = []
                continue
            name8 = e[0:8].decode("latin1", "replace").rstrip()
            ext3 = e[8:11].decode("latin1", "replace").rstrip()
            short = name8 + ("." + ext3 if ext3 else "")
            long_name = ""
            if lfn_parts:
                chunks = []
                for x in sorted(lfn_parts, key=lambda z: z[0] & 0x1F):
                    chunks.append(x[1:11] + x[14:26] + x[28:32])
                long_name = b"".join(chunks).decode("utf-16-le", "replace").split("\x00")[0]
                lfn_parts = []
            name = long_name or short
            if name in (".", "..", ""):
                continue
            hi = struct.unpack_from("<H", e, 20)[0] if self.fat_type == "FAT32" else 0
            clus = struct.unpack_from("<H", e, 26)[0] | (hi << 16)
            size = struct.unpack_from("<I", e, 28)[0]
            path = prefix + "/" + name if prefix else name
            if attr & 0x10:
                yield ("dir", path, clus, size)
            else:
                yield ("file", path, clus, size)
        return

    def walk(self):
        """Yield (kind, path, size, content_bytes) and directories as kind 'dir'."""
        results = []
        seen_dirs = set()

        def emit_dir(raw, prefix):
            for kind, path, clus, size in self._parse_dir(raw, prefix):
                if is_host_metadata(path.rsplit("/", 1)[-1]):
                    continue
                if kind == "dir":
                    results.append(("dir", path, 0, None))
                    key = (prefix, path)
                    if key not in seen_dirs:
                        seen_dirs.add(key)
                        sub = self.read_cluster_chain(clus, 0)
                        emit_dir(sub, path)
                else:
                    content = self.read_cluster_chain(clus, size)
                    results.append(("file", path, size, content))

        if self.fat_type == "FAT32":
            root_raw = self.read_cluster_chain(self.root_cluster, 0)
        else:
            root_raw = self.data[self.root_off:self.root_off + self.root_len]
        emit_dir(root_raw, "")
        return results


def esp_manifest_from_bytes(data):
    gpt = parse_gpt(data)
    parts = gpt["parts"]
    if not parts:
        raise ValueError("GPT has no partitions")
    # Prefer an EFI System Partition; fall back to the first partition.
    esp_guid = "C12A7328-F81F-11D2-BA4B-00A0C93EC93B"
    chosen = next((p for p in parts if p["type_guid"] == esp_guid), parts[0])
    start = chosen["first_lba"] * 512
    end = (chosen["last_lba"] + 1) * 512
    fat = FATVolume(data[start:end])
    entries = []
    for kind, path, size, content in fat.walk():
        if kind == "dir":
            entries.append({"path": path, "type": "dir", "mode": "-", "size": 0, "sha256": None})
        else:
            etype, nsize, digest, norm, _extra = normalize_file_bytes(path, content, "auto")
            entry = {"path": path, "type": etype, "mode": "-", "size": nsize, "sha256": digest}
            if norm:
                entry["normalize"] = norm
            entries.append(entry)
    meta = {"filesystem": fat.fat_type, "volume_label": fat.label,
            "partition_type_guid": chosen["type_guid"]}
    return canonical_document("esp", entries, meta)


def esp_manifest_from_image(path):
    return esp_manifest_from_bytes(pathlib.Path(path).read_bytes())


# --------------------------------------------------------------------------
# Directory tree / EFI directory

def tree_manifest(root):
    root = pathlib.Path(root)
    entries = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if not is_host_metadata(d))
        filenames[:] = sorted(f for f in filenames if not is_host_metadata(f))
        for name in dirnames + filenames:
            p = pathlib.Path(dirpath) / name
            rel = p.relative_to(root).as_posix()
            st = p.lstat()
            if stat.S_ISLNK(st.st_mode):
                entries.append({"path": rel, "type": "link", "mode": f"{st.st_mode & 0o7777:04o}",
                                "size": 0, "sha256": None, "target": os.readlink(p)})
            elif stat.S_ISDIR(st.st_mode):
                entries.append({"path": rel, "type": "dir", "mode": f"{st.st_mode & 0o7777:04o}",
                                "size": 0, "sha256": None})
            elif stat.S_ISREG(st.st_mode):
                data = p.read_bytes()
                entries.append({"path": rel, "type": "file", "mode": f"{st.st_mode & 0o7777:04o}",
                                "size": len(data), "sha256": sha256_bytes(data)})
            else:
                raise ValueError(f"unsupported file type: {p}")
    return canonical_document("tree", entries, {})


def efi_manifest(path):
    path = pathlib.Path(path)
    if path.is_file() and not path.is_dir():
        # Allow an ESP image as input for convenience.
        return esp_manifest_from_bytes(path.read_bytes())
    root = path
    entries = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if not is_host_metadata(d))
        filenames[:] = sorted(f for f in filenames if not is_host_metadata(f))
        for name in dirnames:
            p = pathlib.Path(dirpath) / name
            rel = p.relative_to(root).as_posix()
            entries.append({"path": rel, "type": "dir", "mode": "-", "size": 0, "sha256": None})
        for name in filenames:
            p = pathlib.Path(dirpath) / name
            rel = p.relative_to(root).as_posix()
            data = p.read_bytes()
            etype, size, digest, norm, _ = normalize_file_bytes(rel, data, "auto")
            entry = {"path": rel, "type": etype, "mode": "-", "size": size, "sha256": digest}
            if norm:
                entry["normalize"] = norm
            entries.append(entry)
    return canonical_document("efi", entries, {})


def file_manifest(path, normalize):
    data = pathlib.Path(path).read_bytes()
    entry = {"path": ".", "type": "file", "mode": "-", "size": len(data)}
    if normalize == "none":
        entry["sha256"] = sha256_bytes(data)
    else:
        etype, size, digest, norm, _ = normalize_file_bytes(path, data, normalize)
        entry["type"] = etype
        entry["size"] = size
        entry["sha256"] = digest
        if norm:
            entry["normalize"] = norm
    return canonical_document("file", [entry], {})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("tree"); p.add_argument("path"); p.add_argument("--output")
    p = sub.add_parser("file"); p.add_argument("path"); p.add_argument("--normalize", choices=["none", "pe-coff", "macho", "auto"], default="none"); p.add_argument("--output")
    p = sub.add_parser("hfs"); p.add_argument("path"); p.add_argument("--output")
    p = sub.add_parser("efi"); p.add_argument("path"); p.add_argument("--output")
    p = sub.add_parser("esp"); p.add_argument("path"); p.add_argument("--output")
    args = ap.parse_args()

    if args.cmd == "tree":
        doc, blob, digest = tree_manifest(args.path)
    elif args.cmd == "file":
        doc, blob, digest = file_manifest(args.path, args.normalize)
    elif args.cmd == "hfs":
        doc, blob, digest = hfs_manifest_from_bytes(pathlib.Path(args.path).read_bytes())
    elif args.cmd == "efi":
        doc, blob, digest = efi_manifest(args.path)
    elif args.cmd == "esp":
        doc, blob, digest = esp_manifest_from_image(args.path)
    if getattr(args, "output", None):
        pathlib.Path(args.output).write_bytes(blob)
    summary = {
        "schema": SCHEMA,
        "kind": doc["kind"],
        "digest": digest,
        "entries": len(doc["entries"]),
        "bytes": len(blob),
        "meta": doc["meta"],
    }
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
