#!/usr/bin/env python3
"""Run the isolated end-to-end Apple Container CLI test against Darwin/mu.

This stages trial copies of the installed 1.7.1 binaries with the
com.apple.containex.* service namespace (see prepare-trial-container.py), starts
the trial apiserver, and drives real `container run` commands through the
Darwin/mu `darwin-mu-runtime` XPC plugin. The installed com.apple.container.*
runtime and app root are never stopped or modified.
"""
import argparse
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime, timezone

RELEASE = pathlib.Path(__file__).resolve().parent.parent
PREPARE = RELEASE / "scripts/prepare-trial-container.py"
DEFAULT_ROOT = pathlib.Path.home() / ".hermes/cache/scratch/darwin-mu-e2e"
DEFAULT_LOG = RELEASE / "release/0.1.0/evidence/container-cli-e2e.log"


class Runner:
    def __init__(self, log_path):
        self.log_path = pathlib.Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.fh = self.log_path.open("w", encoding="utf-8")

    def emit(self, text=""):
        print(text, flush=True)
        self.fh.write(text + "\n")
        self.fh.flush()

    def run(self, cmd, timeout=60, expect=0):
        self.emit("$ " + shlex.join([str(c) for c in cmd]))
        result = subprocess.run([str(c) for c in cmd], text=True,
                                capture_output=True, timeout=timeout)
        if result.stdout:
            self.emit(result.stdout.rstrip("\n"))
        if result.stderr:
            self.emit(result.stderr.rstrip("\n"))
        self.emit(f"[rc={result.returncode}]")
        if expect is not None and result.returncode != expect:
            raise AssertionError(f"command failed: expected {expect}, got {result.returncode}")
        return result

    def close(self):
        self.fh.close()


def installed_apiserver_pid():
    out = subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/com.apple.container.apiserver"],
                         text=True, capture_output=True).stdout
    m = re.search(r"^\s*pid = (\d+)", out, re.M)
    if not m:
        raise AssertionError("installed com.apple.container.apiserver is not running")
    return int(m.group(1))


def trial_labels():
    out = subprocess.run(["launchctl", "list"], text=True, capture_output=True, check=True).stdout
    labels = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[2].startswith("com.apple.containex."):
            labels.append(parts[2])
    return labels


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(DEFAULT_ROOT))
    ap.add_argument("--log", default=str(DEFAULT_LOG))
    args = ap.parse_args()
    trial = pathlib.Path(args.root)
    cli = trial / "bin/container"
    runner = Runner(args.log)
    before_pid = installed_apiserver_pid()
    runner.emit(f"trial_container_cli_e2e start={datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}")
    runner.emit(f"installed_apiserver_pid_before={before_pid}")
    ok = False
    try:
        runner.run([sys.executable, PREPARE, trial], timeout=90)
        runner.run([cli, "system", "start", "--app-root", trial / "app",
                    "--install-root", trial, "--disable-kernel-install",
                    "--timeout", "15"], timeout=45)
        status = runner.run([cli, "system", "status"], timeout=15)
        assert "status              running" in status.stdout, status.stdout
        assert str(trial / "app") in status.stdout, status.stdout

        uname = runner.run(
            [cli, "run", "--rm", "--network", "none", "--runtime", "darwin-mu-runtime",
             "--entrypoint", "/bin/uname", "alpine:3.22", "-a"],
            timeout=120, expect=0)
        assert "Darwin localhost 27.3.0" in uname.stdout, uname.stdout
        assert "xnu-12377.101.15-25-gfe7b2b36b" in uname.stdout, uname.stdout
        assert "arm64" in uname.stdout, uname.stdout
        assert "-dirty" not in uname.stdout, uname.stdout
        assert "Invalid argument" not in uname.stdout, uname.stdout

        echo = runner.run(
            [cli, "run", "--rm", "--network", "none", "--runtime", "darwin-mu-runtime",
             "--entrypoint", "/bin/echo", "alpine:3.22", "container-cli-ok"],
            timeout=60, expect=0)
        assert "container-cli-ok" in echo.stdout, echo.stdout

        exit7 = runner.run(
            [cli, "run", "--rm", "--network", "none", "--runtime", "darwin-mu-runtime",
             "--entrypoint", "/bin/sh", "alpine:3.22", "-c", "exit 7"],
            timeout=60, expect=7)

        # Verify auto-remove completed and no trial container remains.
        for _ in range(20):
            listing = runner.run([cli, "list"], timeout=10)
            body = [line for line in listing.stdout.splitlines() if line.strip()]
            if len(body) <= 1:
                break
            time.sleep(0.25)
        else:
            raise AssertionError("trial container was not auto-removed")

        runner.run([cli, "system", "stop", "--prefix", "com.apple.containex."], timeout=30)
        leftovers = trial_labels()
        if leftovers:
            raise AssertionError(f"trial labels still loaded: {leftovers}")
        after_pid = installed_apiserver_pid()
        runner.emit(f"installed_apiserver_pid_after={after_pid}")
        assert after_pid == before_pid, "installed apiserver PID changed"
        runner.emit("CONTAINER_CLI_E2E_OK")
        ok = True
    finally:
        # Clean up only trial-namespaced labels if an error left them behind.
        for label in trial_labels():
            subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}/{label}"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        runner.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
