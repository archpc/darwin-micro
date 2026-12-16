# Phase 1.5 consolidated image — workspace report

Date: 2026-12-16 (EST/UTC). Workspace:
`/Users/sein/Code/phase15-final-image`. Scope: build and install one
consolidated deterministic Darwin/µ image from the promoted Phase 1.5
components. No `sudo`, firmware, physical disk, live Hermes state, GUI,
`virtio-blk`, or multi-principal work. Component sources were read-only; the
d9 build was performed in a workspace copy of `phase1`.

## Outcome

| Item | Value |
|---|---|
| Canonical image | `/Users/sein/Code/darwin-micro/build/darwin-mu-vz.img`, 64,000,000 B |
| Canonical image SHA-256 | `89b8c7e428124f176c3b86d3b053cab4d33a5574d78f6ed228efdb4a9e4a41c8` |
| `root.hfs` | 33,554,432 B, SHA-256 `170c96fd95932090c753509f0a4fa1e4120494d610f859873a41e1e8c6f4d119` |
| `esp.img` | 64,000,000 B, SHA-256 `89b8c7e428124f176c3b86d3b053cab4d33a5574d78f6ed228efdb4a9e4a41c8` |
| `BOOTAA64.EFI` | 15,872 B, SHA-256 `73a42b978f7d6f73bb34303524b64ba25d619ef5388b8ac7810702e40e5d619f` |
| `loader.o` | 31,511 B, SHA-256 `3b6b675c0c1923b522cfa88e9446efbaf864f6352070fe7a72ae85eaea04cfbe` |
| kernel | 11,511,000 B, SHA-256 `111d155e9915120a8cbe7972f41c9eeb868d682f7da691c5d18e03213d45943a` |
| Rollback backup (untouched) | `build/rollback/darwin-mu-vz-a0ad856.img`, SHA-256 `a5c606165cb32427027eec71f9121f968ffb55f382d5d11649499a51b0fe62d5` |
| Human acceptance | **NOT performed**; procedure at `docs/human-acceptance-phase15.md` |

## 1. Root tree assembly

Inputs and actions (workspace `artifacts/root-tree`, 433 public entries,
`cp -Rp` from the guest candidate preserving modes):

| Path | Source/action | SHA-256 |
|---|---|---|
| `opt/homebrew/bin/tmux` | replaced with `/Users/sein/Code/phase15-tmux/build/tmux-3.8a-kqueue`, mode 0755 | `8938eb3c60ee66f4a7aba78afe5c2cd26f27813ef0a57f4b68a9912080aa2ea8` |
| `usr/libexec/d9` | built from workspace copy of `phase1` at `e220db1` via `sh src/port/darwin-mu/build-guest.sh d9`, mode 0755 | `346f9938e2817554efd3c15fe6be620ed13c2e35df0e79d4f94617bfd92b3ac5` |
| `usr/libexec/d9-guest-workflow.sh` | `guest-workflow.sh` with only `D9=/bin/d9` → `D9=/usr/libexec/d9`, mode 0755 | `717876dbd6fbec785d93c08d287ef381edc4548efa01da8fe7f5db801f710349` |
| `usr/libexec/serial-gate-fixture` | copied from `/Users/sein/Code/phase15-serial/work/gate-build/serial-gate-fixture`, mode 0755 | `5276d97ef303a2b6745fa1645cbb55cc74d0069d811e161f3740737961e6d7a8` |

- `/bin/tmux -> ../opt/homebrew/bin/tmux` and the ncurses terminfo Cellar
  symlink were preserved.
- d9 build output: 117,328 B; `nm -u d9` emits 29 external symbols, all 29
  resolved against `console-runtime-link/exports.json`, 0 missing. The prior
  port report had 30 including `_gettimeofday`; `d9p_now_ms` is dead-stripped
  because the CLI does not use it. See `evidence/d9-symbol-audit.txt`.
- Closure: tmux's six dependencies all present in the root; d9 and the fixture
  only need `/usr/lib/libSystem.B.dylib`. `otool -L` output is in
  `evidence/closure.txt`.
