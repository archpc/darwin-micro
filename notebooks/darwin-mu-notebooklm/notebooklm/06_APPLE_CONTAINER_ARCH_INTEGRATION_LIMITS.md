# 06 — Apple Container Architecture, Integration Work, Guest Contracts and Remaining Limitations

## Read this first: verification boundary

| Claim | Status |
|---|---|
| Stock Apple Container 1.7.1 CLI/API/XPC lifecycle driven against `darwin-mu-runtime` in an isolated renamed trial namespace (`com.apple.containex.*`) | **VERIFIED in trial only** |
| Trial commands `/bin/uname -a`, `/bin/echo`, `/bin/sh -c 'exit 7'` through `container run --rm --network none --runtime darwin-mu-runtime alpine:3.22` | **VERIFIED in trial only**: rc 0 / rc 0 / rc 7; auto-removal; installed apiserver PID unchanged |
| Installed `com.apple.container.*` files/services modified or restarted | **No** — deliberately untouched; installed apiserver PID unchanged |
| Native stock Apple Container CLI execution in the installed `com.apple.container.*` namespace with `darwin-mu-runtime` installed in the unmodified stock plugin hierarchy | **UNVERIFIED** — not performed |
| Linux container/OCI image execution (Alpine rootfs, Linux binaries, namespaces/cgroups) | **Not implemented / not verified** — commands ran in the Darwin/µ guest root |
| Production migration or stock second-apiserver coexistence | **Blocked** by singleton launchd/Mach names and fixed DNS ports; future work |

The packet follows the project’s explicit requirement to acknowledge that **native Apple Container CLI execution remains unverified**. The verified result is a protocol/CLI integration test in an isolated trial namespace, not native installed-runtime support.

## Apple Container 1.7.1 architecture (source baseline)

Source baseline: local `apple/container` 1.7.1 at commit `a15b46097aa4c2325da13c1fb5192b9274aab083` and Containerization 0.54.0 at `baf212e5a8e432e539beee325050aa26443a154d`.

### CLI, APIServer, single-user singleton

- `container` is the user CLI; `container-apiserver` is a per-user launchd/Mach service. `ContainerClient` hard-codes Mach service `com.apple.container.apiserver`.
- `container system start` resolves sibling `container-apiserver`, writes `<appRoot>/apiserver/apiserver.plist` with label and Mach service `com.apple.container.apiserver` (`RunAtLoad`, session types Aqua/Background/System, filtered root environment), bootstraps it with `/bin/launchctl`, pings health, verifies the machine API server, and installs/pulls default `vminit` image/kernel if absent.
- `container system status` checks `launchctl print <domain>/<prefix>apiserver` and pings. `container system stop` pings, stops containers through the apiserver, waits up to 20 s, boots out apiserver, then boots out labels matching a prefix (default `com.apple.container.`). The `--prefix` hook was used for the trial namespace (`com.apple.containex.`).
- App root defaults to `~/Library/Application Support/com.apple.container` and honors `CONTAINER_APP_ROOT`; install root defaults to the `container` executable’s grandparent and honors `CONTAINER_INSTALL_ROOT`; logging honors `CONTAINER_LOG_ROOT`.
- Singleton constraints: fixed apiserver label/Mach service; APIServer DNS servers bind fixed loopback addresses `127.0.0.1:2053` (container hostnames) and `127.0.0.1:1053` (localhost resolver). A second stock apiserver cannot coexist with the installed singleton in one user session.

### Plugin discovery, manifests and launchd identity

