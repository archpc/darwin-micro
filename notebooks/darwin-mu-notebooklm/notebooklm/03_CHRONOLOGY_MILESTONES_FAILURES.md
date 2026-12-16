# 03 — Development Chronology, Milestones, Breakthroughs, Failed Approaches and Resolutions

## Evidence basis and labels

- Both repositories expose the same 50-commit history, all dated 2026-12-15 EST; history appears consolidated onto one bring-up day. `release/0.1.0` branch head is `31be88d`; annotated tag `v0.1.0` points to `e166a11`.
- Desktop milestone reports 001–014 are preserved historical provenance with raw serial snapshots; they are **not** retroactive 0.1.0 release evidence. `[H]` marks historical findings; `[V]` marks repo/release-verified facts; `[A]` marks assumptions/unverified; `[F]` marks future work.
- Key raw snapshot hashes are listed in `13_SOURCE_INDEX.md`. Historical serial logs 002–014 are in the repo/local worktree; Desktop report 001 supplies the boundary evidence; all 14 Desktop reports have immutable raw snapshots with matching SHA-256 hashes.

## Milestone sequence 001–014

| Milestone | Report date/time (EST) | Key commit(s) / provenance | Result and scope | 0.1.0 status |
|---|---|---|---|---|
| **001 — EFI loader → XNU boundary** | 2026-12-15 12:37:51 | Loader `0413ce9`; disposable BCM2711 XNU payload with `_start` hook; raw snapshot SHA-256 `d783486c...50893` | Serial: `LOADER: entering XNU kernel`, `XNU-EARLY-BOUNDARY-OK`; loader read Mach-O, built boot_args, prearmed virtio-console TX, exited Boot Services, cleaned caches, disabled EL1 MMU/caches, branched to XNU entry. Guest did not self-terminate; host timeout 8 s. | **[H]** Historic boundary proof, not VZGENERIC boot. Retained. |
| **002 — VZGENERIC XNU kprintf** | 12:45:46 | Commit `9474736`; historical kernel banner `xnu-12377.101.15-24-g0c7ff3823-dirty`, Darwin 25.5.0; raw SHA-256 `f4c6b0a7...ff8de` | First VZGENERIC kernel output over virtio-console; timing 204.3 ms spawn→banner (first serial 198.7 ms, marker 204.0 ms); reached IOKit then stalled waiting for CPU/interrupt/timer services. | **[H]** Superseded by clean 0.1.0 kernel. |
| **003 — Single-core boot, GICv3 timer, root-media wait** | 12:58:03 | Commit `ce4a89f`; raw SHA-256 `64a6b09f...e5c96` | `IORTC` resource removed IOKit time stall; `VZCPU` registered CPU 0; GICv3 Group 1 + PPI 27 timer IRQ path integrated; reached `bsd_init` waiting for HFS root. Timing banner 203.8 ms, VZCPU registered 221.0 ms, root-media wait 222.3 ms. | **[H]** Historical; core features carried forward. |
| **004 — Ramdisk HFS+ root mount / PID 1 exec boundary** | 13:00:23 | Commit `6dc1ae6`; raw SHA-256 `740c4492...f7c7d` | Loader loaded `ROOT.HFS`, emitted RAMDisk memory-map, `rd=md0`; XNU mounted HFS+ `XNURoot` on `md0`, completed `bsd_init`, tried `/sbin/launchd`; dummy non-executable placeholder produced errno 13 panic (expected mount-path proof). | **[H]** Incomplete boot; mount path proven. |
| **005 — Userspace shell** | 13:23:51 | Commit `54fb65d`; raw SHA-256 `10064041...10c145` | Fixed PAN (`__ARM_PAN_AVAILABLE__ 1`) and ramdisk overlap (`topOfKernelData` past ramdisk); `launchd` exec, PID 1 ready, writable 16 MiB HFS+ RAM root, `/dev/console` output, rc startup PASS, zsh prompt `darwin#`. Timing prompt 2483.1 ms. | **[H]** Reproduced by current image. |
| **006 — Virtio-console RX** | 13:26:31 | Commit `01b6bdb`; raw SHA-256 `479a29b9...c613ae5` | Loader configured RX queue 0 with 16 buffers; XNU polled used ring into 256-byte FIFO; host sent `echo RX-OK\r`, shell printed `RX-OK` and new prompt. | **[H]** Reproduced. |
| **007 — PTY allocation / fork-exec** | 13:30:38 | Commit `d8e242d`; raw SHA-256 `9152f644...61c3bf7` | `options pty`/`ptmx`; `/dev/ptmx` → `/dev/ttys000`; child on slave ran `/bin/sh -c "echo PTY_CHILD_OK; exit 7"`; master read output, wait status 7; `PTY PASS`. | **[H]** Reproduced. |
| **008 — Userspace process/session/shell/PTY sweep** | 13:43:25 | Sources consolidated in `3a6a40a` later; raw SHA-256 `2a815025...d5a99` | `console-probe --signal-mask`, console fd/foreground tty/accounts/fenv/fork-exec/stderr/orphan adoption, 15 shell utilities, session test, PTY probe passed in one boot. | **[H]** Reproduced in part by current root/tests. |
| **009 — AF_UNIX socketpair** | 13:50:38 | Commit `e74664f`; raw SHA-256 `a774b03b...b9f5e9` | VZGENERIC `SOCKETS` with only `localdomain_s`; socketpair(AF_UNIX, SOCK_STREAM) fds 3,4; 12-byte round trip `SOCKET_DATA`; `SOCKET PASS`. | **[H]** Reproduced. |
| **010 — AF_UNIX pathname sockets** | 13:51:35 | Commit `031875b`; raw SHA-256 `352c1d0a...f9603` | Pathname bind/listen/connect/accept, fds 5/6/7, 8-byte `PATH_OK` round trip; `PATHNAME PASS`. | **[H]** Reproduced. |
| **011 — libSystem socket wrappers** | 13:53:21 | Commit `78e63ea`; raw SHA-256 `5de65341...b4974` | Custom `libSystem.B.dylib` with socket wrappers, `chkstk` and `memset_chk`; libc-symbol probe passed socketpair and pathname tests (`LIBC_PATH PASS`). | **[H]** Reproduced by wrapper build. |
| **012 — tmux PTY interactive** | 17:33:47 | Commit `fdd151c`; tmux `next-3.9` pinned `49a37d45...`; raw SHA-256 `6e38da02...df143` | Historical raw log: `tmux-pty-test` forkpty on `/dev/ttys000`, interactive `new-session` rendered status bar, pane printed `PTY_OK`, `C-b d` detached, client exited 0, server persisted, `capture-pane -p` returned `PTY_OK`, `kill-server` succeeded. | **[H]** Retained with narrow scope; detached-session/split-window/`list-panes`/`PANE1` overclaims retracted. |
| **013 — Baseline measurements** | 17:56:05 | `scripts/build-image.sh`, 16 MiB `console.hfs`; raw SHA-256 `e4936208...d475ca8f` | Serial log contained only `MEASURE_OK`; old marker/timing claim (roughly 2.33–2.34 s across 3 runs) lacked raw per-run logs. | **[H]** Superseded by 20-run quiet fresh-state benchmark. |
| **014 — Guest controller workload** | 18:04:00 | `darwin-mu` controller + `build/darwin-mu-vz.img`; raw SHA-256 `cd22f513...f4fcf` | Original transcript emitted `MU_WORKLOAD_OK` before workload, `/bin/uname -a` printed `uname: sysctl: Invalid argument`, no `__MU_RC_*` statuses. | **[H]** Rejected by `check-transcript.py`; superseded by `release/0.1.0/evidence/workload.log`. |