- `artifacts/root-tree` is the final assembled tree; `artifacts/root-tree-mtime`
  is a copy with varied mtimes used only for build 3.

## 2. Deterministic build

Tooling adaptation: `scripts/deterministic/build-deterministic-full.sh` in
canonical `darwin-micro` now accepts `--root-size SIZE` / `ROOT_SIZE` and passes
it to `root-image.py` (default remains `16m`); usage/help updated. No other
change to deterministic scripts.

Commands (executed from `/Users/sein/Code/darwin-micro`; builds 2 and 3 used the
same arguments with their own build dirs):

```sh
scripts/deterministic/build-deterministic-full.sh \
  --build-dir /Users/sein/Code/phase15-final-image/artifacts/build1 \
  --root-tree /Users/sein/Code/phase15-final-image/artifacts/root-tree \
  --kernel /Users/sein/Code/phase15-serial/darwin-mu/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric \
  --loader /Users/sein/Code/darwin-micro/probes/xnu-early/loader.c \
  --root-size 32m
# build2: same tree/kernel/loader, --build-dir artifacts/build2
# build3: --root-tree artifacts/root-tree-mtime (all mtimes varied, fixed seed),
#         --kernel artifacts/inputs-mtime/kernel.development.vzgeneric (mtime 2001-03-04 05:06),
#         --loader artifacts/inputs-mtime/loader.c (same mtime),
#         --build-dir artifacts/build3-mtime
```

All three builds printed identical hashes for `root.hfs`, `esp.img`,
`BOOTAA64.EFI`, `loader.o`, and `kernel`:

```
root.hfs 170c96fd95932090c753509f0a4fa1e4120494d610f859873a41e1e8c6f4d119
esp.img 89b8c7e428124f176c3b86d3b053cab4d33a5574d78f6ed228efdb4a9e4a41c8
BOOTAA64.EFI 73a42b978f7d6f73bb34303524b64ba25d619ef5388b8ac7810702e40e5d619f
loader.o 3b6b675c0c1923b522cfa88e9446efbaf864f6352070fe7a72ae85eaea04cfbe
kernel 111d155e9915120a8cbe7972f41c9eeb868d682f7da691c5d18e03213d45943a
```

Canonical manifest v1 files were byte-identical across all three builds
(SHA-256 shown in `evidence/manifests.sha256`):

| Manifest | SHA-256 |
|---|---|
| `tree.manifest.json` | `7236f7f3ee10d5d0ac7949b8072017ec60b67818782dbbe88a57ce40583f704b` |
| `hfs.manifest.json` | `3694bf8419e92c7a4d4c32e89975f7f590d1d654e1c0ab885c7af661570b2642` |
| `kernel.manifest.json` | `b4db42234a6ba793bc1ca1c171c58df735cb800e0a97500b1c11a04159549acf` |
| `loader.manifest.json` | `6af83e9bfc816fd53a9688c2a6a358771e92d8af4adc9038d647faeeb7ba9716` |
| `esp.manifest.json` | `9f1cb5cc40a0e4d4df1f8a7b0d106a4bf5998948811ae71d7ced4d8ba47a5752` |

## 3. Content/mode/structure validation (build 1)

```sh
D=scripts/deterministic
python3 $D/determinize.py check-esp artifacts/build1/esp.img                 # OK
python3 $D/validate-image.py artifacts/build1/esp.img \
  --efi artifacts/build1/BOOTAA64.EFI \
  --kernel artifacts/build1/kernel.development.vzgeneric \
  --hfs artifacts/build1/root.hfs                                             # 85/85, problems []
python3 $D/check-mode-equality.py --tree artifacts/build1/root-tree \
  --hfs artifacts/build1/root.hfs --out evidence/build1/mode-equality.json    # 433/433, 0 diffs
python3 $D/validate-host.py --image artifacts/build1/esp.img \
  --efi artifacts/build1/BOOTAA64.EFI \
  --kernel artifacts/build1/kernel.development.vzgeneric \
  --hfs artifacts/build1/root.hfs --tree artifacts/build1/root-tree \
  --out evidence/build1/validate-host.json --rawdir evidence/build1/host       # all_pass true
```

