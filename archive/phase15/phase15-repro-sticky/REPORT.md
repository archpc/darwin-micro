# Phase 1.5 Workstream 3 — Deterministic HFS/ESP builder sticky-bit/mode preservation fix and re-verification

Date: 2026-12-16 (UTC). Workspace: `/Users/sein/Code/phase15-repro-sticky/`.
Read-only references: `/Users/sein/Code/phase15-repro/{REPORT.md,ref,raw,work}` and
`/Users/sein/.hermes/cache/scratch/phase15/repro`. Canonical repos
`~/Code/darwin-micro` and `~/Code/darwin9-research` were not modified (before/after
heads and `git status --porcelain` recorded in `raw/canonical-*` and verified equal in
`raw/canonical-repos-untouched.txt`). No sudo, firmware, physical disk, or live Hermes
state changes; all images/vars are disposable files under this workspace.

## Outcome

- **PASS — HFS POSIX modes now match the source tree exactly, including sticky bits.**
  `tmp` and `var/tmp` are `1755` in `root.hfs` (previously `0755`), and all 407 tree
  entries have identical `path`/`type`/`mode`/`size`/`sha256`/`target` in the tree and
  HFS content manifests across all three builds. The HFS root folder itself was checked
  separately (`0755` tree vs `0755` HFS).
- **PASS — minimal fix; no hdiutil replacement required.** `determinize.py hfs` now
  optionally takes `--modes-from-tree DIR` and rewrites HFS+ catalog `fileMode` bits
  from the source tree inside its existing post-patch pass; the build script passes the
  copied `root-tree`. Compared with the previous (passing but sticky-bit-lossy) patched
  `root.hfs`, only **2 bytes** differ — the high bytes of the two mode fields at offsets
  1602414 and 1742426 (`0x41 -> 0x43`, i.e. `0755 -> 1755`). No content, allocation, or
  B-tree location bytes changed (`raw/hfs-patch-byte-diff.txt`).
- **PASS — byte reproducibility across two clean builds and one mtime-varied build.**
  Three builds (`build1`, `build2`, `build3-mtime`) produced identical SHA-256 for
  `root.hfs`, `esp.img`, `BOOTAA64.EFI`, `loader.o`, and the kernel fixture:
  - `root.hfs` `49ea3426cea8271d3f456aa0fe07e24961af45b25ece89546c0617f1d67f14c6`
  - `esp.img` `d319fca799d0dee15eadcb79e5acaeec2aa9297ab4b332d63aa2866e2821075f`
  - `BOOTAA64.EFI` `73a42b978f7d6f73bb34303524b64ba25d619ef5388b8ac7810702e40e5d619f`
  - `loader.o` `3b6b675c0c1923b522cfa88e9446efbaf864f6352070fe7a72ae85eaea04cfbe`
  - kernel `fb26a5da5fabc44b75a94470116b82fd06c2c88cd092f6731737be41874288b8`
- **PASS — content manifest v1 equality.** All five canonical manifests (`tree`,
  `hfs`, `esp`, normalized `kernel`, normalized `loader`) are byte-identical across
  the three builds. The tree vs HFS entry comparison is exact for all 407 entries,
  with no mode diffs.
- **PASS — `check-esp OK` and GPT/FAT validation for all three builds.** `check-esp`
  returned `OK` for each image; `validate-image.py` passed **85/85 checks** for each.
  Primary and backup GPT entry arrays are equal, both partition type GUIDs are ESP,
  and both header/entry CRCs are valid; FAT16 geometry, dual FAT equality, payload
  chains, and payload hashes are correct.
- **PASS — host fsck/mount validation.** `fsck_msdos -n` rc **0** (`5 files, 34674 KiB
  free (17337 clusters)`); `diskutil list` recognizes `GUID_partition_scheme` + 64.0 MB
  `EFI`; read-only ESP mount exposes exactly the three payloads with SHA-256 equal to
  build inputs; HFS read-only mount `diff -qr` against `root-tree` is empty; image
  hashes unchanged before/after attach/fsck/mount.
- **PASS — VZ boot with fresh vars copy and prompt + baseline probes.** The
  deterministic `esp.img` reaches `darwin#`; the 11-command Phase 0 baseline suite
  passes **11/11** (all rc 0, expected substrings present); a guest mode probe shows
  `drwxr-xr-t@` for `/tmp` and `/var/tmp`; 5 timed boots complete in mean **2.3531 s**
  (p50 **2.3516 s**). All 18 boots used fresh disposable image and `vars.bin` copies;
  image SHA-256 unchanged after every boot and `vars.bin` mutated every boot.

