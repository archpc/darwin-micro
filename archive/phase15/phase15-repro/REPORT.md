# Phase 1.5 Workstream 3 — Deterministic HFS/ESP builder VZ boot-test and clean-build reproducibility

Date: 2026-12-16 (UTC). Workspace: `/Users/sein/Code/phase15-repro/`. Host: macOS 27.3
(26C62), Darwin 27.3.0 arm64, `Mac17,9`, 15 CPUs, 48 GiB RAM, Apple clang 21.0.0
(clang-2100.5.3.3), Homebrew LLD 23.1.7, Python 3.9.6. The deterministic builder
scripts were taken unchanged from
`/Users/sein/.hermes/cache/scratch/phase1/inv-repro/ref/` (hashes in
`raw/ref-sha256.txt`; `raw/ref-sha256.txt` covers the six unchanged reference
scripts plus the four added harness scripts). Canonical `~/Code/darwin-micro` and
`~/Code/darwin9-research` were not modified; only disposable files under this
workspace and scratch copies were used. No sudo, firmware, physical disk, or live
Hermes state changes.

## Outcome

- **PASS — byte reproducibility across clean builds and mtime-varied source.**
  Three builds (`build1`, `build2`, `build3-mtime`, different directories, 3–6 s
  apart; `build3-mtime` from a tree with every entry mtime changed) produced
  identical SHA-256 for `root.hfs`, `esp.img`, `BOOTAA64.EFI`, `loader.o`, and the
  kernel fixture:
  - `root.hfs` `51e215d6091369f7eac5633b2c56d1db3e32a0b22418d1d53b0cc11d86735a03`
  - `esp.img` `a3d1934cc2c91389019e253ac8b9a6d748ea09e7d1887ec297c23e07e203d783`
  - `BOOTAA64.EFI` `73a42b978f7d6f73bb34303524b64ba25d619ef5388b8ac7810702e40e5d619f`
  - `loader.o` `3b6b675c0c1923b522cfa88e9446efbaf864f6352070fe7a72ae85eaea04cfbe`
  - kernel `fb26a5da5fabc44b75a94470116b82fd06c2c88cd092f6731737be41874288b8`
- **PASS — content manifest v1 equality.** All five canonical manifests
  (`tree`, `hfs`, `esp`, normalized `kernel`, normalized `loader`) are
  byte-identical across the three builds, with the same digests as inv-repro.
- **PASS — GPT/FAT geometry and backup GPT consistency.** `check-esp` = `OK`
  for all three images; 85 geometry/CRC/payload checks pass for all three.
  Primary and backup GPT headers, disk GUID, partition type GUID (ESP on both),
  unique GUID, and full 128×128 entry arrays are equal and both CRCs are valid.
  The original Phase 0 B1 images were independently re-checked and confirmed
  inconsistent (primary type ESP, backup type Microsoft Basic Data,
  `PROBLEMS: partition 0: primary/backup type or unique GUID differ`).
- **PASS — VZ boot with fresh vars copy.** The deterministic `esp.img` boots to
  the `darwin#` prompt, all 11 Phase 0 baseline commands exit 0 with expected
  outputs, and 5 timed boots complete in mean 2.3700 s (p50 2.3719 s), matching
  the Phase 0 probe baseline (mean 2.3661 s). Fresh `vars.bin` is mandatory
  (mutates deterministically to `fbc77712…` each boot); image bytes unchanged.
- **PASS — host validation.** `fsck_msdos -n` rc 0, GPT recognized by
  `diskutil list` as `GUID_partition_scheme` + 64.0 MB `EFI`, read-only ESP mount
  exposes exactly the three payloads matching build inputs, HFS read-only mount
  `diff -qr` against the root tree is empty.
- **Residual caveat (unchanged, not a boot blocker):** root tree vs HFS manifest
  shows only two mode differences (`tmp`, `var/tmp`: `1755` in tree vs `0755` in
  HFS — hdiutil path drops the sticky bit). Kernel is still the frozen prebuilt
  `-dirty` fixture; only normalized content equality is claimed for it.

