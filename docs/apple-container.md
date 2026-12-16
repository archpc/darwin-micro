# Apple Container integration notes (Darwin/µ experiment)

Research baseline from local clones of `apple/container` 1.7.1
(`a15b46097aa4c2325da13c1fb5192b9274aab083`) and its pinned
Containerization 0.54.0 (`baf212e5a8e432e539beee325050aa26443a154d`).

## Guest contract used by Apple Container today

- Default runtime is Linux: Kata Linux kernel Image plus `vminit` init
  filesystem (OCI `ghcr.io/apple/containerization/vminit`), booted with EFI
  on ARM64.
- Guest transport uses virtio devices: virtio-console, virtio-vsock
  (agent port 1024), virtio-fs (host directory share tag `virtiofs`),
  virtio-blk/ext4 for rootfs/initfs, and optional virtio-net/vmnet.
- Host/guest RPC uses vsock; Linux guest expects `/proc`, cgroups, namespaces,
  pivot_root, capabilities, binfmt_misc, overlayfs and netlink inside the
  guest. These Linux assumptions do not exist in Darwin/µ.
- `container` supports runtime plugins discovered under
  `<install-root>/libexec/container-plugins` (or app-bundle plugins), selected
  per container (`--runtime` / runtime handler). The plugin speaks the runtime
  XPC routes and launches the VM/runtime process.
- VZ configuration exposes EFI boot (`VZEFIBootLoader`), generic platform
  (`VZGenericPlatformConfiguration`), virtio devices, and multiple directory
  shares.

## Darwin/µ path (experimental, separate from installed container runtime)

1. Do not reuse the Linux `vminit`/runc path. A Darwin/µ runtime plugin must
   own guest boot, lifecycle, exec/attach and storage using a Darwin guest
   contract.
2. Boot Darwin/µ with the existing VZGenericPlatform + VZEFIBootLoader path;
   expose a Darwin/µ control channel over virtio-vsock (or part of a future
   Darwin-native runtime protocol), with virtio-blk/ext4 or HFS+ image
   storage and virtiofs for host mounts.
3. Verify the runtime-plugin discovery/launch contract against the installed
   container 1.7.1 before implementing routes; keep all trial files outside
   the installed runtime until verified.
4. First milestone: boot the committed Darwin/µ image through the plugin and
   execute a command, then add attach/detach, persistent storage, mounts and
   networking incrementally.

## 0.1.0 implementation status

`experiments/apple-container-runtime/darwin-mu-runtime/` implements an
isolated Swift/XPC runtime service (`scripts/build-plugin.sh`). It handles
the runtime lifecycle routes used by a container run (`createEndpoint`,
`bootstrap`, `state`, `statistics`, `createProcess`, `start`, `wait`,
`kill`, `resize`, `stop`, `shutdown`, `clean`), launches the verified
Virtualization.framework guest through `vzprobe`, and executes guest commands
over the serial console with real exit statuses. `resize`/`clean` are
accepted no-ops, `statistics` is a minimal stub, and `kill` records local exit
137 rather than delivering a guest signal. Only vsock `dial`, file copy, and
disk snapshot return explicit unsupported errors; host mounts and guest
networking are not implemented.

The plugin is kept out of the installed `/opt/homebrew/libexec/container-plugins`
root. An isolated trial namespace using `com.apple.containex.*` service-prefix
copies of the installed 1.7.1 binaries verified the full stock CLI/API path:
`container run --rm --network none --runtime darwin-mu-runtime` with
`alpine:3.22` returned the Darwin `uname -a` output with rc=0, echoed output
with rc=0, propagated `sh -c 'exit 7'` as CLI exit 7, and auto-removed the
containers while the installed apiserver PID stayed unchanged. Details and
trial-specific boundaries are in `docs/container-cli-e2e.md`. The installed
runtime itself remains untouched and stock second-apiserver coexistence is
still blocked by singleton launchd names and fixed DNS ports.
