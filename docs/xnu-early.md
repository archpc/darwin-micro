# EFI loader to XNU entry boundary

Goal: prove the loader-to-kernel boundary independently of full platform init.

Payload: disposable BCM2711 XNU kernel with one hook in `osfmk/arm64/start.s`
`_start` (BCM2711 only). The hook expects x1 = physical pointer to a loader
owned struct `{ data_addr, avail_addr, notify_addr }`, overwrites the first
marker byte with `X`, publishes descriptor 1 (avail.idx=2), and writes queue 1
to the virtio notify address.

Loader (`probes/xnu-early/loader.c`):
- EFI SimpleFileSystem reads `\EFI\BOOT\KERNEL.MACHO`.
- Allocates 16 MiB source and an 80 MiB identity-mapped destination window
  (16 MiB aligned, leaving 64 MiB usable) via AllocatePages (EfiLoaderCode for
  destination).
- Parses Mach-O 64 segments, copies virtual->physical at base+0x4000, zeros BSS.
- Builds boot_args v2 at base+0x1000000, virtBase=0xfffffff007000000,
  physBase=base, memSize to 0x90000000 (512 MiB VZ RAM), command line filled.
- Prearms virtio-console TX queue 1: descriptor 0 loader log, descriptor 1 XNU
  marker. Loader log sent before ExitBootServices; serial received
  `LOADER: entering XNU kernel`.
- Reads BAR0 from PCI config (64-bit BAR, VZ 0x100010000 class) to compute the
  absolute notify address; the earlier offset-only notify value caused a
  guest fault after MMU disable.
- Gets memory map, calls ExitBootServices(ImageHandle, map_key), verifies OK.
- Cleans loader image, kernel range, and boot metadata to PoC; copies no stub
  needed because loader VA=PA (AT S1E1R verified identity for efi_main, kernel
  entry and destination window); disables EL1 M/C/I in SCTLR_EL1, `ic iallu`,
  `tlbi vmalle1`, branches to kernel entry with x0=boot_args_pa,
  x1=early_console_pa.

Observed serial:
```
LOADER: entering XNU kernel
XNU-EARLY-BOUNDARY-OK
```
VM then times out (expected: kernel `_start` continues to `start_first_cpu`
with intentionally incomplete DT/platform state; no ResetSystem).

EFI variable log confirms: li/sfs/root/file open, 11.46 MB read, dest alloc,
console found/init, bar0 0x100000000? (notify offset 0x4004), macho loaded,
bootargs built, mmap ok, exit bs ok.

Toolchain: Xcode 27.3 clang, lld-link (Homebrew llvm@21), MacOSX27.3.sdk.