## Technical breakthroughs and how they were achieved

### 1. VZGenericPlatform and virtio-console bring-up

VZ generic has no PL011 UART; initial EFI variable proof was not serial-observable. The project built an EFI virtio-console PCI client (`1af4:1043`, modern virtio, queue 1 TX) and then a polled XNU serial backend driven by device-tree ring/buffer/notify properties. GICv3 Group 1 and the 24 MHz virtual timer (PPI 27) were brought up at EFI level, then integrated into XNU `machine_routines_vz.c`; PSCI 1.1 over HVC was probed, including successful EFI-level `CPU_ON` for CPU1 with full MPIDR `0x80000001` (kernel remains CPU0-only). *(Historical probe facts; core paths appear in current kernel.)*

### 2. EFI-to-XNU entry and loader contract

Milestone 001 proved EFI loader → XNU entry independently of full platform init. The loader maps Mach-O segments into an identity-mapped destination window, builds `boot_args` v2 and a flattened Apple device tree, prearms virtio queues, exits boot services, flushes caches/TLB, disables EL1 MMU/caches, and jumps to the kernel. A critical fix: notify address must be the absolute `BAR0 + offset`; an offset-only notify caused a post-MMU-disable fault. An earlier 80 MiB destination window/32 MiB ramdisk reservation fix prevented overlapping the ramdisk.