## 1. Inputs (read-only)

| Input | Identity |
|---|---|
| Root tree `/Users/sein/.hermes/cache/scratch/phase0/shared/root-tree` | 407 entries; manifest v1 `tree` digest `ecb62484…3f3baf5` |
| Kernel `…/darwin-micro-work-vz/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric` | 11,510,928 B, SHA-256 `fb26a5da…4288b8` |
| `loader.c` `/Users/sein/Code/darwin-micro/probes/xnu-early/loader.c` | SHA-256 `5dd5239a…6ac8f0f` |
| `vars.bin` `/Users/sein/Code/darwin-micro/host/vzprobe/vars.bin` | 131,072 B, SHA-256 before boot `999d6b5d…6a4e4`; after boot `fbc77712…dc4b` |
| `vzprobe` | SHA-256 `71541ce4…7b745d` |
| Phase 0 `probe.img` / `console.hfs` | `7c02a91d…25ab0` / `3c189d0a…e6ce5c` |

Host build tools recorded: macOS 27.3 (26C62), Apple clang 21.0.0, LLD 23.1.7,
Python 3.9.6. Full host info: `raw/host-info.txt`.

## 2. Clean builds and byte reproducibility

Exact build commands (full list in `raw/commands.txt`):

```sh
mkdir -p work/build1 work/build2 work/build3-mtime
# build1 and build2: identical inputs, separate dirs, 3 s apart
sh ref/build-deterministic-full.sh work/build1 \
  /Users/sein/.hermes/cache/scratch/phase0/shared/root-tree \
  /Users/sein/Code/darwin-micro/.worktrees/darwin-micro-work-vz/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric \
  /Users/sein/Code/darwin-micro/probes/xnu-early/loader.c
sleep 3
sh ref/build-deterministic-full.sh work/build2 ...same args...
# build3-mtime: every entry mtime set to 2001-01-01T00:00:00Z + i*137 s
sh ref/build-deterministic-full.sh work/build3-mtime work/mtime-source-tree ...same kernel/loader args...
```

`work/mtime-source-tree` mtime-manifest SHA-256:
`39c57369c87bf0e53412ce4291c804adc40eeba4facb4d657d2f0cec141246e1`
(all 407 entries had distinct mtimes vs the source tree).

| Artifact | Bytes | SHA-256 (identical in build1, build2, build3-mtime) | `cmp` b1=b2 / b1=b3 |
|---|---:|---|---|
| `root.hfs` | 16,777,216 | `51e215d6091369f7eac5633b2c56d1db3e32a0b22418d1d53b0cc11d86735a03` | equal / equal |
| `esp.img` | 64,000,000 | `a3d1934cc2c91389019e253ac8b9a6d748ea09e7d1887ec297c23e07e203d783` | equal / equal |
| `BOOTAA64.EFI` | 15,872 | `73a42b978f7d6f73bb34303524b64ba25d619ef5388b8ac7810702e40e5d619f` | equal / equal |
| `loader.o` | 31,511 | `3b6b675c0c1923b522cfa88e9446efbaf864f6352070fe7a72ae85eaea04cfbe` | equal / equal |
| `kernel.development.vzgeneric` | 11,510,928 | `fb26a5da5fabc44b75a94470116b82fd06c2c88cd092f6731737be41874288b8` | equal / equal |

Build wall times: `build1` 11:29:44–11:29:58Z (14 s, first/cold hdiutil call),
`build2` 11:30:02–11:30:06Z (4 s), `build3-mtime` measured 4.344 s
(11:30:12–11:30:16Z). Logs: `raw/build1.log`, `raw/build2.log`,
`raw/build3-mtime.log`, `raw/build3-mtime-timing.txt`, `raw/repro-hashes.json`.

## 3. Content manifest v1 equality

Commands: `python3 ref/content-manifest.py {tree|hfs|esp} <artifact> --output …`,
`python3 ref/content-manifest.py file <file> --normalize {macho|pe-coff} --output …`
for all three builds. All manifest JSON documents are byte-identical across
builds (`raw/manifests/`, `raw/manifest-equality.json`):