- User plugin directory: `<installRoot>/libexec/container-plugins`; packaged plugins: `<installRoot>/libexec/container/plugins`; app bundle plugins: `Contents/Resources/plugins`. CLI searches user, app-bundle, then packaged; APIServer searches user then packaged. First plugin name wins; duplicates warn/skip.
- `DefaultPluginFactory` expects `<plugin>/config.toml` (legacy `config.json` fallback with warning), `bin/<plugin-name>`, optional `resources/`. App-bundle factory expects `<name>.app/Contents/Resources/config.toml`, `Contents/MacOS/<name>`. Plugin name is directory/app name.
- `PluginConfig` has `abstract`, optional `author`, optional `servicesConfig` (`loadAtBoot`, `runAtLoad`, `defaultArguments`, `services[{type, description}]`). No `servicesConfig` means a CLI plugin; otherwise daemon service type is `runtime`, `network`, `core`, or `auxiliary`. Runtime plugins are per-container; network plugins per-network; core plugins singleton. Built-in core images/clusters/machine API/cluster-host-store have `loadAtBoot=true`; vmnet network has `runAtLoad=true`; Linux runtime has both false. Darwin/µ runtime manifest is `type="runtime"`, both false, `defaultArguments=[]`.
- Launchd labels: `com.apple.container.<plugin-name>` (or `.<instanceId>` for instantiated plugin). Mach services: `com.apple.container.<type>.<plugin-name>` (or `.<instanceId>`). For a runtime plugin: label `com.apple.container.<runtime-name>.<container-id>`, Mach service `com.apple.container.runtime.<runtime-name>.<container-id>`. Darwin/µ: label `com.apple.container.darwin-mu-runtime.<uuid>`, Mach service `com.apple.container.runtime.darwin-mu-runtime.<uuid>`.
- `ServiceManager` uses `/bin/launchctl` (`bootstrap`, `bootout`, `kickstart -k`, `kill`, `list`, `print`); domain derived from `launchctl managername` (`system`, `user/<uid>`, `gui/<uid>`).
- `PluginLoader.registerWithLaunchd` writes `service.plist` under `<appRoot>/plugin-state/<plugin-name>/` or a per-container bundle path. Arguments: plugin binary, `start` (or supplied args), optional `--resources <url>`, optional `--debug`, then `defaultArguments`; environment passes only `CONTAINER_*` and proxy variables plus app/install/log root.
- `PluginsService.loadAll` registers `loadAtBoot` plugins; ContainersService finds runtime plugins, and at container bootstrap registers the selected runtime plugin with `--root <container-bundle> --uuid <container-id> [--debug]`, `instanceId=container-id`; `service.plist` goes into the container bundle. On stop/cleanup, apiserver calls `shutdown` (best effort), then `launchctl bootout` runtime label, then deletes bundle for auto-remove. On restart, auto-remove containers found on disk are reaped and runtime services deregistered.

### Default Linux guest contract (why Darwin/µ cannot reuse it)

Apple Container’s normal runtime is Linux:

- Boots a Linux Kata kernel image plus `vminit` init filesystem (OCI `ghcr.io/apple/containerization/vminit`) with EFI on ARM64.
- Guest transports: virtio-console, virtio-vsock (agent port 1024), virtio-fs (host directory tag `virtiofs`), virtio-blk/ext4 for rootfs/initfs, optional virtio-net/vmnet.
- Host/guest RPC uses vsock; Linux guest expects `/proc`, cgroups, namespaces, `pivot_root`, capabilities, `binfmt_misc`, overlayfs and netlink.
- Darwin/µ has none of those Linux assumptions. It has no Linux ABI, no vsock implementation, no mount/copy-in, no namespace/cgroup isolation, and no guest networking. A Darwin/µ plugin must own guest boot/lifecycle/exec over a Darwin-native channel instead.

### Runtime XPC protocol (1.7.1)

All XPC dictionaries carry `com.apple.container.xpc.route`; errors are JSON in `com.apple.container.xpc.error` (`{code, message}`). Two connections:

1. **Bootstrap connection:** `RuntimeClient.create(id:runtime:)` connects to Mach service `com.apple.container.runtime.<runtime>.<id>` and sends `com.apple.container.runtime/createEndpoint`. The runtime replies with `runtimeServiceEndpoint` (XPC endpoint created from an anonymous connection).
2. **Container connection:** client creates a second connection from that endpoint, used for lifecycle/process/file/stats/shutdown routes.

