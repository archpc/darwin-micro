#!/usr/bin/env python3
"""Interactive PTY attach/detach on a derived test image (consolidated root tree
plus the prior /usr/libexec/tmux-pty-test helper). Not the canonical image."""
import importlib.util, json, os
W = "/Users/sein/Code/phase15-final-image"
IMAGE = W + "/artifacts/build-ptytest/esp.img"
spec = importlib.util.spec_from_file_location("serial_driver", os.path.join(W, "scripts/serial_driver.py"))
sd = importlib.util.module_from_spec(spec); spec.loader.exec_module(sd)
res = {"image": IMAGE, "image_sha256": sd.sha256_file(IMAGE), "tests": [], "checks": {},
       "note": "derived test image = final root tree + /usr/libexec/tmux-pty-test (sha256 aa01604b...)"}
os.makedirs(os.path.join(W, "work/boots-pty", "pty"), exist_ok=True)
vm = sd.SerialVM(IMAGE, os.path.join(W, "work/boots-pty", "pty"), lifetime=90,
                 log_prefix=os.path.join(W, "evidence/pty/pty"), events=True)
tests = [
    ("pty_helper", "/usr/libexec/tmux-pty-test", ["PTY_OK", "TPTY ok=1 status=0"]),
    ("session_persists_ls", "tmux ls </dev/null >/tmp/l0 2>&1; cat /tmp/l0", ["t:"]),
    ("capture_pane_after_detach", "tmux capture-pane -p -t t </dev/null >/tmp/c 2>&1; cat /tmp/c", ["PTY_OK"]),
    ("kill_server", "tmux kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", []),
    ("post_kill_ls", "tmux ls </dev/null >/tmp/e 2>&1; cat /tmp/e", ["no server running"]),
]
try:
    res["boot_to_prompt_s"] = vm.boot(20)
    res["boot_prompt_ok"] = True
    for name, cmd, expect in tests:
        rec = vm.run(cmd, 20)
        out = rec.get("out", "")
        ok = (rec["rc"] == 0) and not rec["timeout"] and all(e in out for e in expect)
        res["tests"].append({"name": name, "cmd": cmd, "rc": rec["rc"], "timeout": rec["timeout"],
                             "dur": rec["dur"], "out": out, "expect": expect, "pass": bool(ok)})
        res["checks"][name] = bool(ok)
        print(f"{name}: rc={rec['rc']} timeout={rec['timeout']} dur={rec['dur']} pass={ok}")
        if not ok: print("  out:", repr(out))
finally:
    res["vm_close"] = vm.close()
    res["image_unchanged"] = res["vm_close"].get("image_after_sha256") == res["image_sha256"]
res["all_pass"] = all(res["checks"].values()) and res["image_unchanged"]
with open(os.path.join(W, "evidence/pty/results.json"), "w") as f:
    json.dump(res, f, indent=2)
print("ALL_PASS" if res["all_pass"] else "FAIL")
