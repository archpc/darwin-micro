#!/usr/bin/env python3
"""Reproduce the baseline 16-descriptor host->guest RX boundary on the
canonical image (fresh disposable copies only)."""
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import time

BASE = "/Users/sein/Code/phase15-serial"
CANON_IMG = "/Users/sein/Code/darwin-micro/build/darwin-mu-vz.img"
CANON_VARS = "/Users/sein/Code/darwin-micro/host/vzprobe/vars.bin"
VZPROBE = "/Users/sein/Code/darwin-micro/host/vzprobe/vzprobe"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


spec = importlib.util.spec_from_file_location(
    "serial_vm", "/Users/sein/.hermes/cache/scratch/phase1/inv-serial/scripts/serial_vm.py")
svm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(svm)

run_dir = os.path.join(BASE, "work/baseline-boundary")
os.makedirs(run_dir, exist_ok=True)
img = os.path.join(run_dir, "disk.img")
vp = os.path.join(run_dir, "vars.bin")
shutil.copyfile(CANON_IMG, img)
shutil.copyfile(CANON_VARS, vp)
meta = {
    "image_src": CANON_IMG, "image_src_sha256": sha(CANON_IMG),
    "vars_src": CANON_VARS, "vars_src_sha256": sha(CANON_VARS),
    "image_before_sha256": sha(img), "vars_before_sha256": sha(vp),
    "vzprobe_sha256": sha(VZPROBE),
}
prefix = os.path.join(BASE, "logs/baseline-boundary")
vm = svm.SerialVM(img, vp, seconds=45, log_prefix=prefix, vzprobe=VZPROBE)
res = dict(meta)
try:
    boot_t = vm.boot_baseline(timeout=20)
    res["boot_to_prompt_s"] = round(boot_t, 6)
    vm.drain(quiet=0.05)
    res["writes"] = []
    # 20 single-char writes spaced far enough apart to drain the poll loop.
    for i, ch in enumerate("abcdefghijklmnopqrst"):
        t_send = vm.send(ch)
        data = vm.drain(quiet=0.06, timeout=0.2)
        res["writes"].append({
            "i": i + 1, "char": ch, "t_send": round(t_send, 6),
            "echoed": (ch.encode() in data), "received_hex": data.hex(),
        })
        time.sleep(0.03)
    res["accepted_writes"] = sum(1 for w in res["writes"] if w["echoed"])
    res["accepted_chars"] = "".join(w["char"] for w in res["writes"] if w["echoed"])
    vm.send("\r")
    time.sleep(0.3)
    vm.drain(quiet=0.05)
finally:
    vm.close()
res["image_after_sha256"] = sha(img)
res["vars_after_sha256"] = sha(vp)
res["image_unchanged"] = res["image_after_sha256"] == res["image_before_sha256"]
with open(os.path.join(BASE, "logs/baseline-boundary.result.json"), "w") as f:
    json.dump(res, f, indent=2)
print(json.dumps({k: res[k] for k in (
    "boot_to_prompt_s", "accepted_writes", "accepted_chars",
    "image_unchanged")}, indent=2))
print("echoed:", [w["char"] for w in res["writes"] if w["echoed"]])
print("dropped:", [w["char"] for w in res["writes"] if not w["echoed"]])