Stock `RuntimeLinux` has a Mach-service server listening only for `createEndpoint` and a separate `XPCServer` on the anonymous connection serving all container routes.

Runtime routes (prefixed `com.apple.container.runtime/`): `createEndpoint`, `shutdown`, `bootstrap`, `stop`, `state`, `statistics`, `dial`, `createProcess`, `start`, `kill`, `resize`, `wait`, `exec`, `copyIn`, `copyOut`, `snapshotDisk`, `clean`. Stock 1.7.1 client/server handlers cover all except `exec`; `exec` exists only in the route enum with no client method/server route in this source.

Runtime keys: `id`, `port`, `exitCode`, `exitedAt`, `fd`, `stopOptions`, `runtimeServiceEndpoint`, `signal`, `snapshot`, `stdin`, `stdout`, `stderr`, `width`, `height`, `processConfig`, `statistics`, `sourcePath`, `destinationPath`, `fileMode`, `createParents`, `imagePath`, `dynamicEnv`, `networkBootstrapInfos`. `bootstrap` carries JSON `dynamicEnv`/`networkBootstrapInfos` plus stdio FDs; `createProcess` carries `id` + JSON `processConfig` + stdio FDs; `state` returns JSON `snapshot`; `wait` returns `exitCode`/`exitedAt`; `statistics` returns JSON `statistics`; copy/snapshot routes carry path/mode/parents/image fields.

## Darwin/µ runtime plugin (`darwin-mu-runtime`)

Source: `experiments/apple-container-runtime/darwin-mu-runtime/Sources/main.swift` (single Swift file, built by `scripts/build-plugin.sh` with `swiftc -swift-version 5 -O ... -framework Foundation` and ad-hoc `codesign`). Manifest: `config.toml` + `bin/darwin-mu-runtime`. Final binary SHA-256 `6f419fa96a6b4c917ac038221cea7408cb01c84ec8f4135d115b6377959ad05e`.

### Serial transport and guest control

- Starts `vzprobe <image> <temp/vars.bin> 3600` with fresh EFI vars and read-only image; image defaults to the repo `build/darwin-mu-vz.img`, overridable by `DARWIN_MU_IMAGE`; harness defaults to repo `host/vzprobe/vzprobe`, overridable by `DARWIN_MU_VZPROBE`.
- Waits up to 20 s for `darwin# ` prompt. Commands are wrapped with nonce begin/exit markers (`printf` begin marker; command; capture `$?`; print `__MU_RC_<nonce>=<rc>`), limited to 180 UTF-8 bytes, default 120 s timeout. This uses the guest’s zsh/serial shell, not vsock.
- Bundle input: reads `runtime-configuration.json` (from stock container creation, containing `containerConfiguration`/`options`), with fallback `config.json`. On `bootstrap`, writes `config.json` and `options.json` into the container bundle so the apiserver exit monitor and auto-remove path can read them.
- State snapshot JSON reports `status` (`running` only after boot/init start, else `stopped`), empty `networks`, and a one-entry `containers` list derived from container configuration. Init process spec comes from `containerConfiguration.initProcess`.
- Separate experimental pieces: `experiments/apple-container-runtime/darwin-mu/bin/darwin-mu` is the Python serial controller/workload driver (not the XPC plugin); `darwin-mu-cli/` contains a CLI-plugin descriptor.

### Route matrix

