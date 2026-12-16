# Phase 1.5 consolidated Darwin/µ image

Date: 2026-12-16 (EST). This document records the single consolidated
deterministic image built from the promoted Phase 1.5 components: serial
PA/FIFO fixes, guest utilities + terminfo, pinned tmux 3.8a kqueue, and the
hardened core guest port. No `sudo`, firmware, physical disk, live Hermes
state, GUI, `virtio-blk`, or multi-principal behavior was touched.

## Bottom line

- Canonical image updated to `/Users/sein/Code/darwin-micro/build/darwin-mu-vz.img`:
  **64,000,000 B**, SHA-256
  `89b8c7e428124f176c3b86d3b053cab4d33a5574d78f6ed228efdb4a9e4a41c8`.
- Three builds from identical inputs (build 1, build 2, and an mtime-varied
  build 3) produced byte-identical `root.hfs`, `esp.img`, `BOOTAA64.EFI`,
  `loader.o`, and kernel, with identical canonical manifest v1 digests.
- Booted final image passes baseline probes **11/11** (mean boot to prompt
  **2.3327 s** over five timed boots), terminal shell checks **13/13**, tmux
  foreground `new-session -d` in **0.0320–0.0341 s** with panes/capture/kill,
  and the complete offline d9 workflow in **2.18 s** (13 events; final verify
  `ok=true`; torn-tail, corruption, copied-store, and lock recovery observed).
- Sustained bounded-input gate completed in one VM: status **pass** — 12,000 writes, 1,204,800 host→guest bytes, 1920.861 s first-write→post-gate (receipt at 1920.848 s), min actual write gap 0.050019 s, exact stream/re-read file SHA-256 `ba617723cc06bd85391d3ca0e43128adfd661e8487767ebf9e514bbde4933cc3` (received=expected=1204800, write_errors=0, read_errors=0).
- Rollback image is unchanged: `build/rollback/darwin-mu-vz-a0ad856.img`
  SHA-256 `a5c606165cb32427027eec71f9121f968ffb55f382d5d11649499a51b0fe62d5`
  (tag `rollback-pre-phase15-a0ad856`).
- Human acceptance has **NOT** been performed; see
  `docs/human-acceptance-phase15.md`. Direct interactive tmux attach on the
  serial console stalled in the harness and is not claimed; the PTY
  attach/detach path passed on a derived test image with the prior helper.

## Assembled root tree

Root tree staging is archived in `~/Archive/Code/phase15-final-image.tar.zst`
at `artifacts/root-tree` (a copy of `~/Archive/Code/phase15-guest.tar.zst`
at `darwin-mu/build/root/console-tree` with the following changes; modes
preserved, 433 public entries):

| Path | Action | Bytes | SHA-256 |
|---|---|---:|---|
| `opt/homebrew/bin/tmux` | replaced with pinned 3.8a kqueue binary (mode 0755); `/bin/tmux -> ../opt/homebrew/bin/tmux` preserved | 1,244,296 | `8938eb3c60ee66f4a7aba78afe5c2cd26f27813ef0a57f4b68a9912080aa2ea8` |
| `usr/libexec/d9` | hardened core guest port built from `phase1-core` `e220db1` via `build-guest.sh d9` (mode 0755) | 117,328 | `346f9938e2817554efd3c15fe6be620ed13c2e35df0e79d4f94617bfd92b3ac5` |
| `usr/libexec/d9-guest-workflow.sh` | `guest-workflow.sh` with `D9=/usr/libexec/d9` (only diff), mode 0755 | 5,317 | `717876dbd6fbec785d93c08d287ef381edc4548efa01da8fe7f5db801f710349` |
| `usr/libexec/serial-gate-fixture` | serial gate fixture from phase15-serial build (mode 0755) | 36,304 | `5276d97ef303a2b6745fa1645cbb55cc74d0069d811e161f3740737961e6d7a8` |

Dylib closure (no new closure):

- tmux: `/opt/homebrew/opt/{utf8proc,ncurses,libevent,jemalloc}/lib/...`,
  `/usr/lib/libSystem.B.dylib`, `/usr/lib/libresolv.9.dylib` — all present in
  the root tree.
