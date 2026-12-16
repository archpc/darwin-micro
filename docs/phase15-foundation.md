# Phase 1.5 foundation promotion

Date: 2026-12-16 (EST). This document records the canonical promotion of the
accepted Phase 1.5 workstreams into `darwin-micro` and `darwin9-research`
(`phase1-core`). No remote push was performed; live Hermes state, firmware,
physical disks, `sudo`, GUI/new primitives and `virtio-blk` work were untouched.
The canonical image `build/darwin-mu-vz.img` was not rebuilt or modified; the
next task builds the consolidated image from these units.

## Promotion map

| Workstream | Canonical files (darwin-micro main) | Commit |
|---|---|---|
| Serial RX fixes + bounded contract | `patches/pe_serial-rx-repost-pa.patch`, `patches/pe_serial-rx-fifo-no-drop.patch`, `patches/pe_serial-rx-combined.diff`, `docs/serial-contract.md` | `6a2a00c` |
| Guest usability utilities + terminfo | `support/session-build.py`, `support/console-build.py`, `support/console.mk`, `userspace/{sha256sum,base64,cmp,fsinfo,guest_freopen}.c`, `docs/guest-usability.md` | `76b63d2` |
| tmux stable 3.8a | `scripts/build-tmux.sh`, `patches/tmux-allow-kqueue-darwin.patch`, `docs/tmux-kqueue.md` | `bd505b1` |
| Deterministic image tooling | `scripts/deterministic/{build-deterministic-full.sh,content-manifest.py,determinize.py,build-esp.py,root-image.py,check-mode-equality.py,validate-image.py,validate-host.py,run-vz.py,run-suite.py}`, `docs/deterministic-images.md` | `dbb5088` |
| Core hardening + optional guest port | `darwin9-research` branch `phase1-core` fast-forwarded to `e220db1`; optional port at `phase1/src/port/darwin-mu` (no host default change) | `e220db1` |

The Phase 1.5 candidate artifacts remain read-only references in the archived
workspaces `~/Archive/Code/phase15-{serial,guest,tmux,repro-sticky}.tar.zst`.
Kernel source is
not tracked in `darwin-micro`; the serial patch files plus contract document
are the canonical units.

## Rollback preservation

| Item | Value |
|---|---|
| darwin-micro rollback tag | `rollback-pre-phase15-a0ad856` -> `a0ad856b6879161636b4b272e1da5a672cd6b872` (pre-promotion `main`) |
| Old image backup | `build/rollback/darwin-mu-vz-a0ad856.img`, 64,000,000 B, SHA-256 `a5c606165cb32427027eec71f9121f968ffb55f382d5d11649499a51b0fe62d5` |
| Canonical image (unchanged) | `build/darwin-mu-vz.img`, 64,000,000 B, SHA-256 `a5c606165cb32427027eec71f9121f968ffb55f382d5d11649499a51b0fe62d5` |
| Research acceptance tag | `phase1-accepted-e00c4fd` -> `e00c4fda057120f2913d24158ed9d7195b2c5f48` (kept on `darwin9-research`) |
| Reconciled core | `e220db11efa5dc8450382c19f3fc8ca569958a98` (`phase15-reconciled` and now `phase1-core`) |

## Serial bounded contract

- **Max single host write: 1,024 B**; **min chunk gap: 50 ms**. The macOS 27.3
  VZ `VZFileHandleSerialPortAttachment` silently drops bytes beyond 1,024 B in
  one host write; guest RX-ring enlargement did not move the boundary.
- A single write of 1,025 B or more is cleanly rejected by the controller
  before writing any bytes (`HostWriteTooLarge`); split transfers of up to
  8,192 B (e.g. 2×1,024, 4×1,024, 8×1,024, 16×256, ≤300 B chunks) pass with
  exact SHA-256 receipts. Gaps of 0/2/5 ms lost data; 10–50 ms passed, so the
  controller defaults to 50 ms.
- Sustained gate (bit-identical candidate components, so not rerun): 12,000
  host writes, 1,204,800 host→guest bytes, 1,919.915 s first-write→receipt,
  zero drops/errors; stream and re-read file SHA-256
  `ba617723cc06bd85391d3ca0e43128adfd661e8487767ebf9e514bbde4933cc3`.
- Candidate evidence: patched `pe_serial.c` SHA-256
  `352276ccf77411780b63f26286fe134e6cf571017320265434dace86afcad730`; kernel
  SHA-256 `111d155e9915120a8cbe7972f41c9eeb868d682f7da691c5d18e03213d45943a`;
  32 MiB-root candidate image SHA-256
  `c8a19401a5e45fe8a51c8295487ef9e99d90003e930b2efc9b14b0b01f38a0c6`.

## tmux stable 3.8a pin

- Official release archive `tmux-3.8a.tar.gz` (898,084 B), tag `3.8a` peeled
  commit `f07aba2f99e150d262f28844c2ccd6a8a34fb809`; archive SHA-256
  `fabf29af2d69e2760f3d07aed912f281907290a25ec4459e31e4b8cff154d0c9`.
- `patches/tmux-allow-kqueue-darwin.patch` updated/verified for 3.8a (two
  `setenv("EVENT_NOKQUEUE"/"EVENT_NOPOLL")` lines removed), SHA-256
  `89156174982afbd64e32b4b68c98d28566192094af5276bd5ed7215bb2a73046`.
- `scripts/build-tmux.sh` pins the archive digest, pins
  `PKG_CONFIG_PATH=/opt/homebrew/Cellar/ncurses/6.6/lib/pkgconfig`, checks the
  patch, verifies the binary hash and six-library closure, and does not need
  `install_name_tool` or `strip`.