| Route | Behavior |
|---|---|
| `createEndpoint` | Returns endpoint for anonymous connection; serves per-connection XPC requests. |
| `bootstrap` | Duplicates stdout/stderr FDs, boots serial guest, writes bundle `config.json`/`options.json`; ignores dynamic env/network bootstrap info. |
| `state` | Returns snapshot JSON (`running`/`stopped`, empty networks, container entry). |
| `statistics` | Minimal stub: `{id, numProcesses: 1}`; not real guest statistics. |
| `createProcess` | Duplicates stdio FDs and records process spec (from `processConfig`). |
| `start` | Runs shell-quoted executable/arguments on the guest over serial on a worker queue; writes output to stdout FD else stderr FD. |
| `wait` | Polls process record; returns real guest exit code and timestamp. |
| `kill` | Non-init process records local exit 137 without sending a guest signal; init process schedules `stop()`. |
| `resize` | Accepted no-op. |
| `stop` | Stops guest (`vzprobe` killed, FDs closed, pending processes exit 143). |
| `shutdown` | Stops guest, schedules process exit after 2.0 s, waits 0.75 s for concurrent wait replies before launchd deregistration. |
| `clean` | Accepted no-op. |
| `dial` | Explicit unsupported error (vsock not implemented). |
| `copyIn` | Explicit unsupported error. |
| `copyOut` | Explicit unsupported error. |
| `snapshotDisk` | Explicit unsupported error. |
| Unknown | `invalidArgument` error. |

Host mounts and guest networking are absent. `stopOptions`, `signal`, `port`, file-copy keys, dynamic env and network bootstrap info are not meaningfully implemented. The serial engine merges output and strips markers/ANSI; signal delivery is not implemented.

### Bugs found and fixed during integration

- Initial scaffold/config-only commits `85bff9e`, `48a914d`; serial controller `f42ff60`; CLI scaffold `a0ad856`.
- Input mismatch: plugin initially expected `config.json` while stock containers write `runtime-configuration.json`; fixed to parse `runtime-configuration.json` (`containerConfiguration`/`options`) with fallback.
- State/status: running state was reported before process/init start; fixed to set running only after boot/init.
- Bundle files: apiserver exit monitor/auto-remove needed `config.json` and `options.json`; plugin now writes them on bootstrap.
- XPC connection bug: main-connection handler treated events as dictionaries; the anonymous connection actually yields connection events and requires serving each connection as an XPC session; fixed to handle `XPC_TYPE_CONNECTION` and route dictionary requests per connection.
- Shutdown race: plugin exited after 0.2 s and could deregister before concurrent wait replies reached the CLI; changed to 2.0 s exit and 0.75 s grace; CLI exit status 7 then propagated reliably.
- Related commits: `f741087` (audit follow-ups), `bf55e2a` (CLI E2E + fixes), `31be88d` (receipt refresh).

## Trial namespace methodology and verified results

Because the installed apiserver is a singleton with fixed names/DNS ports, `scripts/prepare-trial-container.py` stages an isolated trial namespace:

1. Copies installed 1.7.1 `container`, `container-apiserver`, and plugins (`container-core-images`, `machine-apiserver`, `container-core-clusters`, `container-network-vmnet`) from `/opt/homebrew/Cellar/container/1.7.1_3` into a scratch trial install root; installed files untouched.
2. Applies same-length byte patches to rewrite `com.apple.container*` service/label string literals to `com.apple.containex*`; preserves existing code-signing entitlements and ad-hoc re-signs copies.
3. Stages `darwin-mu-runtime` in trial `libexec/container-plugins/darwin-mu-runtime/`, patches only its Mach-service label prefix to `com.apple.containex.runtime.darwin-mu-runtime.`, and links trial `build/`/`host/` to release artifacts.
4. Uses separate trial app/install roots and copies the installed default kernel so `system start` does not prompt; pulls `alpine:3.22`/`vminit` into trial app root on fresh runs (requires network).

`scripts/e2e-container-cli.py` starts the trial apiserver, runs commands, checks auto-removal/trial cleanup, and asserts the installed `com.apple.container.apiserver` PID is unchanged. Evidence: `release/0.1.0/evidence/container-cli-e2e.log` (SHA-256 `9d0f71ce0a3b406bca5ecd716df2adb94a4c6f37c96c7a96dfce762625b1b81e`).

