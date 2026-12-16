#!/usr/bin/env python3
"""Final-image shell/utility/terminfo checks on a disposable copy with fresh vars."""
import importlib.util, json, os
W = "/Users/sein/Code/phase15-final-image"
IMAGE = "/Users/sein/Code/darwin-micro/build/darwin-mu-vz.img"
spec = importlib.util.spec_from_file_location("serial_driver", os.path.join(W, "scripts/serial_driver.py"))
sd = importlib.util.module_from_spec(spec); spec.loader.exec_module(sd)
res = {"image": IMAGE, "image_sha256": sd.sha256_file(IMAGE), "tests": [], "checks": {}}
os.makedirs(os.path.join(W, "work/boots-shell", "shell"), exist_ok=True)
vm = sd.SerialVM(IMAGE, os.path.join(W, "work/boots-shell", "shell"), lifetime=90,
                 log_prefix=os.path.join(W, "evidence/shell/shell"), events=True)
tests = [
    ("prompt_echo", "echo SHELL_PROMPT_OK", ["SHELL_PROMPT_OK"]),
    ("stdin_is_tty", "[ -t 0 ] && [ -t 1 ] && echo IS_TTY", ["IS_TTY"]),
    ("tmp_modes", "ls -ld /tmp /var/tmp", ["drwxrwxrwt"]),
    ("terminfo_entries", "ls /usr/share/terminfo/74/tmux-256color /usr/share/terminfo/73/screen /usr/share/terminfo/73/screen-256color", ["tmux-256color", "screen-256color"]),
    ("terminfo_cellar_link", "ls -ld /opt/homebrew/Cellar/ncurses/6.6/share/terminfo", ["terminfo"]),
    ("sha256sum", "echo -n abc | sha256sum", ["ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"]),
    ("base64", "echo -n abc | base64", ["YWJj"]),
    ("cksum", "echo -n abc | cksum", ["1219131554"]),
    ("od", "printf 'abc\\n' | od -An -tx1", ["61  62  63"]),
    ("cmp", "printf 'abc\\n' > /tmp/a; printf 'abc\\n' > /tmp/b; cmp /tmp/a /tmp/b && echo SAME", ["SAME"]),
    ("zsh", "zsh -c 'echo ZSH_OK; echo $((3*7))'", ["ZSH_OK", "21"]),
    ("job_control", "sleep 1 & wait; echo WAIT_OK", ["WAIT_OK"]),
    ("final_tools_present", "ls /usr/libexec/d9 /usr/libexec/serial-gate-fixture /usr/libexec/d9-guest-workflow.sh", ["d9", "serial-gate-fixture", "d9-guest-workflow.sh"]),
]
try:
    res["boot_to_prompt_s"] = vm.boot(20)
    res["boot_prompt_ok"] = True
    for name, cmd, expect in tests:
        rec = vm.run(cmd, 12)
        out = rec.get("out", "")
        ok = rec["rc"] == 0 and not rec["timeout"] and all(e in out for e in expect)
        res["tests"].append({"name": name, "cmd": cmd, "rc": rec["rc"], "timeout": rec["timeout"],
                             "dur": rec["dur"], "out": out, "expect": expect, "pass": bool(ok)})
        res["checks"][name] = bool(ok)
        print(f"{name}: rc={rec['rc']} timeout={rec['timeout']} pass={ok}")
        if not ok: print("  out:", repr(out[-300:]))
finally:
    res["vm_close"] = vm.close()
    res["image_unchanged"] = res["vm_close"].get("image_after_sha256") == res["image_sha256"]
res["all_pass"] = all(res["checks"].values()) and res["image_unchanged"]
with open(os.path.join(W, "evidence/shell/results.json"), "w") as f:
    json.dump(res, f, indent=2)
print("ALL_PASS" if res["all_pass"] else "FAIL")
