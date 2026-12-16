# 01 — Origins, Motivation, Intended Use Cases and Design Philosophy

## Executive summary

Darwin/µ (also written “Darwin/mu” or “uDarwin” in notes) is a minimal, source-built ARM64 Darwin distribution created on 2026-12-15. It targets only Apple Virtualization.framework's generic ARM64 platform: `VZGenericPlatformConfiguration` plus `VZEFIBootLoader`. Its purpose was to move from a conventional macOS installation and from earlier Raspberry Pi/QEMU experiments to a standalone, source-accounted Darwin system that can boot on Apple Silicon under Apple's own hardware-assisted virtualization.

The project produced a verified 0.1.0 baseline: a pinned, patched XNU `VZGENERIC` kernel booting through a custom EFI loader onto a writable 16 MiB HFS+ RAM root, startup of a script-driven PID 1 (`/sbin/launchd`), a zsh prompt (`darwin#`), PTY/AF_UNIX/LibSystem primitives, historical PTY-backed tmux evidence, and an isolated experimental Apple Container runtime plugin. It is not a full macOS distribution, not a Linux container runtime, and not a general-purpose secure multi-tenant platform.

## Project origins and historical context

- The project wiki entry for `darwin-mu` was created and updated on 2026-12-15. It describes the goal as a “minimal, source-built ARM64 Darwin distribution for Apple Virtualization.framework (`VZGenericPlatform` + `VZEFIBootLoader`), eventually with `tmux` as the primary interactive environment and Apple Container integration.”
- The repository history is consolidated onto one day, 2026-12-15 EST: 50 commits span 12:06–20:33, from the first VZ EFI platform probe (`de61d2e`) through the final 0.1.0 receipt (`31be88d`). This reflects a fast, instrumented bring-up campaign rather than a long-lived upstream project.
- Earlier work retained only for provenance included a Raspberry Pi/BCM2711 XNU branch (`xnu-on-pi` at `684b06fcabba2983931ee3766a2f47bf776b8327`), KDK 26.5, a Swift development snapshot, and Pi/QEMU-era userspace notes. ADR 0001 and the repository’s standing constraints retired QEMU, Raspberry Pi/BCM2711 production targets, software CPU emulation, and alternative hypervisors. The historical BCM2711 kernel was reused only as a disposable payload to prove the EFI-loader-to-XNU entry boundary in milestone 001.
- The VZ pivot was based on local probes and public VZ surveys. Apple’s public VZ API has no custom-XNU `VZMacOSBootLoader` kernel-URL property; `VZEFIBootLoader` can boot an arbitrary EFI payload. VZGenericPlatform exposes no PL011 UART, so the project built a virtio-console PCI path.
- The repository names two related references: HakiOS, for generic ARM64 platform/GICv3/PSCI/PIC design direction (upstream commit `e0a081a`, branch `common`), and PureDarwin, for virtio-pci/PCI-ECAM direction (`IOVirtIOTransport`/`PDArmPCI`). HakiOS reference files were vendored under `contrib/hakios-generic/`; its README says they are inputs/reference for a VZGENERIC configuration and were not compiled into Darwin/µ as-is. No PureDarwin source tree is vendored.
- The dedicated development repository is `~/Code/darwin-micro` (local development; `main` at `a0ad856` in this snapshot). The verified release branch lives in `~/Code/darwin-micro-release` (`release/0.1.0`, final branch head `31be88d`; annotated tag `v0.1.0` points to `e166a11`). The project GitHub repository is `https://github.com/archpc/darwin-micro` (GitHub visibility: private) and is the publication target.

## Motivation

The project was motivated by a combination of systems-engineering and verification goals:

1. **Boot Darwin from open source on Apple-native virtualization.** Rather than installing macOS or using QEMU/BCM2711, demonstrate a minimal, source-built XNU machine configuration that runs under Apple Virtualization.framework's generic EFI platform.
2. **Own the full boot contract.** Build and understand each layer: GPT/ESP image, EFI loader, Mach-O kernel load, Apple device tree, `boot_args` v2, GICv3/timer, virtio-console, HFS+ RAM root, PID 1, and userspace.
3. **Establish a narrow userspace/ABI base.** Verify the primitives needed for an interactive shell and tmux: console RX/TX, PTYs, `forkpty`, AF_UNIX sockets, `SCM_RIGHTS`, select, kqueue/kevent, custom LibSystem wrappers, and shell utilities.
4. **Explore Apple Container integration on a Darwin guest.** Apple's container tool normally runs Linux microVMs with `vminit`, vsock, virtiofs, and Linux assumptions. The experiment asked whether a Darwin guest could expose the Apple Container runtime XPC contract using a Darwin-native guest and serial control channel, isolated from the installed runtime.
5. **Practice evidence-driven release engineering.** Replace milestone markers and prose claims with raw serial logs, machine-checkable exit statuses, deterministic kernel builds, repeatable benchmarks, receipts, and explicit limitations.

## Intended use cases

### Clearly supported / intended

- **ARM64 Darwin kernel and platform bring-up lab:** studying XNU on `VZGenericPlatform`, platform experts, CPU registration, GICv3/timer, polled virtio-console, and generic ARM64 boot paths.
- **EFI/VZ firmware and boot-contract experiments:** custom EFI loader, Mach-O mapping, Apple device tree synthesis, `boot_args`, and virtio queue handoff.
- **Minimal Darwin userspace and ABI testbed:** verifying PTY, AF_UNIX, `SCM_RIGHTS`, select/kqueue, LibSystem wrapper behavior, zsh startup, script-driven PID 1, and tmux event-loop compatibility.
- **Guest controller and runtime-protocol prototype:** a serial marker controller (`darwin-mu`) and an experimental Apple Container XPC runtime plugin (`darwin-mu-runtime`) for learning the plugin lifecycle and container/process routes.
- **Reproducible evidence and release-methodology demonstration:** pinned XNU base plus patch, deterministic kernel builds, raw workload/benchmark evidence, a release gate, and receipt generation.
- **Single-tenant local development appliance:** a controlled, trusted-host, single-vCPU guest for experiments where a small, inspectable root and serial shell are the point.

### Explicitly not intended / not supported

- General-purpose desktop or laptop macOS replacement.
- Running typical macOS applications, Finder/WindowServer, Apple frameworks, Metal/GPU workloads, audio, or APFS/sealed-boot macOS installations.
- Running Linux containers or OCI images as workloads. The Apple Container plugin is a Darwin guest runtime shim; it has no Linux ABI, no image-root mount, no namespaces/cgroups, and no guest networking.
- Production container runtime migration in place of the installed Apple Container 1.7.1 runtime.
- Multi-tenant or untrusted-code isolation. The VZ hardware VM is the meaningful isolation boundary; Darwin/µ adds no attested boot, MAC/sandbox hardening, network attack-surface hardening, or multi-tenant separation.
- Persistent storage, host file sharing, GPU, networking, multi-CPU scalability, or high-throughput I/O.
- A native installed-namespace Apple Container CLI verification. That remains **UNVERIFIED**; only the isolated renamed `com.apple.containex.*` trial namespace was tested.

## Design philosophy and governing constraints

The repository states standing constraints in `README.md`; these shaped every architecture decision:

1. **Apple-native, hardware-assisted virtualization only.** Target `VZGenericPlatformConfiguration` + `VZEFIBootLoader`. No QEMU, no Raspberry Pi/BCM2711 production target, no software CPU emulation, no alternative hypervisor or runtime.
2. **Retain the local Apple toolchain, but keep it out of Git.** The host uses macOS 27.3, Xcode 27.3, `MacOSX27.3.sdk`, and KDK 27.3 (`KDK_27.3_26C60.kdk`). `toolchain/` is local-only and gitignored; acquisition scripts, checksums, patches, and verified evidence are committed. Several gigabytes of Apple developer tooling are not committed.
3. **Source-built, pinned, provenance-accounted XNU.** Build from pinned base `0c7ff3823a5e7bc45a6a703fb9484691bfa7b1da` plus the tracked `patches/vzgeneric-scaffold.patch`, with fixed build date, source-prefix mapping, and deterministic linker flags so the kernel banner has no `-dirty` suffix and clean builds match byte-for-byte.
4. **Minimal, inspectable root and explicit hardware.** One guest CPU requested by the host and registered by the guest (CPU 0); fixed 512 MiB guest RAM; 16 MiB HFS+ RAM root; serial console as the early control path. Simplicity beats hidden complexity.
5. **Isolation from installed Apple Container runtime.** Experimental plugin work stays outside `/opt/homebrew/libexec/container-plugins` and the installed app root. Trial services use renamed `com.apple.containex.*` labels in a scratch root; the installed `com.apple.container.*` runtime remains untouched.
6. **Fresh-state verification by default.** The host harness defaults to fresh EFI variable state and read-only disk attachment; reusing EFI vars (`--reuse-vars`) or writing the disk (`--writable-disk`) is explicit. Timeout arguments are validated, and timeout-stop completion is enforced.
7. **Verify outcomes, not promises.** Success markers must follow real guest command exit statuses; `scripts/check-transcript.py` rejects premature markers, nonzero statuses, and known historical failure text. Historical milestone prose is treated as provenance, not as release evidence.
8. **Separate historical evidence from release evidence.** Milestones 001–014 live as immutable historical snapshots; the 0.1.0 gate and receipt cite current evidence under `release/0.1.0/evidence/`.
9. **Record limitations and contradictions.** Known defects (direct foreground tmux on `/dev/console`, serial 180-character envelope, image non-determinism, unsupported container routes, native CLI unverified) are documented rather than smoothed over.
10. **Safety/authority boundaries.** No host service changes, no sudo, no installed runtime modifications, and no claims of production readiness beyond what the evidence shows.

## Goals versus non-goals at a glance

| Dimension | Darwin/µ 0.1.0 goal | Explicit non-goal / boundary |
|---|---|---|
| Kernel | Source-built XNU ARM64 `VZGENERIC` | Full macOS kernel feature set or userland |
| Boot | EFI loader under `VZGenericPlatform` + `VZEFIBootLoader` | `VZMacOSBootLoader` / macOS restore image |
| Root | 16 MiB HFS+ RAM disk, writable in RAM | Persistent root, APFS, sealed system volume |
| Userspace | launchd/PID 1, zsh, core shell tools, PTY/AF_UNIX/LibSystem, tmux PTY path | macOS app compatibility, GUI, frameworks, GPU |
| CPU | Single vCPU, CPU 0 | SMP / secondary CPU bring-up |
| Network | None; virtio-console serial only | TCP/IP, virtio-net/vmnet, vsock |
| Storage | RAM only; host disk attached read-only by default | virtio-blk persistent disk, virtiofs mounts |
| Container integration | Isolated experimental runtime plugin; trial namespace CLI lifecycle; serial command/exit mapping | Native installed-namespace verification; Linux container execution |
| Security | Trusted local test vehicle inside Apple's hardware VM | Attested boot, MAC/sandbox hardening, multi-tenant isolation |
| Reproducibility | Deterministic kernel from pinned base + patch | Byte-identical HFS/FAT image or clean-machine build from repo alone |

## What “0.1.0” meant to the project

The release notes describe 0.1.0 as a minimal ARM64 Darwin guest booted through Virtualization.framework with source-built XNU, a writable 16 MiB HFS+ RAM root, PID 1/launchd, zsh, core shell utilities, PTY/AF_UNIX/LibSystem support, tmux, and an isolated experimental Apple Container runtime plugin using the serial guest channel. The release fixed the confirmed review findings: `uname -a` exit/full output, final workload markers, clean kernel provenance, CPU topology matching, fresh/read-only harness defaults, raw benchmark evidence, and explicit Apple Container integration boundaries.

The project is best understood as a carefully verified bring-up appliance and research artifact, with an unusually strict evidence culture, rather than as a finished operating-system distribution.
