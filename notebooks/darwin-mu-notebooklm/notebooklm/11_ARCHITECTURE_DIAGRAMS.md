# 11 — Architecture Diagrams

All diagrams are ASCII/text representations intended for accurate mental-model building. They are simplified; exact source/evidence references are in the surrounding documents. `[V]` indicates components/values backed by source or release evidence; `[H]` historical probe facts; `[E]` experimental.

## 1. End-to-end boot and control path

```text
                         macOS 27.3 arm64 host
┌─────────────────────────────────────────────────────────────────────────┐
│  host/vzprobe/vzprobe  (Swift, Virtualization.framework)               │
│  ┌─────────────────────────┐   ┌─────────────────────────────────────┐  │
│  │ VZGenericPlatformConfig │   │ VZEFIBootLoader + EFIVariableStore │  │
│  │ cpuCount = 1            │   │ fresh EFI vars by default           │  │
│  │ 512 MiB RAM             │   │ --reuse-vars opt-in                 │  │
│  └─────────────────────────┘   └─────────────────────────────────────┘  │
│  ┌─────────────────────────┐   ┌─────────────────────────────────────┐  │
│  │ VZVirtioBlockDevice     │   │ VZVirtioConsole (serial stdio)      │  │
│  │ read-only by default    │   │ VZVirtioEntropy                     │  │
│  └───────────┬─────────────┘   └───────────────┬─────────────────────┘  │
└──────────────┼─────────────────────────────────┼────────────────────────┘
               │                                 │
               v                                 v
  build/darwin-mu-vz.img                 serial console in/out
  (64,000,000 B GPT/ESP disk)                     │
  ┌────────────────────────────────┐              │
  │ \EFI\BOOT\BOOTAA64.EFI         │              │
  │ \EFI\BOOT\KERNEL.MACHO         │              │
  │ \EFI\BOOT\ROOT.HFS (16 MiB)    │              │
  └───────────────┬────────────────┘              │
                  v                               │
  EFI loader (BOOTAA64.EFI)                       │
  - parse Mach-O; map kernel; copy ROOT.HFS       │
  - build boot_args v2 + Apple DT                 │
  - prearm virtio-console RX/TX queues            │
  - ExitBootServices; clean; jump to XNU          │
                  │                               │
                  v                               │
  XNU VZGENERIC kernel                            │
  - VZPlatformExpert / VZCPU (CPU0)               │
  - GICv3 + PPI 27 timer; polled virtio-console   │
  - AF_UNIX localdomain, PTY/ptmx, HFS+ md0       │
  - bsd_init -> /sbin/launchd -> /etc/rc -> zsh   │
                  │                               │
                  └────────── darwin# prompt ──────┘
```

Additional host-side controllers **[E]** sit beside the boot path: `darwin-mu` (Python serial controller/workload) and `darwin-mu-runtime` (Swift XPC plugin that spawns `vzprobe` and talks to the same serial console).

## 2. Disk image and memory handoff layout

```text
build/darwin-mu-vz.img (64,000,000 bytes) [V]
┌──────────────────────────────────────────────────────────────┐
│ GPT + ESP (FAT)                                               │
│   /EFI/BOOT/BOOTAA64.EFI  (loader)                            │
│   /EFI/BOOT/KERNEL.MACHO  (XNU VZGENERIC)                     │
│   /EFI/BOOT/ROOT.HFS      (HFS+ raw root, 16 MiB)             │
└──────────────────────────────────────────────────────────────┘

Guest physical memory (512 MiB configured; RAM base 0x70000000) [V]/[H]
┌──────────────────────────────────────────────────────────────┐
│ base + 0x0000000 : EFI/loader identity-mapped window (80 MiB) │
│                    allocated 16 MiB aligned; kernel at +0x4000│
│ base + 0x1000000 : boot_args v2 (1152 B)                      │
│ base + 0x1040000 : flattened Apple device tree (ADT)          │
│ base + 0x2000000 : ROOT.HFS copy (16 MiB root; 32 MiB ceiling)│
│                    topOfKernelData placed past ramdisk        │
└──────────────────────────────────────────────────────────────┘

Boot-arg cmdline [V]:
  debug=0x8 serial=3 -noprogress rd=md0
Device-tree nodes [V]:
  chosen (RAMDisk memory-map) / cpus (apple,vz-cpu, reg=0, PSCI)
  arm-io/gic / vzconsole (rings, buffers, notify) / defaults
```

Loader notify rule **[H]**: absolute address = `BAR0 + capability offset + queue offset × multiplier`; offset-only notify caused a post-MMU-disable guest fault.

## 3. XNU VZGENERIC platform and BSD/userland layers

