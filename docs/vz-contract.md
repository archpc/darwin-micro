# VZGenericPlatform hardware and boot contract

Sources: external public VZ surveys (9front-on-VZ, VirelaiOS, netbsd-vz,
FreeBSD-vz, cloud-boot) plus local probes.

## Machine

| Resource | Value |
|---|---|
| RAM base | `0x70000000` |
| PCI ECAM | `0x40000000` |
| PCI MMIO window | `0x50000000 - 0x6ffdffff` |
| GICv3 distributor | `0x10000000` |
| GICv3 redistributor | `0x10010000` |
| PL031 RTC | `0x20050000` |
| UART | none (no PL011) |
| Console | virtio-console PCI `1af4:1043`, modern only |
| Primary IRQs | Group 1 IRQ; virtual timer PPI 27; per-slot INTx SPI 32+slot |
| Timer frequency | 24 MHz |
| Secondary CPUs | PSCI over HVC |

## EFI

- `VZEFIBootLoader` uses a GPT disk with one ESP (`C12A7328-...`), FAT32, and
  `\EFI\BOOT\BOOTAA64.EFI`.
- Fresh variable store has no boot entries; removable path is used.
- UEFI `ConOut` is not routed to the virtio-console serial port. With no GPU
  configured it has no observable target.
- `efi_main` returning re-enters the ESP image; use
  `ResetSystem(EfiResetShutdown)` for deterministic single-run probes.

## Virtio console (local probe result)

- Device `1af4:1043`, BAR0 64-bit, firmware-assigned, accessed through
  `EFI_PCI_IO_PROTOCOL`.
- Negotiate `VIRTIO_F_VERSION_1` only. TX queue is queue 1 (`1af4:1043`
  reported `num_queues=4`, `queue_size=256`, notify offset 0x4...).
- `probes/efi-console` sends successfully while UEFI Boot Services are active:
  host `vzprobe` serial log received `DARWIN-MU-VZ-CONSOLE-TX-COMPLETE`, and the EFI
  variable trace records `driver_ok_status=0x0f`, `used_idx=1`.

## XNU port direction

- New standalone `VZGENERIC` ARM64 machine config, plain arm64, no PPL/SPTM.
- Source pmap and asm (`nos_arm_pmap`, `nos_arm_asm`), no KDK `lib*.os.*.a`.
- Reuse HakiOS GenericARM PE/CPU, GICv3 Group 1, PSCI HVC; PureDarwin
  `IOVirtIOTransport`/`PDArmPCI` logic for virtio-pci and ECAM.
- EFI loader synthesizes Apple device tree and `boot_args`; kernel console via
  virtio-console.

## Local EFI probe results (2026-12-15)

Trace captured over virtio-console from `BOOTAA64.EFI` under VZGenericPlatform:

- `CurrentEL=1`, `CNTFRQ_EL0=0x16e3600` (24 MHz), `CNTVCT_EL0` advances.
- `PSCI_VERSION` over HVC returns `0x00010001` (PSCI 1.1).
- `PSCI_AFFINITY_INFO(cpu1)` returned `0xffffffff` (-1); needs investigation
  with correct MPIDR/affinity arguments, do not treat as CPU OFF/ON.
- Virtio console: dev features `0x30000000/0x5`, FEATURES_OK `0x0b`,
  num_queues=4, queue size 256, notify_off=1, DRIVER_OK `0x0f`, TX used_idx=1.

## GICv3 / timer IRQ probe result (2026-12-15)

`probes/efi-irq` (same EFI console + PCI probe, plus exception setup):

- `ICC_SRE_EL1` reads back `0x7`; `GICD_CTLR` `0x52 -> 0x53`.
- GICR WAKER ChildrenAsleep clears; `GICR_ISENABLER0 = 0x08000000` (PPI 27 only).
- With `CNTV_TVAL_EL0=2400000` (100 ms at 24 MHz) and Group 1 IRQ unmasked, the
  EL1 vector handler receives INTID `0x1b` (27), count 1.
- Disabling CNTP timer before arming was required to stop UEFI's own physical
  timer (PPI 30) from firing first.

## PSCI CPU_ON probe result (2026-12-15)

- CPU0 `MPIDR_EL1 = 0x80000000` in the EFI probe. The kernel `VZCPU` log
  prints the CPU affinity value (`MPIDR 0x0` for CPU0), not the full MPIDR
  register; this label difference is terminology, not a topology mismatch.
  `AFFINITY_INFO(1)` = 1 (OFF) before start.
- `CPU_ON(0xC4000003, target=1, entry=0x8e5877f8, ctx=0x1234)` returns 0.
- `AFFINITY_INFO(1)` = 2 (ON_PENDING); `AFFINITY_INFO(0x80000001)` = 0 (ON).
- Target affinity is the full MPIDR value (`0x80000001` for CPU1).
- Secondary entry is a physical address in the identity-mapped EFI image; code
  cache cleaned with `dc civac` before CPU_ON.
