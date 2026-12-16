# 02 — Architecture: XNU, VZGENERIC, EFI Loader, Virtual Hardware, HFS+, LibSystem, Userspace and tmux

## System at a glance

Darwin/µ is a one-vCPU ARM64 Darwin appliance built from an EFI-bootable disk image. The macOS host launches a Virtualization.framework VM with `VZGenericPlatformConfiguration` and `VZEFIBootLoader`; firmware runs the custom `BOOTAA64.EFI` loader; the loader maps the pinned `VZGENERIC` XNU Mach-O kernel, passes `boot_args` v2 and a synthesized Apple device tree, and enters XNU; XNU mounts a 16 MiB HFS+ RAM disk (`md0`), starts the script-driven `/sbin/launchd` as PID 1, launches `/bin/sh /etc/rc`, and reaches `/bin/zsh` on the virtio-console serial console. Host-side control runs through `vzprobe` and, separately, a Python serial controller and an experimental Swift/XPC Apple Container runtime plugin.

## Boot and runtime flow

```text
macOS 27.3 arm64 host
  host/vzprobe/vzprobe (Swift, signed)
    - VZGenericPlatformConfiguration
    - VZEFIBootLoader + VZEFIVariableStore (fresh by default; --reuse-vars opt-in)
    - VZVirtioBlockDevice (read-only default; --writable-disk opt-in)
    - VZVirtioConsoleDeviceSerialPortConfiguration <-> serial stdin/stdout
    - VZVirtioEntropyDeviceConfiguration
    - config.cpuCount = 1; 512 MiB guest RAM
            |
            v
build/darwin-mu-vz.img  (64,000,000 bytes; GPT disk with ESP)
  /EFI/BOOT/BOOTAA64.EFI   custom EFI loader (probes/xnu-early/loader.c)
  /EFI/BOOT/KERNEL.MACHO   XNU VZGENERIC kernel
  /EFI/BOOT/ROOT.HFS       writable 16 MiB HFS+ RAM root
            |
            v
EFI loader (BOOTAA64.EFI)
  - parse Mach-O 64 segments; map at 16 MiB-aligned destination window + 0x4000; zero BSS
  - copy ROOT.HFS into memory; reserve it in boot_args->topOfKernelData
  - build boot_args v2 at base+0x1000000; cmdline:
      debug=0x8 serial=3 -noprogress rd=md0
  - synthesize flattened Apple device tree: chosen, cpus, arm-io/gic, vzconsole, defaults
  - prearm virtio-console queues (0 RX / 1 TX, 16 descriptors)
  - ExitBootServices; clean caches/TLB; disable EL1 MMU/caches; branch to XNU
            |
            v
XNU VZGENERIC (patches/vzgeneric-scaffold.patch)
  - machine config MASTER.arm64.vzgeneric; VZGENERIC.h
  - VZPlatformExpert -> VZCPU (apple,vz-cpu), IORTC resource, PSCI SYSTEM_OFF
  - GICv3 Group 1 + virtual timer PPI 27; many GIC helpers stubbed
  - polled virtio-console serial driver (has_irq=false; 256-byte FIFO)
  - BSD: AF_UNIX only, PTY/ptmx, HFS+ md0 RAM root
  - bsd_init -> /sbin/launchd (userspace/init.c) -> /bin/sh /etc/rc -> /bin/zsh
            |
            v
Host-side controllers (separate from core boot)
  experiments/apple-container-runtime/darwin-mu/bin/darwin-mu
    Python serial guest controller; marker protocol; workload/exit statuses
  experiments/apple-container-runtime/darwin-mu-runtime/bin/darwin-mu-runtime
    Swift XPC Apple Container runtime plugin; spawns vzprobe; serial control
```

## Host harness (`host/vzprobe/host.swift`)

- Swift Virtualization.framework harness, built by `host/vzprobe/build.sh` and signed with its entitlements. Artifact hash: `217c2c00a49984a36be84a3ad71746eaa1a993931031054995305c472613ef6a`.
- Uses `VZGenericPlatformConfiguration` and `VZEFIBootLoader`, with a host-side `VZEFIVariableStore`.
- Verification defaults: fresh EFI variable store per run unless `--reuse-vars` is passed; disk attached read-only unless `--writable-disk` is passed.
- Requests exactly one CPU (`config.cpuCount = 1`) and fixed guest memory. Timeout arguments are validated; timeout-stop completion is enforced by the harness.
- Console is `VZVirtioConsoleDeviceSerialPortConfiguration` wired to host serial stdin/stdout; adds `VZVirtioEntropyDeviceConfiguration` and `VZVirtioBlockDevice` for the VZ disk image.

## Virtual hardware contract

Facts from `docs/vz-contract.md` and local EFI probes (historical probe logs are not part of the release evidence set):

