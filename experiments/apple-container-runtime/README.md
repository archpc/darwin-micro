# Experimental Apple Container runtime plugin (Darwin/µ)

Isolated runtime plugin implementation for Darwin/µ. Nothing here modifies the
installed Apple Container runtime, install root, or host launchd services.

## Layout

```
experiments/apple-container-runtime/
├── darwin-mu/                 # Python serial controller used for guest tests
│   ├── config.toml
│   └── bin/darwin-mu
├── darwin-mu-cli/             # trial CLI plugin descriptor
└── darwin-mu-runtime/         # runtime service plugin (Swift/XPC)
    ├── config.toml
    ├── Sources/main.swift
    └── bin/darwin-mu-runtime  # built by scripts/build-plugin.sh
```

`scripts/build-plugin.sh` compiles `darwin-mu-runtime` for arm64. The binary is
a launchd-managed XPC service that implements the Apple Container 1.7.1 runtime
routes:

- `createEndpoint`, `bootstrap`, `state`, `statistics`, `stop`, `shutdown`
- `createProcess`, `start`, `wait`, `kill`, `resize`
- `clean`; `resize`/`clean` are accepted no-ops, `statistics` is a minimal
  stub (`numProcesses: 1`), and non-init `kill` records local exit 137 without
  sending a guest signal. `dial`, `copyIn`, `copyOut`, and `snapshotDisk`
  return explicit unsupported errors.

The runtime boots `build/darwin-mu-vz.img` through the existing `vzprobe`
Virtualization.framework harness, using fresh EFI state and a read-only image
attachment. Guest commands use a serial-console marker protocol with real
guest exit statuses; init/exec processes inherit Container API stdio file
descriptors. `sandbox` state is returned from the bundle's
`runtime-configuration.json` (`containerConfiguration`), with a generic
hand-written `config.json` fallback for local tests; the route self-test uses
`runtime-configuration.json`.

## Invocation and verification

The launchd job label is
`com.apple.container.runtime.darwin-mu-runtime.<uuid>` and the launch arguments
are the Apple Container plugin contract:

```sh
experiments/apple-container-runtime/darwin-mu-runtime/bin/darwin-mu-runtime \
  start --root <bundle> --uuid <uuid>
```

A deterministic self-test exercises the plugin's own serial guest engine and
runtime route handlers:

```sh
scripts/build-plugin.sh
experiments/apple-container-runtime/darwin-mu-runtime/bin/darwin-mu-runtime selftest
# route handler self-test against a temporary runtime-configuration.json bundle:
experiments/apple-container-runtime/darwin-mu-runtime/bin/darwin-mu-runtime \
  selftest-routes --root <temp-bundle> --uuid mu-test-routes
```

## End-to-end CLI test

The isolated trial namespace E2E is implemented and passing:

```sh
python3 scripts/prepare-trial-container.py
python3 scripts/e2e-container-cli.py \
  --log release/0.1.0/evidence/container-cli-e2e.log
```

It drives stock 1.7.1 `container run --rm --network none --runtime
darwin-mu-runtime alpine:3.22` through `com.apple.containex.*` trial service
copies and verifies `/bin/uname -a` rc=0, `/bin/echo` rc=0, `/bin/sh -c
'exit 7'` rc=7, auto-removal, trial cleanup, and unchanged installed apiserver
PID. See `docs/container-cli-e2e.md` for method and trial boundaries.

## Current limitations and isolation

- Transport is the verified serial console, not virtio-vsock; `dial` and
  guest networking are not implemented.
- Guest filesystem copy and host mounts are not implemented; the Darwin guest
  uses its built-in 16 MiB HFS+ RAM root.
- The plugin does not alter `/opt/homebrew/libexec/container-plugins` or the
  installed runtime. Trial manifests and patched service-prefix copies live
  under a separate scratch root and `com.apple.containex.*` launchd labels;
  full stock coexistence in the installed namespace still needs a separate
  macOS user/VM or a namespaced source build with distinct DNS ports.
- Trial runs use `--network none`; the ad-hoc vmnet trial copy cannot create a
  default vmnet network. Trial DNS listener bind failure is logged but
  nonfatal for the tested XPC/run path.
