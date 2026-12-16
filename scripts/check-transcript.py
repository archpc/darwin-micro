#!/usr/bin/env python3
"""Validate Darwin/mu workload transcripts.

The checker is intentionally strict: the final positive marker must be the last
non-empty output line, every recorded command must have rc=0, and known partial
failure text (for example the old uname/sysctl error) is rejected.
"""
import argparse
import re
import sys


def validate_workload_transcript(text):
    errors = []
    lines = [line.strip() for line in text.replace("\r", "").split("\n") if line.strip()]
    if not lines:
        return ["empty transcript"]
    if lines[-1] != "MU_WORKLOAD_OK":
        errors.append("final line is not MU_WORKLOAD_OK")
    if any(line == "MU_WORKLOAD_OK" for line in lines[:-1]):
        errors.append("premature MU_WORKLOAD_OK marker")
    if "Invalid argument" in text:
        errors.append("unexpected Invalid argument diagnostics")
    for needle in ("Darwin ", "arm64", "MU_FILE_CLEAN"):
        if needle not in text:
            errors.append(f"missing required output: {needle}")
    statuses = re.findall(r"\[rc=(-?\d+)\]", text)
    if not statuses:
        errors.append("no recorded command exit statuses")
    elif any(int(code) != 0 for code in statuses):
        errors.append("nonzero guest command exit status")
    if text.count("[rc=") != 4:
        errors.append("expected four recorded guest command statuses")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transcript")
    args = parser.parse_args()
    with open(args.transcript, encoding="utf-8", errors="replace") as fh:
        errors = validate_workload_transcript(fh.read())
    if errors:
        for item in errors:
            print(f"FAIL: {item}")
        return 1
    print("TRANSCRIPT_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
