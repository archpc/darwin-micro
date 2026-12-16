# Phase 1.5 workstream 1 — Darwin/µ VZ serial RX fixes and sustained-input gate

Date: 2026-12-16 (EST). Host: macOS 27.3 (26C62), arm64, Xcode 27.3 / KDK 27.3.
Candidate tree: `/Users/sein/Code/phase15-serial/darwin-mu` (isolated copy; no
canonical `.git` link). Evidence root: `/Users/sein/Code/phase15-serial/`.
Canonical `~/Code/darwin-micro*`, canonical image/vars/vzprobe, firmware,
physical disks and live Hermes state were not modified. All boots used
disposable image + fresh EFI-vars copies. No sudo or firmware/disk writes.

## Verdict

**PASS.** Both serial patches (`0001` RX repost PA fix and `0002` RX FIFO
no-drop guard) were integrated into the isolated XNU source, the VZGENERIC
kernel was rebuilt from that source, a disposable 32 MiB-root candidate image
was built through the loader/root-image path, baseline probes passed, and one
VM completed the sustained-input gate:

- **12,000 host writes** (> 10,000), **1,204,800 host→guest bytes** (> 1 MiB)
- **1,919.915 s first-write→receipt** (> 1,800 s / > 30 minutes), 1,919.910 s
  first→last write; VM lifetime 1,922.294 s
- **Zero silent input loss / zero errors**: guest received exactly 1,204,800
  bytes and both stream and re-read `/tmp/gate-received.bin` SHA-256 matched
  the independently computed host digest
  `ba617723cc06bd85391d3ca0e43128adfd661e8487767ebf9e514bbde4933cc3`
- 24 of the writes were 300-byte bursts (crossing the 256-byte RX FIFO
  boundary); the remaining 11,976 were 100 bytes. The console prompt returned
  and a post-gate `echo POST_GATE_OK` succeeded.

One residual limitation was observed outside the gate: a single 4,096-byte
host write did not complete within a 15 s burst smoke, while a single
300-byte write passed. **Follow-up resolution:** the cliff is a host-side
1,024-byte single-write limit in the VZ serial file-handle attachment, not a
guest driver/fixture bug; guest RX-ring enlargement did not move it. The
contract is now explicitly bounded at **<= 1,024 bytes per single host
write**, enforced by the controller with clean rejection above the limit and
paced chunking for larger transfers. Single 256/300/1024 B writes pass, and
split 2048/4096/8192 B transfers pass with exact digests. Kernel, fixture and
image are bit-identical to the gate components, so the prior sustained gate
remains valid. See "Single-burst boundary resolution (follow-up)".

## Single-burst boundary resolution (follow-up)

### Reproduction on the final candidate image

`scripts/burst_reproduction.py` bypassed the new write guard and measured raw
single host writes on the final candidate (`c8a19401…`, fresh image/vars per
case; evidence `logs/burst-reproduction.result.json`,
`logs/burst-reproduction-*.raw`):

| Single raw host write | Result |
|---|---|
| 1,024 B | PASS, receipt `received=1024 expected=1024`, stream/file SHA `ae5a1e8e…`, 0.011 s |
| 1,025 B | FAIL: no receipt within 3 s |
| 2,048 B | FAIL: no receipt; only first 1,024 B delivered |
| 4,096 B | FAIL: no receipt within 3 s |
| 8,192 B | FAIL: no receipt within 3 s |

The 2,048 B case proves silent tail loss: after 1.5 s an extra 1,024 B of
distinct bytes was sent and the fixture completed with 2,048 B whose SHA-256
was `a0503562556d8b7f9b9724b79200d259457d8852ed1ba092bbe4414a02acae1a`,
exactly `SHA256(first 1024 B of the original write || extra 1024 B)`. The last
1,024 B of the original write never reached the guest.

### Diagnosis: host VZ serial input chunking, not guest RX descriptors/FIFO or fixture read size

- **Fixture read size ruled out**: the fixture reads with a 4,096 B buffer in
  both the passing 1,024 B test and the failing 1,025 B test; the boundary is
  exactly at 1,024 B in the host write, not at the fixture read size.