### 3. Root filesystem and PID 1

Milestone 004 proved HFS+ mount and PID1 exec path but panicked errno 13 with a dummy `/sbin/launchd`. The fixes that produced a shell (005):

- `__ARM_PAN_AVAILABLE__ 1` in `VZGENERIC.h` so `copyinstr`/user-memory access did not hang.
- `boot_args->topOfKernelData = root_pa + root_len` so the ramdisk is reserved and not overwritten by VM allocation (previously corrupted HFS B-tree nodes).
- A real 16 MiB HFS+ `console.hfs` root with a staged init/launchd, rc script, zsh, console device, and utilities.
- Result: launchd exec succeeded, PID 1 ready, writable HFS RAM root, `darwin#` at ~2.48 s in that historical boot.

### 4. Console RX, PTY and AF_UNIX/libSystem

- RX: loader configured queue 0 with 16 writable 64-byte buffers; XNU polled the used ring into a 256-byte FIFO and reposted descriptors; host `echo RX-OK\r` produced output and new prompt.
- PTY: enabled `pty`/`ptmx`; `/dev/ptmx` → `/dev/ttys000`; child `setsid`/`TIOCSCTTY`/exec; wait status 7 verified.
- AF_UNIX: limited socket domain to `localdomain_s`, supplied stubs for missing INET/CFIL/socket-filter symbols, weak `net_stubs`, guarded MPTCP; verified socketpair and pathname bind/listen/connect/accept.
- LibSystem: rebuilt custom `libSystem.B.dylib` with direct `svc #0x80` socket wrappers, `forkpty`, `select$DARWIN_EXTSN`, stack-check and memset shims, and reexported Apple dylibs; libc-symbol probe passed.

### 5. select/libevent/kqueue and tmux

Probes verified more than forced-select tmux needed: `sendmsg`/`recvmsg`, `forkpty`, `SCM_RIGHTS`, kqueue/kevent socketpair and listening accept, `readv`/`writev`, select reading/writing/listening readiness, `select$DARWIN_EXTSN`, and libevent's kqueue probe/base. Root cause of tmux startup stall: upstream Darwin `osdep_event_init()` forces libevent's select backend (`EVENT_NOKQUEUE=1`, `EVENT_NOPOLL=1`); under that backend tmux's client/server identify/command messages did not trigger the peer write callback. Resolution: remove those two `setenv` calls (`patches/tmux-allow-kqueue-darwin.patch`), keeping libevent unmodified. Historical milestone 012 then showed a working PTY-backed session, detach, capture-pane and kill-server.

### 6. `uname -a`, CPU topology and clean provenance

- Historical `uname -a` failed with `uname: sysctl: Invalid argument`: `VZPlatformExpert` inherited false model/machine queries, so `hw.machine` returned `EINVAL`. Fixed with `getMachineName="arm64"`, `getModelName="VZGeneric"` in the patch; current `uname -a` returns full output with rc 0.
- Host previously requested two CPUs while guest registered only CPU 0. Harness now sets `config.cpuCount = 1`; kernel build sets physical/logical CPU sysctls to 1. EFI-vs-kernel MPIDR label difference is terminology (kernel prints affinity value 0, not full MPIDR); documented as not a topology mismatch.
- Historical kernels were 25.5.0 dirty builds. Release kernel builds from pinned base `0c7ff382...` + tracked patch, with fixed build date, `-fmacro-prefix-map`/`-ffile-prefix-map`, `BUILD_LTO=0`, `-Wl,-no_uuid`, producing deterministic commit `fe7b2b36...` and two byte-identical builds.

