# 08 — Release 0.1.0, Outstanding Defects, Practical Applications and Future Roadmap

## Release identity and publication

| Item | Value |
|---|---|
| Release | Darwin/µ 0.1.0 |
| Release branch | `release/0.1.0` in `~/Code/darwin-micro-release` |
| Branch head (final packet source) | `31be88d` (`release: refresh receipt with container CLI E2E evidence`) |
| Annotated tag `v0.1.0` points to | `e166a11` (`release: refresh Darwin/mu 0.1.0 receipt`) |
| Receipt `source_commit` | `bf55e2a07e33bf1d42ed0f1b0332a9904f98cf7d` (HEAD before receipt generation; final receipt commit is `31be88d`) |
| Receipt file | `release/0.1.0/receipt.json` |
| GitHub repository | Private project repository `https://github.com/archpc/darwin-micro` (GitHub visibility: private; maintainer identity omitted here) |
| Publication note | Release notes and receipt asset were updated for the trial CLI evidence; tag still points to `e166a11` while branch head is `31be88d`. Treat artifact hashes/branch head as identifying the tested code. |

## What 0.1.0 contains

Darwin/µ 0.1.0 is a minimal ARM64 Darwin guest booted through Apple Virtualization.framework (`VZGenericPlatformConfiguration` + `VZEFIBootLoader`) with:

- Source-built, deterministic XNU `VZGENERIC` kernel from pinned base + tracked scaffold patch.
- Custom EFI loader (`BOOTAA64.EFI`) and 64,000,000-byte GPT/ESP image containing loader, kernel and 16 MiB HFS+ RAM root.
- launchd/PID 1 script init, zsh prompt (`darwin#`), core shell utilities, console RX/TX, PTY/forkpty, AF_UNIX socketpair/pathname, `SCM_RIGHTS`, select, kqueue/kevent, custom LibSystem wrappers.
- Historical tmux `next-3.9` with minimal kqueue-enabling patch and PTY-backed session evidence (narrow scope).
- Release verification gate: 11 tests, fresh-state workload, transcript checker, raw serial assertions, 20/20 fresh-state benchmark boots, plugin self-tests, artifact hashes, host metrics, receipt.
- Isolated experimental Apple Container runtime plugin (`darwin-mu-runtime`) and trial-namespace CLI E2E evidence.

## Verified release evidence (exact)

- Kernel: `807e1cd22ab7b6b205b16c3441683207d29a9c8fe9878b9407b912641a984be4`; 11,510,928 bytes; two clean builds byte-identical.
- Image: `2d383b491b89930f7e98d112cf54ac55440ba14c6993a4744992cd40e9453347`; 64,000,000 bytes.
- Host harness: `217c2c00a49984a36be84a3ad71746eaa1a993931031054995305c472613ef6a`.
- Runtime plugin: `6f419fa96a6b4c917ac038221cea7408cb01c84ec8f4135d115b6377959ad05e`.
- Boot benchmark: 20/20 passed, 0 failed; median 2.329583271 s, p95 2.330916917 s, min 2.326659167 s, max 2.331860292 s.
- Idle `vzprobe` RSS: 12,256 KiB single snapshot; root tree 371 files / 13,519,726 content bytes.
- Gate: 11/11 tests in 10.155 s; `TRANSCRIPT_OK`; `SERIAL_RAW_CHECK_OK 6638`; plugin serial/route self-tests rc 0; `RELEASE_VERIFICATION_PASSED`.
- Trial Apple Container CLI: `/bin/uname -a` rc 0 full Darwin output; `/bin/echo` rc 0; `/bin/sh -c 'exit 7'` rc 7; auto-remove; installed apiserver PID unchanged (`28623`).

## Explicit release caveats

- **Native stock Apple Container CLI execution remains UNVERIFIED.** The isolated trial namespace (`com.apple.containex.*`) is verified; installing the plugin into the unmodified stock `com.apple.container.*` namespace was not done.
- The trial CLI run commands executed in the Darwin/µ guest root, not in the Alpine OCI rootfs.
- Historical milestone evidence (001–014) is provenance, not release evidence; 013/014 are superseded/rejected and 012 has narrower verified scope.
- 0.1.0 is a bring-up appliance/experimental runtime, not macOS, not Linux containers, and not a security-hardened multi-tenant platform.

