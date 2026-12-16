# Suggested NotebookLM Studio prompts for the Darwin/µ packet

Upload the files in `notebooklm/` first. Use these prompts with the sources selected. They are written to force accurate caveats rather than marketing-style summaries.

## Audio Overview / Deep Dive (podcast)

Create a technically accurate 12–18 minute two-host deep dive on Darwin/µ (uDarwin) 0.1.0. Explain:
1. What it is: a minimal, source-built ARM64 Darwin appliance for Apple Virtualization.framework using VZGenericPlatformConfiguration + VZEFIBootLoader, custom EFI loader, pinned patched XNU VZGENERIC kernel, 16 MiB HFS+ RAM root, launchd/PID 1, zsh, narrow PTY/AF_UNIX/LibSystem primitives, historical tmux PTY work, and an experimental Apple Container runtime plugin.
2. How the boot path works from host vzprobe → EFI loader → XNU → HFS+ md0 → launchd → zsh, and why VZGenericPlatform has no PL011 UART (virtio-console instead).
3. The measured 0.1.0 evidence: 20/20 fresh boots (median ~2.33 s, boot-to-prompt only), 12,256 KiB idle vzprobe RSS single snapshot, kernel determinism (two identical builds), image non-determinism, release gate results.
4. The failures and resolutions: BCM2711/QEMU retirement, EFI/virtio console bring-up, PAN/ramdisk overlap, forced-select tmux stall and kqueue fix, uname/sysctl machine-name bug, dirty kernel provenance, premature workload marker, masked verification gate, plugin XPC/bundle/shutdown bugs.
5. Apple Container integration must be described carefully: the isolated renamed trial namespace (`com.apple.containex.*`) passed stock CLI `container run` lifecycle tests for `/bin/uname -a` (rc 0), `/bin/echo` (rc 0), and `/bin/sh -c 'exit 7'` (rc 7) with auto-removal and unchanged installed apiserver PID; commands ran in the Darwin/µ guest root, not Alpine Linux rootfs. Explicitly say **native stock Apple Container CLI execution in the installed namespace remains UNVERIFIED**.
6. End with scope boundaries: not macOS, not Linux containers, no persistent storage/networking/GPU/multi-CPU full support, serial 180-byte envelope, trial DNS/vmnet constraints, future roadmap.

Do not call Darwin/µ “macOS,” “a Linux container runtime,” or “a drop-in replacement” for either. Do not claim tmux detached panes/split-window or Alpine Linux binaries were verified. Do not turn estimates into billed costs.

## Architecture socratic deep dive

Using `02_ARCHITECTURE_XNU_TO_TMUX.md`, `06_APPLE_CONTAINER_ARCH_INTEGRATION_LIMITS.md`, and `11_ARCHITECTURE_DIAGRAMS.md`, walk through the architecture as a senior systems engineer:
- Explain the memory/disk handoff layout (64 MB GPT/ESP image, loader mapping, boot_args v2, Apple device tree, ramdisk reservation, virtio-console queues).
- Explain why VZPlatformExpert/VZCPU/GICv3/PPI 27 are a new minimal platform expert, what is stubbed, and why single CPU is intentional.
- Explain HFS+ RAM root construction and its non-determinism.
- Explain custom LibSystem/PTY/AF_UNIX/kqueue and why tmux needed the Darwin kqueue patch.
- Explain the Apple Container two-connection XPC protocol, plugin launchd identity, route matrix, serial marker control, trial namespace method, and every limitation. Pause on what “native Apple Container CLI unverified” means and why the trial is not native.

## Study guide

Create a study guide with:
- 12 key terms from the glossary (VZGenericPlatform, VZEFIBootLoader, VZGENERIC, VZPlatformExpert, PPI 27, HFS+ md0, LibSystem, select$DARWIN_EXTSN, kqueue, AF_UNIX, runtime plugin createEndpoint, trial namespace).
- A timeline of milestones 001–014 (one sentence each for what it did and whether it is historical vs current evidence).
- Ten verified capabilities and ten non-capabilities.
- Five exact numbers/hashes with their meaning (boot median/p95, kernel SHA, image size, idle RSS, trial CLI exit 7).
- Five short-answer questions on failures/resolutions and limitations, with grounded answers.
- A “common overclaims to correct” section using the packet's warning list.

## Critical review / fact-check discussion

Act as a rigorous fact checker. Produce a 10-point evidence audit that distinguishes VERIFIED, HISTORICAL, EXPERIMENTAL, ASSUMPTION/UNVERIFIED and FUTURE claims in the packet. Specifically interrogate:
1. Native Apple Container CLI vs isolated trial namespace.
2. Whether Alpine Linux rootfs executed.
3. Kernel vs image reproducibility.
4. tmux milestone 012 scope vs retracted claims.
5. Milestone 014 invalid transcript and milestone 013 timing.
6. Clean-machine build closure and missing pinned inputs.
7. Single CPU/BCM2711 scaffold debt.
8. Host model-economics estimates vs invoices.
9. Trial DNS collision/vmnet/network-none constraints.
10. Security boundary/threat model claims.

For each, cite the packet document and state what evidence would be needed to close the gap.

## Short audio overview (under 5 minutes)

Give a crisp briefing: what Darwin/µ is; the three biggest engineering achievements; the three biggest limitations; exactly what the Apple Container isolated trial proved and what remains unverified; why it is neither macOS nor a Linux container runtime; what comes next. Keep the required caveats intact.