- d9 and `serial-gate-fixture`: `/usr/lib/libSystem.B.dylib` only.
- d9 symbol audit: 29 external symbols emitted by the linked binary, all 29
  resolved against the runtime export lists, 0 missing. The prior port report
  listed 30 including `_gettimeofday`; `d9p_now_ms` is dead-stripped because
  the CLI does not reference it, so `gettimeofday` is not in the final link.
  `evidence/d9-symbol-audit.txt` has the per-symbol list.
- `d9` is an `-Os -g` cross-build; changing the source checkout path can move
  embedded debug strings and change its binary hash. The hash above is the one
  actually staged in the consolidated image.

## Deterministic build recipe

`scripts/deterministic/build-deterministic-full.sh` previously hardcoded a
16 MiB root. It now accepts `--root-size SIZE` or `ROOT_SIZE` (default `16m`)
and passes it to `root-image.py`; `--help` was updated. No other build step
changed. The canonical command used (build 1; builds 2 and 3 differ only in
build dir and mtime-varied input paths):

```sh
cd ~/Code/darwin-micro
# Extract the archived Phase 1.5 workspaces into a scratch directory first:
#   mkdir -p /tmp/phase15
#   tar --zstd -xf ~/Archive/Code/phase15-final-image.tar.zst -C /tmp/phase15
#   tar --zstd -xf ~/Archive/Code/phase15-serial.tar.zst -C /tmp/phase15
scripts/deterministic/build-deterministic-full.sh \
  --build-dir /tmp/phase15/phase15-final-image/artifacts/build1 \
  --root-tree /tmp/phase15/phase15-final-image/artifacts/root-tree \
  --kernel /tmp/phase15/phase15-serial/darwin-mu/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric \
  --loader /Users/sein/Code/darwin-micro/probes/xnu-early/loader.c \
  --root-size 32m
```

Build 3 copied the assembled tree, varied every tree entry's mtime with a
fixed-seed Python `os.utime` pass (root mtime also varied), and touched copies
of the kernel and `loader.c` to 2001-03-04 05:06 before running the same
recipe. All other inputs were identical. Evidence: `artifacts/build{1,2,3-mtime}`,
`logs/build{1,2,3-mtime}.log`.

## Determinism and content identity

### Artifact hashes (identical in all three builds)

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `root.hfs` (32 MiB, 4096-byte allocation blocks) | 33,554,432 | `170c96fd95932090c753509f0a4fa1e4120494d610f859873a41e1e8c6f4d119` |
| `esp.img` (GPT + FAT16 ESP) | 64,000,000 | `89b8c7e428124f176c3b86d3b053cab4d33a5574d78f6ed228efdb4a9e4a41c8` |
| `BOOTAA64.EFI` | 15,872 | `73a42b978f7d6f73bb34303524b64ba25d619ef5388b8ac7810702e40e5d619f` |
| `loader.o` | 31,511 | `3b6b675c0c1923b522cfa88e9446efbaf864f6352070fe7a72ae85eaea04cfbe` |
| kernel (`kernel.development.vzgeneric`) | 11,511,000 | `111d155e9915120a8cbe7972f41c9eeb868d682f7da691c5d18e03213d45943a` |

ESP payload layout (from `artifacts/build1/logs/esp-builder.json`):
`BOOTAA64.EFI` 15,872 B, `KERNEL.MACHO` 11,511,000 B, `ROOT.HFS` 33,554,432 B;
disk GUID `dfd545ece4ec7ad0c4f0654aa77b23b7`, partition GUID
`4d5aed4f5ebcfeda25b25f31d408d6bf`, FAT serial `80286eec`.

### Canonical manifest v1 digests (identical in all three builds)

| Manifest | Digest |
|---|---|
| tree | `7236f7f3ee10d5d0ac7949b8072017ec60b67818782dbbe88a57ce40583f704b` |
| hfs | `3694bf8419e92c7a4d4c32e89975f7f590d1d654e1c0ab885c7af661570b2642` |
| kernel | `b4db42234a6ba793bc1ca1c171c58df735cb800e0a97500b1c11a04159549acf` |
| loader | `6af83e9bfc816fd53a9688c2a6a358771e92d8af4adc9038d647faeeb7ba9716` |
| esp | `9f1cb5cc40a0e4d4df1f8a7b0d106a4bf5998948811ae71d7ced4d8ba47a5752` |