- **Guest RX ring capacity ruled out by controlled enlargement experiments**
  (temporarily applied in the isolated candidate and fully reverted):
  16 descriptors × 1,024 B (16 KiB RX ring), 16 × 2,048 B (32 KiB), and
  64 × 64 B descriptors (4 KiB ring; TX ring left at 16) were each built into
  loader + kernel and booted. All still passed a single 1,024 B write and still
  failed single 2,048/4,096 B writes with the same 1,024 B cliff. The guest RX
  FIFO (256 B) and patch `0002` were not the limiting factor; the host VZ
  `VZFileHandleSerialPortAttachment` silently drops bytes beyond 1,024 B from
  one host write before the virtio queue can consume them.
- **Chunk pacing measured**: 1,024 B chunks with 0, 2 or 5 ms inter-chunk gaps
  lost data (host reads coalesced), while 10,15,20,30 and 50 ms gaps completed
  with exact SHA. The controller default is a conservative 50 ms.
- No final kernel/loader/source change was kept from those experiments: the
  tree was restored and final component hashes verified bit-identical to the
  gate (`logs/final-component-gate-match.json`).

### Explicit bounded contract and enforcement

- **Documented maximum single host write: 1,024 bytes.**
- `scripts/serial_driver.py`: `MAX_HOST_WRITE_BYTES = 1024`,
  `MIN_CHUNK_DELAY_S = 0.05`. `SerialVM.send(data)` raises
  `HostWriteTooLarge` *before writing any bytes* when `len(data) > 1024`
  (clean rejection; no guest corruption or fixture hang). `send(data,
  chunked=True[, chunk_size][, chunk_delay])` splits into chunks of
  1..1,024 B and requires `chunk_delay >= 0.05 s`; invalid chunk sizes or
  shorter delays raise `ValueError` before writing.
- `scripts/sustained_gate.py` refuses any plan whose largest write exceeds
  1,024 B.
- `scripts/candidate_burst_smoke.py` now records an over-limit single write as
  a clean guard rejection instead of hanging the fixture.
- Regression script: `scripts/serial_boundary_regression.py`
  (`logs/boundary-regression.result.json`, status **pass**; raw
  `logs/boundary-regression.raw`/`.events.jsonl`).

| Test | Outcome |
|---|---|
| guard rejects chunk_delay 0.0/0.01 s, chunk_size 1025 | PASS (`ValueError` before writes) |
| single 1,025 / 2,048 / 4,096 / 8,192 B | PASS: clean `HostWriteTooLarge` reject; shell `REJECTION_ALIVE` rc 0 afterwards |
| single 256 B | PASS receipt SHA `ce2b0746…` |
| single 300 B | PASS receipt SHA `ff341e14…` |
| single 1,024 B (twice) | PASS receipt SHA `ae5a1e8e…` |
| split 2,048 B = 2 × 1,024 B | PASS SHA `6e96b8a0…` |
| split 4,096 B = 4 × 1,024 B | PASS SHA `d01bd9c5…` |
| split 8,192 B = 8 × 1,024 B | PASS SHA `b857e4b4…` |
| split 4,096 B = 16 × 256 B | PASS SHA `d01bd9c5…` |
| split 8,192 B = 28 chunks ≤300 B | PASS SHA `b857e4b4…` |

All fixture cases reported `write_errors=0 read_errors=0 termios_ok=1`, shell
prompt returned, and post-test `echo POST_REGRESSION_OK` passed. Candidate
image SHA stayed `c8a19401…`; checks: `all_tests_pass`, `boot_prompt`,
`post_rejection_shell`, `post_test_shell`, `image_unchanged` all true.

### Sustained-input gate preservation (no rerun required)

Final candidate components are bit-identical to the components that passed the
12,000-write / 1,204,800-byte / 1,919.915 s gate
(`logs/final-component-gate-match.json`, `pass: true`,
`all_components_match: true`):