- Modes: tree/HFS 433/433 entries equal; `tmp` and `var/tmp` are `1777`
  (`drwxrwxrwt`) in both; 2 mode bytes changed from `0777` to `1777` by the
  modes-from-tree pass; 436 catalog records patched.
- Host validation: `fsck_msdos -n` rc 0 (`5 files, 18290 KiB free (9145 clusters)`);
  read-only ESP/HFS mounts succeeded; payload hashes matched source; HFS tree
  diff rc 0; no forbidden host metadata; ESP/HFS hashes unchanged.
- The root image is 33,554,432 B (32 MiB) with 4096-byte allocation blocks.
  ESP is 64,000,000 B and fits all three payloads (15,872 + 11,511,000 +
  33,554,432 B).

## 4. Boot, shell, tmux, d9, recovery

All runs use a disposable image copy and a fresh `vars.bin` copy; raw serial
logs are preserved. Canonical image hash before/after all runs:
`89b8c7e428124f176c3b86d3b053cab4d33a5574d78f6ed228efdb4a9e4a41c8`.

- **Baseline suite 11/11** via `scripts/deterministic/run-suite.py --image
  /Users/sein/Code/darwin-micro/build/darwin-mu-vz.img --outdir
  evidence/boot-suite --results evidence/boot-suite/results.json --timed
  evidence/boot-suite/timed.json --timed-count 5`. Timed boots: 2.3337,
  2.3317, 2.3319, 2.3334, 2.3328 s (mean 2.3327 s). Evidence:
  `evidence/boot-suite/`.
- **Terminal shell/utilities 13/13** (`scripts/run_shell_checks.py`,
  `evidence/shell/results.json`): prompt echo, stdin/stdout TTY, sticky
  `/tmp`+`/var/tmp`, terminfo entries and Cellar symlink, sha256sum/base64/
  cksum/od/cmp/zsh/job control, new tools present. `tty` utility is absent;
  TTY check uses `[ -t 0 ]`.
- **tmux** (`scripts/run_tmux_tests.py`, `evidence/tmux/results.json`):
  `tmux 3.8a`; foreground `tmux -L fg new-session -d -s x /bin/sh` rc 0 in
  0.0339/0.0320/0.0341 s; `jobs` empty; background client job `done`;
  `jobs -l` shows done; panes `%0`, `%1`; capture `HELLO`; `kill-server`;
  post-kill `ls` rc 1 with `no server running on /tmp/tmux-0/cap`.
  Non-attach clients used `</dev/null >/tmp/... 2>&1`. Direct interactive
  attach on the serial console was attempted and **stalled** (no client
  output/prompt return) — not claimed as passing.
- **Derived PTY test** (`scripts/run_pty_test.py`, `evidence/pty/results.json`):
  a derived test image = final root tree + prior `/usr/libexec/tmux-pty-test`
  (`aa01604b…`) + `tmux-src -> tmux` symlink; all 5 checks passed (`PTY_OK`,
  `TPTY ok=1 status=0`, session persists, capture shows `PTY_OK`, kill-server).
  Derived image hashes: root `4c716a4d9b0c4c5f55a1ea21c9e0519115477bd7d1969725714b20acecd4b507`,
  esp `6848bbfb271574f4729f9e5ca510ab4a5cd073a94808c579f11dd49f57eef12a`.
  This is supplementary evidence only; the canonical root does not include the
  helper or symlink.
- **d9 offline workflow** (`scripts/run_d9_workflow.py`,
  `evidence/d9/results.json`, raw `evidence/d9/workflow.raw`): command
  `/bin/sh /usr/libexec/d9-guest-workflow.sh`, rc 0, 2.18 s, 20/20 checks
  passed. Covers init, actors/spaces, CAS dedupe/get/verify, records,
  default-deny, grants, obligations, approvals, gate, commit, idempotent
  replay, obligation transition, verify (`ok":"true"`, 13 events), lock
  exclusion, copied-store restart verify, torn-tail repair (`truncated 34` then
  `0`), and corrupt-CAS refusal (rc 1, hash mismatch for referenced blob).
  Final `last_hash` `a2c547fc12f3a82507871bcfde74afb5904d9c892ac15e7e84bbdfaaf196ed8a`.
