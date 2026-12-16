#!/usr/bin/env python3
"""Record host-side metrics used in the Darwin/mu release documentation."""
import hashlib
import importlib.machinery
import importlib.util
import json
import pathlib
import platform
import subprocess
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONTROLLER = ROOT / "experiments/apple-container-runtime/darwin-mu/bin/darwin-mu"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_controller():
    loader = importlib.machinery.SourceFileLoader("darwin_mu_controller", str(CONTROLLER))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    if spec is None:
        raise RuntimeError("cannot load controller module")
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def main():
    image = ROOT / "build/darwin-mu-vz.img"
    kernel = ROOT / "build/kernel.development.vzgeneric"
    tree = pathlib.Path(
        sys.argv[1]
        if len(sys.argv) > 1
        else pathlib.Path.home() / "Code/darwin-micro-work/build/root/console-tree"
    )
    if not tree.is_dir():
        raise SystemExit(f"missing root tree: {tree}")
    files = [p for p in tree.rglob("*") if p.is_file()]
    dm = load_controller()
    vm = dm.VM(image)
    try:
        rss_kib = int(subprocess.check_output(
            ["ps", "-p", str(vm.p.pid), "-o", "rss="], text=True
        ).strip())
    finally:
        vm.stop()
    metrics = {
        "measured_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "host": {
            "uname": platform.machine() + " " + platform.system(),
            "macos": platform.mac_ver()[0],
        },
        "vzprobe_idle_rss_kib": rss_kib,
        "root_tree": {
            "path": str(tree),
            "files": len(files),
            "content_bytes": sum(p.stat().st_size for p in files),
        },
        "artifacts": {
            "image": {"bytes": image.stat().st_size, "sha256": sha256(image)},
            "kernel": {"bytes": kernel.stat().st_size, "sha256": sha256(kernel)},
        },
    }
    out = ROOT / "release/0.1.0/evidence/host-metrics.json"
    out.write_text(json.dumps(metrics, indent=2, sort_keys=True) + "\n")
    print(out)
    print(json.dumps(metrics, sort_keys=True))


if __name__ == "__main__":
    main()