## Outstanding defects / limitations

| # | Defect / limitation | Severity / status | Evidence / detail |
|---|---|---|---|
| 1 | Native installed-namespace Apple Container CLI unverified | **Open verification gap** (explicitly unverified) | Plugin not installed in stock hierarchy; installed runtime untouched; trial uses patched copies; singleton launchd names + DNS ports 1053/2053 block stock coexistence. |
| 2 | Serial-only runtime transport | **Design limitation** | 180-byte command envelope; 120 s default command timeout; serial engine merges/strips output; no vsock/`dial`; guest networking absent. |
| 3 | Missing container features | **Explicit unsupported/stub** | Unsupported: `dial`, `copyIn`, `copyOut`, `snapshotDisk`; no host mounts; `resize`/`clean` no-ops; `statistics` fixed `numProcesses:1`; non-init `kill` records host exit 137 without guest signal; init `kill` stops VM; bootstrap ignores dynamic env/network info. |
| 4 | No Linux container semantics | **Out of scope** | No Linux kernel/ABI, namespaces/cgroups, pivot_root, overlayfs, binfmt_misc, netlink, or OCI rootfs mount; trial commands run in Darwin/µ root. |
| 5 | Single CPU only | **Open kernel gap** | Host requests 1 CPU; kernel registers CPU0; `VZCPU::startCPU` stub; secondary CPU startup unproven. |
| 6 | Kernel scaffold debt | **Nonblocking technical debt** | Reuses BCM2711 paths (`BCM2711 1`, `-DARM64_BOARD_CONFIG_BCM -mcpu=apple-m1`), debug logging/`DEBUG_BSDINIT 1`, empty conditional blocks, many GIC/IPI helpers stubbed, polling-only console. |
| 7 | Build closure not self-contained | **Open reproducibility gap** | Needs local root/runtime trees, SDK/KDK, XNU repo/worktree, prebuilt archives/headers; `CHECKSUMS.sha256` pins historical items/probes only; LibSystem/tmux/root-tree hashes not in receipt. |
| 8 | Image not byte-reproducible | **Known limitation** | `hdiutil`/`diskutil` timestamps and random IDs; kernel is deterministic only. |
| 9 | tmux direct foreground on `/dev/console` hangs | **Known nonblocking defect** | Isolated from kqueue/select/socket/forkpty/libevent; PTY-backed/redirected paths verified. |
| 10 | Historical tmux overclaims / main-vs-release doc drift | **Documentation scope risk** | Milestone 012 log lacks `new-session -d`, `tmux ls`, `split-window`, `list-panes`, `%0/%1`, `PANE1`; release docs retracted these; development `main` docs may still assert more; historical tmux binary hash not attached to 0.1.0 evidence. |
| 11 | Trial namespace fragility | **Experimental limitation** | Same-length binary literal renaming, ad-hoc signing, shared DNS port bind errors (nonfatal), ad-hoc vmnet cannot create default network (`--network none`), fresh-run network pulls required. |
| 12 | Missing security/tenancy hardening | **Out of scope** | Trusted host controller; no attested boot, MAC/sandbox hardening, multi-tenant separation, network attack-surface hardening; trial isolation operational not a security boundary. |
| 13 | Missing/short metrics | **Evidence gap** | No peak/repeated RSS, guest CPU time, workload latency, power/energy, build time/resources, long-run stability; idle RSS one snapshot. |
| 14 | Stale wiki and historical artifacts | **Documentation hygiene** | Wiki `darwin-mu` still lists console RX as a next step though milestone 006 exists; stops at 011; does not mention 012–014 or 0.1.0 baseline; treat as historical snapshot. |
| 15 | Historical milestone 014 rejected | **Resolved by supersession** | Premature `MU_WORKLOAD_OK`, `uname: sysctl: Invalid argument`, missing statuses; negative test rejects it; current workload passes. |
| 16 | No persistent storage/networking/GPU/full macOS userland | **Scope boundary** | RAM root, no NIC/vsock/virtio-fs, no GPU; no macOS frameworks/apps/APFS/Secure Boot. |

## Practical applications (honest scope)

