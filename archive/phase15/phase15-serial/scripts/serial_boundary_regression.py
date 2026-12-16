#!/usr/bin/env python3
"""Bounded serial single-write contract regression for the Phase 1.5 candidate.

Verified contract (macOS 27.3 VZ virtio-console, polled XNU driver):
- A single host write up to 1024 bytes is delivered intact.
- A single host write >1024 bytes is truncated/dropped by the host VZ
  FileHandle attachment before it reaches the guest; larger transfers must be
  split into <=1024-byte chunks separated by >=50 ms.
This script boots a fresh disposable copy of the candidate image and checks:
1. Guard rejects over-limit single writes before touching the VM.
2. Single writes at 256, 300 and 1024 bytes pass with exact SHA-256 receipts.
3. Split writes covering 2048, 4096 and 8192 bytes (and alternate chunk
   sizes 256/300) pass with exact SHA-256 receipts.
4. The shell remains healthy and the source image is unchanged.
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


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def pattern(n):
    return bytes((i * 37 + (i >> 8) * 91 + 13) & 255 for i in range(n))


def run_fixture_case(vm, name, size, send_kwargs=None):
    """Run one fixture receipt test. Returns a result dict."""
    send_kwargs = send_kwargs or {}
    data = pattern(size)
    expected_sha = hashlib.sha256(data).hexdigest()
    res = {
        "name": name,
        "kind": "fixture_receipt",
        "bytes": size,
        "send_kwargs": send_kwargs,
        "host_sha256": expected_sha,
    }
    t0 = time.monotonic()
    try:
        vm.send(f"/usr/libexec/serial-gate-fixture {size}\r")
        _, _, ok_ready = vm.read_until(b"GATE_FIXTURE_READY", timeout=5)
        res["fixture_ready"] = ok_ready
        if not ok_ready:
            raise RuntimeError("fixture READY not seen")
        t_send = time.monotonic()
        vm.send(data, **send_kwargs)
        raw, t_done, ok_done = vm.read_until(b"GATE_FIXTURE_DONE", timeout=10)
        res["send_to_done_s"] = round(time.monotonic() - t_send, 6)
        res["fixture_done"] = ok_done
        text = raw.decode("utf-8", "replace")
        m = RECEIPT_RE.search(text)
        if not m:
            res["receipt"] = None
            res["match"] = False
            res["error"] = "no receipt in output"
        else:
            g = m.groups()
            res["receipt"] = {
                "received": int(g[0]), "expected": int(g[1]),
                "stream_sha256": g[2], "file_bytes": int(g[3]),
                "file_sha256": g[4], "write_errors": int(g[5]),
                "read_errors": int(g[6]), "termios_ok": int(g[7]),
            }
            res["match"] = (
                ok_done
                and int(g[0]) == size and int(g[1]) == size
                and int(g[3]) == size
                and g[2] == expected_sha and g[4] == expected_sha
                and int(g[5]) == 0 and int(g[6]) == 0 and int(g[7]) == 1)
        _, _, ok_prompt = vm.read_until(sd.DEFAULT_PROMPT, timeout=5)
        res["prompt_returned"] = ok_prompt
        res["pass"] = bool(res.get("match") and ok_prompt)
    except Exception as exc:
        res["error"] = repr(exc)
        res["pass"] = False
    res["elapsed_s"] = round(time.monotonic() - t0, 6)
    return res


def run_reject_case(vm, name, size):
    """A >1024 B single write must raise before any bytes hit the VM."""
    data = b"R" * size
    res = {"name": name, "kind": "guard_reject", "bytes": size}
    try:
        vm.send(data)
        res["rejected"] = False
        res["error"] = "send did not raise"
    except sd.HostWriteTooLarge as exc:
        res["rejected"] = True
        res["exception"] = type(exc).__name__
        res["message"] = str(exc)
    except Exception as exc:
        res["rejected"] = False
        res["error"] = repr(exc)
    res["pass"] = bool(res.get("rejected"))
    return res


def main():
    run_dir = os.path.join(BASE, "work", "boundary-regression")
    os.makedirs(run_dir, exist_ok=True)
    log_prefix = os.path.join(BASE, "logs", "boundary-regression")
    image_before = sd.sha256_file(IMAGE)
    res = {
        "schema": "phase15-serial-boundary-regression-v1",
        "generated_utc": utc_now(),
        "status": "running",
        "image_src": IMAGE,
        "image_before_sha256": image_before,
        "contract": {
            "max_single_host_write_bytes": sd.MAX_HOST_WRITE_BYTES,
            "min_chunk_delay_s": sd.MIN_CHUNK_DELAY_S,
            "single_write_limit_cause": (
                "host VZ FileHandle serial attachment drops bytes beyond 1024 B "
                "in one write; guest RX descriptor/FIFO size changes did not move "
                "the cliff"),
        },
        "tests": [],
    }
    vm = sd.SerialVM(IMAGE, run_dir, lifetime=180, log_prefix=log_prefix,
                     events=True)
    try:
        res["boot_to_prompt_s"] = round(vm.boot(timeout=20), 6)
        vm.drain(quiet=0.05)

        # Guard validation (no bytes are written, so no fixture is running).
        for bad_delay in (0.0, 0.01):
            trial = {"name": f"guard_reject_delay_{bad_delay}", "kind": "guard_param"}
            try:
                vm.send(b"x" * 1025, chunked=True, chunk_delay=bad_delay)
                trial["pass"] = False
                trial["error"] = "short chunk delay was accepted"
            except ValueError as exc:
                trial["pass"] = True
                trial["exception"] = type(exc).__name__
                trial["message"] = str(exc)
            res["tests"].append(trial)
        trial = {"name": "guard_reject_chunk_size_1025", "kind": "guard_param"}
        try:
            vm.send(b"x" * 512, chunked=True, chunk_size=1025)
            trial["pass"] = False
            trial["error"] = "oversize chunk_size was accepted"
        except ValueError as exc:
            trial["pass"] = True
            trial["exception"] = type(exc).__name__
            trial["message"] = str(exc)
        res["tests"].append(trial)

        # Over-limit single writes are rejected cleanly at the controller.
        for n in (1025, 2048, 4096, 8192):
            res["tests"].append(run_reject_case(vm, f"single_reject_{n}", n))

        # Prompt still works after rejected writes.
        alive = vm.run("echo REJECTION_ALIVE")
        res["post_rejection_shell"] = {
            "rc": alive["rc"],
            "pass": alive["rc"] == 0 and "REJECTION_ALIVE" in alive["out"],
        }

        # Single writes at/under the proven boundary.
        for n in (256, 300, 1024, 1024):
            name = f"single_{n}" if not any(
                t["name"].startswith(f"single_{n}") for t in res["tests"]
            ) else f"single_{n}_repeat"
            res["tests"].append(run_fixture_case(vm, name, n))

        # Split writes covering sizes above the single-write limit.
        res["tests"].append(run_fixture_case(
            vm, "split_2048_2x1024", 2048, {"chunked": True}))
        res["tests"].append(run_fixture_case(
            vm, "split_4096_4x1024", 4096, {"chunked": True}))
        res["tests"].append(run_fixture_case(
            vm, "split_8192_8x1024", 8192, {"chunked": True}))
        res["tests"].append(run_fixture_case(
            vm, "split_4096_16x256", 4096,
            {"chunked": True, "chunk_size": 256}))
        res["tests"].append(run_fixture_case(
            vm, "split_8192_chunk300", 8192,
            {"chunked": True, "chunk_size": 300}))

        alive2 = vm.run("echo POST_REGRESSION_OK")
        res["post_test_shell"] = {
            "rc": alive2["rc"],
            "pass": alive2["rc"] == 0 and "POST_REGRESSION_OK" in alive2["out"],
        }
    except Exception as exc:
        res["error"] = repr(exc)
    finally:
        res.update(vm.close())
    res["image_after_sha256"] = res.get("image_after_sha256")
    res["image_unchanged"] = res.get("image_after_sha256") == image_before
    checks = {
        "boot_prompt": "boot_to_prompt_s" in res,
        "all_tests_pass": all(t.get("pass") for t in res["tests"]) and bool(res["tests"]),
        "post_rejection_shell": res.get("post_rejection_shell", {}).get("pass", False),
        "post_test_shell": res.get("post_test_shell", {}).get("pass", False),
        "image_unchanged": res.get("image_unchanged", False),
    }
    res["checks"] = checks
    res["status"] = "pass" if all(checks.values()) else "fail"
    res["failures"] = [k for k, v in checks.items() if not v]
    out_path = os.path.join(BASE, "logs", "boundary-regression.result.json")
    with open(out_path, "w") as f:
        json.dump(res, f, indent=2)
    print(json.dumps({k: res[k] for k in (
        "status", "checks", "failures", "image_before_sha256",
        "image_after_sha256", "boot_to_prompt_s")}, indent=2))
    for t in res["tests"]:
        print(f"{t['name']}: pass={t.get('pass')} "
              f"{t.get('receipt', '') if t.get('kind') == 'fixture_receipt' else t.get('exception', t.get('error', ''))}")
    raise SystemExit(0 if res["status"] == "pass" else 1)


if __name__ == "__main__":
    main()
