#!/usr/bin/env python3
"""Generate release/0.1.0/receipt.json from tracked evidence and git state."""
import hashlib
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REL = ROOT / "release/0.1.0"
EV = REL / "evidence"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def main():
    head = git("rev-parse", "HEAD")
    benchmark = json.loads((EV / "benchmark.json").read_text())
    kernel = ROOT / "build/kernel.development.vzgeneric"
    image = ROOT / "build/darwin-mu-vz.img"
    patch = ROOT / "patches/vzgeneric-scaffold.patch"
    receipt = {
        "release": "0.1.0",
        "source_commit": head,
        "source_commit_note": "Repository HEAD immediately before receipt generation; the receipt commit and later documentation commits may follow on the branch.",
        "branch": git("branch", "--show-current"),
        "host": {
            "uname": "Darwin Honk 27.3.0 arm64 (macOS 27.3, build 26C62)",
            "container": "1.7.1",
        },
        "xnu": {
            "base_commit": "0c7ff3823a5e7bc45a6a703fb9484691bfa7b1da",
            "applied_commit": "fe7b2b36b8e01a8e17efb7bcdde305e45053cfdf",
            "patch": "patches/vzgeneric-scaffold.patch",
            "patch_sha256": sha256(patch),
            "kernel_sha256": sha256(kernel),
            "kernel_bytes": kernel.stat().st_size,
            "clean_builds": json.loads((REL / "kernel-builds.json").read_text()).get("clean_builds", [])
            if (REL / "kernel-builds.json").exists() else [],
        },
        "artifacts": {
            "image": {
                "path": "build/darwin-mu-vz.img",
                "sha256": sha256(image),
                "bytes": image.stat().st_size,
            },
            "host_harness": {
                "path": "host/vzprobe/vzprobe",
                "sha256": sha256(ROOT / "host/vzprobe/vzprobe"),
            },
            "runtime_plugin": {
                "path": "experiments/apple-container-runtime/darwin-mu-runtime/bin/darwin-mu-runtime",
                "sha256": sha256(ROOT / "experiments/apple-container-runtime/darwin-mu-runtime/bin/darwin-mu-runtime"),
            },
        },
        "verification": {
            "tests": "release/0.1.0/evidence/tests.log",
            "workload": "release/0.1.0/evidence/workload.log",
            "raw_serial": "release/0.1.0/evidence/serial-workload.log",
            "transcript_check": "release/0.1.0/evidence/transcript-check.log",
            "benchmark": "release/0.1.0/evidence/benchmark.json",
            "plugin_selftest": "release/0.1.0/evidence/plugin-selftest.log",
            "plugin_routes_selftest": "release/0.1.0/evidence/plugin-routes-selftest.log",
            "cli_e2e_log": "release/0.1.0/evidence/container-cli-e2e.log",
            "cli_e2e_script": "scripts/e2e-container-cli.py",
            "host_metrics": "release/0.1.0/evidence/host-metrics.json",
            "gate_log": "release/0.1.0/evidence/verify-release.log",
            "verification_script": "scripts/verify-release.sh",
        },
        "benchmark": benchmark,
        "app_container": {
            "plugin": "experiments/apple-container-runtime/darwin-mu-runtime",
            "transport": "serial console",
            "routes_with_handlers": [
                "createEndpoint", "bootstrap", "state", "statistics", "stop",
                "shutdown", "createProcess", "start", "wait", "kill", "resize",
                "clean",
            ],
            "partial_or_stub_routes": {
                "statistics": "minimal stub; numProcesses fixed at 1",
                "resize": "accepted no-op",
                "clean": "accepted no-op",
                "kill": "non-init records local exit 137 without guest signal; init stops VM",
            },
            "explicit_unsupported_routes": ["dial", "copyIn", "copyOut", "snapshotDisk"],
            "installed_runtime_modified": False,
            "cli_e2e": {
                "status": "passed",
                "log": "release/0.1.0/evidence/container-cli-e2e.log",
                "method": "isolated com.apple.containex.* trial namespace with patched service-prefix copies",
                "verified": [
                    "container run /bin/uname -a rc=0 with full Darwin arm64 output",
                    "container run /bin/echo rc=0 with container-cli-ok",
                    "container run /bin/sh -c 'exit 7' returns CLI exit 7",
                    "auto-remove cleanup and unchanged installed apiserver PID",
                ],
            },
            "launchd_e2e": "verified via isolated trial namespace; installed com.apple.container runtime untouched",
        },
        "known_limitations": [
            "Serial transport command envelope is 180 characters.",
            "HFS/FAT image builds are functionally reproducible but not byte-identical due host hdiutil/diskutil timestamps and IDs.",
            "Direct foreground tmux on /dev/console remains a known nonblocking defect.",
            "Installed Apple Container runtime untouched; CLI E2E verified in an isolated com.apple.containex trial namespace; stock singleton coexistence still blocked by launchd names and fixed DNS ports; trial uses --network none.",
            "Runtime plugin resize/clean are no-ops, statistics is a minimal stub, and non-init kill records local exit 137 without a guest signal.",
            "Host mounts and guest networking are not implemented; only dial/copyIn/copyOut/snapshotDisk return explicit unsupported errors.",
        ],
    }
    out = REL / "receipt.json"
    out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(out)
    print("source_commit", head)


if __name__ == "__main__":
    sys.exit(main())