- **Kernel/platform bring-up laboratory:** measure and study XNU boot under `VZGenericPlatform`; test platform-expert/CPU/GIC/timer/serial changes with a fast ~2.33 s boot-to-prompt loop.
- **EFI/bootloader research:** experiment with Mach-O loading, Apple device tree synthesis, `boot_args`, virtio queues, and GPT/ESP construction.
- **Darwin ABI and event-loop experiments:** validate PTY/forkpty, AF_UNIX, `SCM_RIGHTS`, select/kqueue, `select$DARWIN_EXTSN`, LibSystem wrapper behavior, and tmux’s Darwin event-backend choice.
- **Runtime plugin protocol research:** use the serial-controlled Darwin guest to prototype/extend Apple Container runtime XPC routes and bundle lifecycle, with explicit unsupported errors rather than false success.
- **Verification-methodology artifact:** example of deterministic kernel build, raw serial evidence, strict transcript validation, isolated trial namespace testing, receipts, and explicit limitation accounting.
- **Single-tenant development appliance:** a tiny, inspectable root and serial shell for controlled host-trusted experiments; not a user OS or production container host.

## Future roadmap

Priorities are proposed **[F]**, not commitments; each is grounded in a current gap.

### 1. Close the Apple Container verification boundary honestly

- Verify native stock installed-namespace CLI execution only in a separately authorized environment: a separate macOS user/VM, a clean test host, or a source-built namespaced Apple Container with distinct DNS ports and service names. Never stop/replace the installed runtime merely to test.
- Install the plugin in the stock plugin hierarchy only in that isolated environment; record exact binaries, launchd labels, DNS ports, commands, and installed runtime baseline.
- Keep the current `com.apple.containex.*` trial harness as reproducible evidence and explicitly label native namespace **UNVERIFIED** until closed.

### 2. Upgrade Darwin guest transport and runtime semantics

- Replace serial marker control with virtio-vsock/agent or a Darwin-native structured control protocol; implement proper stdio separation, `signal`, `stopOptions`, resize, real `statistics`, and real process/session semantics.
- Add per-container filesystem/rootfs support: virtio-blk/HFS+ or ext4 image handling, `copyIn`/`copyOut`, snapshots, and eventually virtio-fs host mounts.
- Add guest networking (virtio-net/vmnet) only with explicit network-isolation semantics; do not claim isolation from vmnet alone.
- Remove the 180-byte serial envelope and add structured binary-safe data transfer.

### 3. Mature the kernel/platform port

- Implement secondary CPU bring-up/PSCI SMP, real GIC per-slot INTx/IRQ-driven virtio-console, virtio-block/entropy/network devices, and dynamic hardware discovery where practical.
- Remove BCM2711 reuse, debug prints/`DEBUG_BSDINIT 1`, empty conditional blocks, and scaffold-only stubs; produce a clean, reviewable patch set.
- Expand verified syscall/ABI coverage only as real consumers require; keep surfaced features tested end to end.
- Resolve direct foreground tmux on `/dev/console`; re-evidence detached/split-window/list-panes only if implemented and proven.

### 4. Full reproducibility and provenance closure

- Pin active SDK/KDK, XNU archives/headers, root/runtime trees, LibSystem/tmux binaries, and container test images in checksums/receipt.
- Build deterministic HFS/FAT/ESP images or document a verifiable canonicalization procedure; keep functional equivalence tests.
- Provide a documented clean-machine/fetchable build path for committed recipes and minimal seed inputs; separate proprietary Apple inputs from open-source acquisition steps.

### 5. Userspace, storage and usability (only if a consumer exists)

- Add persistent block storage and ordered flush/unmount/recovery before claiming a persistent root; keep RAM recovery root initially.
- Add utilities or package workflows only for demonstrated needs; avoid turning a bring-up appliance into a half-maintained distro by default.
- Keep documentation/wiki reconciliation and evidence labeling current; archive stale claims explicitly instead of silently editing history.

### 6. Security hardening if untrusted workloads are ever considered

- Define adversary/threat model first; consider measured boot/attestation, MAC/sandbox policy, controller authentication, least privilege, and audit logging. Do not present the current serial-controlled guest or ad-hoc trial namespace as a security boundary.