### Modes, structure, and host validation

- `check-mode-equality.py`: `entries_equal: true`, 433/433 tree and HFS
  entries, 0 diffs. Sticky entries match: `tmp` and `var/tmp` are `1777`
  (`drwxrwxrwt`) in both tree and HFS. The HFS post-pass changed 2 mode fields
  from `0777` to `1777` (and 436 catalog records total, including file-type
  bits); tree root mode is `0755`. Evidence: `evidence/build1/mode-equality.json`,
  `artifacts/build1/logs/hfs-patch.json`.
- `determinize.py check-esp`: `OK`.
- `validate-image.py`: **85/85** checks passed, `problems: []` (protective MBR,
  primary/backup GPT headers and entry arrays, FAT16 geometry/dual FAT/payload
  chains, payload hashes; 125,000 sectors, 124,920-sector partition).
- `validate-host.py`: `all_pass: true`, `problems: []`; `fsck_msdos -n` rc 0
  (`Warning: 5 files, 18290 KiB free (9145 clusters)`); read-only ESP and HFS
  mounts succeeded; payload hashes matched; HFS tree diff rc 0; no forbidden
  host files (AppleDouble etc.); image and HFS unchanged before/after.
  Evidence: `evidence/build1/validate-host.json`, `evidence/build1/host/`.

## Boot and guest verification on the final image

All runs use disposable copies of `/Users/sein/Code/darwin-micro/build/darwin-mu-vz.img`
and a fresh copy of `host/vzprobe/vars.bin`; the canonical image SHA-256 was
`89b8c7e4…` before and after all verification.

### Baseline suite (11/11)

`python3 scripts/deterministic/run-suite.py --image build/darwin-mu-vz.img
--outdir evidence/boot-suite ...`: **11/11 passed** (`ls`, console, pty, socket,
rights, select, kevent, ipc, random, shell-commands, session). Five timed boots:
2.3337, 2.3317, 2.3319, 2.3334, 2.3328 s (mean 2.3327 s). Evidence:
`evidence/boot-suite/results.json`, `timed.json`, `suite/*/serial.log`.

### Terminal shell and utilities

`evidence/shell/results.json`: **13/13** checks passed. Prompt echo; stdin/stdout
are TTYs; `/tmp` and `/var/tmp` `drwxrwxrwt`; terminfo entries
`tmux-256color`, `screen`, `screen-256color` and the ncurses Cellar symlink
present; `sha256sum` of `abc` matches
`ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad`;
`base64` gives `YWJj`; `cksum` gives `1219131554 4`; `od`, `cmp`, `zsh`, job
control, and all four new `/usr/libexec` tools present. The root has no `tty`
utility; TTY-ness is checked with `[ -t 0 ]`.

### tmux 3.8a

`evidence/tmux/results.json` — all functional checks passed:

- `tmux -V`: `tmux 3.8a`.
- Foreground `tmux -L fg new-session -d -s x /bin/sh` (`rc=0`, timeout false)
  in **0.0320–0.0341 s** over 3 trials (all < 1 s); shell `jobs` output empty.
- Background client `&`: `jobs -l` reports `[1] + done`; `tmux -L bg ls`
  shows `y: 1 windows`; pane background job writes `BGOK`.
- Split window, `list-panes` yields `%0` and `%1`; `capture-pane` returns
  `HELLO`; `kill-server` succeeds; post-kill `ls` reports
  `no server running on /tmp/tmux-0/cap`.
- Non-attach tmux clients use stdio redirection on this serial TTY; foreground
  `new-session` is unredirected.
