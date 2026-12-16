# Darwin/µ (uDarwin) NotebookLM Research Packet

Prepared: 2026-12-15 EST (2026-12-16 UTC). Read-only investigation; no Darwin/µ or release files were modified to build this packet.

## Packet layout

```text
darwin-mu-notebooklm/
├── README.md                         # this guide
├── STUDIO_PROMPTS.md                 # suggested NotebookLM prompts (outside upload folder)
├── Audio_Overview_Prompt.txt         # short podcast prompt
├── MANIFEST.sha256                   # SHA-256 hashes of packet files
├── notebooklm/                       # upload-ready Markdown sources
│   ├── 00_MASTER_INDEX.md
│   ├── 01_ORIGINS_MOTIVATION_USE_CASES.md
│   ├── 02_ARCHITECTURE_XNU_TO_TMUX.md
│   ├── 03_CHRONOLOGY_MILESTONES_FAILURES.md
│   ├── 04_PROVENANCE_TOOLCHAIN_BUILD_REPRODUCIBILITY.md
│   ├── 05_PERFORMANCE_FOOTPRINT_CAPABILITIES.md
│   ├── 06_APPLE_CONTAINER_ARCH_INTEGRATION_LIMITS.md
│   ├── 07_COMPARISONS_DARWIN_PROJECTS.md
│   ├── 08_RELEASE_010_DEFECTS_APPLICATIONS_ROADMAP.md
│   ├── 09_HERMES_METHODOLOGY_DELEGATION_ECONOMICS.md
│   ├── 10_GLOSSARY.md
│   ├── 11_ARCHITECTURE_DIAGRAMS.md
│   ├── 12_CHRONOLOGICAL_TIMELINE.md
│   └── 13_SOURCE_INDEX.md
└── darwin-mu-notebooklm-2026-12-15.zip
```

Upload the `.md` files in `notebooklm/` as individual NotebookLM sources, or upload the whole folder if your NotebookLM client supports folder upload. Start with `00_MASTER_INDEX.md`; it carries the status legend and the mandatory caveats. The packet is ~22,600 words across 14 Markdown sources, well inside NotebookLM limits; there are no PDFs, spreadsheets, secrets, or raw log dumps.

## Mandatory accuracy caveats for any generated audio/report

- Darwin/µ 0.1.0 is a **minimal ARM64 Darwin appliance** booted through Apple Virtualization.framework (`VZGenericPlatformConfiguration` + `VZEFIBootLoader`) with a source-built pinned XNU `VZGENERIC` kernel, custom EFI loader, 16 MiB HFS+ RAM root, zsh, narrow PTY/AF_UNIX/LibSystem primitives, historical tmux PTY evidence, and an experimental Apple Container runtime plugin.
- **It is not macOS and not a Linux container runtime.** No macOS apps/frameworks/GUI/APFS/GPU; no Linux kernel/ABI, namespaces/cgroups, overlayfs, vsock or OCI rootfs mounting.
- **Native stock Apple Container CLI execution remains UNVERIFIED.** The isolated trial namespace (`com.apple.containex.*`, renamed/ad-hoc-signed copies of stock 1.7.1 binaries, separate app/install roots) verified stock CLI → apiserver → runtime XPC → serial guest commands: `/bin/uname -a` rc 0 with full Darwin output, `/bin/echo` rc 0, `/bin/sh -c 'exit 7'` rc 7, auto-removal, installed apiserver PID unchanged. The trial commands ran in the Darwin/µ guest root, **not** in the Alpine OCI rootfs. Native installed-namespace execution with the plugin in the stock plugin hierarchy was not performed.
- Kernel builds are deterministic byte-identical (`807e1cd22ab7b6b205b16c3441683207d29a9c8fe9878b9407b912641a984be4`, two clean builds); HFS/FAT images are functionally similar but **not byte-identical**.
- Historical milestones 001–014 are historical provenance, not retroactive 0.1.0 evidence; milestone 013 timing and milestone 014 transcript were superseded/rejected. tmux evidence supports PTY-backed session, detach, capture-pane and kill-server only; direct foreground tmux on `/dev/console` remains a known defect; detached panes/split-window/list-panes are not in 0.1.0 evidence.
- 20/20 fresh-state boots passed with rc-0 `uname -a`: median 2.329583271 s, p95 2.330916917 s, min 2.326659167 s, max 2.331860292 s; host wall-clock boot-to-prompt, not workload time. Single idle `vzprobe` RSS snapshot 12,256 KiB.

## Source and privacy note

The packet sanitizes local usernames, host names, commit-author identities and emails; uses `~/` paths; contains no secrets/credentials; and does not dump raw logs or source trees. All measurements and hashes come from tracked release evidence, historical milestone reports (with snapshot hash matching verified), repository source, project wiki snapshots, local Apple Container source, and read-only Hermes session telemetry snapshots. See `notebooklm/13_SOURCE_INDEX.md` for source paths, hashes and external URLs.

## Verification

- All source Markdown files are UTF-8 Markdown, no PDF/XLSX.
- Secret/PII scan is run before packaging; see packet delivery notes for `SECRET_SCAN_CLEAN` and archive `unzip -tq` result.
