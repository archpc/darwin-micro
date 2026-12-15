# Darwin/µ

Minimal, source-built ARM64 Darwin distribution targeting **Apple
Virtualization.framework** (`VZGenericPlatformConfiguration` +
`VZEFIBootLoader`) and eventual native Apple Container integration.

Standing constraints:

- Apple-native, hardware-assisted virtualization only. No QEMU, no BCM2711 /
  Raspberry Pi target, no software CPU emulation, no alternate hypervisor.
- Retain Honk's macOS 27.3 SDK, Xcode 27.3 and KDK 27.3.
- `toolchain/` is local-only and gitignored. Acquisition scripts, checksums and
  patches are committed.
- Experimental VZ work stays separate from any installed Apple Container runtime.

## Status (first executable probe)

`probes/efi-hello` is a 2.5 KiB `BOOTAA64.EFI` that runs under
`VZGenericPlatform + VZEFIBootLoader` and writes an EFI variable. The host
`vzprobe` runner booted it and the host-side variable store contains
`DARWIN-MU-EFI-PROBE-OK`. This proves EFI handoff and arbitrary EFI payload
execution on VZ.

VZ exposes **no PL011 UART** for the generic platform (console is virtio-console
PCI). The first probe therefore proves execution via the EFI variable store, not
serial output. Next: an EFI virtio-console driver or loader-owned transport for
early console.

## Layout

- `host/vzprobe/` — Swift VZ host harness (VZGenericPlatform, EFIBootLoader,
  virtio-blk, virtio-console serial, EFI variable store).
- `probes/efi-hello/` — minimal UEFI executable probe.
- `scripts/acquire-toolchain.sh` — recreate local SDK/KDK copies from host 27.3.
- `patches/` — KDK 27.3 header shim and retired BCM2711 27.3 compatibility work.
- `docs/` — decisions, toolchain versions, provenance.
- `CHECKSUMS.sha256` — pinned download and probe hashes.

## Immediate next steps

1. Extend the EFI probe with virtio-pci console output and verify `vzprobe`
   receives output over the configured serial port.
2. Inventory XNU platform abstractions and reusable Darnix / PureDarwin /
   HakiOS work for a generic-VZ ARM64 platform port (GICv3, generic timer,
   virtio-pci block/console/entropy, no PL011, no Apple HVC services).
3. Establish whether the proprietary KDK `lib*.os.*.a` archive dependency can be
   removed for a standalone generic platform.