| Manifest | Entries | Canonical doc bytes | Digest = SHA-256(canonical doc) | Equal across 3 builds |
|---|---:|---:|---|---|
| root tree (`tree`) | 407 | 60,980 | `ecb624840ccca0a0fbd835178bb30da0f884dd1001abe0b940ee344942f3baf5` | yes |
| HFS root (`hfs`) | 407 | 61,002 | `120bbfb432aca3eda9b155f60ad776614a5662bc07e5abaae1f970204e926ff7` | yes |
| ESP image (`esp`) | 5 | 878 | `b64e9b62a24e416b111b33477843755b314a8ec6b5be34518fd7fe82f5a1e3b1` | yes |
| kernel (`file --normalize macho`) | 1 | 255 | `0b4f112bd2b8638492ab2a11d90506c2ac0cdfd2900bc58fe4e5c8a37e02b2e5` | yes |
| loader (`file --normalize pe-coff`) | 1 | 249 | `6af83e9bfc816fd53a9688c2a6a358771e92d8af4adc9038d647faeeb7ba9716` | yes |

These digests match inv-repro's reference values (`ecb62484…`, `120bbfb4…`,
`b64e9b62…`, `0b4f112b…`, `6af83e9b…`).

Root-tree vs HFS manifest comparison (`raw/tree-vs-hfs-manifest-diff.json`):
407 entries each, no paths only in one side, and all types/sizes/content hashes
equal. Only two mode differences exist: `tmp` and `var/tmp` are `1755` in the
tree but `0755` in the HFS image. This is the known inv-repro sticky-bit
discrepancy; it is not silently ignored and remains a manifest-policy/builder
follow-up.

## 4. GPT / FAT geometry and backup GPT consistency

`python3 ref/determinize.py check-esp work/build{1,2,3-mtime}/esp.img` returned
`OK` for all three (`raw/check-esp-build*.txt`).

`python3 ref/validate-image.py work/<b>/esp.img --efi … --kernel … --hfs …`
passed **85/85 checks** for each of the three builds
(`raw/validate-build{1,2,3-mtime}.json`). Key facts (all three images identical
SHA, so geometry identical):

- Image 64,000,000 B = 125,000 × 512 B sectors. Protective MBR: type `0xEE`,
  start LBA 1, size 124,999 sectors, boot flag 0, CHS `feffff`/`feffff`,
  signature `0x55AA`.
- Primary GPT header LBA 1 (`EFI PART`, rev `0x00010000`, header size 92):
  MyLBA 1, AlternateLBA 124,999, FirstUsableLBA 34, LastUsableLBA 124,966,
  entries LBA 2, 128 × 128-byte entries, disk GUID
  `dfd545ece4ec7ad0c4f0654aa77b23b7`; header CRC `0x29f838bd` stored =
  calculated, entries CRC `0x1d7c3b5b` stored = calculated.
- Backup GPT header LBA 124,999: MyLBA 124,999, AlternateLBA 1, same usable
  range, entries LBA 124,967, same disk GUID, header CRC `0xb4bd0b63` stored =
  calculated, entries CRC `0x1d7c3b5b` stored = calculated. All header
  fields except CRC/MyLBA/AltLBA/EntriesLBA are identical to primary; the full
  primary and backup partition entry arrays are byte-identical.
- Partition 0: type GUID `28732ac11ff8d211ba4b00a0c93ec93b` (EFI System
  Partition) in **both** primary and backup arrays; unique GUID
  `4d5aed4f5ebcfeda25b25f31d408d6bf` equal in both; start LBA 40, last LBA
  124,959; attributes 0; name empty; entries 1–127 empty in both arrays.
