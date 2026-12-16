# Deterministic HFS/ESP image tooling

Reusable tooling promoted from the Phase 1.5 workstream 3 candidate into
`scripts/deterministic/`. It builds a byte-reproducible 16 MiB HFS+ root image
and 64,000,000 B GPT+FAT16 EFI System Partition image, and validates content
and metadata equality without host mounts (except the optional host-side
read-only validation script).

## Tools

- `build-deterministic-full.sh` — end-to-end recipe. Inputs are repository
  paths/arguments, with canonical defaults:
  - `--build-dir` / `BUILD_DIR`: `$ROOT/build/deterministic`
  - `--root-tree` / `ROOT_TREE`: `$ROOT/build/root/console-tree`
  - `--kernel` / `KERNEL`:
    `${KERNEL:-$HOME/Code/darwin-micro-work-vz/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric}`
  - `--loader` / `LOADER`: `$ROOT/probes/xnu-early/loader.c`
  - `--root-size` / `ROOT_SIZE`: `16m` by default; passed to `root-image.py`
    (`32m` was used for the consolidated Phase 1.5 image)
  - `LLD_LINK`: `/opt/homebrew/bin/lld-link`
- `root-image.py` — creates the raw page-aligned HFS+ root with `hdiutil`
  (defaults resolve to the canonical repository root: `build/root/tree` and
  `build/root/root.hfs`); adapts the Phase 1.5 copy only by resolving its
  repository root from `scripts/deterministic/`.
- `determinize.py` — post-processes HFS+ and ESP wrapper metadata deterministically.
  `hfs IMAGE --modes-from-tree DIR [--output OUT]` also rewrites every public
  HFS+ catalog `fileMode` from the source tree (preserving HFS file-type bits)
  and requires the HFS public path set to equal the tree path set.
- `content-manifest.py` — canonical content manifests v1 (`tree`, `file
  --normalize macho|pe-coff`, `hfs`, `efi`, `esp`).
- `build-esp.py` — pure deterministic GPT+FAT16 ESP builder (no host mounts;
  fixed GUIDs/serials/timestamps from a seed).
- `check-mode-equality.py` — verifies every content-manifest v1 field
  (path/type/mode/size/sha256/target) is identical between a tree and an HFS
  image and lists sticky-bit entries.
- `validate-image.py` — verifies GPT primary/backup headers, CRCs, entry arrays,
  FAT16 geometry/dual-FAT/payload chains and payload hashes.
- `validate-host.py` — optional read-only host validation (`fsck_msdos -n`,
  `hdiutil` read-only ESP/HFS mounts, payload/tree diff, stray metadata scan).
- `run-vz.py` / `run-suite.py` — disposable VZ boot helper and baseline suite.
  Paths resolve from the canonical repository root; override with `VZPROBE`
  and `VZPROBE_VARS`.

## Usage

```sh
# Build deterministic root.hfs, esp.img and manifests with canonical defaults.
scripts/deterministic/build-deterministic-full.sh

# Or specify inputs explicitly.
scripts/deterministic/build-deterministic-full.sh \
  --build-dir build/deterministic-check \
  --root-tree build/root/console-tree \
  --kernel "$HOME/Code/darwin-micro-work-vz/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric" \
  --loader probes/xnu-early/loader.c \
  --root-size 32m

# Verify mode equality (including sticky bits) and image structure.
python3 scripts/deterministic/check-mode-equality.py \
  --tree build/deterministic/root-tree --hfs build/deterministic/root.hfs
python3 scripts/deterministic/validate-image.py build/deterministic/esp.img \
  --efi build/deterministic/BOOTAA64.EFI \
  --kernel build/deterministic/kernel.development.vzgeneric \
  --hfs build/deterministic/root.hfs
```

## Sticky-bit / mode guarantee

`hdiutil create -srcfolder` preserves ordinary permission bits but drops the
sticky bit from directories: `tmp` and `var/tmp` became `0755` instead of
`1755` in the raw HFS+ image. The build recipe therefore **requires**
`determinize.py hfs --modes-from-tree <root-tree>` after `root-image.py`.
That pass patches the 16-bit `fileMode` field (`data_off + 42`, big-endian) in
every public HFS+ catalog record and the root folder, preserving file-type bits
(`(current & 0xF000) | tree_mode`). Without `--modes-from-tree`, sticky bits
are not guaranteed; with it, all 407 tree entries plus the root folder match
the source tree exactly (`tmp`/`var/tmp` `1755`).

## Verified deterministic results (Phase 1.5 candidate)

Three builds (`build1`, `build2`, and an mtime-varied `build3-mtime`) produced
identical hashes and byte-identical canonical manifests:

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `root.hfs` | 16,777,216 | `49ea3426cea8271d3f456aa0fe07e24961af45b25ece89546c0617f1d67f14c6` |
| `esp.img` | 64,000,000 | `d319fca799d0dee15eadcb79e5acaeec2aa9297ab4b332d63aa2866e2821075f` |
| `BOOTAA64.EFI` | 15,872 | `73a42b978f7d6f73bb34303524b64ba25d619ef5388b8ac7810702e40e5d619f` |
| `loader.o` | 31,511 | `3b6b675c0c1923b522cfa88e9446efbaf864f6352070fe7a72ae85eaea04cfbe` |
| kernel fixture | 11,510,928 | `fb26a5da5fabc44b75a94470116b82fd06c2c88cd092f6731737be41874288b8` |

The sticky-bit fix changed only 2 bytes from the previous deterministic
`root.hfs` (two catalog `fileMode` high bytes `0x41 -> 0x43`, i.e. `0755 ->
1755`); no content/allocation bytes changed. `root.hfs` `49ea3426…` and
`esp.img` `d319fca7…` were verified on the candidate. Mode equality passed
407/407 entries plus root (0 diffs); `check-esp` OK; `validate-image.py` 85/85
checks passed; host `fsck_msdos -n` rc 0, read-only ESP/HFS mount checks passed;
VZ boot reached `darwin#` (mean 2.3531 s over 5 timed boots), baseline suite
11/11 passed, guest `/tmp` and `/var/tmp` showed `drwxr-xr-t` (sticky bit).

## Limits

- Determinism is established on this host (macOS 27.3 (26C62), Apple clang
  21.0.0, Homebrew LLD 23.1.7, Python 3.9.6); no cross-host/OS claim.
- `SOURCE_DATE_EPOCH` is still ignored by `hdiutil`; the post-patch handles
  deterministic metadata. Keeping the tree's modes/content fixed and running
  the `--modes-from-tree` pass is required.
- `fsck_hfs -n` on a regular file is unavailable on macOS (ioctl error); HFS
  validity is checked by read-only mount diff plus catalog manifest/mode
  equality.
