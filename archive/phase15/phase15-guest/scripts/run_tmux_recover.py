#!/usr/bin/env python3
"""Foreground select-tmux: after timeout send Ctrl-C and probe whether the
detached session was created and whether the shell recovers."""
import json
import os
import shutil
import sys
sys.path.insert(0, os.path.dirname(__file__))
from guest import Guest

WORK = "/Users/sein/Code/phase15-guest/work"
IMGS = os.path.join(WORK, "imgs")
BOOTS = os.path.join(WORK, "boots")

def run(tag, image, cmd, probe):
    boot_dir = os.path.join(BOOTS, tag)
    if os.path.exists(boot_dir):
        shutil.rmtree(boot_dir)
    os.makedirs(boot_dir, exist_ok=True)
    img = os.path.join(boot_dir, "image.img")
    shutil.copyfile(os.path.join(IMGS, image), img)
    g = Guest(img, boot_dir, log_prefix=os.path.join(boot_dir, "serial.raw"),
              timeout=20, lifetime=90)
    assert g.boot_ok
    r = g.run(cmd, timeout=5)
    out = {"tag": tag, "first": r}
    # Send Ctrl-C and see if shell returns to prompt or remains wedged.
    g.budget_chunks += 1
    g.budget_bytes += 1
    g.send_raw(b"\x03", timeout=1.0)
    got = g.drain(timeout=2.0)
    out["after_ctrlc_raw"] = __import__("base64").b64encode(got).decode()
    out["after_ctrlc_text"] = got.decode("utf-8", "replace")
    # Attempt probe anyway if buffer has prompt or blindly (may timeout if wedged).
    if g.max_chunks is None or g.budget_chunks + 3 <= g.max_chunks:
        out["probe"] = g.run(probe, timeout=6)
    s = g.close()
    s["recover"] = out
    print(json.dumps(out, indent=2))
    return s

if __name__ == "__main__":
    res = {}
    res["fix-fg-recover"] = run(
        "tmux-fix-fg-recover", "fix16.img",
        "tmux -L fg new-session -d -s x /bin/sh",
        "tmux -L fg ls </dev/null >/tmp/l 2>&1; cat /tmp/l")
    res["select-fg-recover"] = run(
        "tmux-select-fg-recover", "diag16.img",
        "/opt/homebrew/bin/tmux-select -L fg new-session -d -s x /bin/sh",
        "/opt/homebrew/bin/tmux-select -L fg ls </dev/null >/tmp/l 2>&1; cat /tmp/l")
    with open(os.path.join(WORK, "tmux-recover-results.json"), "w") as f:
        json.dump(res, f, indent=2)
