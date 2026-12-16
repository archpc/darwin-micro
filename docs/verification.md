# Darwin/µ verification guide

## One-command release gate

From the repository root, after the kernel/image/harness/plugin are built:

```sh
scripts/verify-release.sh release/0.1.0/evidence \
  > release/0.1.0/evidence/verify-release.log 2>&1
```

The script requires:

- `host/vzprobe/vzprobe`
- `build/kernel.development.vzgeneric`
- `build/darwin-mu-vz.img`
- `experiments/apple-container-runtime/darwin-mu/bin/darwin-mu`
- `experiments/apple-container-runtime/darwin-mu-runtime/bin/darwin-mu-runtime`

It runs with `set -euo pipefail` and writes command logs before checking
statuses, so a failing test, invalid transcript, dirty/missing kernel banner,
missing raw serial markers, failed benchmark run, or failed plugin self-test
aborts the gate. Recording the full console with the redirection above keeps
`evidence/verify-release.log` as the gate transcript.

## What the gate checks

1. **Regression tests**

   ```sh
   python3 -m unittest discover -s tests -p 'test_*.py' -q
   ```

   Covers guest workload/transcript validation, live fresh-state `uname -a`,
   controller exit-status behavior, plugin config/self-tests, and rejection of
   the historical broken milestone-014 transcript.

2. **Fresh-state workload**

   `darwin-mu --workload --serial-log ...` boots fresh EFI state, runs `uname
   -a`, file write/read/remove/cleanup, and pipeline checks, and emits
   `MU_WORKLOAD_OK` only after every command returns status 0. Raw serial
   output is saved alongside the cleaned transcript.

3. **Transcript validation**

   `scripts/check-transcript.py` requires full `Darwin ... arm64` output for
   `uname -a`, no `Invalid argument`, real `[rc=0]` markers, clean file
   roundtrip markers, and the final `MU_WORKLOAD_OK` marker.

4. **Fresh boot benchmark**

   `scripts/benchmark-boots.py --runs 20 --image build/darwin-mu-vz.img
   --out release/0.1.0/evidence/benchmark.json` performs 20 independent
   fresh-state boots, verifies rc=0 and complete `uname -a` output on each, and
   writes raw per-run samples and summary statistics to `benchmark.json`.

5. **Plugin self-tests**

   - `darwin-mu-runtime selftest` exercises the plugin's serial guest engine.
   - `darwin-mu-runtime selftest-routes --root <bundle> --uuid <id>` exercises
     bootstrap/state/start/wait routes against a temporary
     `runtime-configuration.json` bundle and real guest `uname -a`; the gate
     saves this output to `evidence/plugin-routes-selftest.log`.
   - `swiftc -typecheck tests/plugin_client.swift` checks the XPC contract client
     source.

6. **Artifact receipt inputs**

   `shasum -a 256` records the built image, kernel, host harness and plugin
   hashes. `scripts/collect-host-metrics.py` records the idle RSS, root-tree
   counts and artifact sizes in `evidence/host-metrics.json`.
   `scripts/make-release-receipt.py` combines these with git state, benchmark
   samples and kernel build records into `release/0.1.0/receipt.json`.
   `source_commit` in the receipt is the repository HEAD immediately before
   receipt generation; the receipt commit and later documentation commits may
   follow on the branch, while the artifact hashes identify the tested binaries.

## End-to-end CLI gate (separate, opt-in)

```sh
python3 scripts/e2e-container-cli.py \
  --log release/0.1.0/evidence/container-cli-e2e.log
```

This stages isolated `com.apple.containex.*` copies of the installed 1.7.1
CLI/apiserver/core plugins plus the Darwin/µ runtime plugin, starts the trial
services, and runs real `container run --rm --network none --runtime
darwin-mu-runtime` commands. It asserts full Darwin `uname -a` output at rc=0,
stdout echo at rc=0, CLI exit-status propagation (`exit 7`), auto-removal,
trial-only cleanup, and that the installed `com.apple.container.apiserver` PID
is unchanged. It is kept separate from `verify-release.sh` because it requires
user launchd trial services and network access for image pulls on a fresh
trial root. Full details and trial boundaries are in
`docs/container-cli-e2e.md`.

## Kernel reproducibility

Two independent clean builds are recorded in `release/0.1.0/kernel-builds.json`
and `release/0.1.0/evidence/kernel-build-{1,2}.{out,log}`. Both use:

- pinned XNU base commit `0c7ff3823a5e7bc45a6a703fb9484691bfa7b1da` plus
  tracked `patches/vzgeneric-scaffold.patch`
- fixed `KERNEL_BUILD_DATE=2026-12-15 00:00:00 UTC`
- source prefix mapping for `__FILE__` paths
- `-Wl,-no_uuid` to prevent random `LC_UUID` bytes

Expected clean kernel SHA-256:
`807e1cd22ab7b6b205b16c3441683207d29a9c8fe9878b9407b912641a984be4`.

## Evidence map

| Artifact | Meaning |
|---|---|
| `evidence/tests.log` | unittest gate output |
| `evidence/workload.log` | cleaned guest workload transcript with real statuses |
| `evidence/serial-workload.log` | raw serial output for the workload boot |
| `evidence/transcript-check.log` | transcript validator result |
| `evidence/benchmark.json` | 20 raw fresh-boot samples and statistics |
| `evidence/benchmark.log` | per-run benchmark console output |
| `evidence/plugin-selftest.log` | runtime plugin serial self-test output |
| `evidence/plugin-routes-selftest.log` | runtime route-handler self-test output |
| `evidence/verify-release.log` | complete gate console transcript |
| `evidence/host-metrics.json` | idle RSS, root-tree counts and artifact sizes |
| `evidence/container-cli-e2e.log` | isolated stock CLI `container run` E2E transcript |
| `evidence/kernel-build-1/2.out` | clean kernel build summaries and hashes |
| `evidence/kernel-build-1/2.log` | full clean kernel build logs |
| `kernel-builds.json` | two-build reproducibility comparison |
| `receipt.json` | release receipt tied to the source commit and artifacts |

Historical probe numbers in `docs/vz-contract.md`, `docs/xnu-early.md` and
`docs/tmux-kqueue.md` come from local historical logs and are not part of the
current release evidence set; current 0.1.0 claims are backed by the evidence
map above.

## Expected release readings

On Honk (macOS 27.3 arm64, Apple Container 1.7.1), the 0.1.0 verification pass
observed:

- 11/11 tests passed
- `TRANSCRIPT_OK`
- `SERIAL_RAW_CHECK_OK`
- 20/20 boots passed with median ~2.33 s, p95 ~2.33 s
- plugin serial and route self-tests returned rc 0
- isolated stock CLI E2E: `/bin/uname -a` rc 0, `/bin/echo` rc 0, `/bin/sh -c 'exit 7'` rc 7, auto-removal and unchanged installed apiserver PID
- two clean kernel builds produced identical SHA-256 values

## Boundaries not covered by this gate

- Full `container run --runtime` against the installed singleton apiserver is
  verified through the isolated `com.apple.containex.*` trial namespace; do not
  stop or replace the installed service to test it in place. Trial DNS ports
  collide with the installed apiserver (nonfatal for the tested run path) and
  trial runs use `--network none`.
- `hdiutil`/`diskutil` HFS/FAT image metadata is not byte-identical across
  builds; the kernel build is deterministic.
- Direct foreground tmux on `/dev/console` is a known nonblocking defect; only
  the historical PTY-backed session evidence is claimed.
- Serial transport has a 180-character command envelope.
