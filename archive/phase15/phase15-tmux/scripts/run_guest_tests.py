#!/usr/bin/env python3
"""Boot-test patched tmux 3.8a on disposable roots derived from phase15-guest."""
import hashlib
import json
import os
import shutil
import sys
sys.path.insert(0, os.path.dirname(__file__))
from guest import Guest

ROOT = "/Users/sein/Code/phase15-tmux"
IMGS = os.path.join(ROOT, "work", "imgs")
BOOTS = os.path.join(ROOT, "work", "boots")

# (tag, image, max_chunks, [(command, timeout), ...])
CASES = [
    ("fg38-16", "tmux16.img", 15, [
        ("tmux -V", 5),
        ("tmux -L fg new-session -d -s x /bin/sh", 5),
        ("jobs", 5),
        ("tmux -L fg ls </dev/null >/tmp/l 2>&1; cat /tmp/l", 5),
        ("tmux -L fg kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", 5),
        ("/usr/libexec/fsinfo", 8),
    ]),
    ("bgjobs38-16", "tmux16.img", 15, [
        ("tmux -L bg new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1 & echo BG$!", 5),
        ("sleep 1; jobs -l", 8),
        ("tmux -L bg ls </dev/null >/tmp/l 2>&1; cat /tmp/l", 5),
        ("tmux -L bg new-window -d -t x '/bin/sh -c \"sleep 1; echo BGOK >/tmp/bg\"' </dev/null >/tmp/n 2>&1", 5),
        ("sleep 2; cat /tmp/bg", 6),
        ("tmux -L bg kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", 5),
    ]),
    ("workflow38-16", "tmux16.img", 15, [
        ("tmux -L w new-session -d -s x '/bin/sh -c \"echo HELLO; sleep 60\"'", 5),
        ("tmux -L w ls </dev/null >/tmp/l 2>&1; cat /tmp/l", 5),
        ("tmux -L w split-window -d -t x /bin/sh </dev/null >/tmp/s 2>&1; cat /tmp/s", 5),
        ("tmux -L w list-panes -t x -F '#{pane_id}' </dev/null >/tmp/p 2>&1; cat /tmp/p", 5),
        ("sleep 1; tmux -L w capture-pane -p -t x.0 </dev/null >/tmp/c 2>&1; cat /tmp/c", 6),
        ("tmux -L w kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", 5),
        ("tmux -L w ls </dev/null >/tmp/e 2>&1; cat /tmp/e", 5),
    ]),
    ("pty38-16", "tmux16.img", 15, [
        ("/usr/libexec/tmux-pty-test", 15),
        ("tmux ls </dev/null >/tmp/l0 2>&1; cat /tmp/l0", 5),
        ("tmux capture-pane -p -t t </dev/null >/tmp/c 2>&1; cat /tmp/c", 5),
        ("tmux kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", 5),
    ]),
    ("timing38-16", "tmux16.img", 15, [
        ("tmux -V", 5),
        ("tmux -L a new-session -d -s x /bin/sh", 5),
        ("tmux -L a kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", 5),
        ("tmux -L b new-session -d -s x /bin/sh", 5),
        ("tmux -L b kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", 5),
        ("tmux -L c new-session -d -s x /bin/sh", 5),
        ("tmux -L c kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", 5),
    ]),
    ("baseline-stall-16", "tmux16.img", 15, [
        ("/opt/homebrew/bin/tmux-baseline-3.8a -V", 5),
        ("/opt/homebrew/bin/tmux-baseline-3.8a -L base new-session -d -s x /bin/sh", 4),
    ]),
    ("prior-next39-16", "tmux16.img", 15, [
        ("/opt/homebrew/bin/tmux-next39-kqueue -V", 5),
        ("/opt/homebrew/bin/tmux-next39-kqueue -L n39 new-session -d -s x /bin/sh", 5),
        ("sleep 1; /opt/homebrew/bin/tmux-next39-kqueue -L n39 ls </dev/null >/tmp/l 2>&1; cat /tmp/l", 5),
        ("/opt/homebrew/bin/tmux-next39-kqueue -L n39 kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", 5),
    ]),
    # 32 MiB image: same matrix
    ("fg38-32", "tmux32.img", 15, [
        ("tmux -V", 5),
        ("tmux -L fg new-session -d -s x /bin/sh", 5),
        ("jobs", 5),
        ("tmux -L fg ls </dev/null >/tmp/l 2>&1; cat /tmp/l", 5),
        ("tmux -L fg kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", 5),
        ("/usr/libexec/fsinfo", 8),
    ]),
    ("bgjobs38-32", "tmux32.img", 15, [
        ("tmux -L bg new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1 & echo BG$!", 5),
        ("sleep 1; jobs -l", 8),
        ("tmux -L bg ls </dev/null >/tmp/l 2>&1; cat /tmp/l", 5),
        ("tmux -L bg new-window -d -t x '/bin/sh -c \"sleep 1; echo BGOK >/tmp/bg\"' </dev/null >/tmp/n 2>&1", 5),
        ("sleep 2; cat /tmp/bg", 6),
        ("tmux -L bg kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", 5),
    ]),
    ("workflow38-32", "tmux32.img", 15, [
        ("tmux -L w new-session -d -s x '/bin/sh -c \"echo HELLO; sleep 60\"'", 5),
        ("tmux -L w ls </dev/null >/tmp/l 2>&1; cat /tmp/l", 5),
        ("tmux -L w split-window -d -t x /bin/sh </dev/null >/tmp/s 2>&1; cat /tmp/s", 5),
        ("tmux -L w list-panes -t x -F '#{pane_id}' </dev/null >/tmp/p 2>&1; cat /tmp/p", 5),
        ("sleep 1; tmux -L w capture-pane -p -t x.0 </dev/null >/tmp/c 2>&1; cat /tmp/c", 6),
        ("tmux -L w kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", 5),
        ("tmux -L w ls </dev/null >/tmp/e 2>&1; cat /tmp/e", 5),
    ]),
    ("pty38-32", "tmux32.img", 15, [
        ("/usr/libexec/tmux-pty-test", 15),
        ("tmux ls </dev/null >/tmp/l0 2>&1; cat /tmp/l0", 5),
        ("tmux capture-pane -p -t t </dev/null >/tmp/c 2>&1; cat /tmp/c", 5),
        ("tmux kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", 5),
    ]),
    ("timing38-32", "tmux32.img", 15, [
        ("tmux -V", 5),
        ("tmux -L a new-session -d -s x /bin/sh", 5),
        ("tmux -L a kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", 5),
        ("tmux -L b new-session -d -s x /bin/sh", 5),
        ("tmux -L b kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", 5),
        ("tmux -L c new-session -d -s x /bin/sh", 5),
        ("tmux -L c kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", 5),
    ]),
    ("baseline-stall-32", "tmux32.img", 15, [
        ("/opt/homebrew/bin/tmux-baseline-3.8a -V", 5),
        ("/opt/homebrew/bin/tmux-baseline-3.8a -L base new-session -d -s x /bin/sh", 4),
    ]),
    ("prior-next39-32", "tmux32.img", 15, [
        ("/opt/homebrew/bin/tmux-next39-kqueue -V", 5),
        ("/opt/homebrew/bin/tmux-next39-kqueue -L n39 new-session -d -s x /bin/sh", 5),
        ("sleep 1; /opt/homebrew/bin/tmux-next39-kqueue -L n39 ls </dev/null >/tmp/l 2>&1; cat /tmp/l", 5),
        ("/opt/homebrew/bin/tmux-next39-kqueue -L n39 kill-server </dev/null >/tmp/k 2>&1; cat /tmp/k", 5),
    ]),
]


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_case(tag, image, max_chunks, steps):
    boot_dir = os.path.join(BOOTS, tag)
    if os.path.exists(boot_dir):
        shutil.rmtree(boot_dir)
    os.makedirs(boot_dir, exist_ok=True)
    img_copy = os.path.join(boot_dir, "image.img")
    shutil.copyfile(os.path.join(IMGS, image), img_copy)
    sha_before = sha_file(img_copy)
    g = Guest(img_copy, boot_dir, log_prefix=os.path.join(boot_dir, "serial.raw"),
              timeout=20, lifetime=90, max_chunks=max_chunks)
    if not g.boot_ok:
        g.close(write_results=False)
        raise RuntimeError(f"{tag}: boot failed")
    for cmd, timeout in steps:
        r = g.run(cmd, timeout=timeout)
        print(f"{tag}: rc={r['rc']} timeout={r['timeout']} dur={r['dur']:.3f} chunks={r['chunks']} cmd={cmd}")
        print("   out=" + r["out"].replace("\n", " | ")[:600])
    s = g.close()
    sha_after = sha_file(img_copy)
    s.update({"tag": tag, "image_name": image, "max_chunks": max_chunks,
              "image_sha256_before": sha_before, "image_sha256_after": sha_after,
              "image_unchanged": sha_before == sha_after})
    return s


if __name__ == "__main__":
    wanted = set(sys.argv[1:])
    out_path = os.path.join(ROOT, "work", "guest-results.json")
    results = {}
    if os.path.exists(out_path):
        results = json.load(open(out_path))
    for tag, image, max_chunks, steps in CASES:
        if wanted and tag not in wanted:
            continue
        results[tag] = run_case(tag, image, max_chunks, steps)
        with open(out_path, "w") as f:
            json.dump(results, f, indent=2)
    print("DONE", sorted(results))
