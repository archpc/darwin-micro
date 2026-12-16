#!/usr/bin/env python3
"""Run guest tool/terminfo/HF1 boot tests against the fixed 16 MiB candidate image."""
import json
import os
import shutil
import sys
sys.path.insert(0, os.path.dirname(__file__))
from guest import Guest

WORK = "/Users/sein/Code/phase15-guest/work"
IMGS = os.path.join(WORK, "imgs")
BOOTS = os.path.join(WORK, "boots")

TESTS = {
 "tools-a": [
  "mkdir -p /w; printf 'ALPHA\\nbeta\\n' > /w/n",
  "sha256sum /w/n",
  "cksum /w/n",
  "base64 /w/n",
  "od -An -tx1 /w/n",
  "hexdump -C /w/n",
  "base64 /w/n > /w/b; base64 -d /w/b > /w/r",
  "cmp /w/n /w/r && echo CMPOK",
  "printf 'AAEC/w==' | base64 -d > /w/x",
  "od -An -tx1 /w/x; base64 /w/x",
  "sha256sum /w/x; cksum /w/x",
  "printf 'ABCE\\n' > /w/y; cmp /w/n /w/y",
  "cmp -s /w/n /w/y; echo CMPDIFF$?",
  "command -v diff; echo DIFFRC$?",
 ],
 "tools-b": [
  "printf 'a\\nDERIVED\\n' > /tmp/s",
  "sha256sum < /tmp/s",
  "base64 < /tmp/s",
  "printf 'x\\n' | sha256sum",
  "printf 'QUJD\\n' | base64 -d; echo B64DEC$?",
  "printf 'not!base64' | base64 -d; echo B64BAD$?",
  "cksum < /tmp/s",
  "printf '' > /tmp/e; base64 /tmp/e | od -An -tx1",
  "sha256sum /nope; echo MISSING$?",
 ],
 "terminfo-a": [
  "ls -l /usr/share/terminfo/74/tmux-256color /usr/share/terminfo/73/screen /usr/share/terminfo/73/screen-256color",
  "ls -l /opt/homebrew/Cellar/ncurses/6.6/share/terminfo",
  "printf 'ALPHA\\nbeta\\n' > /tmp/n",
  "TERM=tmux-256color less -F /tmp/n </dev/null",
  "printf 'q!\\n' | TERM=tmux-256color vim -es /tmp/n",
  "TERM=screen less -F /tmp/n </dev/null",
  "printf 'q!\\n' | TERM=screen vim -es /tmp/n",
  "printf 'q!\\n' | TERM=vt100 vim -es /tmp/n",
  "TERM=xterm-256color less -F /tmp/n </dev/null",
 ],
 "hf1-a": [
  "mkdir -p /w; printf 'ALPHA\\nbeta\\n' > /w/n",
  "sed -i '' 's/ALPHA/DERIVED/' /w/n; cat /w/n",
  "printf 'sha256sum \"$1\"; cksum \"$1\"\\n' > /w/h; chmod +x /w/h",
  "sh /w/h /w/n",
  "sha256sum /w/n > /w/n.sha; base64 /w/n > /w/n.b64",
  "cat /w/n.sha; cat /w/n.b64",
  "printf '%%s/beta/BETA/\\nwq\\n' | TERM=vt100 vim -es /w/n",
  "cat /w/n; sha256sum /w/n",
 ],
 "hf1-reopen": [
  "mkdir -p /w; printf 'SAVED\\nline2\\n' > /w/saved",
  "sha256sum /w/saved > /w/saved.sha; base64 /w/saved > /w/saved.b64; cat /w/saved.sha",
 ],
}

def run_one(tag, image="fix16.img"):
    boot_dir = os.path.join(BOOTS, tag)
    if os.path.exists(boot_dir):
        shutil.rmtree(boot_dir)
    os.makedirs(boot_dir, exist_ok=True)
    img_copy = os.path.join(boot_dir, "image.img")
    shutil.copyfile(os.path.join(IMGS, image), img_copy)
    g = Guest(img_copy, boot_dir, log_prefix=os.path.join(boot_dir, "serial.raw"),
              timeout=20, lifetime=90)
    assert g.boot_ok, f"{tag}: boot failed"
    for cmd in TESTS[tag]:
        g.run(cmd, timeout=10)
    if tag == "hf1-reopen":
        # Exit zsh; init respawns a fresh login shell in the same boot (RAM root persists).
        g.budget_chunks += 1
        g.budget_bytes += 5
        g.send_raw(b"exit\r", timeout=0.5)
        g._read_until(b"darwin# ", timeout=10)
        g._read_until(b"\x1b[?2004h", timeout=2)
        g.run("cat /w/saved; sha256sum /w/saved; cat /w/saved.b64", timeout=10)
    s = g.close()
    print(f"{tag}: boot={s['boot_time']:.3f}s chunks={s['chunks']}")
    for r in s["results"]:
        print(f"  rc={r['rc']} timeout={r['timeout']} dur={r['dur']:.3f} cmd={r['cmd']}")
        print("    out=" + r["out"].replace("\n", "\\n")[:360])
    return s

if __name__ == "__main__":
    tags = sys.argv[1:] or list(TESTS)
    all_results = {}
    for tag in tags:
        all_results[tag] = run_one(tag)
    with open(os.path.join(WORK, "tools-results.json"), "w") as f:
        json.dump(all_results, f, indent=2)