Verified trial commands/results:

- Trial `container system start --app-root <trial>/app --install-root <trial> --disable-kernel-install --timeout 15` → rc 0; status running, client/server 1.7.1, trial paths.
- `container run --rm --network none --runtime darwin-mu-runtime --entrypoint /bin/uname alpine:3.22 -a` → CLI rc 0; full Darwin 27.3.0 arm64 output with `xnu-12377.101.15-25-gfe7b2b36b`.
- `container run ... --entrypoint /bin/echo alpine:3.22 container-cli-ok` → CLI rc 0, prints `container-cli-ok`.
- `container run ... --entrypoint /bin/sh alpine:3.22 -c 'exit 7'` → CLI rc 7 (real guest status propagated through runtime XPC).
- Auto-remove completed (`container list` empty after polling); `container system stop --prefix com.apple.containex.` cleaned trial labels; installed apiserver PID unchanged (`28623` before and after); log ends `CONTAINER_CLI_E2E_OK`.
- Trial-specific facts: trial DNS listeners collide with installed fixed ports 1053/2053 (`Address already in use`) but XPC/run path remains functional; ad-hoc vmnet trial copy cannot create a default network, so all runs use `--network none`.

### Important interpretation

- The CLI commands `/bin/uname`, `/bin/echo`, `/bin/sh` resolved in the **Darwin/µ guest root**, not in the pulled Alpine OCI filesystem. The OCI pull/creation flow was exercised, but image rootfs mounting is not implemented. The result proves CLI → apiserver → runtime plugin XPC → serial guest command/exit path, not Linux container execution.
- Trial namespace copying/renaming/ad-hoc signing is an operational test harness, not a production deployment mechanism and not a security boundary.

## Remaining limitations and risks

1. **Native stock installed-namespace CLI execution remains UNVERIFIED.** The plugin was never installed in the stock plugin hierarchy and the installed runtime was never restarted/replaced. Do not claim native Apple Container CLI support.
2. **Singleton/port constraints.** Fixed `com.apple.container.*` launchd/Mach names and loopback DNS ports 1053/2053 prevent a stock second apiserver coexisting with the installed one; production needs a separate macOS user/VM or a source-level namespaced build with distinct DNS ports.
3. **Trial limitations.** Same-length binary literal renaming, ad-hoc signing, shared DNS port collisions, ad-hoc vmnet failure, `--network none`, fresh-run network requirement for image pulls.
4. **Serial transport only.** No virtio-vsock/agent; no guest networking; no host mounts; no persistent storage; no `copyIn`/`copyOut`; no disk snapshot; 180-byte command envelope; 120 s default command timeout.
5. **Stubbed routes.** `resize`/`clean` no-ops; `statistics` fixed `numProcesses: 1`; non-init `kill` records local exit 137 without a guest signal; init kill/stop tears down the VM; bootstrap ignores dynamic env/network bootstrap infos; stop/signal/port keys unimplemented.
6. **No Linux container semantics.** No Linux kernel/ABI, namespaces, cgroups, pivot_root, overlayfs, binfmt_misc, netlink, OCI rootfs mount, or image isolation. Guest command execution uses Darwin/µ root and zsh/serial shell.
7. **No per-container isolation beyond one VM per bundle.** No filesystem, process, network, or cgroup isolation inside the Darwin guest; trusted-host, single-tenant experimental plugin.
8. **Runtime plugin not production hardened.** No hardening/authentication beyond stock XPC peer checks; ad-hoc signing for trial copies; serial channel not a hardened protocol; no real stats/resize/signals; no sustained soak/stress evidence.
9. **Protocol drift risk.** Tested against Apple Container 1.7.1 and local source `a15b460...`; newer Apple Container versions may add routes/semantics (`exec` enum already lacks handler in 1.7.1) and break the plugin.
