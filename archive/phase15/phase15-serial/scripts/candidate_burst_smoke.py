#!/usr/bin/env python3
"""Quick candidate burst smoke: 300-byte (>256 FIFO) and 4096-byte (>4 KiB)
single host writes through the raw gate fixture."""
import hashlib
import importlib.util
import json
import os
import re

BASE = "/Users/sein/Code/phase15-serial"
spec = importlib.util.spec_from_file_location("serial_driver", os.path.join(BASE, "scripts/serial_driver.py"))
sd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sd)

IMAGE = os.path.join(BASE, "work/candidate-image/darwin-mu-vz.img")
run_dir = os.path.join(BASE, "work/candidate-burst-smoke")
os.makedirs(run_dir, exist_ok=True)
res = {"image_sha256": sd.sha256_file(IMAGE), "tests": []}
vm = sd.SerialVM(IMAGE, run_dir, lifetime=90,
                 log_prefix=os.path.join(BASE, "logs/candidate-burst-smoke"), events=True)
try:
    res["boot_to_prompt_s"] = round(vm.boot(timeout=20), 6)
    vm.drain(quiet=0.05)
    for n in (300, 4096):
        pattern = bytes((i * 37 + (i >> 8) * 91 + 13) & 255 for i in range(n))
        exp = hashlib.sha256(pattern).hexdigest()
        if n > sd.MAX_HOST_WRITE_BYTES:
            test = {"bytes": n, "host_sha256": exp, "guard_reject": True}
            try:
                vm.send(pattern)
                test["rejected"] = False
                test["match"] = False
            except sd.HostWriteTooLarge as exc:
                test["rejected"] = True
                test["exception"] = type(exc).__name__
                test["message"] = str(exc)
                test["match"] = True
            res["tests"].append(test)
            continue
        vm.send(f"/usr/libexec/serial-gate-fixture {n}\r")
        _, _, ok_ready = vm.read_until(b"GATE_FIXTURE_READY", timeout=5)
        t_send = vm.send(pattern)
        data, t_done, ok_done = vm.read_until(b"GATE_FIXTURE_DONE", timeout=15)
        _, _, ok_prompt = vm.read_until(sd.DEFAULT_PROMPT, timeout=5)
        text = data.decode("utf-8", "replace")
        m = re.search(r"GATE_FIXTURE_RESULT received=(\d+) expected=(\d+) stream_sha256=([0-9a-f]{64}) file_bytes=(-?\d+) file_sha256=([0-9a-f]{64}) write_errors=(\d+) read_errors=(\d+) termios_ok=(\d+)", text)
        test = {"bytes": n, "ready": ok_ready, "done": ok_done, "prompt": ok_prompt,
                "host_sha256": exp, "receipt": text.strip()}
        if m:
            g = m.groups()
            test.update({"received": int(g[0]), "expected": int(g[1]),
                         "stream_sha256": g[2], "file_bytes": int(g[3]),
                         "file_sha256": g[4], "write_errors": int(g[5]),
                         "read_errors": int(g[6]), "termios_ok": int(g[7]),
                         "match": g[2] == exp and g[4] == exp})
        else:
            test["match"] = False
        res["tests"].append(test)
        r = vm.run("echo POST_BURST_ALIVE", timeout=10)
        res.setdefault("post_tests", []).append(
            {"after_bytes": n, "rc": r["rc"], "pass": "POST_BURST_ALIVE" in r["out"]})
finally:
    res.update(vm.close())
with open(os.path.join(BASE, "logs/candidate-burst-smoke.result.json"), "w") as f:
    json.dump(res, f, indent=2)
print(json.dumps(res, indent=2))
