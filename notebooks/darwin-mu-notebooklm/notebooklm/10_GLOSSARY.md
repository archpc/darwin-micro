# 10 — Glossary

Short, packet-specific definitions. Labels in brackets are quick status hints, not substitutes for the evidence sections.

## System and project terms

| Term | Definition |
|---|---|
| **Darwin/µ (uDarwin, Darwin/mu)** | The minimal source-built ARM64 Darwin appliance documented in this packet: XNU `VZGENERIC`, EFI loader, HFS+ RAM root, userspace shell, tmux, experimental Apple Container runtime plugin. Not macOS or a Linux container runtime. |
| **VZ / Virtualization.framework** | Apple's macOS framework for hardware-assisted virtual machines. Darwin/µ uses its generic platform + EFI boot path, not the macOS guest boot path. |
| **VZGenericPlatformConfiguration** | Virtualization.framework configuration for generic (non-macOS-specific) ARM64/other platform guests; exposes generic hardware including virtio-console and GICv3. |
| **VZEFIBootLoader** | Virtualization.framework boot loader that boots an EFI payload from a disk image; used with a host-side EFI variable store. |
| **VZEFIVariableStore** | Host-side EFI variable state; fresh by default in Darwin/µ verification; `--reuse-vars` opts into reuse. |
| **VZMacPlatformConfiguration / VZMacOSBootLoader** | Virtualization.framework path for full macOS guests using a macOS restore image; not used by Darwin/µ. |
| **EFI / UEFI** | Firmware interface used by the VZ guest; Darwin/µ's custom `BOOTAA64.EFI` runs as an EFI application. |
| **ESP (EFI System Partition)** | FAT partition containing `\EFI\BOOT\BOOTAA64.EFI` (and, in Darwin/µ, kernel/root payloads); GPT partition type `C12A7328-…`. |
| **GPT** | GUID Partition Table; Darwin/µ's image builder rewrites the partition type to ESP GUID and recomputes GPT CRCs. |
| **BootAA64.EFI** | The Darwin/µ EFI loader application (`probes/xnu-early/loader.c`), built as a cdecl/Windows-target EFI PE and linked with `lld-link`. |
| **Boot args / `boot_args` v2** | XNU boot handoff structure built by the loader at `base+0x1000000` with memory, device-tree, command line, and virtual/physical base fields; Darwin/µ command line includes `debug=0x8 serial=3 -noprogress rd=md0`. |
| **Apple device tree (ADT)** | Flattened device tree synthesized by the loader (`chosen`, `cpus`, `arm-io`/GIC, `vzconsole`, `defaults`) to describe VZ generic hardware to XNU. |
| **Mach-O** | Apple executable/object format; loader parses 64-bit Mach-O segments for XNU and maps/copies them into memory. |
| **XNU** | Apple's open-source Darwin kernel. Darwin/µ uses a pinned XNU base plus a local `VZGENERIC` scaffold patch. |
| **VZGENERIC** | Darwin/µ's new XNU ARM64 machine configuration/platform expert target for VZ generic hardware (`MASTER.arm64.vzgeneric`, `VZGENERIC.h`, `VZPlatformExpert`, `VZCPU`). |
| **VZPlatformExpert** | XNU platform expert for VZ generic; provides machine `arm64`, model `VZGeneric`, IORTC resource and PSCI system-off. |
| **VZCPU** | Single IOKit CPU nub matching `apple,vz-cpu`; registers CPU 0; `startCPU` is a stub (no secondary CPU bring-up). |
| **Platform expert** | XNU abstraction providing machine-specific services (CPU, interrupts, timers, serial, halt); VZPlatformExpert is Darwin/µ's platform expert. |
| **IORTC** | IOKit real-time-clock resource; VZPlatformExpert publishes one to avoid a 30 s time-service stall. |
| **GICv3** | ARM Generic Interrupt Controller v3; Darwin/µ uses distributor `0x10000000`, redistributor `0x10010000`, Group 1 IRQs. |
| **PPI 27** | Private Peripheral Interrupt 27, the ARM virtual timer interrupt; verified via EFI probe (INTID `0x1b`) and kernel timer path. |
| **PSCI** | Power State Coordination Interface over HVC; EFI probe found PSCI 1.1 (`0x00010001`) and CPU_ON support for CPU1, though the kernel registers only CPU0. |
| **MPIDR** | Multiprocessor Affinity Register; full target for CPU1 was `0x80000001`; kernel log affinity value `0x0` for CPU0 is a label, not a full MPIDR. |
| **virtio-console** | PCI virtio serial device (`1af4:1043`, modern virtio only); Darwin/µ's console is a polled TX/RX backend over this device, not a PL011 UART. |
| **POL / PL011** | ARM physical UART; absent on VZ generic platform; Darwin/µ has no PL011 path. |
| **`SCM_RIGHTS`** | UNIX socket ancillary-data mechanism for passing file descriptors; verified in guest AF_UNIX tests. |
| **AF_UNIX / localdomain** | Local UNIX-domain socket family; Darwin/µ's kernel attaches only `localdomain_s` (no INET/INET6). |
| **select$DARWIN_EXTSN** | Darwin-specific extended `select` symbol/ABI; custom LibSystem wrapper verified in guest probes. |
| **forkpty / PTY / ptmx** | Pseudo-terminal allocation (`/dev/ptmx` → `/dev/ttys000`) and child session/execution; verified in guest and historical tmux session. |
| **kqueue / kevent** | BSD event notification mechanism; verified directly and through libevent/tmux patch. |
| **libevent** | Event-notification library used by tmux; Darwin/µ verified its kqueue and select probes; upstream tmux forces select on Darwin. |
| **HFS+** | Apple Hierarchical File System Plus; Darwin/µ's root is a 16 MiB HFS+ RAM volume (`md0`) built from a local root tree. |
| **md0 / RAM disk** | In-memory block device created by XNU from the loader's `RAMDisk` memory-map entry; mounted as HFS+ root. |
| **`topOfKernelData`** | Boot-arg field raised past the ramdisk so `arm_vm_init` reserves the ramdisk rather than handing it to the VM allocator. |
| **PAN** | Privileged Access Never (ARM64); historical boot hang fixed by `__ARM_PAN_AVAILABLE__ 1` in `VZGENERIC.h`. |
| **launchd (Darwin/µ)** | Here, a script-driven PID 1 (`userspace/init.c` staged as `/sbin/launchd`), not Apple's full launchd; remounts root, forks `/bin/sh /etc/rc`, provides recovery/respawn and shutdown request handling. |
| **`darwin#`** | The verified zsh prompt on the serial console. |
| **LibSystem** | Darwin's system library layer; Darwin/µ builds a custom `libSystem.B.dylib` with socket/PTY/select/stack-check wrappers reexporting Apple system dylibs. |
| **dyld** | Darwin dynamic linker; custom LibSystem reexports `libdyld` among other system libraries. |
| **tmux `next-3.9`** | Pinned tmux revision `49a37d454c3c79af7799d695d427befc6c36eac9`; patched to allow kqueue in Darwin event init. |
| **Apple Container 1.7.1** | The installed container CLI/runtime baseline in this project. Its default runtime runs Linux microVMs with Kata/`vminit`, vsock, virtiofs, virtio-blk and vmnet. |
| **`container` / `container-apiserver`** | Apple Container user CLI and per-user launchd/Mach API server (`com.apple.container.apiserver`). |
| **Vminit / Kata** | Linux guest init filesystem and kernel stack used by Apple Container's normal Linux runtime; not used by Darwin/µ itself (only pulled in trial for image/reference flow). |
| **OCI image** | Open Container Initiative image format; `alpine:3.22` was referenced in the isolated trial CLI flow; its rootfs was not mounted/executed by Darwin/µ. |
| **Runtime plugin** | Apple Container plugin type `runtime` selected per container via `--runtime`; provides XPC runtime service routes and launches the guest/runtime. |
| **XPC / Mach service** | Apple IPC/Mach-service mechanism used between Apple Container CLI/APIServer and runtime plugins; bootstrap service uses `createEndpoint`, then anonymous connection serves routes. |
| **`createEndpoint`** | Runtime XPC route returning `runtimeServiceEndpoint` so the client can open the second (container) XPC connection. |
| **`bootstrap` / `state` / `process` routes** | Runtime lifecycle routes; Darwin/µ implements a serial subset and returns explicit errors for unsupported routes. |
| **container bundle** | Per-container directory passed to runtime plugin (`--root <bundle> --uuid <id>`); stock creation writes `runtime-configuration.json`; Darwin/µ writes `config.json`/`options.json` for apiserver exit/auto-remove. |
| **`runtime-configuration.json`** | Stock container-creation bundle input containing `containerConfiguration` and options; Darwin/µ plugin reads it, with `config.json` fallback. |
| **`config.json` / `options.json`** | Bundle files read by apiserver exit monitor/cleanup; Darwin/µ plugin writes them on bootstrap. |
| **Serial marker protocol** | Host/guest controller protocol: nonce begin marker, command, exit-status marker (`__MU_RC_<nonce>=<rc>`); limited to 180 UTF-8 bytes for commands. |
| **Apple Container trial namespace** | Isolated test setup copying stock 1.7.1 binaries into a scratch root, renaming `com.apple.container*` literals to `com.apple.containex*`, ad-hoc signing, and using separate app/install roots. **Not** the native installed namespace. |
| **Native Apple Container CLI** | Running stock CLI/apiserver in the installed `com.apple.container.*` namespace with plugin installed in the stock hierarchy. **UNVERIFIED** for Darwin/µ. |
| **DNS ports 1053 / 2053** | Fixed loopback DNS listener ports used by Apple Container apiserver; cause bind collision for a second stock/trial apiserver; nonfatal for trial XPC/run path. |
| **vmnet** | Apple's virtual network plugin/framework; trial ad-hoc copy cannot create default network, so trial runs use `--network none`. |
| **virtio-vsock / vsock** | Host/guest socket transport used by Apple Container's Linux agent (port 1024); Darwin/µ implements no vsock; `dial` returns unsupported. |
| **virtio-fs / virtiofs** | Host directory sharing transport/tag `virtiofs`; not implemented in Darwin/µ; no host mounts. |
| **virtio-blk** | Virtual block device; Darwin/µ attaches the VZ disk read-only by default for boot image only; no persistent guest disk support. |
| **Snapshot / copyIn / copyOut** | Runtime routes for disk snapshot and file copy; explicitly unsupported in Darwin/µ plugin. |
| **`statistics` / `resize` / `kill`** | Partial/stub routes: statistics fixed `numProcesses:1`; resize no-op; kill records host exit 137 for non-init without guest signal; init kill stops VM. |
| **HakiOS** | Public XNU-on-phone/QEMU project; Darwin/µ vendors reference generic ARM64 files under `contrib/hakios-generic/` (upstream commit `e0a081a`); README says not compiled as-is. |
| **PureDarwin** | Community standalone Darwin project with broader desktop/hardware targets; Darwin/µ cites its virtio-pci/PCI-ECAM direction but vendors no PureDarwin source. |
| **Darling** | Linux userspace runtime translating macOS binaries/APIs via Mach-O loader/`darlingserver` and reimplemented frameworks; not a hypervisor guest or Darwin kernel distribution. |
| **QEMU `vmapple`** | QEMU machine model emulating Virtualization.framework's macOS guest device model; requires Apple Silicon/macOS 12+ host and an existing VZ macOS image; not used by Darwin/µ. |
| **Deterministic build** | Same inputs + toolchain produce identical bytes; verified for Darwin/µ kernel (fixed date, path maps, no UUID); not verified for HFS/FAT image. |
| **Functional reproducibility vs byte reproducibility** | Image contents behave equivalently but metadata (timestamps/random IDs) differs; kernel is byte-identical. |
| **Receipt** | `release/0.1.0/receipt.json`: source commit/branch, host/tool metadata, XNU provenance, artifact hashes, benchmark samples, verification paths and known limitations. |
| **Evidence taxonomy** | `[V]` verified, `[H]` historical, `[E]` experimental, `[A]` assumption/unverified, `[F]` future. |
| **Hermes delegation** | Parent/child agent pattern used to parallelize bounded research/audit/implementation; child summaries are self-reports; parent reconciles and owns acceptance/publication. |
| **Model economics** | Measured token/API-call ledger plus estimated cost; `estimated_cost_usd` is not an invoice; `actual_cost_usd` may be null; include auxiliary/compression and subagent rows. |
