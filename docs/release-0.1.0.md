# Darwin/µ 0.1.0 release notes and evidence audit

## Release summary

Darwin/µ 0.1.0 is a minimal ARM64 Darwin guest booted through Apple
Virtualization.framework (`VZGenericPlatformConfiguration` +
`VZEFIBootLoader`) with source-built XNU, a writable 16 MiB HFS+ RAM root,
PID 1/launchd, zsh, core shell utilities, PTY/AF_UNIX/libSystem support, tmux,
and an isolated experimental Apple Container runtime plugin using the verified
serial guest channel.

The release fixes the confirmed review findings:

- `uname -a` now exits 0 and prints the complete `Darwin ... arm64` line.
  Root cause: VZPlatformExpert inherited model/machine queries that returned
  false, making `hw.machine` return `EINVAL`. Fixed in
  `patches/vzgeneric-scaffold.patch` and rebuilt cleanly.
- Workload success is now final: `MU_WORKLOAD_OK` is emitted only after all
  commands return exit status 0. The historical partial milestone-014
  transcript is rejected by `scripts/check-transcript.py`.
- Kernel provenance is clean: `scripts/build-kernel.sh` builds from pinned
  base `0c7ff3823a5e7bc45a6a703fb9484691bfa7b1da` plus the tracked patch; no
  `-dirty` kernel banner.
- CPU topology matches: host requests one CPU and guest registers CPU 0.
- Verification defaults are clean: fresh EFI variable state, read-only disk
  attachment, validated timeouts, and enforced timeout-stop completion.
- Raw performance evidence replaces the unbacked marker-only claim:
  `release/0.1.0/evidence/benchmark.json` contains 20 fresh-state runs.
- Apple Container CLI integration is verified end to end through an isolated
  `com.apple.containex.*` trial namespace using stock 1.7.1 CLI/apiserver
  binaries and the Darwin/µ runtime plugin: `uname -a` rc=0 with full output,
  echo rc=0, `sh -c 'exit 7'` propagated as rc=7, auto-removal successful, and
  installed apiserver PID unchanged; see
  `release/0.1.0/evidence/container-cli-e2e.log` and
  `docs/container-cli-e2e.md`.

## Milestone reconciliation

Historical numbered reports and immutable snapshots remain in
`~/Desktop/darwin-mu/`. They are historical evidence, not retroactive
release evidence. An independent follow-up audit confirmed that historical
milestone evidence supports only milestones 005–012 in part; milestone 014
and the old timing claim were superseded by the fresh-state release evidence
here. The follow-up also corrected tmux overclaims, the CPU affinity-label
clarification, the runtime plugin's `runtime-configuration.json` input, and
repo-relative packaging paths.

| Milestone | Historical evidence | 0.1.0 status |
|---|---|---|
| 001 | EFI-to-XNU boundary marker with disposable BCM2711 payload | Historical boundary proof; retained |
| 002 | VZGENERIC kernel kprintf over virtio-console | Historical |
| 003 | Single-core VZGENERIC boot progress | Historical |
| 004 | Ramdisk root mount progress | Historical (incomplete boot) |
| 005 | PID 1, writable RAM root, shell prompt | Historical; reproduced by current image |
| 006 | Console RX/TX and echo | Historical; reproduced |
| 007 | PTY probing | Historical; reproduced |
| 008 | Userspace probe suite | Historical; reproduced |
| 009 | AF_UNIX socketpair | Historical; reproduced |
| 010 | AF_UNIX pathname sockets | Historical; reproduced |
| 011 | libSystem socket wrappers | Historical; reproduced |
| 012 | tmux PTY session, pane capture, kill-server | Historical; retained |
| 013 | Baseline marker; historical timing claim lacked raw per-run log | Superseded by 20-run raw benchmark |
| 014 | Partial workload transcript: `uname` sysctl failure, marker before workload, no __MU_RC markers | Superseded by fresh-state verified workload in `release/0.1.0/evidence/workload.log` |

## Verified 0.1.0 artifacts

- Kernel: `build/kernel.development.vzgeneric`, built by
  `scripts/build-kernel.sh` (pinned XNU commit and patch; SHA-256 in
  `release/0.1.0/receipt.json`).
- Image: `build/darwin-mu-vz.img`, 64,000,000 bytes.
- Host harness: `host/vzprobe/vzprobe`.
- Runtime plugin: `experiments/apple-container-runtime/darwin-mu-runtime/bin/darwin-mu-runtime`.
- Verification: `scripts/verify-release.sh` runs unit/integration tests,
  fresh-state workload, transcript validation, 20 fresh-state benchmark
  boots, and plugin serial and route-handler self-tests.

## Apple Container integration boundary

The plugin implements handlers for the runtime service XPC routes for a
serial-controlled Darwin guest: endpoint creation, bootstrap/state, process
create/start/wait/kill, stop/shutdown, plus resize/clean/statistics.
`resize` and `clean` are accepted no-ops, `statistics` is a minimal stub with
`numProcesses: 1`, and `kill` records a local exit 137 for non-init processes
rather than delivering a guest signal. Explicit unsupported errors are
returned only for vsock `dial`, file copy (`copyIn`/`copyOut`) and
`snapshotDisk`; host mounts and guest networking are not implemented. The
installed Apple Container runtime and `/opt/homebrew` install root are
untouched. An isolated trial namespace (`com.apple.containex.*` service-prefix
copies of the stock 1.7.1 binaries) verified the real CLI lifecycle with
`container run --network none --runtime darwin-mu-runtime`: full Darwin
`uname -a` output at rc=0, echo at rc=0, guest exit status 7 propagated to CLI
exit 7, auto-removal, and unchanged installed apiserver PID. Stock
second-apiserver coexistence in the installed namespace remains blocked by
singleton launchd names and fixed DNS ports; see `docs/container-cli-e2e.md`.

## Known limitations / nonblocking defects

- Serial transport has a 180-character command envelope.
- Image builds through `hdiutil`/`diskutil` are functionally reproducible but
  not yet byte-identical due host-generated timestamps and filesystem IDs;
  kernel clean builds are deterministic from the pinned commit and patch.
- Direct foreground tmux on `/dev/console` remains a nonblocking compatibility
  defect.
- Historical evidence and earlier launchd/XPC launchd bootstrap are constrained
  by host policy; no production host state was modified.
