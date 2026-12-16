# Darwin/µ

Minimal, source-built ARM64 Darwin distribution targeting **Apple
Virtualization.framework** (`VZGenericPlatformConfiguration` +
`VZEFIBootLoader`), with a script-driven userspace, tmux, and an isolated
experimental Apple Container runtime plugin.

## Standing constraints

- Apple-native, hardware-assisted virtualization only. No QEMU, no
  Raspberry Pi/BCM2711 target, no software CPU emulation, no alternative
  hypervisor or runtime.
- Retain Honk's macOS 27.3 SDK, Xcode 27.3 and KDK 27.3.
- `toolchain/` is local-only and gitignored. Acquisition scripts, checksums,
  patches and verified evidence are committed.
- Experimental Apple Container work stays separate from the installed runtime.
- Guest CPU topology is single-core (CPU 0); the host harness requests exactly
  one CPU, matching the kernel and guest logs.

## Verified 0.1.0 baseline

- Source-built XNU (`VZGENERIC`) boots via `VZGenericPlatform` +
  `VZEFIBootLoader` to a writable 16 MiB HFS+ RAM root, launchd/PID 1, and
  zsh (`darwin#`).
- The clean kernel is built by `scripts/build-kernel.sh` from pinned base
  `0c7ff3823a5e7bc45a6a703fb9484691bfa7b1da` plus
  `patches/vzgeneric-scaffold.patch`; the kernel banner has no dirty suffix
  and reports the applied VZGenericPlatform commit. The VZ platform expert
  supplies `arm64`/`VZGeneric` machine/model names so `uname -a` exits 0 with
  full output.
- Virtio-console TX/RX, GICv3/PPI 27 timer, single-core CPU 0, AF_UNIX
  sockets (socketpair + pathname), PTYs, `forkpty`, `SCM_RIGHTS`, select and
  kqueue/kevent are verified in-guest.
- The host harness uses fresh EFI state by default, requires an explicit
  `--reuse-vars` to reuse an existing store, attaches the disk read-only by
  default (`--writable-disk` opt-in), validates timeout arguments, and
  enforces timeout-stop completion.
- The serial guest controller boots fresh state, uses a marker protocol that
  returns real guest exit statuses, and emits `MU_WORKLOAD_OK` only after all
  workload checks pass. `scripts/check-transcript.py` rejects the historical
  partial milestone-014 transcript (`Invalid argument`, premature marker, no
  exit statuses).
- The isolated Apple Container runtime plugin lives under
  `experiments/apple-container-runtime/darwin-mu-runtime/` and is built by
  `scripts/build-plugin.sh`. It implements the 0.1.0 serial-control subset of
  the Apple Container 1.7.1 runtime XPC contract; unsupported routes return
  explicit errors. An isolated trial namespace (renamed `com.apple.containex.*`
  service copies) verified real `container run` commands end to end against
  the plugin; see `docs/container-cli-e2e.md`.
- tmux `next-3.9` with the minimal Darwin kqueue patch
  (`patches/tmux-allow-kqueue-darwin.patch`) is built reproducibly by
  `scripts/build-tmux.sh`; historical milestone 012 raw evidence covers a
  PTY-backed interactive session, detach, capture-pane, and kill-server.
  Detached-session/pane claims are not part of the verified 0.1.0 baseline
  until separately re-evidenced. Direct foreground tmux on `/dev/console`
  remains a known nonblocking compatibility defect.

## 0.1.0 measurements (raw evidence in `release/0.1.0/evidence/`)

- 20/20 consecutive fresh-state boots reached `darwin#` with rc=0 `uname -a`:
  median 2.330 s, p95 2.331 s, min 2.327 s, max 2.332 s (host wall clock).
- Host metrics evidence (`release/0.1.0/evidence/host-metrics.json`): idle
  `vzprobe` RSS 12,256 KiB; kernel 11,510,928 bytes; EFI image 64,000,000
  bytes; root tree 371 files / 13,519,726 content bytes; rootfs 16,777,216
  bytes.
  Two independent clean kernel builds are byte-identical
  (SHA-256 `807e1cd22ab7b6b205b16c3441683207d29a9c8fe9878b9407b912641a984be4`).
- Workload transcript: `uname -a` rc=0 and full `Darwin ... arm64` output,
  file write/read/remove round trip, cleanup check, and sort pipeline all
  rc=0 with final `MU_WORKLOAD_OK`.
- Plugin serial/runtime-route self-tests: `PLUGIN_SELFTEST_RC=0` and
  `PLUGIN_ROUTES_RC=0` against a temporary `runtime-configuration.json`
  bundle with real guest `uname -a`; outputs are in
  `evidence/plugin-selftest.log` and `evidence/plugin-routes-selftest.log`.
