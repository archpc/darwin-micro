#!/usr/bin/env python3
"""Measure fresh-state guest boot latency with Virtualization.framework.

Each run uses a new EFI variable store and a read-only disk attachment. Time is
host monotonic wall clock from vzprobe launch to the `darwin# ` prompt.
"""
import argparse
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import statistics
import sys
import time


def load_controller(root):
    path = root / "experiments/apple-container-runtime/darwin-mu/bin/darwin-mu"
    loader = importlib.machinery.SourceFileLoader("darwin_mu_controller", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def main():
    root = pathlib.Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--image", default=str(root / "build/darwin-mu-vz.img"))
    parser.add_argument("--out", required=True)
    parser.add_argument("--boot-timeout", type=float, default=15)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be >= 1")
    controller = load_controller(root)
    samples = []
    for index in range(args.runs):
        started = time.monotonic()
        record = {"run": index + 1, "ok": False}
        try:
            vm = controller.VM(args.image, boot_timeout=args.boot_timeout,
                               workload_timeout=args.boot_timeout + 20)
            try:
                record["boot_seconds"] = time.monotonic() - started
                rc, output = vm.run("/bin/uname -a", timeout=10)
                record.update({
                    "rc": rc,
                    "output": output,
                    "ok": rc == 0 and "Darwin " in output and "arm64" in output
                    and "Invalid argument" not in output,
                })
                if not record["ok"]:
                    record["error"] = "uname validation failed"
            finally:
                vm.stop()
        except Exception as exc:
            record["boot_seconds"] = time.monotonic() - started
            record["error"] = str(exc)
        samples.append(record)
        print(f"run {index + 1}/{args.runs}: ok={record['ok']} "
              f"boot={record.get('boot_seconds', 0):.3f}s"
              + (f" error={record['error']}" if record.get("error") else ""), flush=True)

    ok_times = [item["boot_seconds"] for item in samples if item.get("ok")]
    summary = {
        "runs_requested": args.runs,
        "runs_passed": len(ok_times),
        "runs_failed": args.runs - len(ok_times),
        "artifact": str(pathlib.Path(args.image).resolve()),
        "host": {"uname": os.uname().machine + " " + os.uname().sysname,
                 "macos": os.uname().release},
        "samples": samples,
    }
    if ok_times:
        ordered = sorted(ok_times)
        summary.update({
            "median_seconds": statistics.median(ok_times),
            "min_seconds": ordered[0],
            "max_seconds": ordered[-1],
            "p95_seconds": ordered[max(0, int(round(0.95 * (len(ordered) - 1))))],
        })
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: summary.get(k) for k in (
        "runs_requested", "runs_passed", "runs_failed",
        "median_seconds", "p95_seconds", "min_seconds", "max_seconds")}, indent=2))
    return 0 if len(ok_times) == args.runs else 1


if __name__ == "__main__":
    raise SystemExit(main())