```text
┌─────────────────────────────────────────────────────────────────────┐
│ XNU VZGENERIC (source-built; pinned base + vzgeneric scaffold)      │
│                                                                     │
│  platform expert layer                                              │
│  ┌─────────────────────────┐   ┌─────────────────────────────────┐  │
│  │ VZPlatformExpert        │   │ VZCPU (apple,vz-cpu)            │  │
│  │ machine=arm64           │   │ reg=0; registers CPU0           │  │
│  │ model=VZGeneric         │   │ startCPU stub (no SMP)          │  │
│  │ IORTC resource          │   │ all-CPU/boot IOKit keys         │  │
│  │ PSCI SYSTEM_OFF         │   └─────────────────────────────────┘  │
│  └───────────┬─────────────┘                                        │
│              │                                                      │
│  ┌───────────v─────────────┐   ┌─────────────────────────────────┐  │
│  │ GICv3 + timer           │   │ pe_serial (virtio-console)      │  │
│  │ GICD 0x10000000         │   │ polled TX/RX; has_irq=false     │  │
│  │ GICR 0x10010000         │   │ 256-byte FIFO; DT ring props    │  │
│  │ Group1; SGI0; PPI27     │   └───────────────┬─────────────────┘  │
│  │ rtclock_intr; many      │                   │                    │
│  │ GIC helpers stubbed     │                   │                    │
│  └───────────┬─────────────┘                   │                    │
│              │                                 │                    │
│  ┌───────────v─────────────────────────────────v─────────────────┐  │
│  │ BSD layer                                                      │  │
│  │  AF_UNIX only (localdomain_s); no INET/INET6/vsock             │  │
│  │  PTY/ptmx; HFS+ md0 mounted from loader RAM disk               │  │
│  │  bsd_init -> /sbin/launchd (script PID1) -> /etc/rc -> /bin/zsh│  │
│  └───────────────────────────┬────────────────────────────────────┘  │
└──────────────────────────────┼──────────────────────────────────────┘
                               v
┌─────────────────────────────────────────────────────────────────────┐
│ Userspace root (HFS+ RAM volume; 16 MiB)                            │
│  /sbin/launchd (userspace/init.c)   /bin/sh /etc/rc                 │
│  zsh (darwin# prompt, /var/root history)                            │
│  custom libSystem.B.dylib wrappers (socket/forkpty/select/chkstk)   │
│  core shell utilities; PTY/AF_UNIX probe programs; tmux (patched)   │
└─────────────────────────────────────────────────────────────────────┘
```

## 4. Apple Container runtime plugin protocol and trial E2E path

```text
TRIAL NAMESPACE ONLY (com.apple.containex.*) [V trial / native UNVERIFIED]
┌─────────────────────────────────────────────────────────────────────┐
│ trial `container` CLI                                               │
│   -> trial apiserver (renamed launchd label/Mach service)           │
│   -> launchd runtime plugin job for container UUID                  │
│        darwin-mu-runtime start --root <bundle> --uuid <uuid>        │
│        Mach service: com.apple.containex.runtime.darwin-mu-runtime. │
│                        <uuid>                                       │
│                                                                     │
│  1. RuntimeClient connects to Mach service, sends                   │
│     com.apple.container.runtime/createEndpoint                      │
│  2. Plugin returns runtimeServiceEndpoint (anonymous connection)    │
│  3. Client opens container connection; sends lifecycle/process      │
│     routes (route key: com.apple.container.xpc.route)               │
│                                                                     │
│  Implemented routes [E]:                                            │
│   createEndpoint, bootstrap, state, statistics (stub),              │
│   createProcess, start, wait, kill (local 137 for non-init),        │
│   resize (noop), stop, shutdown, clean (noop)                       │
│  Explicit unsupported [E]: dial, copyIn, copyOut, snapshotDisk      │
│                                                                     │
│  Plugin internals [E]:                                              │
│   runtime-configuration.json -> writes config.json/options.json     │
│   spawns vzprobe <image> <temp/vars.bin> 3600                       │
│   waits for darwin# ; runs shell-quoted command over serial         │
│   nonce markers; max 180 UTF-8 bytes; default 120 s timeout          │
│   commands execute in Darwin/µ guest root, NOT Alpine Linux rootfs  │
└─────────────────────────────────────────────────────────────────────┘

Installed namespace boundary:
  /opt/homebrew/Cellar/container/1.7.1_3 and com.apple.container.*
  apiserver remain untouched; native installed-namespace execution
  is UNVERIFIED. Trial uses fixed DNS ports 1053/2053 (bind collision
  logged, nonfatal for tested path) and --network none.
```

Trial results **[V trial]**: `/bin/uname -a` rc 0 full Darwin output; `/bin/echo` rc 0 (`container-cli-ok`); `/bin/sh -c 'exit 7'` rc 7; auto-remove; installed apiserver PID unchanged (`28623`). Log hash `9d0f71ce...`.

## 5. Verification and evidence pipeline

```text
source + local inputs
  ├─ pinned XNU base + patches/vzgeneric-scaffold.patch
  ├─ local SDK/KDK (toolchain/ gitignored)
  ├─ local root tree / runtime tree / kernel archives
  └─ scripts/build-{kernel,image,libsystem,tmux,plugin}.sh
                │
                v
artifacts: kernel (deterministic hash) + image (functional, not byte-identical)
           + vzprobe + darwin-mu controller + darwin-mu-runtime plugin
                │
                v
scripts/verify-release.sh  (set -euo pipefail; evidence first)
  ├─ 11 Python tests
  ├─ fresh-state workload + transcript checker + raw serial assertions
  ├─ 20 fresh-state boot benchmark (JSON samples/statistics)
  ├─ plugin serial/route self-tests + Swift typecheck
  ├─ artifact SHA-256 + host metrics
  └─ RELEASE_VERIFICATION_PASSED
                │
                v
make-release-receipt.py -> release/0.1.0/receipt.json
                           (source_commit, artifacts, benchmark, limits)

separate opt-in gate:
scripts/e2e-container-cli.py -> isolated com.apple.containex trial CLI E2E
                               -> container-cli-e2e.log (CONTAINER_CLI_E2E_OK)
                               -> installed apiserver PID unchanged
```

Key hashes: kernel `807e1cd22ab7...` (two clean builds identical); image `2d383b491b89...`; harness `217c2c00a499...`; plugin `6f419fa96a6b...`; evidence hashes and milestone snapshot hashes are in `13_SOURCE_INDEX.md`.