## 1. Root cause and fix

The `hdiutil create -srcfolder` HFS+ path preserves regular permission bits but drops
the sticky bit from folders: in `root.raw.hfs`, the HFS+ catalog folder records for
`tmp` and `var/tmp` had `fileMode` `0x41ED` (`0755`) while the source tree has
`1755` (`0x43ED`). All other 405 entries already matched. Because HFS+ stores POSIX
mode in the catalog record's 16-bit `fileMode` field (`data_off + 42`, big-endian), the
smallest deterministic fix is to patch that field from the source tree during the
existing catalog metadata pass.

Changes:

- `ref/determinize.py`:
  - Added `collect_tree_modes()` using `lstat()` and `mode & 0o7777` for every entry
    plus the root directory, skipping host-metadata names as `content-manifest.py` does.
  - `hfs_patch(..., modes_from_tree=None)` now resolves catalog folder/file paths
    (excluding HFS+ private metadata subtrees) and requires the public HFS path set to
    equal the tree path set; it patches `fileMode` at `abs_data + 42` preserving the
    file-type bits (`(current & 0xF000) | tree_mode`) for all public records and the
    root folder, and reports mode counts/changes in the JSON report.
  - CLI `hfs` accepts `--modes-from-tree DIR`.
- `ref/build-deterministic-full.sh`: passes
  `--modes-from-tree "$BASE/root-tree"` to `determinize.py hfs`.
- `ref/check-mode-equality.py` (added verifier): compares content-manifest v1 entries
  between a tree and an HFS image, requiring exact equality of every field including
  mode, and lists all sticky-bit entries and their tree/HFS modes.
- Patch files: `raw/determinize-mode-patch.diff`, `raw/build-script-mode-patch.diff`.

Build-level patch report (`work/build1/logs/hfs-patch.json`; identical on all builds):

```json
{"catalog_records_patched": 410, "catalog_date_fields_patched": 2460,
 "catalog_extents": [[386, 64]], "hfs_epoch_unix": 0, "hfs_time": 2082844800,
 "mode_fields_from_tree": 408, "mode_fields_changed": 2,
 "mode_changes": [{"path": "tmp", "old": "0755", "new": "1755"},
                  {"path": "var/tmp", "old": "0755", "new": "1755"}],
 "hfs_root_mode_before": "0755", "tree_root_mode": "0755",
 "volume_id": "7f44a5b385682345"}
```

`mode_fields_from_tree` is 407 public tree entries plus the root folder. `root.hfs`
changed from the previous reference `51e215d6…` to `49ea3426…`; `esp.img` changed from
`a3d1934c…` to `d319fca7…` because its `ROOT.HFS` payload changed. `BOOTAA64.EFI`,
`loader.o`, and the kernel hash are unchanged from the reference.

## 2. Clean builds and byte reproducibility

Exact commands in `raw/commands.txt`. Builds were run fresh into separate directories:

```sh
sh ref/build-deterministic-full.sh work/build1 <shared-root-tree> <kernel> <loader.c>
sleep 3
sh ref/build-deterministic-full.sh work/build2 <shared-root-tree> <kernel> <loader.c>
sh ref/build-deterministic-full.sh work/build3-mtime work/mtime-source-tree <kernel> <loader.c>
```

`work/mtime-source-tree` is a fresh copy of the shared root tree with every entry's
mtime set to 2001-01-01T00:00:00Z + index×137 s (407 entries; mtime+mode manifest
SHA-256 `78c45fb6f0875a471c771c2d193ca11152af249843f23a8268dc6fb7c865d423`); its mode
map was verified equal to the source tree.

| Artifact | Bytes | SHA-256 (identical build1 / build2 / build3-mtime) | `cmp` b1=b2 / b1=b3 |
|---|---:|---|---|
| `root.hfs` | 16,777,216 | `49ea3426cea8271d3f456aa0fe07e24961af45b25ece89546c0617f1d67f14c6` | equal / equal |
| `esp.img` | 64,000,000 | `d319fca799d0dee15eadcb79e5acaeec2aa9297ab4b332d63aa2866e2821075f` | equal / equal |
| `BOOTAA64.EFI` | 15,872 | `73a42b978f7d6f73bb34303524b64ba25d619ef5388b8ac7810702e40e5d619f` | equal / equal |
| `loader.o` | 31,511 | `3b6b675c0c1923b522cfa88e9446efbaf864f6352070fe7a72ae85eaea04cfbe` | equal / equal |
| `kernel.development.vzgeneric` | 11,510,928 | `fb26a5da5fabc44b75a94470116b82fd06c2c88cd092f6731737be41874288b8` | equal / equal |