- Tested binary `build/tmux-3.8a-kqueue`: 1,244,296 B, SHA-256
  `8938eb3c60ee66f4a7aba78afe5c2cd26f27813ef0a57f4b68a9912080aa2ea8`,
  reproduced on a clean rebuild. Foreground `new-session -d` completes in
  **0.034 s** on 16 MiB and 32 MiB roots; PTY attach/detach, panes,
  `capture-pane` and `kill-server` verified. Prior `next-3.9` provenance
  (commit `49a37d45…`, binary `09e5b459…`, 1,323,896 B) is retained in
  `docs/tmux-kqueue.md`.

## Deterministic image tooling

- Reusable tools live under `scripts/deterministic/`; defaults resolve to the
  canonical repository (`build/deterministic`, `build/root/console-tree`,
  `probes/xnu-early/loader.c`, `${KERNEL:-$HOME/Code/darwin-micro-work-vz/...}`)
  and can be overridden by CLI flags/env. No scratch paths are hardcoded.
- `build-deterministic-full.sh` builds `root.hfs` via `root-image.py`, then
  **requires** `determinize.py hfs --modes-from-tree <root-tree>` and
  `build-esp.py` for the GPT/FAT16 `esp.img`, then emits canonical content
  manifests v1.
- **Sticky/mode guarantee:** `hdiutil create -srcfolder` drops the sticky bit
  from `tmp` and `var/tmp` (`1755` -> `0755`). The `--modes-from-tree` pass
  patches all public HFS+ catalog `fileMode` fields plus the root folder from
  the source tree (preserving file-type bits), requiring identical path sets.
  Without that flag sticky bits are not preserved; with it all **407/407**
  public entries plus root match exactly (only 2 bytes changed from the prior
  deterministic image, both `0755 -> 1755` mode high bytes).
- Verified hashes (three clean/mtime-varied builds, byte-identical):
  `root.hfs` `49ea3426cea8271d3f456aa0fe07e24961af45b25ece89546c0617f1d67f14c6`
  (16,777,216 B), `esp.img`
  `d319fca799d0dee15eadcb79e5acaeec2aa9297ab4b332d63aa2866e2821075f`
  (64,000,000 B). `check-esp` OK, `validate-image.py` 85/85, host fsck/mount
  validation passed, and VZ boot/suite passed (11/11; `/tmp` and `/var/tmp`
  observed `drwxr-xr-t`). Host-scoped determinism (macOS 27.3, clang 21.0.0,
  LLD 23.1.7, Python 3.9.6); no cross-host claim.

## Guest utilities footprint

Promoted source changes build and stage `sha256sum`, `base64`, `cmp`, `cksum`,
`od` (`hexdump -> od`) and optional `fsinfo`, add `tmux-256color`, `screen` and
`screen-256color` terminfo entries, create the
`/opt/homebrew/Cellar/ncurses/6.6/share/terminfo -> /usr/share/terminfo`
Cellar symlink, and install the corresponding zsh completions. Candidate
16 MiB footprint delta: 17 new entries, **270,336 B / 66 HFS blocks** (1,064 ->
998 free 4 KiB blocks). Tool binary sizes/hashes and verification details are
in `docs/guest-usability.md`. The candidate's `support/root-overlay` fixture
bundle (Homebrew tmux baseline, dylibs, locale, retained probes) was **not**
promoted; `console-build.py` only stages it if a future overlay directory is
present. `diff`, `du`, `date`, `expr`, `tar` and `sync` remain absent; empty
`base64` emits 0 bytes instead of macOS's one newline.

## Core reconcile status

`darwin9-research` branch `phase1-core` was fast-forwarded from `e00c4fd` to
`e220db1` (`phase15-reconciled`; contains hardening `39274b8` and optional
Darwin/µ guest port `050d666`). Verification from the `phase1` worktree:
`make test` passed `TEST SUMMARY: pass=87 fail=0` and
`HARDENING SUMMARY label=native pass=131 fail=0`; candidate sanitize/fuzz
evidence remains in `phase1/reconciliation/` and `phase1/tests/evidence/`.
The optional guest port lives at `phase1/src/port/darwin-mu` (guest binary
117,680 B, SHA-256
`feab07654373132e347109bde744dfae11e121d2a1347760dab0ec77a259e2ee`); no host
default changed. Rust remains experimental/unpromoted.

## Verification record

- `git apply --check -p1` passed for all three Phase 1.5 guest support diffs;
  canonical `support/{session-build.py,console-build.py,console.mk}` are
  byte-identical to the candidate files after application.
- `python3 -m py_compile` passed for modified/new Python scripts; `bash -n`
  passed for `scripts/build-tmux.sh` and
  `scripts/deterministic/build-deterministic-full.sh`.
- Serial patches dry-run/applied in order to the pre-patch canonical XNU source
  (SHA `21ab5416…`) reproduce the verified patched `pe_serial.c` SHA `352276cc…`.
- tmux patch dry-run (`patch --dry-run -p1`) applied cleanly to the extracted
  official 3.8a archive.
- Core `make test` in `~/Code/darwin9-research` (branch `phase1-core`,
  `phase1/`): 87 + 131 checks passed, 0 failed.
- Working trees clean except pre-existing untracked artifacts from the retired
  Phase 1 worktree (historical `.gitignore`, preserved in the project archive).

## Remaining ceilings (unchanged)

- Cooperative single-core polling serial driver (`has_irq = false`); no new
  interrupt path.
- Volatile RAM-backed HFS+ root; no durable storage or `virtio-blk`.
- No GUI, no guest compiler/network/service stack, no new dylib closure.
- Host VZ serial attachment still caps single writes at 1,024 B.
- Kernel source not tracked in `darwin-micro`; patches + docs are canonical.
- Apple Container work remains isolated/experimental; no host default change.