| Final component | SHA-256 |
|---|---|
| Candidate image `work/candidate-image/darwin-mu-vz.img` | `c8a19401a5e45fe8a51c8295487ef9e99d90003e930b2efc9b14b0b01f38a0c6` |
| Candidate kernel / extracted `KERNEL.MACHO` | `111d155e9915120a8cbe7972f41c9eeb868d682f7da691c5d18e03213d45943a` |
| `root32.hfs` / extracted `ROOT.HFS` | `3d3a4ba3b368e1d3cd85a8161bc38a9cb7cf81698eefa4ba260ce0d852225387` |
| Rebuilt `BOOTAA64.EFI` | `23b3874185ba00e9b9cbb34e0b6d3e0081d1844684d90ed2aa88988beefc0abd` |
| Gate fixture `work/gate-build/serial-gate-fixture` | `5276d97ef303a2b6745fa1645cbb55cc74d0069d811e161f3740737961e6d7a8` |
| `pexpert/arm/pe_serial.c` | `352276ccf77411780b63f26286fe134e6cf571017320265434dace86afcad730` |
| `pexpert/DEVELOPMENT/pe_serial.o` | `1ea2ba5fd339a0b5f7151073aec17fb976a91d81cdecc60b232c950d17e51cb2` |
| Loader source `work/image-build/xnu-early/loader.c` | `5dd5239a7eea8b1eed7b06e4d36ce3c5a416764c2409de0a621f4ed267ac8f0f` |

Only controller/evidence scripts changed (plus added regression evidence).
The gate's 16 checks, independent verification (`ba617723…` stream/file SHA)
and image/vars provenance remain as recorded in `logs/gate.result.json` and
`logs/gate-independent-verification.json`; rerun `scripts/sustained_gate.py`
only if kernel or fixture later changes.

## Provenance and canonical integrity

Canonical inputs (re-hashed after all work; `logs/canonical-integrity.txt`):

| Artifact | SHA-256 |
|---|---|
| `build/darwin-mu-vz.img` (64,000,000 B) | `a5c606165cb32427027eec71f9121f968ffb55f382d5d11649499a51b0fe62d5` |
| `host/vzprobe/vars.bin` | `999d6b5dd28fda9c4080fd5af497b7996acbde5c910e383b8ce8ce03df56a4e4` |
| `host/vzprobe/vzprobe` | `71541ce4dc54edc0dc99b7edbdbb99886e5bbc6063a3ae51e105402e107b745d` |
| Canonical worktree `xnu/pexpert/arm/pe_serial.c` | `21ab5416d4597e1319aa0b47095e3c0796a197b03a1aa5b149a8a23fb2265d1d` |

`git -C /Users/sein/Code/darwin-micro status --short` was clean at
`a0ad856`; the canonical image/vars/vzprobe mtimes were unchanged
(Dec 15 19:38 / Dec 15 13:25 / Dec 15 12:03).

## Baseline boundary reproduction (cheap first check)

`scripts/baseline_boundary.py` booted a fresh copy of the canonical
`a5c606…` image with fresh vars: boot-to-prompt **2.359314 s**; 20 spaced
single-char writes `a`–`t` gave **16 accepted** (`a`–`p`) and **4 dropped**
(`q`–`t`), matching the Phase 1 baseline. Image SHA unchanged; vars changed
from `999d6b5d…` to `fbc77712…`. Evidence:
`logs/baseline-boundary.*`, `logs/baseline-boundary.result.json`.

## Source integration and candidate kernel build

Both patches were applied in order to
`/Users/sein/Code/phase15-serial/darwin-mu/xnu/pexpert/arm/pe_serial.c`:

1. `patches/0001-pe_serial-rx-repost-pa.patch` — read loader-supplied
   `rx-buf-pa` and use it for reposted RX descriptor addresses instead of the
   kernel VA.
2. `patches/0002-pe_serial-rx-fifo-no-drop.patch` — if a used entry does not
   fit in the remaining 256-byte RX FIFO, leave it pending (break before
   advancing/reposting) instead of silently dropping tail bytes.

Pre-patch source SHA `21ab5416…`; post-patch source SHA
`352276ccf77411780b63f26286fe134e6cf571017320265434dace86afcad730`, bit-identical
to the Phase 1 inv-serial patched+0002 reference source. Only
`pexpert/arm/pe_serial.c` was source-modified in the isolated tree.

Rebuild: `scripts/build_candidate_kernel.sh` ran the recorded VZGENERIC make
flags against the isolated tree (`-j8`, 27.3 SDK/KDK, supplied libfirehose/
pthread/bearssl/hfs kernel archives). Because the isolated tree was copied
from a moved worktree, generated build metadata contained stale absolute
paths; `scripts/rewrite_build_paths.py` updated 1,542 text metadata files
(no source edits). The two baseline warning opt-outs
(`-Wno-error=visibility -Wno-error=unused-label`, recovered from the baseline
`.CFLAGS`) were included to reproduce the original build flags. The first two
build attempts failed on stale paths / missing warning opt-outs; both failed
logs are preserved (`logs/build-candidate-kernel.log`,
`logs/build-candidate-kernel-run2.log`). Final build
(`logs/build-candidate-kernel-run3.log`) succeeded:

