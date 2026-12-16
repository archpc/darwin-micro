# Darwin/µ

Minimal, source-built ARM64 Darwin distribution targeting **Apple
Virtualization.framework** (`VZGenericPlatformConfiguration` +
`VZEFIBootLoader`) with tmux as the primary userspace interface and an
isolated experimental path toward native Apple Container integration.

## Standing constraints

- Apple-native, hardware-assisted virtualization only. No QEMU, no
  Raspberry Pi/BCM2711 target, no software CPU emulation, no alternative
  hypervisor or runtime.
- Retain Honk's macOS 27.3 SDK, Xcode 27.3 and KDK 27.3.
- `toolchain/` is local-only and gitignored. Acquisition scripts, checksums,
  patches and verified evidence are committed.
- Experimental Apple Container work stays separate from the installed runtime.

## Verified baseline

- Source-built XNU (`VZGENERIC`) boots via `VZGenericPlatform` +
  `VZEFIBootLoader` to a writable 16 MiB HFS+ RAM root, launchd/PID 1, and
  zsh (`darwin#`).
- Virtio-console TX/RX, GICv3/PPI 27 timer, single-core CPU 0, AF_UNIX
  sockets (socketpair + pathname), PTYs, `forkpty`, `SCM_RIGHTS`, select and
  kqueue/kevent verified in-guest.
- Custom runtime `libSystem` wrappers and stack-check/memset shims are built
  reproducibly from `probes/userspace/` by `scripts/build-libsystem.sh`.
- tmux `3.8a` with the minimal Darwin kqueue patch
  (`patches/tmux-allow-kqueue-darwin.patch`) is built reproducibly by
  `scripts/build-tmux.sh` from the pinned official release archive; detached
  sessions, panes, capture-pane, kill-server, foreground `new-session -d`
  (0.034 s) and PTY-backed interactive attach/detach are verified. Non-attach
  clients on the serial console still require stdio redirection.
- Phase 1.5 adds minimal offline guest utilities (`sha256sum`, `base64`, `cmp`,
  `cksum`, `od`/`hexdump`, optional `fsinfo`) plus `tmux-256color`/`screen`
  terminfo entries, the VZ serial RX patches with a bounded single-host-write
  contract (<=1,024 B per write, >=50 ms chunk gap), and reusable deterministic
  HFS/ESP image tooling under `scripts/deterministic/` with sticky-bit mode
  preservation. See `docs/phase15-foundation.md`.
- `scripts/build-image.sh` produces `build/darwin-mu-vz.img` (16 MiB root,
  VZ EFI loader + kernel + root) with printed SHA-256. The Phase 1.5
  foundation promotion left the canonical image unchanged; the consolidated
  image is built next.
- Milestones 001–013 are preserved in `~/Desktop/darwin-mu/`; serial logs live
  under `host/vzprobe/`.

## Baseline measurements (milestone 013)

- Boot to `darwin#`: 2.33–2.34 s (3 runs, wall clock via host harness).
- Idle host `vzprobe` RSS: ~12.0 MB.
- Kernel: 11,510,816 bytes; rootfs: 16,777,216 bytes; image: 64,000,000 bytes.
- Root tree: 368 files (~11 MB content).

## Layout

- `support/` and `userspace/` — consolidated build pipeline and minimal
  userspace sources.
- `probes/xnu-early/` — VZ EFI loader and ESP builder; default kernel is now
  `VZGENERIC`.
- `probes/userspace/` — probe sources and custom runtime wrapper sources.
- `scripts/` — toolchain acquisition, LibSystem/image/tmux builds, milestone
  reporting.
- `host/vzprobe/` — Swift Virtualization.framework host harness.
- `patches/` — XNU VZGENERIC scaffold and tmux kqueue patch.
- `docs/` — decisions, VZ contract, tmux patch rationale, Apple Container
  guest-contract notes, toolchain provenance.

## Build

```sh
scripts/build-libsystem.sh    # rebuild custom libSystem from committed wrappers
scripts/build-image.sh        # build HFS root + EFI VZ image and print SHA-256
scripts/build-tmux.sh         # pinned tmux source + kqueue patch
```

## Immediate next steps

1. Implement the isolated experimental Apple Container runtime plugin
   (`config.toml` runtime service, `bin/` binary) and Darwin/µ guest control
   channel; keep installed runtime untouched.
2. Add guest storage/mount/exec/attach coverage and practical command-line
   workload verification.
3. Complete final dependency closure/KDK audit and 0.1.0 packaging.
