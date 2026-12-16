#!/usr/bin/env python3
"""Rewrite stale absolute paths in XNU's generated build metadata so the
isolated candidate tree can rebuild in place. Only text metadata is touched;
compiled objects/archives/binaries are left alone."""
import os
import sys

XNU = "/Users/sein/Code/phase15-serial/darwin-mu/xnu"
OLD_PREFIXES = [
    "/Users/sein/Code/darwin-micro-work-vz",
    "/Users/sein/Code/darwin-micro/.worktrees/darwin-micro-work-vz",
]
NEW = "/Users/sein/Code/phase15-serial/darwin-mu"
changed = []
skipped_binary = 0
for root, dirs, files in os.walk(os.path.join(XNU, "BUILD")):
    for name in files:
        path = os.path.join(root, name)
        # Leave compiled artifacts untouched.
        if name.endswith((".o", ".cpo", ".a", ".dylib", ".macho", ".hfs", ".img")) or name in ("kernel.development.vzgeneric", "kernel.development.vzgeneric.unstripped", "kernel.development.vzgeneric.unstripped.noctf"):
            continue
        try:
            raw = open(path, "rb").read()
        except Exception:
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            skipped_binary += 1
            continue
        new = text
        for old in OLD_PREFIXES:
            new = new.replace(old, NEW)
        if new != text:
            with open(path, "wb") as f:
                f.write(new.encode("utf-8"))
            changed.append(path)
print(f"rewrote {len(changed)} text metadata files; skipped {skipped_binary} binary files")
for p in changed[:20]:
    print(" ", p)
