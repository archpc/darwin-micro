#!/usr/bin/env python3
"""Foreground tmux stall isolation cases on disposable candidate images."""
import json
import os
import shutil
import sys
sys.path.insert(0, os.path.dirname(__file__))
from guest import Guest

WORK = "/Users/sein/Code/phase15-guest/work"
IMGS = os.path.join(WORK, "imgs")
BOOTS = os.path.join(WORK, "boots")

CASES = [
 ("tmux-base-fg", "base16.img", 15, [("tmux -L b new -d -s x 'echo hi'", 5)]),
 ("tmux-base-fg-env", "base16.img", 15, [("TERMINFO=/usr/share/terminfo tmux -L b new -d -s x 'echo hi'", 5)]),
 ("tmux-base-bg", "base16.img", 15, [
     ("tmux -L b new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1 & echo BG$!", 5),
     ("sleep 1; tmux -L b ls </dev/null >/tmp/l 2>&1; cat /tmp/l", 10)]),
 ("tmux-fix-fg", "fix16.img", 15, [("tmux -L fg new-session -d -s x /bin/sh", 6)]),
 ("tmux-fix-fg-redirboth", "fix16.img", 15, [("tmux -L fg new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1; cat /tmp/o", 6)]),
 ("tmux-fix-fg-redirin", "fix16.img", 15, [("tmux -L fg new-session -d -s x /bin/sh </dev/null", 6)]),
 ("tmux-fix-fg-redirout", "fix16.img", 15, [("tmux -L fg new-session -d -s x /bin/sh >/tmp/o 2>&1; cat /tmp/o", 6)]),
 ("tmux-fix-bg-noredir", "fix16.img", 15, [
     ("tmux -L bg new-session -d -s x /bin/sh & echo BG$!", 5),
     ("sleep 1; tmux -L bg ls </dev/null >/tmp/l 2>&1; cat /tmp/l", 10)]),
 ("tmux-fix-bg-workaround", "fix16.img", 15, [
     ("tmux -L t new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1 & echo BG$!", 5),
     ("sleep 1; tmux -L t ls </dev/null >/tmp/l 2>&1; cat /tmp/l", 10),
     ("tmux -L t send-keys -t x 'echo P_$TERM >/tmp/p' Enter </dev/null >/tmp/s 2>&1", 5),
     ("sleep 1; cat /tmp/p", 5)]),
 ("tmux-fix-term-dumb", "fix16.img", 15, [("TERM=dumb tmux -L d new-session -d -s x /bin/sh", 6)]),
 ("tmux-fix-term-vt100", "fix16.img", 15, [("TERM=vt100 tmux -L v new-session -d -s x /bin/sh", 6)]),
 ("tmux-fix-term-xterm", "fix16.img", 15, [("TERM=xterm-256color tmux -L x new-session -d -s x /bin/sh", 6)]),
 ("tmux-fix-term-tmux", "fix16.img", 15, [("TERM=tmux-256color tmux -L m new-session -d -s x /bin/sh", 6)]),
 ("tmux-fix-serial-fg", "fix16-serialpatched.img", 200, [("tmux -L fg new-session -d -s x /bin/sh", 6)]),
 ("tmux-fix-serial-fg-redirboth", "fix16-serialpatched.img", 200, [("tmux -L fg new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1; cat /tmp/o", 6)]),
 ("tmux-kq-fg", "diag16.img", 15, [("/opt/homebrew/bin/tmux-src -L fg new-session -d -s x /bin/sh", 6)]),
 ("tmux-kq-fg-redirboth", "diag16.img", 15, [("/opt/homebrew/bin/tmux-src -L fg new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1; cat /tmp/o", 6)]),
 ("tmux-kq-bg", "diag16.img", 15, [
     ("/opt/homebrew/bin/tmux-src -L t new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1 & echo BG$!", 5),
     ("sleep 1; /opt/homebrew/bin/tmux-src -L t ls </dev/null >/tmp/l 2>&1; cat /tmp/l", 10)]),
 ("tmux-kq-pty", "diag16.img", 15, [("/usr/libexec/tmux-pty-test", 10)]),
 ("tmux-select-fg", "diag16.img", 15, [("/opt/homebrew/bin/tmux-select -L fg new-session -d -s x /bin/sh", 6)]),
 ("tmux-select-fg-redirboth", "diag16.img", 15, [("/opt/homebrew/bin/tmux-select -L fg new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1; cat /tmp/o", 6)]),
 ("tmux-select-bg", "diag16.img", 15, [
     ("/opt/homebrew/bin/tmux-select -L t new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1 & echo BG$!", 5),
     ("sleep 1; /opt/homebrew/bin/tmux-select -L t ls </dev/null >/tmp/l 2>&1; cat /tmp/l", 10)]),
 ("pty-probe", "fix16.img", 15, [("/usr/libexec/pty-probe", 8)]),
 ("tmux-fix-bg-jobs", "fix16.img", 15, [
     ("tmux -L bg new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1 & echo BG$!", 5),
     ("sleep 1; jobs -l; tmux -L bg ls </dev/null >/tmp/l 2>&1; cat /tmp/l", 10)]),
 ("tmux-select-bg-jobs", "diag16.img", 15, [
     ("/opt/homebrew/bin/tmux-select -L t new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1 & echo BG$!", 5),
     ("sleep 1; jobs -l; /opt/homebrew/bin/tmux-select -L t ls </dev/null >/tmp/l 2>&1; cat /tmp/l", 10)]),
 ("tmux-kq-bg-jobs", "diag16.img", 15, [
     ("/opt/homebrew/bin/tmux-src -L t new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1 & echo BG$!", 5),
     ("sleep 1; jobs -l; /opt/homebrew/bin/tmux-src -L t ls </dev/null >/tmp/l 2>&1; cat /tmp/l", 10)]),
 ("env-check", "fix16.img", 15, [("echo TERM=$TERM; ls -l /dev/console /dev/tty; stty -a", 8)]),
]

def run_case(tag, image, max_chunks, steps):
    boot_dir = os.path.join(BOOTS, tag)
    if os.path.exists(boot_dir):
        shutil.rmtree(boot_dir)
    os.makedirs(boot_dir, exist_ok=True)
    img_copy = os.path.join(boot_dir, "image.img")
    shutil.copyfile(os.path.join(IMGS, image), img_copy)
    g = Guest(img_copy, boot_dir, log_prefix=os.path.join(boot_dir, "serial.raw"),
              timeout=20, lifetime=90, max_chunks=max_chunks)
    assert g.boot_ok, f"{tag}: boot failed"
    for cmd, timeout in steps:
        r = g.run(cmd, timeout=timeout)
        print(f"{tag}: rc={r['rc']} timeout={r['timeout']} dur={r['dur']:.3f} cmd={cmd}")
        print("   out=" + r["out"].replace("\n", "\\n")[:500])
    s = g.close()
    s["tag"] = tag
    s["image_name"] = image
    s["max_chunks"] = max_chunks
    return s

if __name__ == "__main__":
    wanted = set(sys.argv[1:])
    results = {}
    out_path = os.path.join(WORK, "tmux-results.json")
    if os.path.exists(out_path):
        results = json.load(open(out_path))
    for tag, image, max_chunks, steps in CASES:
        if wanted and tag not in wanted:
            continue
        results[tag] = run_case(tag, image, max_chunks, steps)
        with open(out_path, "w") as f:
            json.dump(results, f, indent=2)
