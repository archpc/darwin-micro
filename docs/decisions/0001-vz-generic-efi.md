# ADR 0001: VZGenericPlatform + VZEFIBootLoader for Darwin/µ

Date: 2026-12-15
Status: accepted

## Decision

Darwin/µ targets Apple Virtualization.framework generic ARM64 guests booted
through EFI. Primary configuration:

- `VZGenericPlatformConfiguration`
- `VZEFIBootLoader` with a host-side `VZEFIVariableStore`
- virtio-pci storage, console, entropy and (later) network devices
- standalone Darwin root and source-built XNU platform support

QEMU, Raspberry Pi/BCM2711 and software CPU emulation are retired. VMAPPLE is
reference-only unless it can satisfy the standalone-distribution objective
without a conventional macOS installation.

## Evidence

- Public VZ API has no custom-XNU boot loader; `VZMacOSBootLoader` has no kernel
  URL or boot-args property. `VZEFIBootLoader` boots arbitrary EFI payloads.
- `vzprobe` booted `BOOTAA64.EFI` and observed `DARWIN-MU-EFI-PROBE-OK` written
  to the EFI variable store.
- VZ generic platform has no PL011 UART; console is virtio-console PCI.

## Consequences

- XNU needs a new minimal platform expert for VZ generic hardware (GICv3,
  generic timer, virtio-pci, EFI handoff), not the Apple VMAPPLE HVC services.
- Early bring-up output must come from an EFI/virtio-console path.
- Proprietary KDK platform archives are not acceptable as a hard dependency
  unless a concrete, reproducible incompatibility proves them necessary.