| Resource | Value / behavior |
|---|---|
| RAM base | `0x70000000`; guest configured for 512 MiB (`MEMORY_SIZE=536870912` build setting; docs refer to 512 MiB VZ RAM) |
| PCI ECAM | `0x40000000` |
| PCI MMIO window | `0x50000000 - 0x6ffdffff` |
| GICv3 distributor | `0x10000000` |
| GICv3 redistributor | `0x10010000` |
| PL031 RTC | `0x20050000` |
| UART | None; no PL011 |
| Console | virtio-console PCI `1af4:1043`, modern virtio only; BAR0 is 64-bit |
| IRQs | Group 1 IRQ; virtual timer PPI 27; per-slot INTx SPI `32+slot` (not fully implemented in kernel) |
| Timer frequency | 24 MHz (`CNTFRQ_EL0 = 0x16e3600`) |
| Secondary CPUs | PSCI over HVC; EFI probe showed PSCI 1.1 (`0x00010001`), CPU_ON works for CPU1 with full MPIDR target `0x80000001`; kernel does **not** bring up CPU1 (host requests one CPU; `VZCPU::startCPU` is a stub) |

EFI probes observed: `CurrentEL=1`, advancing `CNTVCT_EL0`, virtio-console features/queue setup, `ICC_SRE_EL1=0x7`, GICD `CTLR 0x52 -> 0x53`, GICR `ISENABLER0=0x08000000` (PPI 27 only), and an EL1 handler receiving INTID `0x1b` (27). Disabling the physical timer before arming the virtual timer was required because UEFI's PPI 30 fired first. UEFI `ConOut` is not routed to virtio-console; with no GPU configured it has no observable target. Returning from `efi_main` re-enters the ESP image; probes used `ResetSystem(EfiResetShutdown)` for single-run deterministic exit.

## EFI loader and image construction

- Loader source: `probes/xnu-early/loader.c`; ESP/image builder: `probes/xnu-early/build.sh`; docs: `docs/xnu-early.md`, `docs/vz-contract.md`.
- Loader reads `\EFI\BOOT\KERNEL.MACHO` via EFI SimpleFileSystem, parses Mach-O 64 segments, allocates a 16 MiB-aligned 80 MiB destination window, copies to `base+0x4000`, zeroes BSS, and copies `ROOT.HFS` into the memory window at `root_pa=base+0x2000000`. It reserves the full 32 MiB ramdisk span (current root is 16 MiB) and sets `topOfKernelData` past it so XNU's `arm_vm_init` does not hand the root pages to the VM allocator.
- Builds a 1152-byte `boot_args` v2 at `base+0x1000000` (`virtBase=0xfffffff007000000`, `physBase=base`, memory size carried in boot args; command line `debug=0x8 serial=3 -noprogress rd=md0`).
- Synthesizes a flattened Apple device tree at `base+0x1040000` with `chosen` (including a RAMDisk memory-map entry), `cpus` (one `apple,vz-cpu`, `reg=0`, PSCI), `arm-io`/GIC, `vzconsole`, and `defaults` nodes.
- Prearms virtio-console TX queue 1 with descriptors (loader log + early marker); later loader versions prearm queue 0 as RX with 16 writable 64-byte buffers and export ring/buffer/notify properties in the `vzconsole` device-tree node.
- Notify address must be absolute `BAR0 + capability offset + queue offset x multiplier`; an earlier offset-only notify value caused a guest fault after MMU disable.
- Calls ExitBootServices, verifies success, cleans loader/kernel/boot-metadata caches to PoC, disables EL1 MMU/caches, and branches to the kernel entry with `x0=boot_args_pa`, `x1=early_console_pa`.
- Image builder: 64 MB FAT image created with `diskutil image create blank --format RAW --fs MS-DOS`, populated with `BOOTAA64.EFI`, `KERNEL.MACHO`, `ROOT.HFS`, AppleDouble files removed, detached, then GPT partition type rewritten to the ESP GUID (`C12A7328-...`) with GPT CRCs recomputed in Python. Loader compiled with `clang -target aarch64-unknown-windows -ffreestanding -O2` and linked with `lld-link /subsystem:efi_application /entry:efi_main /nodefaultlib`.
- Image artifact: 64,000,000 bytes, SHA-256 `2d383b491b89930f7e98d112cf54ac55440ba14c6993a4744992cd40e9453347`.

## XNU VZGENERIC kernel configuration and platform

Source lock: XNU base `0c7ff3823a5e7bc45a6a703fb9484691bfa7b1da` (`xnu-12377.101.15-24-g0c7ff3823`) + `patches/vzgeneric-scaffold.patch` (55,447 bytes; SHA-256 `ab3f3c39e420c4f4e8664427e54714a8c0dad2cb6e33c4124867e3649d7c3ef6`), producing deterministic local commit `fe7b2b36b8e01a8e17efb7bcdde305e45053cfdf` and kernel banner `xnu-12377.101.15-25-gfe7b2b36b` (no `-dirty`).