- FAT16 at LBA 40: 512 B/sector, 4 sectors/cluster, 1 reserved sector, 2 FATs,
  512 root entries, total sectors 124,920, media `0xF0`, FAT size 122 sectors,
  spt 32 / heads 16, hidden 0 / total32 124,920, extended signature `0x29`,
  serial `80286eec`, label `EFI`, type `FAT16`, boot signature `0x55AA`.
  Data start sector 277, cluster size 2048 B, cluster count 31,160 (valid
  FAT16); both FAT copies byte-identical; `FAT[0]=0xFFF0`, `FAT[1]=0xFFFF`.
  Chains: EFI dir cluster 2, BOOT dir cluster 3, `BOOTAA64.EFI` cluster 4 (8
  clusters), `KERNEL.MACHO` cluster 12 (5,621 clusters, LFN + short alias
  `KERNEL~1.MAC` with valid LFN checksum), `ROOT.HFS` cluster 5633 (8,192
  clusters). No `0xE5` deleted entries, no AppleDouble/`.fseventsd`/Spotlight/
  Trashes entries; payload bytes extracted from FAT match build inputs exactly
  (`BOOTAA64.EFI` 73a42b97…, `KERNEL.MACHO` fb26a5da…, `ROOT.HFS` 51e215d6…).

**Backup GPT consistency of original B1 vs deterministic builder.** Re-running
`check-esp` on the read-only Phase 0 B1 images returned
`PROBLEMS: partition 0: primary/backup type or unique GUID differ` for both
(`raw/original-b1-check-esp.txt`). Direct parsing (`raw/original-b1-gpt-detail.json`):
Phase 0 build1 and build2 have primary type GUID `28732ac1…` (ESP) but backup
type GUID `a2a0d0ebe5b9334487c068b6b72699c7` (Microsoft Basic Data); the
primary/backup entry arrays differ (`entries_arrays_equal: false`), while each
header/array CRC is internally consistent with its own content. The
deterministic builder writes ESP type GUID to both arrays, identical arrays,
and valid CRCs for both headers, so `check-esp` is `OK`.

## 5. Host-side fsck / mount validation

Full log: `raw/host-build1/` and `raw/host-validation-build1.json`
(`validate-host.py`, build1; all three images are byte-identical so results
apply to all).

- `hdiutil attach -nobrowse -readonly -nomount -imagekey diskimage-class=CRawDiskImage work/build1/esp.img`
  succeeded (device `/dev/disk9`); `diskutil list /dev/disk9`:
  `GUID_partition_scheme` 64.0 MB + `EFI EFI` 64.0 MB.
- `/sbin/fsck_msdos -n /dev/disk9s1` rc **0**:
  `Warning: 5 files, 34674 KiB free (17337 clusters)` (phases 1–3 clean).
- `diskutil mount readOnly /dev/disk9s1` mounted `/Volumes/EFI` with exactly
  `EFI`, `EFI/BOOT`, `EFI/BOOT/BOOTAA64.EFI`, `EFI/BOOT/KERNEL.MACHO`,
  `EFI/BOOT/ROOT.HFS`; all three payload SHA-256 values equal the built inputs;
  no `._*`, `.DS_Store`, `.fseventsd`, `.Spotlight-V100`, `.Trashes`, or
  `.TemporaryItems` entries.
- `hdiutil attach -nobrowse -readonly -imagekey diskimage-class=CRawDiskImage work/build1/root.hfs`
  mounted `/Volumes/XNURoot`; `diff -qr work/build1/root-tree /Volumes/XNURoot`
  returned rc 0 with empty output; no stray host metadata files.
- Image hashes before/after attach/fsck/mount were unchanged for both
  `esp.img` and `root.hfs`.
- `fsck_hfs -n work/build1/root.hfs` on the regular file failed as expected:
  rc 8, `Can't get device block size (Inappropriate ioctl for device)`
  (`raw/hfs-fsck-regular-file.log`); HFS validity was checked by read-only
  mount + diff and manifest equality.
- `hdiutil`/`diskutil` emit deprecation warnings; logged in `raw/host-build1/*.log`.

## 6. VZ boot test (fresh vars copy per boot)