| Item | Value |
|---|---|
| Candidate kernel | `darwin-mu/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric` |
| Kernel SHA-256 / size | `111d155e9915120a8cbe7972f41c9eeb868d682f7da691c5d18e03213d45943a` (11,511,000 B) |
| `pexpert/DEVELOPMENT/pe_serial.o` SHA-256 | `1ea2ba5fd339a0b5f7151073aec17fb976a91d81cdecc60b232c950d17e51cb2` |
| Patch presence check | `vz serial: missing rx-buf-pa` string present in kernel |

## Candidate image (32 MiB root)

`scripts/build_candidate_image.sh` copied the baseline console root tree
(canonical `darwin-micro-work/build/root/console-tree`, read-only source) to
`work/candidate-root-tree`, added only `/usr/libexec/serial-gate-fixture`,
built a 32 MiB HFS+ root with canonical `support/root-image.py`, and built the
ESP image with a scratch copy of canonical `probes/xnu-early` (loader source
unchanged). Product build path was used (not direct FAT replacement).

| Artifact | SHA-256 / size |
|---|---|
| Candidate image `work/candidate-image/darwin-mu-vz.img` | `c8a19401a5e45fe8a51c8295487ef9e99d90003e930b2efc9b14b0b01f38a0c6` (64,000,000 B) |
| `work/candidate-image/root32.hfs` | `3d3a4ba3b368e1d3cd85a8161bc38a9cb7cf81698eefa4ba260ce0d852225387` (33,554,432 B) |
| Rebuilt `BOOTAA64.EFI` | `23b3874185ba00e9b9cbb34e0b6d3e0081d1844684d90ed2aa88988beefc0abd` |
| Extracted `KERNEL.MACHO` / `ROOT.HFS` | match built kernel / root hashes above (`logs/extract-candidate-image.log`) |
| Gate fixture `work/gate-build/serial-gate-fixture` | `5276d97ef303a2b6745fa1645cbb55cc74d0069d811e161f3740737961e6d7a8` |

The rebuild loader hash differs from the canonical image loader
(`45da69e2…`) because the canonical loader was recompiled; loader source was
unchanged. The candidate image therefore differs from canonical in kernel,
rebuilt loader, 32 MiB root, and the added fixture.

## Baseline probes on the candidate image

`scripts/candidate_smoke.py` booted a fresh candidate copy: boot-to-prompt
**2.350632 s**; the 256-byte raw-fixture smoke returned matching stream/file
SHA `ce2b0746…`; prompt returned; all probe commands returned rc 0 with PASS
(`logs/candidate-smoke.result.json`, raw in `logs/candidate-smoke.*`):

- `/usr/libexec/console-probe` — `CONSOLE probe PASS: fd0/1/2=console tty=foreground accounts fenv fork-exec-shell`
- `/usr/libexec/console-probe --signal-mask` — `CONSOLE sigsuspend mask PASS`
- `/usr/libexec/pty-probe` — `PTY PASS` (`/dev/ttys000`, child output OK, exit 7)
- `/usr/libexec/socket-probe` — `SOCKETPAIR PASS`, `PATHNAME PASS`
- `/usr/libexec/rights-probe` — `RIGHTS PASS` (SCM_RIGHTS fd + kqueue)
- `/usr/libexec/ipc-probe` — `IPC PASS` (sendmsg + forkpty)
- `/usr/libexec/kevent-probe` — `KEV PASS`
- `/usr/libexec/select-probe` — `SEL2 PASS`
- `/usr/libexec/uio-probe` — `UIO PASS`

Candidate image SHA remained `c8a19401…` after the boot; fresh vars hash
changed to `b5dbda36…`.

## Sustained-input gate (one VM, >10k writes, >1 MiB, >30 min)