### 7. Release verification and Apple Container trial

- Release gate hardened to `bash` with `set -euo pipefail`; records logs before status checks; checks kernel banner cleanliness, tests, workload transcript, raw serial markers, 20 fresh boots, plugin self-tests, typecheck, artifact hashes and host metrics.
- Apple Container path rejected Linux `vminit`/runc/vsock assumptions; implemented isolated Swift/XPC runtime plugin over serial. Fixed plugin XPC bugs uncovered by real CLI testing: anonymous connection served as an XPC listener, `runtime-configuration.json` parsing, state status-before-start, writing `config.json`/`options.json` for apiserver exit monitor/auto-remove, and shutdown reply grace before launchd deregistration.
- E2E was verified in an isolated renamed `com.apple.containex.*` trial namespace (see `06`), **not** in the native installed namespace.

## Failed, retired, or rejected approaches

| Approach | Why it was retired/rejected | Resolution / replacement |
|---|---|---|
| QEMU, software CPU emulation, Raspberry Pi/BCM2711 production target | Standing constraint: Apple-native hardware virtualization only; earlier Pi/QEMU work was heavy/orthogonal; ADR 0001 chose VZ generic + EFI. | Deleted BCM2711 scaffolding (`88fbff1`), defaulted loader to VZGENERIC; retained historical Pi/QEMU notes only as provenance. |
| `VZMacOSBootLoader` / VMAPPLE HVC path | Public VZ API has no custom-XNU boot loader kernel URL; VMAPPLE depends on Apple HVC/paravirt services, not standalone distribution objective. | `VZEFIBootLoader` + new `VZPlatformExpert`/`VZGENERIC` platform expert. VMAPPLE reference-only. |
| Embedded Swift BCM2711 loader / 26.5 KDK modifications | Retired with Pi target; local SDK/KDK changes not carried forward without need. | Current 27.3 SDK/KDK plus narrow `kdk-27.3-trustcache-image4-compat.patch` overlay; acquisition script/checksums committed; toolchain gitignored. |
| Direct VZ kernel boot without EFI | VZ generic hardware path requires EFI handoff and custom platform; no custom kernel boot loader API. | EFI loader + synthesized device tree/boot_args. |
| Early offset-only virtio notify write | Guest fault after MMU disable. | Absolute notify address from BAR0/capability/queue offsets. |
| Dummy `/sbin/launchd` placeholder | Proven mount path, expected errno 13 panic; no userspace. | Real init/launchd, 16 MiB HFS+ root, PAN/ramdisk reservation fixes. |
| Forced-select tmux event path | tmux client/server protocol stalled; select backend did not dispatch peer write callback in this guest. | Minimal Darwin kqueue-enabling tmux patch; libevent untouched. |
| tmux detached-session/split-window/list-panes/PANE1 claims | Raw milestone 012 log does not contain those markers; docs assertions were overclaims. | Retracted in release docs (`f741087`); only PTY session/capture/detach/kill-server remain historical evidence. |
| Linux `vminit`/runc/vsock guest contract for Darwin/µ | Requires Linux kernel, `/proc`, cgroups, namespaces, pivot_root, overlayfs, vsock agent, virtiofs/blk; absent in Darwin/µ. | Darwin-native runtime plugin over serial console with explicit unsupported routes; isolated trial only. |
| Marker-only performance/workload claims | Milestone 013 lacked per-run logs; milestone 014 emitted `MU_WORKLOAD_OK` before workload and had `uname` failure. | Strict transcript checker + fresh-state workload + 20-run raw benchmark. |
| Shell verification pipelines with `| tee` and `|| true` | Masked failures on the left side of a pipeline/missing artifacts. | `bash`/`set -euo pipefail`, direct log redirect, explicit checks, raw serial assertions. |
| Stock second apiserver in installed namespace | Per-user singleton fixed `com.apple.container.apiserver` label/Mach service and fixed loopback DNS ports 1053/2053; ad-hoc trial needs namespace isolation. | Copy binaries to trial root, same-length rename to `com.apple.containex.*`, ad-hoc sign, separate app/install roots; `--network none`; installed PID unchanged. Production needs separate user/VM or source namespaced build. |
| Native installed-namespace Apple Container CLI claim | Never executed in installed namespace; installed runtime untouched by policy. | Explicitly **UNVERIFIED**; only isolated trial evidenced. |