Harness: `ref/run-vz.py` boots
`vzprobe <fresh-copy-esp.img> <fresh-copy-vars.bin> 90`, waits for `darwin# `,
optionally sends `<cmd>; echo __MU_RC=$?\r`, and records raw serial bytes,
timings, image/vars hashes, and load. `ref/run-suite.py` runs the 11 Phase 0
mandatory commands, each on a fresh disposable copy, plus 5 timed boots.

Quick smoke (`raw/vz/quickboot/`): `/bin/ls /usr/libexec` exit 0 in 2.3835 s
including boot; output listed all 17 entries (`console-probe`, `pty-probe`,
`session-test.sh`, etc.). Serial log shows loader banner `LOADER: entering XNU
kernel`, `XNU-EARLY-BOUNDARY-OK`, kernel `Darwin Kernel Version 27.3.0 …
-dirty`, `hfs: mounted XNURoot on device b(1, 0)`, `init: startup PASS`, then
the prompt. The deterministic `BOOTAA64.EFI` (timestamp 0) boots under VZ EFI.

Baseline suite (`raw/suite-results.json`, serial logs in `raw/vz/suite/<name>/`):
11/11 passed, all exit code 0, all expected substrings present.

| Command | Exit | Boot s | Cmd s | Result output (tail) |
|---|---:|---:|---:|---|
| `/bin/ls /usr/libexec` | 0 | 2.3533 | 0.0225 | 17 entries listed |
| `/usr/libexec/console-probe` | 0 | 2.3560 | 0.0193 | `CONSOLE stderr PASS`; `CONSOLE probe PASS: …` |
| `/usr/libexec/pty-probe` | 0 | 2.3554 | 0.0173 | `PTY_DEVICE /dev/ttys000`; `PTY_OUTPUT PTY_CHILD_OK`; `PTY PASS` |
| `/usr/libexec/socket-probe` | 0 | 2.3356 | 0.0159 | `SOCKETPAIR PASS`; `PATHNAME PASS` |
| `/usr/libexec/rights-probe` | 0 | 2.3517 | 0.0185 | `RIGHTS PASS` |
| `/usr/libexec/select-probe` | 0 | 2.3514 | 0.0095 | `SEL2 accept afd=5`; `SEL2 PASS` |
| `/usr/libexec/kevent-probe` | 0 | 2.3454 | 0.0162 | `KEV accept afd=6`; `KEV PASS` |
| `/usr/libexec/ipc-probe` | 0 | 2.3447 | 0.0083 | `IPC PASS` |
| `/usr/libexec/random-probe` | 0 | 2.3575 | 0.0296 | `RANDOM APIs PASS: …` |
| `/bin/sh /usr/libexec/shell-commands-test.sh` | 0 | 2.3545 | 0.0502 | `COMMANDS PASS: 15 standalone utilities, …` |
| `/bin/sh /usr/libexec/session-test.sh` | 0 | 2.3692 | 0.0764 | `SESSION workflow PASS: …` |

Timed boots (`raw/timed-boots.json`, 5 samples, fresh image+`vars.bin` each):

- samples: 2.3861, 2.3719, 2.3738, 2.3657, 2.3523 s
- min 2.3523 / max 2.3861 / mean **2.3700** / p50 **2.3719** / stdev 0.0123 s
- Phase 0 probe baseline: mean 2.3661 s, p50 2.3679 s (difference ~0.004 s,
  within shared-host load variation). Host load before/after each run recorded
  in `raw/timed-boots.json` (shared host load ~2.8–4.9).
- Every boot (17 total: 1 quick + 11 suite + 5 timed) reached `darwin#`;
  image SHA-256 was unchanged after every boot; `vars.bin` mutated from
  `999d6b5d…` to the same `fbc77712…` on every boot (fresh copy required).

## 7. Failures / blockers / residual limitations

1. **No blocking failure** — all requested gates pass on this host.
2. **Sticky-bit mode discrepancy remains** — `tmp` and `var/tmp` are `1755` in
   the root tree but `0755` inside `root.hfs` (HFS manifest vs tree manifest).
   Paths/types/sizes/content match; fix or explicitly record the normalization
   policy.
