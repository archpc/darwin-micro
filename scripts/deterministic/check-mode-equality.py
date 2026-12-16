#!/usr/bin/env python3
"""Compare content-manifest v1 entries (path/type/mode/size/sha256/target) for a
source tree and an HFS+ image.  Exits non-zero unless every entry matches exactly.

Usage: check-mode-equality.py --tree DIR --hfs IMAGE [--out JSON]
"""
import argparse
import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("content_manifest", HERE / "content-manifest.py")
cm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cm)

FIELDS = ("type", "mode", "size", "sha256", "target")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--hfs", required=True)
    ap.add_argument("--out")
    args = ap.parse_args()

    tree_doc, _blob, tree_digest = cm.tree_manifest(args.tree)
    hfs_doc, _blob, hfs_digest = cm.hfs_manifest_from_bytes(pathlib.Path(args.hfs).read_bytes())
    tree = {e["path"]: e for e in tree_doc["entries"]}
    hfs = {e["path"]: e for e in hfs_doc["entries"]}
    only_in_tree = sorted(set(tree) - set(hfs))
    only_in_hfs = sorted(set(hfs) - set(tree))
    entry_diffs = []
    sticky = []
    for path in sorted(set(tree) & set(hfs)):
        a, b = tree[path], hfs[path]
        diffs = {}
        for f in FIELDS:
            if a.get(f) != b.get(f):
                diffs[f] = [a.get(f), b.get(f)]
        if diffs:
            entry_diffs.append({"path": path, "fields": diffs})
        if a.get("mode", "-") not in ("-", "") and int(a["mode"], 8) & 0o1000:
            sticky.append({"path": path, "tree_mode": a.get("mode"), "hfs_mode": b.get("mode")})
    result = {
        "tree_entries": len(tree),
        "hfs_entries": len(hfs),
        "tree_manifest_digest": tree_digest,
        "hfs_manifest_digest": hfs_digest,
        "only_in_tree": only_in_tree,
        "only_in_hfs": only_in_hfs,
        "entry_diffs": entry_diffs,
        "entries_equal": not (only_in_tree or only_in_hfs or entry_diffs),
        "sticky_entries": sticky,
        "sticky_modes_equal": all(s["tree_mode"] == s["hfs_mode"] for s in sticky),
    }
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.out:
        pathlib.Path(args.out).write_text(text)
    print(text, end="")
    return 0 if result["entries_equal"] else 1


if __name__ == "__main__":
    sys.exit(main())
