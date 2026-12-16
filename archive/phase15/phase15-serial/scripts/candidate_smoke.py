#!/usr/bin/env python3
"""Candidate image quick smoke: fixture 256-byte digest and baseline probes."""
import hashlib
import json
import os
import sys
import time
import importlib.util

BASE = "/Users/sein/Code/phase15-serial"
spec = importlib.util.spec_from_file_location(
    "serial_driver", os.path.join(BASE, "scripts/serial_driver.py"))
sd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sd)

IMAGE = os.path.join(BASE, "work/candidate-image/darwin-mu-vz.img")
run_dir = os.path.join(BASE, "work/candidate-smoke")
os.makedirs(run_dir, exist_ok=True)
res = {"image_src": IMAGE, "image_sha256": sd.sha256_file(IMAGE),
       "vars_src_sha256": sd.sha256_file(sd.VARS_SRC)}
vm = sd.SerialVM(IMAGE, run_dir, lifetime=120,
                 log_prefix=os.path.join(BASE, "logs/candidate-smoke"), events=True)
try:
    res["boot_to_prompt_s"] = round(vm.boot(timeout=20), 6)
    vm.drain(quiet=0.05)
    # 256-byte deterministic fixture smoke
    vm.send("/usr/libexec/serial-gate-fixture 256\r")
    data, t, ok = vm.read_until(b"GATE_FIXTURE_READY", timeout=5)
    res["fixture_ready"] = ok
    pattern = bytes((i * 37 + (i >> 8) * 91 + 13) & 255 for i in range(256))
    t_send = vm.send(pattern)
    data, t, ok = vm.read_until(b"GATE_FIXTURE_DONE", timeout=10)
    res["fixture_done"] = ok
    # Consume any trailing newline up to shell prompt.
    _, t_prompt, prompt_ok = vm.read_until(sd.DEFAULT_PROMPT, timeout=5)
    res["prompt_returned_after_fixture"] = prompt_ok
    text = data.decode("utf-8", "replace")
    res["fixture_receipt_raw"] = text
    import re
    m = re.search(r"GATE_FIXTURE_RESULT received=(\d+) expected=(\d+) stream_sha256=([0-9a-f]{64}) file_bytes=(-?\d+) file_sha256=([0-9a-f]{64}) write_errors=(\d+) read_errors=(\d+) termios_ok=(\d+)", text)
    expected_sha = hashlib.sha256(pattern).hexdigest()
    if m:
        got = m.groups()
        res["fixture"] = {
            "received": int(got[0]), "expected": int(got[1]),
            "stream_sha256": got[2], "file_bytes": int(got[3]),
            "file_sha256": got[4], "write_errors": int(got[5]),
            "read_errors": int(got[6]), "termios_ok": int(got[7]),
            "host_expected_sha256": expected_sha,
            "stream_match": got[2] == expected_sha,
            "file_match": got[4] == expected_sha,
        }
    else:
        res["fixture"] = {"error": "no receipt match"}
    vm.drain(quiet=0.05)

    probes = [
        ("console_probe", "/usr/libexec/console-probe"),
        ("console_signal_mask", "/usr/libexec/console-probe --signal-mask"),
        ("pty_probe", "/usr/libexec/pty-probe"),
        ("socket_probe", "/usr/libexec/socket-probe"),
        ("rights_probe", "/usr/libexec/rights-probe"),
        ("ipc_probe", "/usr/libexec/ipc-probe"),
        ("kevent_probe", "/usr/libexec/kevent-probe"),
        ("select_probe", "/usr/libexec/select-probe"),
        ("uio_probe", "/usr/libexec/uio-probe"),
    ]
    res["probes"] = []
    for tag, cmd in probes:
        r = vm.run(cmd, timeout=20)
        r["tag"] = tag
        res["probes"].append(r)
    r = vm.run("uname -a", timeout=10)
    r["tag"] = "uname"
    res["probes"].append(r)
finally:
    res.update(vm.close())
with open(os.path.join(BASE, "logs/candidate-smoke.result.json"), "w") as f:
    json.dump(res, f, indent=2)
print(json.dumps({k: res[k] for k in (
    "boot_to_prompt_s", "fixture_ready", "fixture_done",
    "prompt_returned_after_fixture", "fixture", "image_after_sha256",
    "vars_after_sha256")}, indent=2))
for r in res["probes"]:
    print(f"--- {r['tag']} rc={r['rc']} timeout={r['timeout']} dur={r['dur']:.3f}")
    print(r["out"].strip()[-1500:])
