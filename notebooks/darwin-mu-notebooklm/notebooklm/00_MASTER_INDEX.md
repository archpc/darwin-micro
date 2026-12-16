# 00 — Master Index: Darwin/µ (uDarwin) NotebookLM Research Packet

Prepared: 2026-12-15 EST (2026-12-16 UTC). Sources accessed through 2026-12-15/16. This packet is a read-only, source-grounded synthesis of the Darwin/µ development repository, the 0.1.0 release repository, the project wiki, Desktop milestone reports 001–014, release evidence, source patches, build records, benchmarks, receipts, local Apple Container source, and Hermes session telemetry.

## What this packet is about

Darwin/µ is a minimal, source-built ARM64 Darwin appliance targeting Apple Virtualization.framework through `VZGenericPlatformConfiguration` and `VZEFIBootLoader`. It boots a pinned, patched XNU `VZGENERIC` kernel through a custom EFI loader onto a writable 16 MiB HFS+ RAM root, starts launchd/PID 1, reaches zsh (`darwin#`) on a virtio-console serial console, and supports a narrow verified set of BSD/userspace primitives: PTY/forkpty, AF_UNIX sockets (socketpair and pathname), `SCM_RIGHTS`, select, kqueue/kevent, libSystem wrappers, and tmux through a PTY (historical milestone 012). It also contains an experimental Apple Container runtime XPC plugin that controls the guest over the serial console.

## Non-negotiable verification framing

Read these boundaries before using the packet to make claims:

1. **Darwin/µ 0.1.0 is a minimal Darwin appliance, not macOS.** It is not a full macOS VM, does not run typical macOS applications, and does not provide Finder/WindowServer, Apple frameworks, Metal/GPU, APFS, Secure Boot, networking, persistent storage, or a general security boundary.
2. **Darwin/µ is not a Linux container runtime.** It has no Linux kernel, Linux ABI, namespaces/cgroups, `pivot_root`, overlayfs, `binfmt_misc`, netlink, or OCI rootfs mounting.
3. **Apple Container CLI: native stock execution remains UNVERIFIED.** The release evidence verifies an isolated trial namespace (`com.apple.containex.*`) made from renamed, ad-hoc-signed copies of stock Apple Container 1.7.1 binaries with a patched Darwin/µ plugin label prefix. Stock `container run` commands passed against that trial namespace. Native stock Apple Container CLI execution in the installed `com.apple.container.*` namespace, with the plugin installed in the unmodified stock plugin hierarchy, was not performed and remains **UNVERIFIED**. The installed runtime and `/opt/homebrew` files were not modified.
4. **The trial CLI commands ran in the Darwin/µ guest.** The tested `alpine:3.22` reference exercises the stock CLI/API/XPC lifecycle and exit-status mapping; it does not mean Alpine's Linux rootfs or Linux binaries ran. Without host mounts, `copyIn`, vsock, or a Linux ABI, the image root is not mounted and commands resolve in the Darwin/µ guest root.
5. **Kernel vs image reproducibility is asymmetric.** Two clean kernel builds were byte-identical (SHA-256 `807e1cd22ab7b6b205b16c3441683207d29a9c8fe9878b9407b912641a984be4`). HFS/FAT image builds are functionally similar but not byte-identical because Apple `hdiutil`/`diskutil` stamp times and identifiers.
6. **Historical milestones 001–014 are historical provenance, not retroactive 0.1.0 evidence.** Milestone 014's original transcript contained a premature success marker and `uname: sysctl: Invalid argument`; it is rejected by `scripts/check-transcript.py` and superseded by the fresh-state 0.1.0 workload. The old milestone 013 timing claim lacked raw per-run logs and is superseded by the 20-boot benchmark.

## Status taxonomy used throughout

| Label | Meaning |
|---|---|
| **[V] VERIFIED** | Backed by committed source and/or tracked release evidence files, or by a reproducible file hash/command in the release repository. |
| **[H] HISTORICAL** | Preserved milestone report/raw snapshot from the bring-up day; useful provenance, but not automatically a current 0.1.0 release claim. |
| **[E] EXPERIMENTAL** | Implemented and exercised, but narrow, isolated, stubbed, or outside the core 0.1.0 guarantee. |
| **[A] ASSUMPTION / UNVERIFIED** | Not proven by the available evidence, or explicitly outside what was tested. |
| **[F] FUTURE** | Proposed roadmap or ambition, not implemented or verified. |
| **ESTIMATE** | Measured token/cost ledger estimate from Hermes state; never an invoice or actual billed cost unless explicitly marked actual. |

## Packet contents