Wall times: `build1` 12:32:41–12:32:55Z (14.73 s, cold hdiutil), `build2`
12:32:59–12:33:03Z (4.36 s), `build3-mtime` 12:33:03–12:33:07Z (4.51 s).
Logs: `raw/build1.log`, `raw/build2.log`, `raw/build3-mtime.log`,
`raw/build*.time`, `raw/build-timings.txt`, `raw/byte-comparisons.txt`.

## 3. Content manifest v1 and tree-vs-HFS mode equality

Commands: `python3 ref/content-manifest.py {tree|hfs|esp} …` and
`python3 ref/content-manifest.py file <file> --normalize {macho|pe-coff} …` for all
three builds. All five canonical manifest documents are byte-identical across builds
(`raw/manifests/build{1,2,3-mtime}/`, `raw/manifest-equality.json`):

| Manifest | Entries | Canonical doc bytes | Digest = SHA-256(canonical doc) | Equal across 3 builds |
|---|---:|---:|---|---|
| root tree (`tree`) | 407 | 60,980 | `ecb624840ccca0a0fbd835178bb30da0f884dd1001abe0b940ee344942f3baf5` | yes |
| HFS root (`hfs`) | 407 | 61,002 | `9bd41acbe66786ccf9c28afee1c42c807bcce269dbb37fca90989c1ff641e920` | yes |
| ESP image (`esp`) | 5 | 878 | `6d7b2ed578ef1b670a50dcafbcbdb9200f40f4791e5618c760ea653ee64cbf1c` | yes |
| kernel (`file --normalize macho`) | 1 | 255 | `0b4f112bd2b8638492ab2a11d90506c2ac0cdfd2900bc58fe4e5c8a37e02b2e5` | yes |
| loader (`file --normalize pe-coff`) | 1 | 249 | `6af83e9bfc816fd53a9688c2a6a358771e92d8af4adc9038d647faeeb7ba9716` | yes |

`tree`, `kernel`, and `loader` digests are unchanged from the prior reference. The
`hfs` digest changed from `120bbfb4…` to `9bd41acb…` (the two fixed modes); the `esp`
digest changed from `b64e9b62…` to `6d7b2ed5…` because its `ROOT.HFS` payload hash is
now the fixed image hash.

Tree vs HFS exact entry comparison (`raw/tree-vs-hfs-manifest-diff.json`,
`ref/check-mode-equality.py`, per-build `raw/tree-vs-hfs-*.json`):

- Both sides 407 entries; `only_in_tree = []`, `only_in_hfs = []`,
  `entry_diffs = []`, `entries_equal = true` for build1, build2, build3-mtime.
- Sticky entries: `tmp` tree `1755` / HFS `1755`; `var/tmp` tree `1755` / HFS `1755`;
  `sticky_modes_equal = true` for all builds. All other modes also match exactly.

## 4. GPT / FAT geometry and backup GPT checks

- `python3 ref/determinize.py check-esp work/build{1,2,3-mtime}/esp.img` → `OK` for all
  three (`raw/check-esp-build*.txt`).
- `python3 ref/validate-image.py …` → **85/85 checks passed** for all three
  (`raw/validate-build*.json`; all images byte-identical).
- Image 64,000,000 B = 125,000 × 512 B sectors; protective MBR type `0xEE`, start
  LBA 1, 124,999 sectors, signature `0x55AA`.
- Primary GPT LBA 1: `EFI PART`, rev `0x00010000`, header size 92, MyLBA 1,
  AlternateLBA 124,999, FirstUsable 34, LastUsable 124,966, entries LBA 2,
  128 × 128-byte entries, disk GUID `dfd545ece4ec7ad0c4f0654aa77b23b7`, header CRC
  `0x29f838bd` stored = calculated, entries CRC `0x1d7c3b5b` stored = calculated.
- Backup GPT LBA 124,999: `EFI PART`, MyLBA 124,999, AlternateLBA 1, entries LBA
  124,967, same disk GUID, header CRC `0xb4bd0b63` stored = calculated, entries CRC
  `0x1d7c3b5b` stored = calculated; all header fields except CRC/LBA fields identical
  to primary; primary and backup partition entry arrays byte-identical.
- Partition 0: type GUID `28732ac11ff8d211ba4b00a0c93ec93b` (ESP) in both arrays;
  unique GUID `4d5aed4f5ebcfeda25b25f31d408d6bf` equal in both; start LBA 40, last LBA
  124,959, attributes 0, name empty; entries 1–127 empty in both.
