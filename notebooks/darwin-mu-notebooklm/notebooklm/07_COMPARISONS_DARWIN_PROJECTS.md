# 07 — Comparison with Conventional macOS VMs, Linux Containers, PureDarwin, HakiOS and Other Darwin Projects

## Scope and evidence types

- **Internal [V]/[A]:** Darwin/µ facts come from the release repository, documentation, source patches and release evidence summarized in `02`–`06`.
- **External context:** descriptions of Apple Virtualization.framework, Linux containers, PureDarwin, HakiOS, Darling and QEMU `vmapple` are based on public sources accessed 2026-12-15 and are not verified by building/running those projects. External project status changes; consult current upstream docs. URLs are listed in `13_SOURCE_INDEX.md`.
- **Analysis:** comparisons and threat-model statements are interpretation grounded in the verified scope; no independent security audit or clean-room reproduction was performed for this packet.

## What Darwin/µ actually is, in one sentence

A minimal, source-built ARM64 Darwin appliance for Apple Virtualization.framework’s generic EFI platform, with a single vCPU, 16 MiB HFS+ RAM root, serial shell, narrow BSD/LibSystem/PTY/AF_UNIX/kqueue substrate, historical tmux PTY support, and an isolated experimental Apple Container runtime plugin over serial — not macOS, not Linux containers, and not a general-purpose OS.

## Comparison table

| Project / technology | What runs | Kernel / userspace | Substrate / isolation | Relation to Darwin/µ |
|---|---|---|---|---|
| **Darwin/µ (uDarwin) 0.1.0** | Minimal ARM64 Darwin appliance: serial shell, core tools, tmux PTY historical evidence, experimental runtime plugin | Source-built pinned XNU `VZGENERIC` + custom minimal LibSystem/root; no macOS frameworks, no Linux ABI | Apple VZ generic EFI VM, 1 vCPU, RAM root; single-tenant test vehicle; trial namespace for CLI plugin | Subject of this packet |
| **Conventional macOS VM** | Full macOS | Apple macOS kernel + Apple userland/boot chain; APFS, frameworks, GUI | `VZMacPlatformConfiguration` + `VZMacOSBootLoader` + macOS restore image/installer; hardware VM isolation; heavier | Darwin/µ uses `VZGenericPlatformConfiguration` + `VZEFIBootLoader` and open XNU/custom root; no macOS userland, apps, GUI, APFS, Metal, Secure Boot chain, or macOS compatibility |
| **Linux containers (traditional)** | Linux processes from OCI/rootfs | Host Linux kernel + Linux userland; namespaces + cgroups; shared host kernel | Process isolation, resource limits; mount/network/user namespaces; not a VM | Darwin/µ has no Linux kernel/ABI, namespaces/cgroups, pivot_root, overlayfs, binfmt_misc, netlink, or OCI rootfs mount |
| **Apple `container` default path** | Linux containers as lightweight VMs | Linux Kata kernel + `vminit`/runc; OCI images | Apple Virtualization.framework, Containerization, one Linux VM per container, vmnet, vsock, virtiofs/virtio-blk, XPC | Darwin/µ plugin speaks a subset of runtime XPC but controls a Darwin guest over serial; trial runs commands in Darwin/µ root, not Linux image; native installed CLI unverified |
| **PureDarwin** | Community standalone Darwin; broader desktop/bring-up work | Apple XNU releases + ported open-source software, Wayland/Mesa/GTK etc.; Apple SDK required | QEMU runners/hardware/desktops (x86_64 “Argon” desktops, arm64 shell/QEMU, Jetson TX1 per handbook); much broader | Different scope and target; Darwin/µ is a narrow VZ-generic appliance; docs cite PureDarwin virtio-pci/PCI-ECAM logic as direction, not vendored |
| **HakiOS** | Apple XNU/Darwin on phones and QEMU | XNU + custom loader/drivers/stand-ins for closed Apple components; user space built locally from Apple release files | Phone hardware/QEMU; broader device port | Inspiration/reference for GenericARM GICv3/PSCI/PE pieces; `contrib/hakios-generic` vendored reference files at upstream commit `e0a081a` (README says not compiled as-is); not the same product |
| **Darling** | macOS binaries on Linux | Mach-O loader + `darlingserver` implementing Mach/POSIX/Darwin syscalls atop Linux; reimplemented frameworks (Foundation, AppKit via Cocotron, CoreAudio etc.) | Linux kernel/userspace, no VM | Translation/personality layer, not a Darwin distribution or hypervisor guest; different problem |
| **QEMU `vmapple`** | macOS guest under QEMU | Apple macOS guest | QEMU on Apple Silicon/macOS 12+ host; requires an existing VZ macOS VM image; QEMU emulates the VZ device model but not Virtualization.framework code; guest versions >12.x noted unsupported | Another macOS-VM path; not a minimal open Darwin distribution; Darwin/µ explicitly rejects QEMU/software emulation |

## Dimension-by-dimension comparison