- **Machine config:** new `MASTER.arm64.vzgeneric` and `VZGENERIC.h`, with matching `board_config.h` block and IOKit config-table entry. Reuses some embedded ARM64/BCM2711 code paths (`VZGENERIC.h` defines `BCM2711 1`; build uses `-DARM64_BOARD_CONFIG_BCM -mcpu=apple-m1`); this is functional scaffold, not a clean upstreamable port. Plain arm64, no PPL/SPTM. Source pmap/asm (`nos_arm_pmap`, `nos_arm_asm`); no per-configuration KDK `lib*.os.*.a` archives are required.
- **VZPlatformExpert:** reports machine `arm64` and model `VZGeneric` (the fix for `hw.machine` and `uname -a`), maximum one CPU, publishes `IORTC` resource (removes a 30 s IOKit time stall), and performs PSCI `SYSTEM_OFF` on halt/restart.
- **VZCPU:** `IOCPU` nub matching `apple,vz-cpu`; reads device-tree `reg`, registers CPU 0, publishes boot/all-CPU IOKit keys, completes CPU initialization; `startCPU` is a stub returning success without secondary CPU bring-up.
- **GICv3 and timer:** `osfmk/arm64/machine_routines_vz.c` initializes GICD/GICR, Group 1 IRQs, SGI 0 IPI, PPI 27 level-triggered virtual timer, ICC system registers, and routes timer IRQ dispatch to `rtclock_intr`. Many GIC helpers (IPI send, mask/unmask, configure, pending, monitor enable) are no-ops; only the single-core timer path is proven.
- **Serial console:** `pexpert/arm/pe_serial.c` is an early polled virtio-console driver configured from synthesized DT properties (ring/avail/used/txbuf/notify addresses, RX ring/buffer/notify); `has_irq=false`; polling receives into a 256-byte FIFO and reposts descriptors. The 180-byte serial command envelope in the controller/plugin is a consequence of this simple protocol.
- **BSD surface:** `uipc_domain.c` attaches only `localdomain_s` (AF_UNIX) under `VZGENERIC`. `bsd/kern/vz_socket_stubs.c` provides stubs for missing INET/CFIL/socket-filter symbols; `net_stubs` is weak; MPTCP-only references are guarded. No inet/inet6 networking, no vsock; only AF_UNIX socketpair/pathname and local PTY/session primitives are verified.
- **Scaffold noise / gaps:** debug `kprintf`/`printf` in startup, bsd_init, pe_init, and IOKit paths; `DEBUG_BSDINIT 1`; empty `#if defined(ARM64_BOARD_CONFIG_VZGENERIC)` blocks in `vfs_syscalls.c`; `#if defined(BCM2711)` boundary hook in `start.s`; GIC/IPI stubs; no per-slot INTx or IRQ-driven virtio console. Functional but not a polished production port.

## HFS+ RAM root and root tree

- `support/root-image.py` builds a raw HFS+ volume from a local root tree using `hdiutil create -size 16m -fs HFS+ -volname XNURoot -layout NONE -format UDRW -srcfolder <tree> <dmg>`, validates the HFS+ signature `H+` at offset 1024, parses block/volume geometry from the HFS+ header at offset 1064, strips any container footer, and writes a page-aligned raw volume. The root is copied into RAM by the loader and mounted by XNU as `md0`.
- Root tree used in the 0.1.0 metrics: 371 files, 13,519,726 content bytes; rootfs configured as 16 MiB (16,777,216 bytes); overall VZ image 64,000,000 bytes.
- The root tree is a local build input (default `~/Code/darwin-micro-work/build/root/console-tree`), not committed. HFS/FAT metadata from Apple tools makes image bytes differ across builds even when contents are functionally equivalent; the kernel is the deterministic artifact.

## PID 1, shell and userspace