- FAT16 at LBA 40: 512 B/sector, 4 sectors/cluster, 1 reserved, 2 FATs, 512 root
  entries, 124,920 total sectors, FAT size 122 sectors, spt 32 / heads 16, hidden 0 /
  total32 124,920, serial `80286eec`, label `EFI`, type `FAT16`, boot signature
  `0x55AA`, data start sector 277, cluster size 2048 B, 31,160 clusters, both FAT
  copies byte-identical. Payload chains: `BOOTAA64.EFI` cluster 4 (8 clusters),
  `KERNEL.MACHO` cluster 12 (5,621 clusters), `ROOT.HFS` cluster 5633 (8,192 clusters);
  extracted payload hashes match build inputs exactly.

## 5. Host-side fsck / mount validation

`raw/host-validation-build1.json`, `raw/host-build1/` (`validate-host.py`, build1;
all three images byte-identical):

- `hdiutil attach -nobrowse -readonly -nomount -imagekey diskimage-class=CRawDiskImage
  work/build1/esp.img` succeeded; `diskutil list` shows `GUID_partition_scheme` 64.0 MB
  + `EFI EFI` 64.0 MB.
- `/sbin/fsck_msdos -n <part>` rc **0**, phases 1–3 clean, `Warning: 5 files, 34674
  KiB free (17337 clusters)`.
- Read-only ESP mount `/Volumes/EFI` contains exactly `EFI`, `EFI/BOOT`,
  `EFI/BOOT/BOOTAA64.EFI`, `EFI/BOOT/KERNEL.MACHO`, `EFI/BOOT/ROOT.HFS`; all three
  payload hashes equal build inputs; no `._*`, `.DS_Store`, `.fseventsd`,
  `.Spotlight-V100`, `.Trashes`, or `.TemporaryItems`.
- Read-only HFS mount `/Volumes/XNURoot`: `diff -qr work/build1/root-tree
  /Volumes/XNURoot` rc 0 with empty output; no stray host metadata.
- `esp.img` and `root.hfs` SHA-256 unchanged before/after attach/fsck/mount.
- `fsck_hfs -n` on the regular file remains unavailable on macOS (rc 8, `Can't get
  device block size (Inappropriate ioctl for device)`; `raw/hfs-fsck-regular-file.log`);
  HFS validity is asserted by the read-only mount diff plus full catalog manifest/mode
  equality.

## 6. VZ boot test

Harness: `ref/run-vz.py` copies the image and a fresh `vars.bin` per boot, runs
`vzprobe <candidate.img> <vars.bin> 90`, waits for `darwin# `, optionally sends
`<cmd>; echo __MU_RC=$?\r` and captures raw serial bytes/timings/hashes.
`ref/run-suite.py` runs the 11 Phase 0 baseline commands plus 5 timed boots.

- Quick smoke (`raw/vz/quickboot/`, `raw/vz-quickboot.stdout.json`): `/bin/ls
  /usr/libexec` rc 0, boot 2.3532 s; serial shows loader/kernel banner, `hfs: mounted
  XNURoot`, `init: startup PASS`, prompt. `BOOTAA64.EFI` timestamp 0 boots under VZ EFI.
- Guest mode probe (`raw/vz/modes/`, `raw/vz-modes.stdout.json`): `/bin/ls -ld /tmp
  /var/tmp` rc 0, observed:
  - `drwxr-xr-t@ 2 501 20 68 Jan 1 00:00 /tmp`
  - `drwxr-xr-t@ 2 501 20 68 Jan 1 00:00 /var/tmp`
- Baseline suite (`raw/suite-results.json`, serial logs `raw/vz/suite/<name>/`):
  **11/11 passed**, all exit code 0, expected substrings present (`ls`,
  `console-probe`, `pty-probe`, `socket-probe`, `rights-probe`, `select-probe`,
  `kevent-probe`, `ipc-probe`, `random-probe`, `shell-commands-test`,
  `session-test`).
- Timed boots (`raw/timed-boots.json`, 5 samples): 2.3516, 2.3483, 2.3526, 2.3634,
  2.3499 s; min 2.3483 / max 2.3634 / mean **2.3531** / p50 **2.3516** s; all reached
  prompt.
- Total 18 boots (1 quick + 1 mode probe + 11 suite + 5 timed). Every boot reached
  `darwin#`, image SHA-256 unchanged after boot, `vars.bin` mutated
  `999d6b5d… -> fbc77712…` every boot (fresh copy required).

