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

## Status (working EFI console probe)

- `probes/efi-hello`: minimal EFI app; proved EFI handoff and arbitrary payload
  execution via `DARWIN-MU-EFI-PROBE-OK` in the host EFI variable store.
- `probes/efi-console`: walks `EFI_PCI_IO` handles, finds modern virtio-console
  `1af4:1043`, negotiates `VIRTIO_F_VERSION_1`, programs TX queue 1, transmits.
  Host `vzprobe` serial log shows `DARWIN-MU-VZ-CONSOLE-OK`; EFI variable trace
  records `driver_ok_status=0x0f`, `used_idx=1`.
- VZ has no PL011; UEFI `ConOut` is not the serial port. Console is
  virtio-console PCI only. See `docs/vz-contract.md`.

## Layout

- `host/vzprobe/` — Swift VZ host harness (VZGenericPlatform, EFIBootLoader,
  virtio-blk, virtio-console serial, EFI variable store).
- `probes/efi-hello/` — minimal UEFI executable probe.
- `scripts/acquire-toolchain.sh` — recreate local SDK/KDK copies from host 27.3.
- `patches/` — KDK 27.3 header shim and retired BCM2711 27.3 compatibility work.
- `docs/` — decisions, toolchain versions, provenance.
- `CHECKSUMS.sha256` — pinned download and probe hashes.

## Immediate next steps

1. Bare-metal GICv3 Group 1 / virtual timer PPI 27 / PSCI HVC probe after
   `ExitBootServices` (no KDK; validates the VZGENERIC interrupt model).
2. Add `VZGENERIC` XNU machine config from source (nos_arm_pmap/nos_arm_asm),
   platform expert/CPU, GICv3, PSCI, EFI loader with synthesized Apple device
   tree + boot_args, and virtio-console early output.
3. Add virtio-pci block/entropy and minimal HFS/ramdisk root; then userspace
   (zsh, PTYs, AF_UNIX, socketpair, tmux).
4. Prototype Apple Container runtime plugin + Darwin guest agent over vsock
   (separate from installed runtime).