## Audit findings and resolutions (0.1.0 review cycle)

| Finding | Resolution and evidence |
|---|---|
| `uname -a`/sysctl failure (`Invalid argument`) | `getMachineName`/`getModelName` fixed in patch; rebuilt clean kernel; `workload.log` shows full Darwin/arm64 line and rc 0. |
| Premature success marker in workload | `darwin-mu` emits `MU_WORKLOAD_OK` only after all real guest statuses; `check-transcript.py` rejects premature marker and historic 014 transcript. |
| Unproven controller execution | Fresh-state controller workload uses `[rc=0]` markers and raw serial log; tests validate actual execution. |
| Dirty XNU provenance | Pinned base + tracked patch + deterministic local commit `fe7b2b36...`; clean banner; two clean builds same hash. |
| CPU enumeration mismatch | Host requests 1 CPU; kernel registers CPU 0; CPU0-only topology documented; PSCI/MPIDR clarification. |
| Persistent VM state / writable disk defaults | Fresh EFI vars and read-only disk default; `--reuse-vars` and `--writable-disk` explicit; timeout validation and timeout-stop enforcement. |
| Harness error handling | Validate timeout arguments; enforce timeout-stop completion; clean exit locking; harness tests. |
| Unsupported performance claims | Raw 20-boot benchmark JSON with samples/statistics; historical 013 claim retired. |
| tmux overclaims | Release docs retract detached/split/list-panes/PANE1; historical 012 scope limited; foreground `/dev/console` defect documented. |
| Plugin config input / state / exit-monitor bundle / XPC / shutdown race | Fixed: `runtime-configuration.json` with fallback; running state only after start; writes `config.json`/`options.json`; anonymous connection listener per connection; 2 s exit + 0.75 s reply grace. |
| Repo-relative packaging path errors | `f741087` fixed `build-image.sh` root-image path and loader script defaults; docs cite repo-relative paths. |
| Stale wiki / overclaimed docs | Release docs corrected; wiki `darwin-mu` entry remains historical and lags (still says RX is a next step though milestone 006 exists; no 012–014/0.1.0 baseline). Treat wiki as snapshot, release repo as release truth. |

## Late release chronology (2026-12-15 EST)

| Time | Commit | What changed |
|---|---|---|
| 19:58:55 | `1414b8d` | Release verification: rebuild kernel, tests, workload, transcript check, benchmark, plugin selftest, receipt inputs. |
| 19:59:02 | `a1c13d3` | First 0.1.0 receipt. |
| 20:01:38 | `f741087` | Audit follow-ups: root-image path, plugin config input, CPU affinity wording, tmux claim retractions. |
| 20:01:41 | `e166a11` | Receipt refresh; annotated tag `v0.1.0` points here. |
| 20:03:26 | `1dcf5ca` | Architecture, verification and docs index added. |
| 20:10:33 | `f7db1bc` | Verification gate hardened (`set -euo pipefail`, no masked `| tee`/`|| true`, route self-test, raw-serial checks, host metrics); documentation claims corrected. |
| 20:10:36 | `74d9dcd` | Receipt refresh after audit fixes. |
| 20:33:44 | `bf55e2a` | Apple Container CLI trial E2E verified; plugin XPC/bundle fixes; docs and scripts added. |
| 20:33:50 | `31be88d` | Final receipt refresh with container CLI trial E2E evidence; branch head. |

## Bottom line

The bring-up progressed from an EFI-to-kernel entry proof to a userspace shell, core kernel/userspace primitives, tmux PTY interaction, a clean deterministic kernel release, and an isolated container-runtime protocol prototype. Its failures were useful: they exposed exact boot-contract bugs, overclaims, and unsupported routes. The remaining boundaries are explicit: not macOS, not Linux containers, single CPU, serial transport, non-byte-reproducible images, incomplete clean-machine build closure, and native installed-namespace Apple Container CLI **unverified**.
