# Darwin/µ architecture

## Target and invariants

Darwin/µ is a minimal ARM64 Darwin system that boots under Apple's
Virtualization.framework using `VZGenericPlatformConfiguration` and
`VZEFIBootLoader`. The supported execution path is hardware-assisted Apple
virtualization only. QEMU, software CPU emulation, Raspberry Pi/BCM2711 targets
and alternative hypervisors are not part of the active target; their historical
probes are retained only for provenance.

Repository invariants:

- One guest CPU is requested by the host harness and the guest registers CPU 0.
- Each VM verification run gets fresh EFI variable state by default and attaches
  the disk image read-only by default. Reusing EFI state or writing the disk
  requires an explicit flag.
- Guest success is reported only after commands return real guest exit statuses;
  controller transcripts include per-command markers and a final workload marker.
- The kernel is built from a pinned XNU base commit plus a tracked patch, with a
  fixed build date, deterministic source-prefix mapping and no linker UUID.
- Experimental Apple Container integration is isolated from the installed
  runtime; no host service or `/opt/homebrew` runtime files are modified.

## Boot and runtime path

```
host/vzprobe/host.swift
  VZGenericPlatformConfiguration
  VZEFIBootLoader + fresh/selected EFIVariableStore
  VZVirtioBlockDevice (read-only by default: build/darwin-mu-vz.img)
  VZVirtioConsoleDevice -> serial console stdin/stdout
        |
        v
build/darwin-mu-vz.img
  GPT + ESP + HFS+ root image (16 MiB default)
  ESP: \EFI\BOOT\BOOTAA64.EFI, KERNEL.MACHO, ROOT.HFS
        |
        v
probes/xnu-early loader
  EFI loader parses Mach-O XNU, maps kernel, synthesizes boot metadata, passes
  boot_args, and enters XNU with virtio-console early console.
        |
        v
XNU VZGENERIC (source-built, pinned)
  arm64, VZPlatformExpert/VZCPU, virtio-console, GICv3 timer, HFS+ root,
  launchd/PID 1, zsh on serial console, AF_UNIX/PTY/libSystem wrappers.
```

The guest root filesystem is a writable HFS+ RAM volume built from the local
console/root tree by `support/root-image.py`; the image contains the EFI
loader, kernel and root image. The root tree and Apple SDK/KDK toolchains are
local build inputs rather than committed binaries.

## Source and build layout

- `support/` and `userspace/` — consolidated build pipeline, shell commands,
  wrappers and probe sources.
- `probes/xnu-early/` — VZ EFI loader and ESP builder.
- `host/vzprobe/` — Swift Virtualization.framework harness and historical
  serial logs when present locally.
- `scripts/build-kernel.sh` — creates a detached XNU worktree at pinned base
  `0c7ff3823a5e7bc45a6a703fb9484691bfa7b1da`, applies
  `patches/vzgeneric-scaffold.patch`, commits the applied tree locally and
  builds with deterministic flags.
- `scripts/build-image.sh` — builds the HFS+ root image and VZ disk image from
  the kernel and root tree.
- `scripts/build-libsystem.sh`, `scripts/build-tmux.sh` — rebuild custom
  libSystem wrappers and the pinned patched tmux (`next-3.9`, kqueue patch).
- `scripts/verify-release.sh` — release gate for tests, fresh-state workload,
  transcript validation, 20 boot measurements and plugin self-tests.
- `tests/` — Python regression tests plus a Swift XPC client typecheck source.
- `release/0.1.0/` — tracked raw evidence, build summaries, receipt and kernel
  reproducibility record.

## Guest controller and Apple Container plugin

`experiments/apple-container-runtime/darwin-mu/bin/darwin-mu` is a standalone
Python serial controller used for guest tests and workload evidence. It boots a
fresh VM, speaks a marker protocol over the serial console, and records real
exit statuses. It is not an XPC runtime service plugin; its manifest is CLI
metadata only.

`experiments/apple-container-runtime/darwin-mu-runtime/` is the isolated Swift
XPC runtime plugin implementation:

- Built by `scripts/build-plugin.sh` to
  `.../darwin-mu-runtime/bin/darwin-mu-runtime`.
- Launch contract: `darwin-mu-runtime start --root <bundle> --uuid <id>`
  under launchd with Mach service
  `com.apple.container.runtime.darwin-mu-runtime.<id>`.
- Reads bundle configuration from `runtime-configuration.json`
  (`containerConfiguration`), with a generic hand-written `config.json`
  fallback for local tests; the route self-test uses
  `runtime-configuration.json`. On `bootstrap`, it writes `config.json` and
  `options.json` into the container bundle so the apiserver exit monitor and
  auto-remove path can read them.
- Implements lifecycle and process routes over XPC, boots the verified
  `vzprobe` guest, and maps guest commands to Container API stdio descriptors
  with real exit statuses.
- Explicitly returns unsupported errors for vsock `dial`, `copyIn`, `copyOut`
  and `snapshotDisk`; it does not claim host mounts or guest networking.
- End-to-end CLI coverage uses `scripts/prepare-trial-container.py` +
  `scripts/e2e-container-cli.py` to run stock 1.7.1 `container run` against an
  isolated `com.apple.containex.*` trial namespace; the installed runtime is
  never stopped or modified. See `docs/container-cli-e2e.md`.

## Provenance rules

- Pin external source/tool versions and patch hashes; record artifact SHA-256
  values in `release/0.1.0/receipt.json`.
- Keep `toolchain/` local and ignored; commit acquisition scripts/checksums and
  patches, not Apple developer tooling.
- Preserve historical numbered milestone evidence as historical provenance;
  release claims must cite the current raw evidence in `release/0.1.0/`.
