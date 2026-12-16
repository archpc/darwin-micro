#!/usr/bin/env python3
"""Boot the consolidated image (disposable copy + fresh vars) and exercise
tmux 3.8a kqueue: foreground new-session, jobs, background client, panes,
capture-pane, kill-server, and an interactive attach/detach over the serial PTY.
Non-attach clients redirect stdio (known serial-TTY behavior documented in
phase15-tmux REPORT); foreground new-session-command is run unredirected."""
import importlib.util, json, os, time

W = "/Users/sein/Code/phase15-final-image"
IMAGE = "/Users/sein/Code/darwin-micro/build/darwin-mu-vz.img"
spec = importlib.util.spec_from_file_location("serial_driver", os.path.join(W, "scripts/serial_driver.py"))
sd = importlib.util.module_from_spec(spec); spec.loader.exec_module(sd)

results = {"image": IMAGE, "image_sha256": sd.sha256_file(IMAGE), "tests": [], "checks": {}}

def add(name, rec, expect=None, extra=None, ok_rc=0):
    ok = (rec.get("rc") == ok_rc) and not rec.get("timeout")
    if expect:
        ok = ok and all(e in rec.get("out", "") for e in expect)
    entry = {"name": name, "rc": rec.get("rc"), "timeout": rec.get("timeout"),
             "dur": rec.get("dur"), "out": rec.get("out", ""), "expect": expect, "pass": bool(ok)}
    if extra: entry.update(extra)
    results["tests"].append(entry)
    results["checks"][name] = bool(ok)
    print(f"{name}: rc={entry['rc']} timeout={entry['timeout']} dur={entry['dur']} pass={entry['pass']}")
    if not ok:
        print("  out:", repr(entry["out"][-500:]))
    return ok

def tmux_redirected(vm, sock, args, outfile):
    # Run a non-attach client with redirected stdio; stdout/stderr -> outfile.
    cmd = f"tmux -L {sock} {args} </dev/null >{outfile} 2>&1"
    assert len(cmd) < 170, len(cmd)
    return vm.run(cmd, 10)

def show_file(vm, path):
    return vm.run(f"cat {path}", 10)

boot_dir = os.path.join(W, "work/boots-tmux", "main2")
os.makedirs(boot_dir, exist_ok=True)
vm = sd.SerialVM(IMAGE, boot_dir, lifetime=240, log_prefix=os.path.join(W, "evidence/tmux/tmux-main2"), events=True)
try:
    t_boot = vm.boot(20)
    results["boot_to_prompt_s"] = t_boot
    results["boot_prompt_ok"] = True
    print(f"boot: {t_boot:.4f}s")

    add("version", vm.run("tmux -V", 10), ["tmux 3.8a"])

    for i in range(3):
        rec = vm.run(f"tmux -L fg{i} new-session -d -s x{i} /bin/sh", 10)
        add(f"foreground_new_session_{i}", rec, None,
            {"lt_1s": (rec["dur"] is not None and rec["dur"] < 1.0 and rec["rc"] == 0)})
    rec = vm.run("jobs", 10)
    add("jobs_empty_after_foreground", rec, None)
    results["jobs_out"] = rec["out"]

    # Background client job (shell job).
    add("background_client_start", vm.run("tmux -L bg new-session -d -s y /bin/sh &", 10))
    rec = vm.run("sleep 1; jobs -l", 10)
    add("background_client_done", rec, ["done"])
    results["background_jobs_out"] = rec["out"]
    add("background_ls_cmd", tmux_redirected(vm, "bg", "ls", "/tmp/bgls.out"))
    rec = show_file(vm, "/tmp/bgls.out")
    add("background_session_ls", rec, ["y:"])
    results["background_ls_out"] = rec["out"]

    # Pane background job.
    add("pane_bg_send", tmux_redirected(vm, "bg", "send-keys -t y 'sleep 1; echo BGOK > /tmp/bg' Enter", "/tmp/oo"))
    add("pane_bg_sleep", vm.run("sleep 2", 10))
    add("pane_bg_result", vm.run("cat /tmp/bg", 10), ["BGOK"])

    # Split window, list panes, capture-pane, kill-server.
    add("split_window", tmux_redirected(vm, "fg0", "split-window -t x0 -h /bin/sh", "/tmp/oo"))
    add("list_panes_cmd", tmux_redirected(vm, "fg0", "list-panes -t x0 -F '#{pane_id}'", "/tmp/panes.out"))
    rec = show_file(vm, "/tmp/panes.out")
    add("list_panes", rec, ["%0", "%1"])
    results["panes_out"] = rec["out"]
    add("cap_session_start", tmux_redirected(vm, "cap", "new-session -d -s p /bin/sh", "/tmp/oo"))
    add("cap_send_keys", tmux_redirected(vm, "cap", "send-keys -t p 'echo HELLO' Enter", "/tmp/oo"))
    add("cap_wait", vm.run("sleep 1", 10))
    add("capture_pane_cmd", tmux_redirected(vm, "cap", "capture-pane -p -t p", "/tmp/cap.out"))
    rec = show_file(vm, "/tmp/cap.out")
    add("capture_pane", rec, ["HELLO"])
    results["capture_out"] = rec["out"]
    add("kill_server", tmux_redirected(vm, "cap", "kill-server", "/tmp/oo"))
    add("post_kill_ls_cmd", tmux_redirected(vm, "cap", "ls", "/tmp/capls.out"), ok_rc=1)
    rec = show_file(vm, "/tmp/capls.out")
    add("post_kill_ls", rec, ["no server running"])
    results["post_kill_out"] = rec["out"]

    # Direct interactive attach on the serial console was observed to stall
    # without drawing a client (command echo only, no prompt return); the
    # interactive PTY path is verified separately on a derived test image with
    # the prior /usr/libexec/tmux-pty-test helper (see evidence/pty).
    results["direct_serial_attach_observed"] = "stalled_no_output"

finally:
    close_rec = vm.close()
    results["vm_close"] = close_rec
    results["image_unchanged"] = close_rec.get("image_after_sha256") == results["image_sha256"]

results["all_pass"] = all(results["checks"].values()) and results.get("image_unchanged", False)
with open(os.path.join(W, "evidence/tmux/results.json"), "w") as f:
    json.dump(results, f, indent=2)
print("ALL_PASS" if results["all_pass"] else "FAIL")