- Apple Container CLI E2E: isolated trial namespace with stock 1.7.1 CLI/API
  plus `darwin-mu-runtime` plugin ran `container run` for `/bin/uname -a`
  (rc=0, full Darwin output), `/bin/echo` (rc=0), and `/bin/sh -c 'exit 7'`
  (rc=7); all auto-removed; installed apiserver PID unchanged. Raw console is
  in `evidence/container-cli-e2e.log`; method and boundaries are in
  `docs/container-cli-e2e.md`.
- Historical milestones 001–014 remain in `~/Desktop/darwin-mu/` and are
  preserved as historical evidence; milestone 014's original report is
  superseded by the verified fresh-state workload above (its transcript
  contained the `uname`/sysctl failure and a marker before the workload).

## Layout

- `support/` and `userspace/` — consolidated build pipeline and minimal
  userspace sources.
- `probes/xnu-early/` — VZ EFI loader and ESP builder.
- `probes/userspace/` — probe sources and custom runtime wrapper sources.
- `scripts/` — toolchain acquisition, kernel/LibSystem/image/tmux/plugin
  builds, workload checks, benchmarks, release verification.
- `host/vzprobe/` — Swift Virtualization.framework host harness.
- `patches/` — XNU VZGENERIC scaffold and tmux kqueue patch.
- `docs/` — decisions, VZ contract, tmux rationale, Apple Container notes,
  provenance and release notes; see [docs/README.md](docs/README.md) for the
  full index.
- `docs/architecture.md`, `docs/verification.md` — architecture overview and
  release verification guide.
- `release/0.1.0/` — release evidence and receipts.
- `tests/` — native guest, transcript, harness and plugin regression tests.

## Build and verify

Local prerequisites (outside the repository, not committed):

- XNU source repository at `$HOME/Code/darwin-micro-work-vz/xnu` plus the
  external build tree at `$HOME/Code/darwin-micro-work-vz`; override with
  `DARWIN_MU_XNU_REPO` / `DARWIN_MU_WORK_VZ`.
- Local Apple SDK/KDK under `toolchain/` (or
  `$HOME/Code/darwin-micro/toolchain/`); override with `KDKROOT` /
  `DARWIN_MU_SDK`.
- Existing root tree at `$HOME/Code/darwin-micro-work/build/root/console-tree`;
  override with `ROOT_TREE`.
- Existing runtime tree for `build-libsystem.sh` at
  `$HOME/Code/darwin-micro-work/build/console-runtime-root` and
  `build/system-runtime/init.o`; override with `DARWIN_MU_RUNTIME_ROOT` /
  `DARWIN_MU_INIT_OBJ`.

```sh
scripts/build-kernel.sh       # pinned XNU + patch -> build/kernel.development.vzgeneric
scripts/build-image.sh        # HFS root + EFI VZ image -> build/darwin-mu-vz.img
scripts/build-libsystem.sh    # rebuild custom libSystem from committed wrappers
scripts/build-tmux.sh         # pinned tmux source + kqueue patch
scripts/build-plugin.sh       # Swift/XPC Apple Container runtime plugin
bash host/vzprobe/build.sh    # signed Virtualization.framework harness
scripts/verify-release.sh     # tests, workload, transcript check, 20 boots, plugin selftests
python3 scripts/e2e-container-cli.py  # isolated trial container run CLI E2E
```

The CLI E2E script stages `com.apple.containex.*` trial service copies from the
installed 1.7.1 binaries and uses a separate trial app/install root. It does not
stop or modify the installed `com.apple.container.*` runtime; network access is
needed on a fresh run to pull the test image/vminit. Trial DNS ports collide
with the installed apiserver and are nonfatal for the run path; see
`docs/container-cli-e2e.md`.

## Known limitations

- Apple Container plugin transport is the serial console. `dial` (vsock),
  `copyIn`, `copyOut`, and `snapshotDisk` return explicit unsupported errors.
  Host mounts and guest networking are not implemented. `resize` and `clean`
  are accepted no-ops, `statistics` is a minimal stub with `numProcesses: 1`,
  and `kill` marks a non-init process exit 137 in host state rather than
  sending a guest signal (and stops the VM for the init process).
- Full Apple Container CLI E2E is verified through an isolated trial namespace
  with patched service-prefix copies of the stock 1.7.1 binaries; the installed
  `com.apple.container.*` runtime and app root remain untouched. Stock
  second-apiserver coexistence is still blocked by singleton launchd names and
  fixed DNS ports; a production migration needs a separate macOS user/VM or a
  namespaced source build. The trial run uses `--network none` because the
  ad-hoc vmnet trial copy cannot create a default network.
- The HFS/FAT image build currently produces a functionally identical but not
  byte-identical image across runs because Apple's `hdiutil`/`diskutil`
  stamp current volume/file times and random identifiers; the kernel itself
  is built reproducibly from the pinned commit and patch.
- Direct foreground tmux on `/dev/console` remains a nonblocking defect.