- `userspace/init.c` is staged as `/sbin/launchd` (script-driven substitute PID 1, not Apple's real launchd): it handles `--prepare-root` to remount `/dev/md0`, forks `/bin/sh /etc/rc`, provides respawn/recovery behavior, and listens for `/var/run/init.request` shutdown requests.
- `userspace/rc` and `userspace/zshrc` configure the console shell: `darwin# ` prompt, PATH, history under `/var/root`, and zsh completion initialization.
- Shell utilities and probe programs live under `userspace/`/`support/`/`probes/` in the local root tree; historical milestone 008 verified console-probe signal masks, fd 0/1/2 console setup, foreground tty, accounts, fenv, fork/exec shell, stderr, orphan adoption, 15 standalone utilities, session tests, and PTY probe.
- **Custom LibSystem:** `scripts/build-libsystem.sh` compiles committed wrappers (`chkstk.S`, `memsetchk.c`, `vz_socket_wrappers.c`, `vz_libc_wrappers.c`) with `xcrun clang -target arm64-apple-macos14 -isysroot "$SDK" -fno-builtin -fno-stack-protector -D_FORTIFY_SOURCE=0 -Os`, links `libSystem.B.dylib` with `init.o`, and reexports Apple system dylibs (`libsystem_kernel`, `libsystem_platform`, `libsystem_pthread`, `libsystem_malloc`, `libsystem_c`, `libsystem_blocks`, `libdyld`, `libsystem_info`, `libsystem_terminal`). Wrappers include raw `svc #0x80` socket calls, `forkpty` over `/dev/ptmx`, `select$DARWIN_EXTSN`, and stack-check shims. The build prints a SHA-256, but no LibSystem artifact hash is recorded in the release receipt/evidence.
- **Verified userspace/ABI primitives:** `uname -a` with full Darwin/arm64 output; file create/write/read/remove/cleanup; shell pipeline (`printf 'b\na\n' | sort`); AF_UNIX socketpair and pathname bind/listen/connect/accept; `sendmsg`/`recvmsg` and `SCM_RIGHTS`; PTY/ptmx and `forkpty` with child exit status; `select` read/write/listening readiness; `select$DARWIN_EXTSN`; kqueue/kevent readiness and accept; libevent kqueue/select probes; tmux PTY session (historical milestone 012).

## tmux integration

- Upstream tmux `osdep-darwin.c` forces an event backend by setting `EVENT_NOKQUEUE=1` and `EVENT_NOPOLL=1` in `osdep_event_init()`, selecting libevent's `select` backend on Darwin. On Darwin/µ, under forced select, the tmux client/server startup protocol stalled: the client queued identify and command messages but its event loop did not dispatch the peer-write callback.
- After verifying kqueue/kevent against libevent's probe and directly (socketpair readiness, listening accept, `SCM_RIGHTS`, `forkpty`, select, readv/writev), the minimal patch `patches/tmux-allow-kqueue-darwin.patch` removes the two `setenv()` calls. It does not modify libevent or its validation checks.
- Pinned tmux source: `49a37d454c3c79af7799d695d427befc6c36eac9` (`next-3.9`); built by `scripts/build-tmux.sh` against Homebrew libevent 2.1.13, ncurses 6.6, utf8proc 2.12.0, jemalloc 5.4.0; rewrites ncurses linkage to `/opt/homebrew/opt/ncurses/lib/libncursesw.6.dylib` and strips. Documented historical binary SHA-256 `09e5b459ee20e047368ac26ddcca8713608964a2bcec86d73a74da6e8ee11ec7` is **not** attached to current release evidence.
- Historical milestone 012 log verifies a PTY-backed interactive tmux session, `PTY_OK` pane output, `C-b d` detach, server persistence, `capture-pane -p` returning `PTY_OK`, and `kill-server`. It does **not** contain evidence for `new-session -d`, external `tmux ls`, `split-window`, `list-panes`, `%0:sh`/`%1:sh`, or `PANE1`; those earlier claims were retracted from the release baseline.
- Known nonblocking defect: direct foreground tmux commands whose stdio is `/dev/console` still hang in terminal-client handling. PTY-backed interactive sessions and redirected/non-tty clients are the verified paths.

## Guest controller and Apple Container plugin boundary

- `experiments/apple-container-runtime/darwin-mu/bin/darwin-mu` is a standalone Python serial controller for workload tests and the release workload. It boots fresh-state VMs via `vzprobe`, waits for `darwin# `, wraps commands in nonce begin/exit-status markers, enforces a 180-byte command limit, records real guest exit codes, and emits `MU_WORKLOAD_OK` only after all checks pass. It is not an XPC service plugin.
- `experiments/apple-container-runtime/darwin-mu-runtime/` is the separate Swift/XPC runtime plugin; architecture, XPC routes, bundle files, trial-Namespace CLI results, and limitations are detailed in `06_APPLE_CONTAINER_ARCH_INTEGRATION_LIMITS.md`.

## Architectural invariants and open gaps

- One guest CPU requested and registered; fresh EFI state and read-only disk by default; serial console as the verified control transport.
- Kernel source provenance and deterministic kernel build; image functional but non-byte-reproducible; external build inputs not committed.
- No network device/stack, no vsock, no persistent block disk, no host mounts, no GPU, no userland macOS frameworks, no macOS application compatibility, no attested/MAC hardening.
- Scaffold/debug code and BCM2711 reuse remain; secondary CPU startup, GIC helpers, and interrupt-driven console are unproven.
- Experimental plugin is isolated and narrow; native installed-namespace Apple Container CLI remains **UNVERIFIED**.