- **Direct interactive attach on the serial console was attempted and
  stalled** (command echo only, no client drawing, no prompt return); the
  harness recorded this and does not claim it passed. Interactive PTY
  attach/detach was instead verified on a **derived test image** (consolidated
  root tree plus prior `/usr/libexec/tmux-pty-test` helper
  `aa01604b…` and a `tmux-src -> tmux` symlink): helper returns
  `PTY_OK`, `TPTY ok=1 status=0`; session `t` persists; `capture-pane` shows
  `PTY_OK`; `kill-server` works. Derived image `root.hfs`
  `4c716a4d9b0c4c5f55a1ea21c9e0519115477bd7d1969725714b20acecd4b507`,
  `esp.img` `6848bbfb271574f4729f9e5ca510ab4a5cd073a94808c579f11dd49f57eef12a`.
  Evidence: `evidence/pty/results.json`. This is supplementary, not a claim
  about the canonical root's direct-console attach.

### d9 offline workflow and recovery

`evidence/d9/results.json` (raw serial `evidence/d9/workflow.raw`, 21,896 B) —
**all 20 checks passed**; command
`/bin/sh /usr/libexec/d9-guest-workflow.sh`, rc 0, **2.18 s**:

- init, actor/space add and membership, CAS put/dedupe/get/verify
  (CAS hash `3ca18fb072324f4ccc1cf90adf3d9bb8c26f53c5608f218d44ef122a39c71912`),
  owner record add/list/show, default-deny (rc 1), grants, obligation add,
  approval request, self-approval denial, owner approval, gate allow, record
  commit with approval, and idempotent retry (`idempotent_replay: true`,
  same `rec-12`, no duplicate event).
- Obligation transition to `done` with record evidence; final `verify`
  `{"type":"verify","ok":"true","events":"13",...}`; `WF COMPLETE`.
- Cross-process lock: `lock-hold --ms 2000` prints
  `type=lock ok=true held_ms=2000`; concurrent `status` rc 1 with
  `steward lock busy`; status succeeds afterward.
- Copied store `/tmp/d9store-copy`: fresh-process `verify` `ok=true`,
  `events=13`, same `last_hash`
  `a2c547fc12f3a82507871bcfde74afb5904d9c892ac15e7e84bbdfaaf196ed8a`.
- Torn tail `/tmp/d9crash`: first `verify` `ok=true` with
  `torn_tail_truncated: 34`; second `verify` `ok=true` with
  `torn_tail_truncated: 0`.
- Corrupt committed CAS `/tmp/d9bad`: `verify` rc 1,
  `error: cas corruption: hash mismatch for af0ec5e…` (refuses corruption).
- Post-run probes on the live store and repair copy all returned `ok:true`.

## Sustained input gate (final image, one VM)

Command (workspace-local copy of the Phase 1.5 gate script with an explicit
actual-gap floor added; one VM; disposable image and fresh vars copies):

```sh
# After extracting ~/Archive/Code/phase15-final-image.tar.zst to /tmp/phase15:
cd /tmp/phase15/phase15-final-image
python3 scripts/sustained_gate.py --run-name sustained-gate \
  --image /Users/sein/Code/darwin-micro/build/darwin-mu-vz.img \
  --writes 12000 --interval 0.16 --burst-every 500 --burst-size 300 \
  --base-size 100 --lifetime 2400 --min-gap 0.05
```

Result: **pass**, all 16 checks true.

| Measurement | Value |
|---|---|
| Host writes sent | 12,000 |
| Host→guest bytes sent | 1,204,800 |
| Write sizes | 100 B, with 300 B every 500th write; max 300 B (≤1,024 B) |
| Actual inter-write gap | min **0.050019 s**, median 0.163938 s, max 0.309960 s (all ≥0.05 s) |
| First write → fixture receipt | 1920.848 s |
| First write → post-gate shell healthy | **1920.861 s** (>1,800 s) |
| VM elapsed (spawn → end) | 1923.217 s |
| Guest receipt | `received=1204800 expected=1204800 file_bytes=1204800 write_errors=0 read_errors=0 termios_ok=1` |
| Stream SHA-256 | `ba617723cc06bd85391d3ca0e43128adfd661e8487767ebf9e514bbde4933cc3` |
| Re-read `/tmp/gate-received.bin` SHA-256 | `ba617723cc06bd85391d3ca0e43128adfd661e8487767ebf9e514bbde4933cc3` |
| Host-computed expected SHA-256 | `ba617723cc06bd85391d3ca0e43128adfd661e8487767ebf9e514bbde4933cc3` |
| Post-gate command / prompt return | `post_gate_command_ok=True` |
| Disposable image unchanged | true (before/after `89b8c7e428124f176c3b86d3b053cab4d33a5574d78f6ed228efdb4a9e4a41c8`) |
| Fixture / raw logs | `logs/sustained-gate.serial.raw`, `logs/sustained-gate.serial.events.jsonl`, `logs/sustained-gate.writes.jsonl` |