Fixture: `scripts/serial_gate_fixture.c`, compiled with the proven Phase 0 /
inv-guest cross-probe recipe against the pinned guest runtime and BearSSL
SHA-2 (`sha2small.c`, `dec32be.c`, `enc32be.c`). It sets raw termios, reads
the expected byte count from stdin, writes `/tmp/gate-received.bin`, and
prints a receipt with received/expected counts, stream SHA-256, file size and
re-read file SHA-256, write/read error counters and termios status. No guest
`sha256sum`/`cksum` was added to the root tree.

Driver: `scripts/sustained_gate.py` with fresh copies of candidate image
`c8a19401…` and vars from `999d6b5d…`. Pattern:
`byte(i) = (i*73 + (i>>8)*29 + 17) & 0xff` (all 256 byte values present),
1,204,800 bytes, saved as `work/gate/expected-stream.bin` (SHA
`ba617723…`). 12,000 paced writes at 0.16 s intervals: 11,976 × 100 B and
24 × 300 B (every 500th write).

| Measurement | Exact value |
|---|---|
| VM spawn (mono / UTC) | `70529.152683 s` / `2026-12-16T11:36:51.734145+00:00` |
| Boot-to-prompt | 2.355047 s |
| Fixture ready | spawn+2.364985 s |
| First host write (mono / UTC) | `70531.517685 s` / `2026-12-16T11:36:54.099139+00:00` |
| Last host write (mono / UTC) | `72451.427901 s` / `2026-12-16T12:08:54.009482+00:00` |
| Guest receipt received (mono / UTC) | `72451.432775 s` / `2026-12-16T12:08:54.014358+00:00` |
| Post-gate end (mono / UTC) | `72451.446611 s` / `2026-12-16T12:08:54.028193+00:00` |
| First→last write span | **1,919.910216 s** |
| First write→receipt | **1,919.915090 s** (31 min 59.915 s) |
| First write→post-gate check | 1,919.928905 s |
| VM spawn→end | 1,922.293929 s |
| Host writes | **12,000** (indices 0–11,999 contiguous) |
| Host→guest bytes | **1,204,800** (1,204,800 mod pattern bytes sent) |
| Write sizes | 11,976 × 100 B; 24 × 300 B; min 100 max 300 |
| Pacing / lag | 0.16 s target interval; max send lag 0.150089 s; max write syscall 0.000164 s |
| Throughput | 627.529 B/s, 6.2503 writes/s |
| Host send errors | 0 |
| Guest receipt | `received=1204800 expected=1204800 stream_sha256=ba617723cc06bd85391d3ca0e43128adfd661e8487767ebf9e514bbde4933cc3 file_bytes=1204800 file_sha256=ba617723cc06bd85391d3ca0e43128adfd661e8487767ebf9e514bbde4933cc3 write_errors=0 read_errors=0 termios_ok=1` |
| Drops | 0 (length + stream SHA + file SHA all match; no silent loss) |
| Independent host verification | Python `hashlib` and `shasum -a 256` both `ba617723…`, equal to guest stream and file SHA (`logs/gate-independent-verification.json`) |
| Post-gate | `GATE_FIXTURE_DONE`, shell prompt returned, `echo POST_GATE_OK` matched |
| Image after | `c8a19401…` unchanged; vars after `b5dbda36…` |

All 16 gate checks in `logs/gate.result.json` are true; `failures: []`,
`status: "pass"`. Raw serial (`logs/gate.serial.raw`, timestamped
`logs/gate.serial.events.jsonl`), per-write pacing log
(`logs/gate.writes.jsonl`), `vzprobe` stderr and driver output are preserved.

## Residual issues / limitations

- **32 MiB root**: candidate uses baseline console tree + gate fixture on a
  32 MiB HFS+ RAM root (`root32.hfs` `3d3a4ba3…`, 33,554,432 B). Root writes
  are ephemeral per boot; image SHA stayed unchanged and vars mutated per
  boot. Free-space measurement was not repeated in this workstream (Phase 0
  S1 baseline 32 MiB root had 20.8 MB free before fixture).