- **Canonical promotion**: `cp artifacts/build1/esp.img
  /Users/sein/Code/darwin-micro/build/darwin-mu-vz.img`; backup hash verified
  before and after.

## 5. Sustained input gate

Command (workspace copy of the gate script with enforced actual gap):

```sh
python3 scripts/sustained_gate.py --run-name sustained-gate \
  --image /Users/sein/Code/darwin-micro/build/darwin-mu-vz.img \
  --writes 12000 --interval 0.16 --burst-every 500 --burst-size 300 \
  --base-size 100 --lifetime 2400 --min-gap 0.05
```

Result: **pass** (all checks true) in one VM with disposable image and
fresh vars copies: 12,000 writes, 1,204,800 bytes,
write sizes 100 B / 300 B every 500th (max ≤1,024 B), actual
inter-write gap min 0.050019 s (median 0.163938 s, max 0.309960 s),
first write → receipt 1920.848 s, first write → post-gate command
1920.861 s (>1,800 s), VM elapsed 1923.217 s. Receipt:
received=1204800 expected=1204800 file_bytes=1204800
write_errors=0 read_errors=0
termios_ok=1; stream and re-read file SHA-256 both
`ba617723cc06bd85391d3ca0e43128adfd661e8487767ebf9e514bbde4933cc3` match the independent expected digest `ba617723cc06bd85391d3ca0e43128adfd661e8487767ebf9e514bbde4933cc3`. Disposable
image unchanged (89b8c7e428124f176c3b86d3b053cab4d33a5574d78f6ed228efdb4a9e4a41c8). Raw logs:
`logs/sustained-gate.serial.raw`, `.serial.events.jsonl`, `.writes.jsonl`.

A first attempt was aborted after ~2,100 writes when the inherited catch-up
schedule produced a 0.0105 s actual gap between two writes; logs are preserved
in `logs/sustained-gate-aborted-pregap/` and excluded from the result. The
rerun above adds a hard ≥0.05 s actual-gap floor.

## 6. Canonical docs/scripts and commits

- `docs/phase15-consolidated-image.md`
- `docs/human-acceptance-phase15.md`
- `scripts/human-acceptance-phase15.sh` (prints checklist, boots disposable
  copy with fresh vars, records human-entered observations only; no auto-pass)
- `scripts/deterministic/build-deterministic-full.sh` `--root-size` update

Commit SHAs:

- Canonical consolidated docs/scripts: `d7d892a` (`docs: record consolidated
  Phase 1.5 image, verification, rollback and human acceptance`)
- Prior canonical promotion: `d980f2e`; core reconcile: `e220db1`
- Rollback tags: `rollback-pre-phase15-a0ad856` (darwin-micro),
  `phase1-accepted-e00c4fd` (core)

## 7. Issues and limits

- d9 binary is 117,328 B with 29 external symbols (all resolved), not the
  previously reported ~117.7 KB/30 symbols; the difference is the dead-stripped
  `d9p_now_ms`/`gettimeofday`. Behavior is verified end-to-end.
- Direct tmux attach on the serial console stalled in the automated harness;
  only the derived-image PTY helper test passed. Human acceptance must judge
  console behavior; not claiming interactive attach on the canonical image.
- Root has no `tty` utility; the shell TTY check uses `[ -t 0 ]`.
- Gate pacing is 0.16 s between scheduled writes (>= 0.05 s contract), with
  writes of 100 B and every 500th write 300 B (all <= 1024 B). See gate
  section for actual min spacing.
- Volatile RAM root; no durable storage, GUI, network, service stack, guest
  compiler, new dylibs, or multi-principal work. Determinism is host-scoped.
- Human acceptance NOT performed.