3. **Kernel not rebuilt** — prebuilt `-dirty` fixture
   `fb26a5da…`; normalized Mach-O manifest equality (not raw byte determinism)
   is the kernel claim.
4. **HFS determinism depends on host hdiutil behavior** — deprecated
   `hdiutil create` allocation/B-tree layout; proven on this host (macOS 27.3,
   Apple clang 21.0.0, LLD 23.1.7) across 3 builds incl. mtime-varied; no
   cross-host/cross-OS claim. `SOURCE_DATE_EPOCH` is still ignored by hdiutil
   (inv-repro finding); deterministic post-patch handles metadata.
5. **`fsck_hfs` on regular file unavailable** (rc 8, ioctl error); HFS validity
   asserted via read-only mount + `diff -qr` (empty) and manifest equality.
6. **Deprecated hdiutil/diskutil warnings** logged; host was shared/loaded, so
   timings are not from an idle machine.
7. **Original Phase 0 B1 backup GPT inconsistency** confirmed (see §4); fixed by
   the deterministic builder (`check-esp OK`, primary/backup arrays equal).

## 8. Acceptance assessment (Phase 2 wrapper gate from inv-repro)

| Criterion | Result |
|---|---|
| ≥2 clean builds in different directories/times + 1 mtime-altered build yield identical `root.hfs`, `esp.img`, `loader.o`, `BOOTAA64.EFI` | PASS (3 builds) |
| Content manifest v1 equality (tree, HFS, ESP, kernel normalized; plus loader) | PASS |
| `check-esp OK` | PASS (all 3) |
| `fsck_msdos -n` rc 0 | PASS |
| Read-only mount payload equality | PASS |
| HFS mount / tree diff empty | PASS |
| VZ boot smoke with fresh `vars.bin` | PASS (darwin# prompt; 11/11 suite pass; timed mean 2.370 s) |
| Backup GPT primary/backup consistency | PASS (arrays equal, ESP type both, CRCs valid) |

## 9. Artifact index (all under `/Users/sein/Code/phase15-repro/`)

- `REPORT.md` — this report.
- `results.json` — structured aggregate of all results/hashes/timings.
- `SHA256SUMS` — checksums for deliverables/evidence/build outputs.
- `ref/` — unchanged inv-repro reference scripts (`build-deterministic-full.sh`,
  `build-esp.py`, `content-manifest.py`, `determinize.py`, `root-image.py`,
  `verify-manifests.sh`) plus added harness/validators (`run-vz.py`,
  `run-suite.py`, `validate-image.py`, `validate-host.py`); hashes in
  `raw/ref-sha256.txt`.
- `raw/build{1,2,3-mtime}.log`, `raw/repro-hashes.json`,
  `raw/build-timings.txt`, `raw/build3-mtime-timing.txt`.
- `raw/manifests/build{1,2,3-mtime}/` — canonical manifest v1 JSON + summaries;
  `raw/manifest-equality.json`, `raw/tree-vs-hfs-manifest-diff.json`.
- `raw/validate-build{1,2,3-mtime}.json`, `raw/check-esp-build*.txt`,
  `raw/original-b1-check-esp.txt`, `raw/original-b1-gpt-detail.json`.
- `raw/host-validation-build1.json`, `raw/host-build1/` (attach/fsck/mount/diff
  logs), `raw/hfs-fsck-regular-file.log`.
- `raw/suite-results.json`, `raw/timed-boots.json`, `raw/vz/quickboot/`,
  `raw/vz/suite/*/`, `raw/vz/timed/*/` — serial/stderr/stdout/result logs.
- `raw/commands.txt` — exact commands; `raw/input-hashes.txt`,
  `raw/phase0-input-hashes.txt`, `raw/host-info.txt`.
- `raw/canonical-darwin-micro-status-{before,after}.txt`,
  `raw/canonical-darwin9-research-status-{before,after}.txt`,
  `raw/canonical-darwin-micro-head*.txt`.
- `work/build1`, `work/build2`, `work/build3-mtime` — clean build dirs and
  candidate images (`work/build1/esp.img` is the boot-tested image);
  `work/mtime-source-tree`.
