# End-to-end Apple Container CLI test

## Result

The stock Apple Container 1.7.1 CLI/API lifecycle was verified end to end
against Darwin/µ's `darwin-mu-runtime` XPC runtime plugin on Honk (macOS 27.3
arm64):

- `container run --rm --network none --runtime darwin-mu-runtime --entrypoint
  /bin/uname alpine:3.22 -a` exited 0 and returned the full
  `Darwin localhost 27.3.0 ... xnu-12377.101.15-25-gfe7b2b36b ... arm64`
  output.
- `container run ... --entrypoint /bin/echo alpine:3.22 container-cli-ok`
  exited 0 and printed `container-cli-ok`.
- `container run ... --entrypoint /bin/sh alpine:3.22 -c 'exit 7'` exited 7,
  propagating the real guest command status through the XPC runtime protocol
  and CLI.
- All three containers were auto-removed; `container list` returned to empty.
- The installed `com.apple.container.apiserver` PID was unchanged before and
  after the trial (no installed service stop, restart, or file modification).

Full console evidence: `release/0.1.0/evidence/container-cli-e2e.log`.

## Isolation method

The installed apiserver is a per-user singleton with fixed
`com.apple.container.*` launchd labels and Mach service names, and its DNS
listeners use fixed loopback ports 1053/2053. A stock second apiserver cannot
coexist with it on the same user session.

`scripts/prepare-trial-container.py` stages an isolated trial namespace:

1. Copies the installed 1.7.1 `container`, `container-apiserver`, core image,
   core cluster, machine API and vmnet network plugin binaries from
   `/opt/homebrew/Cellar/container/1.7.1_3` into a scratch trial install root;
   the installed files are never edited.
2. Renames only their service/label string literals from
   `com.apple.container*` to `com.apple.containex*` (same-length byte patches),
   preserves existing code-signing entitlements and re-signs the copies
   ad-hoc.
3. Copies Darwin/µ's `darwin-mu-runtime` plugin binary, patches only its
   Mach-service label prefix to `com.apple.containex.runtime...`, and links the
   trial install root to the built Darwin/µ image and `vzprobe` harness.
4. Uses a separate trial app root and install root; copies only the default
   Linux kernel so system start does not prompt for a kernel download.

`scripts/e2e-container-cli.py` then starts the trial apiserver, runs the three
real CLI cases above, verifies auto-removal and trial-only cleanup, and asserts
that the installed apiserver PID did not change.

## Reproduce

```sh
python3 scripts/prepare-trial-container.py
# or run the full test, which stages a fresh trial root and saves evidence:
python3 scripts/e2e-container-cli.py \
  --log release/0.1.0/evidence/container-cli-e2e.log
```

The test pulls `alpine:3.22` and the Apple vminit image into the trial app root
if they are not already cached. It requires network access to Docker Hub and
GHCR on a fresh run.

## Trial-specific boundaries

- This verifies the real stock CLI/apiserver/plugin wire protocol in an
  isolated **renamed** service namespace. The installed
  `com.apple.container.*` namespace is deliberately untouched.
- The trial apiserver shares loopback DNS ports 1053/2053 with the installed
  apiserver; its DNS listener logs `Address already in use`, but XPC and
  container lifecycle/run paths remain functional. A full production migration
  still needs a separate macOS user/VM or a source-build namespace with
  distinct DNS ports.
- The trial's vmnet plugin cannot create a default vmnet network under the
  ad-hoc copy; all trial cases use `--network none`.
- Darwin/µ's runtime still uses the serial console: `dial`/vsock, file copy,
  disk snapshot, host mounts and guest networking are not implemented, and the
  plugin remains an experimental 0.1.0 runtime.