The submitted stream is deterministic (`byte(i) = (i*73 + (i>>8)*29 + 17) & 0xff`)
and the receipt's stream and re-read-file digests both equal the host's
independently computed digest `ba617723cc06bd85391d3ca0e43128adfd661e8487767ebf9e514bbde4933cc3`; zero guest read/write errors and
termios_ok=1. The post-gate `echo POST_GATE_OK` command returned to the shell
prompt.

An initial attempt with the inherited catch-up schedule was stopped after
about 2,100 writes because a delayed write was followed by a catch-up write
with only a 0.0105 s actual gap, violating the ≥50 ms spacing requirement. That
run was not counted and is preserved under
`logs/sustained-gate-aborted-pregap/`; the rerun above hard-enforces a ≥0.05 s
gap between actual host writes (and still 0.16 s planned pacing).

## Canonical image and rollback

```sh
cp /tmp/phase15/phase15-final-image/artifacts/build1/esp.img \
   /Users/sein/Code/darwin-micro/build/darwin-mu-vz.img
```

Canonical image hash after copy and after all disposable boots:
`89b8c7e428124f176c3b86d3b053cab4d33a5574d78f6ed228efdb4a9e4a41c8`.

Rollback (backup untouched; tag `rollback-pre-phase15-a0ad856`,
`build/rollback/darwin-mu-vz-a0ad856.img` 64,000,000 B, SHA-256
`a5c606165cb32427027eec71f9121f968ffb55f382d5d11649499a51b0fe62d5`):

```sh
cp /Users/sein/Code/darwin-micro/build/rollback/darwin-mu-vz-a0ad856.img \
   /Users/sein/Code/darwin-micro/build/darwin-mu-vz.img
```

The pre-Phase-1.5 rollback backup was verified by hash before the copy and was
not modified. Research acceptance tag `phase1-accepted-e00c4fd` and branch
`phase1-core` `e220db1` are unchanged.

## Remaining limits and non-claims

- Cooperative single-core polling serial driver (`has_irq = false`); no new
  interrupt path. Host VZ serial attachment still caps a single write at
  1,024 B; sustained input requires ≤1,024 B chunks with ≥50 ms spacing.
- Root is volatile RAM-backed HFS+; no durable/reboot-persistent storage, no
  `virtio-blk`, no GUI, no network/service stack, no guest compiler, no new
  dylib closure, no multi-principal work.
- Determinism is host-scoped (macOS 27.3 (26C62), Apple clang 21.0.0, Homebrew
  LLD 23.1.7, Python 3.9.6); no cross-host claim. `SOURCE_DATE_EPOCH` remains
  ignored by `hdiutil`; the `--modes-from-tree` pass is required.
- Direct tmux attach on the serial console is not verified and stalled in the
  harness; PTY attach/detach is verified only on a derived test image with the
  prior helper. Human acceptance must judge the real console behavior.
- Human acceptance has not been performed; do not mark this phase fully
  accepted on machine evidence alone.

## Evidence map

- Workspace: archived at `~/Archive/Code/phase15-final-image.tar.zst` — `REPORT.md`,
  `results.json`, `SHA256SUMS`, `artifacts/` (assembled tree, three builds,
  derived PTY test image), `evidence/` (build, boot suite, shell, tmux, d9,
  pty), `logs/` (build logs, gate raw serial/events/writes, test logs),
  `scripts/` (test drivers and gate copy).
- Canonical docs/scripts: `docs/phase15-consolidated-image.md`,
  `docs/human-acceptance-phase15.md`, `scripts/human-acceptance-phase15.sh`,
  and the `--root-size` update to
  `scripts/deterministic/build-deterministic-full.sh`.
- Raw serial logs are retained under `evidence/*/*.raw` (tmux, d9, shell,
  pty) and `evidence/boot-suite/suite/*/serial.log`.
