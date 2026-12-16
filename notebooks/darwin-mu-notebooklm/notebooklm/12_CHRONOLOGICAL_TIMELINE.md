# 12 — Chronological Timeline

All repository commits below are dated 2026-12-15 (EST). The repository history is consolidated onto one bring-up day; commit times run from 12:06 to 20:33. Desktop milestone report timestamps are historical report dates, not release evidence. Evidence snapshot times are noted where relevant. This timeline is a source-grounded chronology; interpretation and links to evidence are in the other documents.

## Historical provenance before the active VZ target

- Earlier retired work (kept for provenance only): Raspberry Pi/BCM2711 XNU branch `xnu-on-pi` at `684b06fcabba2983931ee3766a2f47bf776b8327`; KDK 26.5 DMG SHA-256 `90ed319c…`; Swift development snapshot SHA-256 `c45e6771…`; Pi/QEMU-era userspace notes. Active target after ADR 0001: Apple Virtualization.framework `VZGenericPlatformConfiguration` + `VZEFIBootLoader`; QEMU, BCM2711 production target and software CPU emulation retired.

## Milestone report timeline (historical proxies)

| Report time (EST) | Milestone | Raw snapshot SHA-256 (first 12) | Key outcome |
|---|---|---|---|
| 12:37:51 | 001 EFI loader → XNU boundary | `d783486c6733` | Disposable BCM2711 payload; `XNU-EARLY-BOUNDARY-OK`; loader/XNU entry proven. |
| 12:45:46 | 002 VZGENERIC XNU kprintf | `f4c6b0a765d6` | First VZGENERIC kernel serial output; historical dirty 25.5.0 build; IOKit stall. |
| 12:58:03 | 003 Single-core boot / GIC timer | `64a6b09f9648` | IORTC resource, VZCPU CPU0, GICv3/PPI 27 timer; root-media wait. |
| 13:00:23 | 004 Ramdisk HFS+ root | `740c44927106` | HFS+ mount and `/sbin/launchd` attempt; expected errno 13 panic with placeholder. |
| 13:23:51 | 005 Userspace shell | `10064041e484` | PAN/ramdisk fixes; PID 1, writable RAM root, `darwin#`. |
| 13:26:31 | 006 Console RX | `479a29b9449d` | RX queue, polled FIFO; `echo RX-OK` verified. |
| 13:30:38 | 007 PTY | `9152f6445911` | `/dev/ptmx` → `/dev/ttys000`; forkpty child exit status 7; `PTY PASS`. |
| 13:43:25 | 008 Userspace tests | `2a8150255deb` | Console/session/shell/PTY probe sweep passed. |
| 13:50:38 | 009 AF_UNIX socketpair | `a774b03b0ad2` | `SOCKET PASS`; AF_UNIX-only socket layer. |
| 13:51:35 | 010 AF_UNIX pathname | `352c1d0a1ddf` | bind/listen/connect/accept; `PATHNAME PASS`. |
| 13:53:21 | 011 LibSystem sockets | `5de6534190ad` | Custom LibSystem wrappers; `LIBC_PATH PASS`. |
| 17:33:47 | 012 tmux PTY interactive | `6e38da02f7a5` | Historical PTY session/capture-pane/detach/kill-server; no detached/split evidence. |
| 17:56:05 | 013 Baseline measurements | `e4936208c53a` | Only `MEASURE_OK`; old timing claim lacked raw per-run logs; superseded. |
| 18:04:00 | 014 Guest controller workload | `cd22f51329be` | Premature marker + `uname: sysctl: Invalid argument`; rejected/superseded. |

## Major engineering phases