## 7. Residual limitations / blockers

1. **No blocking failure** — sticky-bit preservation was achieved cleanly without
   replacing `hdiutil`; all requested gates pass.
2. **Kernel not rebuilt** — frozen prebuilt `-dirty` fixture `fb26a5da…`; only
   normalized Mach-O manifest equality is claimed.
3. **HFS determinism is host-dependent** — established on this host (macOS 27.3
   (26C62), Apple clang 21.0.0, Homebrew LLD 23.1.7, Python 3.9.6); no cross-host/OS
   claim. `hdiutil` still drops sticky bits at creation; the deterministic post-patch
   is now required to restore modes exactly.
4. **`fsck_hfs` on a regular file unavailable** (rc 8 ioctl error); HFS validity is
   covered by read-only mount + `diff -qr` empty and full catalog manifest/mode checks.
5. **Deprecated hdiutil/diskutil warnings** logged; host timings are shared-host.
6. **`SOURCE_DATE_EPOCH` still ignored by hdiutil**; deterministic post-patch handles
   metadata.

## 8. Acceptance assessment

| Criterion | Result |
|---|---|
| HFS modes match source tree exactly, incl. `tmp`/`var/tmp` `1755` and all other modes | PASS (all 407 entries + root; 3 builds) |
| Byte-identical `root.hfs`, `esp.img`, `BOOTAA64.EFI`, `loader.o`, kernel across ≥2 clean builds + mtime-varied build | PASS (build1, build2, build3-mtime) |
| Content manifest v1 equality across builds | PASS (tree/hfs/esp/kernel/loader) |
| Tree-vs-HFS manifest entry/mode equality | PASS (0 diffs; sticky modes 1755=1755) |
| `check-esp` OK | PASS (all 3) |
| GPT/FAT validation | PASS (85/85 checks all 3; primary/backup arrays equal, CRCs valid) |
| `fsck_msdos -n` rc 0 | PASS |
| Read-only ESP mount payload equality / HFS mount tree diff empty | PASS |
| VZ boot prompt + baseline probes with fresh `vars.bin` | PASS (11/11; timed mean 2.3531 s; guest `/tmp` `drwxr-xr-t`) |
| Canonical repos untouched | PASS (head + status before/after equal) |

## 9. Artifact index (under `/Users/sein/Code/phase15-repro-sticky/`)

- `REPORT.md` — this report; `results.json` — structured aggregate; `SHA256SUMS` —
  checksums for workspace files.
- `ref/` — updated reference scripts (`build-deterministic-full.sh`,
  `determinize.py`), added verifier `check-mode-equality.py`, and unchanged copies
  (`build-esp.py`, `content-manifest.py`, `root-image.py`, `verify-manifests.sh`,
  `run-vz.py`, `run-suite.py`, `validate-image.py`, `validate-host.py`); hashes in
  `raw/ref-sha256.txt`; diffs in `raw/*-mode-patch.diff`.
- `raw/build{1,2}.log`, `raw/build3-mtime.log`, `raw/build*.time`,
  `raw/build-timings.txt`, `raw/byte-comparisons.txt`.
- `raw/manifests/build{1,2,3-mtime}/` — canonical manifest v1 JSON + summaries;
  `raw/manifest-equality.json`; `raw/tree-vs-hfs-manifest-diff.json` and
  `raw/tree-vs-hfs-{build1,build2,build3-mtime}.json`.
- `raw/check-esp-build*.txt`, `raw/validate-build*.json`.
- `raw/host-validation-build1.json`, `raw/host-validation-build1.stdout.json`,
  `raw/host-build1/` (attach/fsck/mount/diff logs), `raw/hfs-fsck-regular-file.log`.
- `raw/hfs-patch-byte-diff.txt`, `raw/suite-results.json`, `raw/suite-run.log`,
  `raw/timed-boots.json`, `raw/vz-quickboot.stdout.json`, `raw/vz-modes.stdout.json`,
  `raw/vz/{quickboot,modes,suite/*,timed/*}/`.
- `raw/commands.txt` — exact commands; `raw/input-hashes.txt`, `raw/host-info.txt`,
  `raw/mtime-source-tree-manifest.txt`, `raw/canonical-*`,
  `raw/canonical-repos-untouched.txt`, `raw/ref-sha256.txt`.
- `work/build1`, `work/build2`, `work/build3-mtime` — clean build dirs and candidate
  images (`work/build1/esp.img` boot-tested); `work/mtime-source-tree`.
