#!/usr/bin/env python3
"""Generate and verify SHA256SUMS for Phase 1.5 serial deliverables."""
import hashlib
import os
import subprocess

BASE = "/Users/sein/Code/phase15-serial"
entries = []

def add(rel):
    p = os.path.join(BASE, rel)
    if os.path.isfile(p):
        entries.append(rel)

for rel in ("REPORT.md", "results.json"):
    add(rel)
for d in ("patches", "scripts", "logs"):
    for name in sorted(os.listdir(os.path.join(BASE, d))):
        add(os.path.join(d, name))
for rel in (
    "darwin-mu/xnu/pexpert/arm/pe_serial.c",
    "darwin-mu/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric",
    "work/candidate-image/darwin-mu-vz.img",
    "work/candidate-image/root32.hfs",
    "work/candidate-extract/EFI/BOOT/KERNEL.MACHO",
    "work/candidate-extract/EFI/BOOT/ROOT.HFS",
    "work/candidate-extract/EFI/BOOT/BOOTAA64.EFI",
    "work/gate/expected-stream.bin",
    "work/gate-build/serial-gate-fixture",
    "work/source-pre/pe_serial.c",
    "work/candidate-root-tree/usr/libexec/serial-gate-fixture",
    "work/image-build/xnu-early/loader.c",
    "work/image-build/xnu-early/build.sh",
):
    add(rel)

entries = sorted(set(entries))
lines = []
for rel in entries:
    p = os.path.join(BASE, rel)
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    lines.append(f"{h.hexdigest()}  {rel}")
out = os.path.join(BASE, "SHA256SUMS")
with open(out, "w") as f:
    f.write("\n".join(lines) + "\n")
print(f"wrote {out} with {len(lines)} entries")
# Verify with shasum -c from base.
r = subprocess.run(["shasum", "-a", "256", "-c", "SHA256SUMS"], cwd=BASE,
                   text=True, capture_output=True)
print(r.stdout[-2000:])
print(r.stderr[-2000:])
print("verify_rc=", r.returncode)
raise SystemExit(r.returncode)