| Time (EST) | Phase | Representative commits / events |
|---|---|---|
| 12:06–12:37 | VZ platform/EFI probes and contract | `de61d2e` VZGenericPlatform EFI probe; `806a6b3` virtio-console TX; `7f46e93` timer/PSCI; `f2243ce` GICv3/PPI 27; `2727440` PSCI CPU_ON; `0413ce9` EFI→XNU boundary; `1761fa4` HakiOS reference vendor; `ed18254` milestone report script. |
| 12:45–13:26 | VZGENERIC kernel boot and userspace shell | `9474736` machine config/ADT/serial; `ce4a89f` CPU0/IORTC/GIC; `6dc1ae6` ROOT.HFS; `54fb65d` PID1/shell/ramdisk reserve; `01b6bdb` console RX. |
| 13:30–14:16 | PTY, AF_UNIX, libSystem and event-loop probes | `d8e242d`, `e74664f`, `031875b`, `78e63ea`, `580bc26`, `46dbf28`, `b38d722`, `75aba29`, `0abf6ba`, `f0df2f7`, `5b04507`, `cbca39a`, `b00925d`, `871e53a`, `a9e9b05`. |
| 17:33–18:04 | tmux milestone, image/controller scaffolding, Apple Container notes | `fdd151c` tmux milestone 012; `e6fec51` tmux doc; `f08d571` loader ramdisk/libSystem; `6f4400b` Apple Container contract; `606b719` retracted pane claim; `69c27a4` image script; `3a6a40a` pipeline consolidation; `88fbff1` BCM cleanup; `ec99579` README status; `85bff9e` plugin scaffold; `48a914d` trial workflow; `f42ff60` serial controller; `a0ad856` CLI scaffold. |
| 19:58–20:10 | 0.1.0 verification and audit remediation | `1414b8d` verification; `a1c13d3` receipt; `f741087` audit follow-ups; `e166a11` receipt + tag `v0.1.0`; `1dcf5ca` architecture/verification docs; `f7db1bc` gate hardening/claim corrections; `74d9dcd` receipt. |
| 20:33 | Isolated Apple Container CLI trial E2E + final receipt | `bf55e2a` plugin XPC/bundle fixes + trial E2E; `31be88d` final receipt/branch head. |

## Evidence/measurement timestamps

- Host metrics snapshot: `2026-12-16T01:08:32Z` = 2026-12-15 20:08:32 EST (`host-metrics.json`).
- E2E trial console start: `2026-12-16T01:31:18Z` = 2026-12-15 20:31:18 EST (`container-cli-e2e.log`); log ends `CONTAINER_CLI_E2E_OK`.
- Hermes model-economics telemetry snapshot: 2026-12-15 ~21:36 EST (active session; see `09`; estimates, not invoices).
- Annotated tag `v0.1.0` points to `e166a11`; release branch head is `31be88d`; receipt `source_commit` is `bf55e2a`.

## All 50 repository commits (hashes, time, subject)

