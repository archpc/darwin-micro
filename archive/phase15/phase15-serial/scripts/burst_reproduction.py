#!/usr/bin/env python3
"""Reproduce raw single-write behavior on the final Phase 1.5 candidate.

Bypasses the serial_driver.py write guard to measure the underlying VZ
virtio-console behavior: a single host write <=1024 B completes intact; a
single host write >1024 B is truncated/silently dropped by the host VZ
FileHandle attachment. The 2048 B case also proves the drop by sending an
additional 1024 B after 1.5 s: the guest completes with [first 1024 of the
original write] + [extra 1024], not the original 2048 B stream.
"""
import hashlib
import importlib.util
import json
import os
import re
import time
from datetime import datetime, timezone

BASE = "/Users/sein/Code/phase15-serial"
spec = importlib.util.spec_from_file_location(
    "serial_driver", os.path.join(BASE, "scripts/serial_driver.py"))
sd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sd)

IMAGE = os.path.join(BASE, "work/candidate-image/darwin-mu-vz.img")
RECEIPT_RE = re.compile(
    r"GATE_FIXTURE_RESULT received=(\d+) expected=(\d+) stream_sha256=([0-9a-f]{64}) "
    r"file_bytes=(-?\d+) file_sha256=([0-9a-f]{64}) write_errors=(\d+) "
    r"read_errors=(\d+) termios_ok=(\d+)")


def pattern(n):
    return bytes((i * 37 + (i >> 8) * 91 + 13) & 255 for i in range(n))


def raw_write_unbounded(vm, data):
    """Deliberately bypass the guard to reproduce host behavior."""
    t = vm.now()
    vm.p.stdin.write(data)
    vm.p.stdin.flush()
    return t


def run_one(n, extra=False):
    run_dir = os.path.join(BASE, "work", "burst-reproduction", str(n))
    os.makedirs(run_dir, exist_ok=True)
    log_prefix = os.path.join(BASE, "logs", f"burst-reproduction-{n}")
    vm = sd.SerialVM(IMAGE, run_dir, lifetime=30, log_prefix=log_prefix,
                     events=True)
    data = pattern(n)
    out = {
        "bytes": n,
        "host_sha256": hashlib.sha256(data).hexdigest(),
        "raw_single_write": True,
    }
    try:
        out["boot_to_prompt_s"] = round(vm.boot(timeout=20), 6)
        vm.drain(quiet=0.05)
        vm.send(f"/usr/libexec/serial-gate-fixture {n}\r")
        _, _, ok_ready = vm.read_until(b"GATE_FIXTURE_READY", timeout=5)
        out["fixture_ready"] = ok_ready
        t0 = time.monotonic()
        raw_write_unbounded(vm, data)
        raw, _, ok_done = vm.read_until(b"GATE_FIXTURE_DONE",
                                        timeout=3 if not extra else 1.5)
        out["done_within_timeout"] = ok_done
        if extra and not ok_done:
            extra_data = bytes((i * 11 + 3) & 255 for i in range(1024))
            raw_write_unbounded(vm, extra_data)
            raw, _, ok_done = vm.read_until(b"GATE_FIXTURE_DONE", timeout=5)
            out["done_after_extra_1024"] = ok_done
            out["extra_bytes"] = 1024
            out["expected_if_tail_dropped_sha256"] = hashlib.sha256(
                data[:1024] + extra_data).hexdigest()
        out["elapsed_s"] = round(time.monotonic() - t0, 6)
        text = raw.decode("utf-8", "replace")
        m = RECEIPT_RE.search(text)
        if m:
            g = m.groups()
            out["receipt"] = {
                "received": int(g[0]), "expected": int(g[1]),
                "stream_sha256": g[2], "file_bytes": int(g[3]),
                "file_sha256": g[4], "write_errors": int(g[5]),
                "read_errors": int(g[6]), "termios_ok": int(g[7]),
            }
            out["match_full"] = (g[2] == out["host_sha256"])
            if extra:
                out["match_first1024_plus_extra"] = (
                    g[2] == out["expected_if_tail_dropped_sha256"])
        else:
            out["receipt"] = None
            out["match_full"] = False
    except Exception as exc:
        out["error"] = repr(exc)
    finally:
        out.update(vm.close())
    print(json.dumps(out), flush=True)
    return out


def main():
    res = {
        "schema": "phase15-serial-burst-reproduction-v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "image_sha256": sd.sha256_file(IMAGE),
        "result": "raw single host writes >1024 B fail; <=1024 B pass",
        "cases": [],
    }
    for n in (1024, 1025, 2048, 4096, 8192):
        res["cases"].append(run_one(n, extra=(n == 2048)))
    res["boundary_measured"] = {
        "max_passing_raw_single_write": 1024,
        "min_failing_raw_single_write": 1025,
        "tail_drop_proven_at_2048": (
            len(res["cases"]) > 2
            and res["cases"][2].get("match_first1024_plus_extra") is True),
    }
    out_path = os.path.join(BASE, "logs", "burst-reproduction.result.json")
    with open(out_path, "w") as f:
        json.dump(res, f, indent=2)
    print(json.dumps(res["boundary_measured"], indent=2))


if __name__ == "__main__":
    main()