- **Large single host write (bounded contract)**: a single 4,096-byte write
  does not complete because the host VZ `VZFileHandleSerialPortAttachment`
  silently drops bytes beyond 1,024 B from one host write (raw evidence
  `logs/burst-reproduction.result.json`; guest RX-ring enlargement did not move
  the cliff). The controller now enforces a documented **maximum single host
  write of 1,024 bytes** (`scripts/serial_driver.py` `MAX_HOST_WRITE_BYTES`):
  over-limit `send()` calls raise `HostWriteTooLarge` before any bytes reach
  the guest, and `send(..., chunked=True)` splits larger transfers into
  <=1,024 B chunks with >=0.05 s spacing. Regression:
  `scripts/serial_boundary_regression.py` passes single 256/300/1024 B,
  cleanly rejects 1025/2048/4096/8192 B, and passes split 2048/4096/8192 B
  with exact SHA-256 receipts (`logs/boundary-regression.result.json`).
  0/2/5 ms chunk gaps lost data; 10–50 ms completed. The 12,000-write
  sustained gate remains valid because kernel/fixture/image/source are
  bit-identical to the gate components (`logs/final-component-gate-match.json`).
- **Serial output**: gate verified input direction plus small marker/post-gate
  output; it did not re-run the Phase 0 U1 output-throughput benchmark.
- **IRQ**: driver has `has_irq = false`; verification covers the polled
  `serial_keyboard_poll` 16 ms path only.
- **Latent setup skip**: `vz_serial_setup()` still initializes
  `vz_rx_seen = vz_rx_used->idx`; descriptors consumed before setup could be
  skipped. Not patched (out of requested patch scope).
- **Kernel banner**: uname still shows the prior build timestamp
  `Tue Dec 15 19:38:06 EST 2026`; kernel binary hash changed and contains the
  new `rx-buf-pa` string, but `version.c` was retained during the rebuilt
  kernel link.
- **Loader hash**: unchanged loader source recompiled to `23b38741…` (canonical
  image loader `45da69e2…`), so the candidate image is not byte-identical to
  canonical apart from the expected kernel/root differences.

## Proposed integration patch/commit list

Files: `xnu/pexpert/arm/pe_serial.c` only (no loader change; loader already
provides `rx-buf-pa`).

1. `patches/0001-pe_serial-rx-repost-pa.patch`
2. `patches/0002-pe_serial-rx-fifo-no-drop.patch`

Proposed commit message:

```
xnu: fix VZGENERIC virtio-console RX repost PA and FIFO overflow

Read the loader-provided rx-buf-pa and use it for reposted virtio RX
descriptor DMA addresses instead of the kernel VA, restoring input past the
initial 16 descriptors. If a used RX entry does not fit the remaining
256-byte FIFO, leave it pending for the next poll instead of dropping tail
bytes.
```

Optional follow-up (not implemented): set `vz_rx_seen = 0` at setup to
recover descriptors consumed before driver initialization. Single writes
>1 KiB remain bounded at the host VZ layer (max single host write 1,024 B,
enforced in `scripts/serial_driver.py`; split chunks must be paced >=50 ms).

## Artifacts

- `patches/0001-pe_serial-rx-repost-pa.patch`,
  `patches/0002-pe_serial-rx-fifo-no-drop.patch`,
  `patches/combined-isolated-pe_serial.diff`
- `scripts/` — build, fixture, boundary, smoke, gate, verification and
  aggregation scripts (`build_candidate_kernel.sh`, `build_candidate_image.sh`,
  `build_gate_fixture.sh`, `serial_gate_fixture.c`, `sustained_gate.py`,
  `verify_gate_evidence.py`, `verify_final_components.py`, `make_results.py`,
  `baseline_boundary.py`, `candidate_smoke.py`, `candidate_burst_smoke.py`,
  `serial_driver.py`, `serial_boundary_regression.py`, `burst_reproduction.py`)
- `results.json` — structured combined results including the bounded contract
  and boundary-regression results
- `logs/` — raw serial/event/write logs, hashes, build logs, failed attempts,
  probe receipts, `gate.result.json`, `gate-independent-verification.json`,
  `boundary-regression.result.json`, `burst-reproduction.result.json`,
  `final-component-gate-match.json`, `canonical-integrity.txt`,
  `final-key-hashes.txt`, `SHA256SUMS`
- `work/` — disposable images/vars/root trees/build outputs and expected
  stream; `work/gate/expected-stream.bin`,
  `work/prior-phase15-serial/` (pre-follow-up REPORT/results/SHA256SUMS)
- `SHA256SUMS` — manifest of report, results, patches, scripts, logs and key
  candidate artifacts (verified after generation)
