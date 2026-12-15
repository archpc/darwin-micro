# Experimental Apple Container runtime plugin (Darwin/µ)

Isolated scaffold for a future Darwin/µ runtime plugin. Nothing here modifies
the installed Apple Container runtime or install root.

## Layout

```
experiments/apple-container-runtime/darwin-mu/
├── config.toml          # runtime service descriptor (TOML)
└── README.md
```

The plugin binary will live at `bin/` beside `config.toml` and must expose the
XPC routes documented in `docs/apple-container.md`:

- createEndpoint / bootstrap / state / stop / shutdown / statistics / dial
- createProcess / start / kill / resize / wait / exec
- copyIn / copyOut / snapshotDisk / clean

## Planned Darwin/µ implementation

1. Host-side Swift plugin process (separate from installed container runtime)
   creates a VZ virtual machine using the committed `darwin-mu-vz.img` and
   `VZGenericPlatformConfiguration` + `VZEFIBootLoader`.
2. Guest control channel over virtio-vsock (Darwin/µ kernel support to be
   added) or an interim virtio-console protocol for experiments.
3. Implement lifecycle first (createEndpoint, bootstrap, state, stop,
   shutdown), then process create/start/wait/exec and interactive attach.
4. Add virtio-blk/HFS+ or ext4 storage, virtiofs mounts and vmnet/virtio-net
   only where required by demonstrated workloads.
5. Keep all experimental plugin installation under a separate trial directory
   until verified; never modify the installed container runtime.

Current state: contract and scaffold only; no plugin binary is wired or
installed.