| Time | Hash | Subject |
|---|---:|---|
| 12:06 EST | `de61d2e` | vz: establish VZGenericPlatform EFI probe and provenance |
| 12:18 EST | `806a6b3` | efi: add working VZ virtio-console TX probe and VZ contract notes |
| 12:19 EST | `7f46e93` | efi: probe generic timer and PSCI version over virtio-console logs |
| 12:22 EST | `f2243ce` | efi: validate VZ GICv3 Group 1 and virtual timer PPI 27 IRQ |
| 12:23 EST | `2727440` | efi: validate PSCI CPU_ON and secondary core startup |
| 12:32 EST | `0413ce9` | loader: prove EFI-to-XNU entry boundary with virtio-console marker |
| 12:34 EST | `1761fa4` | contrib: vendor HakiOS generic ARM64 GICv3/PSCI/PE sources |
| 12:37 EST | `ed18254` | scripts: emit milestone reports with commit, timing, exact serial and immutable evidence |
| 12:45 EST | `9474736` | vzgeneric: scaffold machine config, Apple DT loader, and virtio-console serial backend |
| 12:58 EST | `ce4a89f` | vzgeneric: register CPU0, publish IORTC, integrate GICv3 timer/GIC path |
| 13:00 EST | `6dc1ae6` | loader: load ROOT.HFS ramdisk and pass RAMDisk in device tree |
| 13:24 EST | `54fb65d` | vzgeneric: boot userspace root to shell; reserve ramdisk in topOfKernelData |
| 13:26 EST | `01b6bdb` | virtio-console: add RX queue setup in loader and polling receive in XNU |
| 13:30 EST | `d8e242d` | vzgeneric: enable pty/ptmx; add pty-probe |
| 13:50 EST | `e74664f` | vzgeneric: minimal AF_UNIX socket layer and socketpair probe |
| 13:51 EST | `031875b` | socket-probe: verify AF_UNIX pathname bind/connect/listen/accept |
| 13:53 EST | `78e63ea` | runtime: add libSystem socket wrappers and socket-libc probe |
| 13:58 EST | `580bc26` | runtime: stage libc/stack-check wrappers for tmux experiment |
| 13:59 EST | `46dbf28` | probe: verify libc sendmsg/recvmsg and forkpty |
| 14:00 EST | `b38d722` | probe: verify AF_UNIX SCM_RIGHTS and kqueue |
| 14:03 EST | `75aba29` | probe: verify kqueue accept on AF_UNIX listening socket |
| 14:04 EST | `0abf6ba` | probe: verify readv/writev and select on AF_UNIX |
| 14:05 EST | `f0df2f7` | probe: verify select readiness on AF_UNIX listening socket |
| 14:07 EST | `5b04507` | probe: compare libevent kqueue probe and event base method |
| 14:08 EST | `cbca39a` | probe: verify select$DARWIN_EXTSN wrapper |
| 14:10 EST | `b00925d` | probe: verify select writability on AF_UNIX socketpair |
| 14:14 EST | `871e53a` | probe: verify libevent select legacy event loop |
| 14:16 EST | `a9e9b05` | patch: allow kqueue in tmux Darwin event init for testing |
| 17:33 EST | `fdd151c` | milestone 012: interactive tmux session under PTY |
| 17:34 EST | `e6fec51` | docs: document tmux kqueue patch and reproducible build |
| 17:43 EST | `f08d571` | loader: reserve full 32 MiB ramdisk; add reproducible libSystem build script |
| 17:43 EST | `6f4400b` | docs: capture Apple Container guest contract and Darwin runtime path |
| 17:44 EST | `606b719` | docs: record tmux pane verification |
| 17:45 EST | `69c27a4` | build: add reproducible Darwin/mu VZ image script |
| 17:55 EST | `3a6a40a` | build: consolidate runtime/userspace pipeline scripts and sources |
| 17:57 EST | `88fbff1` | cleanup: remove retired BCM2711 scaffolding and default loader to VZGENERIC |
| 17:57 EST | `ec99579` | docs: update README with verified status, builds and measurements |
| 17:58 EST | `85bff9e` | experiments: scaffold isolated Darwin/mu Apple Container runtime plugin |
| 17:59 EST | `48a914d` | docs: add isolated CONTAINER_INSTALL_ROOT trial workflow |
| 18:03 EST | `f42ff60` | experiments: add serial guest controller prototype with exec |
| 18:04 EST | `a0ad856` | experiments: add Darwin/mu CLI plugin scaffold for isolated trial |
| 19:58 EST | `1414b8d` | release: verify Darwin/mu 0.1.0 |
| 19:59 EST | `a1c13d3` | release: add Darwin/mu 0.1.0 receipt |
| 20:01 EST | `f741087` | release: address audit follow-ups for 0.1.0 |
| 20:01 EST | `e166a11` | release: refresh Darwin/mu 0.1.0 receipt |
| 20:03 EST | `1dcf5ca` | docs: add architecture, verification and documentation index |
| 20:10 EST | `f7db1bc` | release: harden verification gate and correct documentation claims |
| 20:10 EST | `74d9dcd` | release: refresh 0.1.0 receipt after audit fixes |
| 20:33 EST | `bf55e2a` | e2e: verify Apple Container CLI run through Darwin/mu runtime plugin |
| 20:33 EST | `31be88d` | release: refresh receipt with container CLI E2E evidence |