| Dimension | Darwin/µ | Conventional macOS VM | Linux container | PureDarwin | HakiOS | Darling |
|---|---|---|---|---|---|---|
| Kernel | Pinned open XNU + local VZGENERIC patch | Apple macOS kernel | Host Linux kernel (or Linux VM kernel) | Apple XNU (versions vary) | Apple XNU + custom support | Linux kernel + syscall shim |
| Boot | Custom EFI loader + boot_args + ADT under VZGeneric | `VZMacOSBootLoader` + macOS restore image | Container runtime/VM boot | Varies (QEMU/hardware, many targets) | Custom loader (phones/QEMU) | Normal Linux boot |
| Userland | Minimal custom root/LibSystem/zsh/tmux | Full macOS | Distro/OCI image | Ported OSS + Darwin pieces, broader | Apple release files assembled locally | Reimplemented Darwin frameworks |
| Host requirement | Apple Silicon macOS 27.3 + Apple SDK/KDK/Xcode | Apple Silicon macOS with Virtualization.framework | Linux (or Apple container on macOS) | Multiple hosts/hardware; Apple SDK | Phone/QEMU | 64-bit x86 Linux |
| macOS app compatibility | No | Yes (the point of macOS) | No | Partial/not the same as macOS | Not a desktop macOS | Some Darwin binaries on Linux |
| Linux container execution | No | Can run separately (not part of guest) | Yes (the point) | No | No | Linux host can run containers separately |
| Persistent storage | No (RAM root; RO disk default) | Yes (APFS virtual disk) | Yes (rootfs/mounts) | Varies | Varies | Host filesystem |
| Networking | None | Yes | Yes | Varies | Phone/emulated networking | Host Linux |
| GPU/display | None | Metal/GPU virtualized | Host/hardware | Varies (broad) | Phone display/GPU work | Host |
| Security boundary | Apple hardware VM; no hardened guest security/MAC/attestation | Apple VM boundary + macOS security stack | Namespaces/cgroups; kernel shared | Varies by port | Phone hypervisor/hardware | Linux kernel boundary |
| Build reproducibility | Kernel deterministic; image not byte-identical; external local inputs | Apple-provided restore image | Image digests/OCI | Nix/QEMU/CI per project | Local Apple files/scripts; fast-moving | Build from Linux sources |
| Status | 0.1.0 minimal appliance + isolated experimental runtime plugin | Mature product path | Mature ecosystem | Community/broader bring-up | Experimental community project | Experimental/compatibility layer |

## Not a full macOS VM

Darwin/µ lacks the entire macOS product stack: no macOS userland, Finder/WindowServer, Apple frameworks, Metal/GPU, audio, networking, APFS, sealed boot, Secure Boot chain, or `VZMacOSBootLoader`/restore-image install. It runs Apple’s open-source XNU with a new minimal platform expert and a custom minimal LibSystem/root. It cannot run typical macOS applications or claim macOS compatibility. Calling it a “macOS VM” would misstate the architecture and the verified evidence.

## Not a Linux container runtime

Darwin/µ has no Linux kernel, Linux ABI, namespaces/cgroups, `pivot_root`, capabilities, overlayfs, `binfmt_misc`, netlink, or OCI rootfs mounting. Apple Container’s normal guest contract depends on all of these plus vsock/virtiofs/virtio-blk/vmnet. The Darwin/µ plugin is a compatibility shim over a Darwin guest and serial marker protocol. The verified isolated CLI run demonstrates the stock CLI/apiserver/runtime XPC lifecycle and exit-status mapping, not execution of Alpine Linux binaries or image contents; absence of mounts/copy-in/vsock makes image-root execution impossible in the verified build. The native installed-namespace CLI path remains **UNVERIFIED**.

## Relationship to PureDarwin and HakiOS

- **PureDarwin:** the handbook describes a community standalone Darwin built from Apple open source plus other open-source code, with broader desktop/hardware targets (x86_64 desktops, arm64 shell/QEMU, Jetson TX1) and a user-supplied Apple SDK. Darwin/µ does not try to be a general desktop; it targets one VZ generic platform. `docs/vz-contract.md` cites PureDarwin `IOVirtIOTransport`/`PDArmPCI` logic as a direction for virtio-pci/PCI-ECAM, but no PureDarwin source tree is vendored in the release repository.
- **HakiOS:** public project booting Apple XNU on Qualcomm phones and in QEMU with its own loader/drivers and stand-ins for closed Apple components; its README describes full Darwin 26/27 user space built locally from Apple files. Darwin/µ vendored four HakiOS generic ARM64 reference files plus README under `contrib/hakios-generic/` from upstream commit `e0a081a` (`common`); the README says they are not compiled into Darwin/µ as-is. HakiOS is an inspiration/reference for GenericARM GICv3/PSCI/PE pieces, not the same product.
- **Darling:** a Linux userspace runtime translating Mach-O/Darwin APIs onto Linux (Mach-O loader, `darlingserver`, reimplemented frameworks), not a hypervisor guest or standalone Darwin kernel/distribution. It solves a different problem.
- **QEMU `vmapple`:** emulates the device model Virtualization.framework exposes to macOS guests and requires an Apple Silicon/macOS 12+ host and an existing VZ macOS VM image; macOS guest versions newer than 12.x are noted unsupported. It is another path to macOS VMs, not a minimal open Darwin appliance; Darwin/µ rejects QEMU/software emulation by design.

## Threat model, security scope and non-equivalence

- The meaningful isolation boundary for Darwin/µ is Apple’s hardware-assisted Virtualization.framework VM: the host harness uses fresh EFI variables and read-only disk attachment by default. Those defaults reduce state persistence risk for tests but do not make the guest a security product.
- Darwin/µ adds no attested boot, no MAC/sandbox hardening, no multi-tenant separation, no network attack surface hardening (indeed, no networking), and no untrusted-workload containment. The serial control channel assumes a trusted host-side controller and has a 180-byte command envelope; it is not a hardened bulk/remote protocol.
- The Apple Container trial namespace isolates the installed container runtime **operationally**, not as a security boundary: it relies on copied binaries, same-length literal renames, ad-hoc signing, separate app/install roots, and trial labels. It is not a production migration or security isolation mechanism.
- No independent security audit, fuzzing, or clean-room reproduction was performed for this packet; external project descriptions are context, not endorsement or verification.