| Document | Coverage |
|---|---|
| `00_MASTER_INDEX.md` | Scope, verification rules, document map, reading guide. |
| `01_ORIGINS_MOTIVATION_USE_CASES.md` | Origins, motivation, intended uses, design philosophy, constraints, non-goals. |
| `02_ARCHITECTURE_XNU_TO_TMUX.md` | Host harness, EFI loader, virtual hardware, XNU VZGENERIC, HFS+, LibSystem, userspace, tmux, plugin boundary. |
| `03_CHRONOLOGY_MILESTONES_FAILURES.md` | Milestones 001–014, breakthroughs, failed/retired approaches, audit findings and resolutions. |
| `04_PROVENANCE_TOOLCHAIN_BUILD_REPRODUCIBILITY.md` | Pinned sources, patches, toolchain, prerequisites, build commands, hashes, reproducibility boundaries, receipt. |
| `05_PERFORMANCE_FOOTPRINT_CAPABILITIES.md` | Exact boot benchmark samples/statistics, sizes, idle RSS, verified capabilities, non-claims, historical timings. |
| `06_APPLE_CONTAINER_ARCH_INTEGRATION_LIMITS.md` | Apple Container 1.7.1 architecture, XPC protocol, Darwin/µ plugin, trial namespace, limitations, native-unverified boundary. |
| `07_COMPARISONS_DARWIN_PROJECTS.md` | Comparison with conventional macOS VMs, Linux containers, PureDarwin, HakiOS, Darling, QEMU VMAPPLE. |
| `08_RELEASE_010_DEFECTS_APPLICATIONS_ROADMAP.md` | Release 0.1.0, artifacts, outstanding defects, practical uses, prioritized future roadmap. |
| `09_HERMES_METHODOLOGY_DELEGATION_ECONOMICS.md` | Hermes workflow, delegation, verification culture, model/token economics, orchestration lessons. |
| `10_GLOSSARY.md` | Terms, acronyms, protocols, kernel and container vocabulary. |
| `11_ARCHITECTURE_DIAGRAMS.md` | Text architecture diagrams: boot, memory/disk, XNU, Apple Container XPC, evidence pipeline. |
| `12_CHRONOLOGICAL_TIMELINE.md` | Full day-of-bring-up timeline and commit/milestone chronology. |
| `13_SOURCE_INDEX.md` | Repositories, commits, artifacts, evidence hashes, milestone report hashes, external URLs, redaction notes. |

## Suggested reading paths

- **Short podcast / executive overview:** `00`, `01`, `05`, `08`, then the verification box in `06`.
- **Technical deep dive:** `02`, `04`, `05`, `06`, `11`, `13`.
- **Historical narrative / failure analysis:** `03`, `12`, then `01` and `08`.
- **Security / scope discussion:** `01`, `02` (guest contract and limitations), `06` (verification boundary), `07` (comparisons and threat model), `08` (defects/roadmap).
- **Study guide:** `10` glossary plus all numbered docs; use the “What is verified / What is not” lists in `05` and `08`.
- **Hermes/orchestration study:** `09`, then the evidence discipline sections in `03`, `04`, and `08`.

## Core reading order for accurate generation

If a derived summary says any of the following, it is wrong or overstated:

- “Darwin/µ runs macOS” — no; it is a minimal Darwin appliance.
- “Darwin/µ runs Linux containers / runs Alpine binaries” — no; only the stock CLI/API/XPC lifecycle was driven in an isolated trial; guest commands ran in the Darwin/µ root.
- “Native installed Apple Container CLI is verified” — no; native stock installed-namespace execution is **UNVERIFIED**; only the renamed `com.apple.containex.*` trial namespace was verified.
- “The kernel and image are both byte-reproducible” — only the kernel is byte-identical; HFS/FAT image metadata is non-deterministic.
- “All 14 historical milestones are release-verified” — no; 001–014 are historical provenance; 013/014 are superseded/rejected, and 012 has a narrower verified scope than some early prose claimed.
- “tmux detached panes/split-window/list-panes are verified” — not in 0.1.0 evidence; historical milestone 012 supports PTY-backed interactive session, detach, capture-pane, and kill-server only; direct foreground tmux on `/dev/console` remains a known defect.
- “Multi-CPU works” — host requests one CPU; kernel registers CPU 0; `VZCPU::startCPU` is a stub; secondary CPU support is unproven.
- “Full clean-machine build reproduces everything from the repo alone” — no; builds need external Apple SDK/KDK/XNU/archive/root inputs not committed; see `04`.

## Source hygiene

This packet uses repo-relative paths and `~/` home-relative paths; personal usernames, host names, commit-author identities, and email addresses are omitted or redacted. Raw logs and source trees are not dumped; exact key lines, hashes, and measurements are quoted instead. Session telemetry is reported as aggregate estimates with explicit `cost_status` caveats. See `13_SOURCE_INDEX.md` for the complete provenance trail.
