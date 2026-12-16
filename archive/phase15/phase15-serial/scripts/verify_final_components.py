#!/usr/bin/env python3
"""Verify the final candidate components are bit-identical to the components
that passed the Phase 1.5 12,000-write sustained-input gate.

Only controller/evidence scripts changed in this follow-up, so the prior gate
remains valid without a 32-minute rerun.
"""
import hashlib
import json
import os

BASE = "/Users/sein/Code/phase15-serial"


def sha(rel):
    h = hashlib.sha256()
    with open(os.path.join(BASE, rel), "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def load(rel):
    with open(os.path.join(BASE, rel)) as f:
        return json.load(f)


gate = load("logs/gate.result.json")
indep = load("logs/gate-independent-verification.json")
prior = load("work/prior-phase15-serial/results.json")
prior_sums = {}
with open(os.path.join(BASE, "work/prior-phase15-serial/SHA256SUMS")) as f:
    for line in f:
        parts = line.strip().split(None, 1)
        if len(parts) == 2:
            prior_sums[parts[1]] = parts[0]

components = {
    "candidate_image": {
        "path": "work/candidate-image/darwin-mu-vz.img",
        "sha256": sha("work/candidate-image/darwin-mu-vz.img"),
        "expected": prior["candidate_image"]["image_sha256"],
    },
    "kernel": {
        "path": "darwin-mu/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric",
        "sha256": sha("darwin-mu/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric"),
        "expected": prior["kernel_build"]["kernel_sha256"],
    },
    "extracted_KERNEL.MACHO": {
        "path": "work/candidate-extract/EFI/BOOT/KERNEL.MACHO",
        "sha256": sha("work/candidate-extract/EFI/BOOT/KERNEL.MACHO"),
        "expected": prior["candidate_image"]["extracted_inner_hashes"]["KERNEL.MACHO"],
    },
    "root32.hfs": {
        "path": "work/candidate-image/root32.hfs",
        "sha256": sha("work/candidate-image/root32.hfs"),
        "expected": prior["candidate_image"]["root_sha256"],
    },
    "extracted_ROOT.HFS": {
        "path": "work/candidate-extract/EFI/BOOT/ROOT.HFS",
        "sha256": sha("work/candidate-extract/EFI/BOOT/ROOT.HFS"),
        "expected": prior["candidate_image"]["extracted_inner_hashes"]["ROOT.HFS"],
    },
    "gate_fixture": {
        "path": "work/gate-build/serial-gate-fixture",
        "sha256": sha("work/gate-build/serial-gate-fixture"),
        "expected": prior["candidate_image"]["fixture_sha256"],
    },
    "pe_serial.c": {
        "path": "darwin-mu/xnu/pexpert/arm/pe_serial.c",
        "sha256": sha("darwin-mu/xnu/pexpert/arm/pe_serial.c"),
        "expected": prior["source_patches"]["post_patch_sha256"],
    },
    "extracted_BOOTAA64.EFI": {
        "path": "work/candidate-extract/EFI/BOOT/BOOTAA64.EFI",
        "sha256": sha("work/candidate-extract/EFI/BOOT/BOOTAA64.EFI"),
        "expected": prior["candidate_image"]["extracted_inner_hashes"]["BOOTAA64.EFI"],
    },
    "loader.c": {
        "path": "work/image-build/xnu-early/loader.c",
        "sha256": sha("work/image-build/xnu-early/loader.c"),
        "expected": prior_sums.get("work/image-build/xnu-early/loader.c"),
    },
    "pe_serial.o": {
        "path": "darwin-mu/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/pexpert/DEVELOPMENT/pe_serial.o",
        "sha256": sha("darwin-mu/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/pexpert/DEVELOPMENT/pe_serial.o"),
        "expected": prior["kernel_build"]["pe_serial_o_sha256"],
    },
}
for c in components.values():
    c["matches_prior_gate_component"] = c["sha256"] == c["expected"]

gate_image = gate["host_info"]["image_src_sha256"]
gate_image_after = gate["image_after_sha256"]
out = {
    "schema": "phase15-serial-final-component-gate-match-v1",
    "reason_prior_gate_still_valid": (
        "Kernel, fixture, source, loader source, root image and candidate image "
        "hashes are identical to the components used by the passing 12,000-write / "
        "1,204,800-byte / 1,919.9 s sustained gate. This follow-up changed only "
        "controller/evidence scripts and added bounded single-write enforcement."
    ),
    "components": components,
    "all_components_match": all(
        c["matches_prior_gate_component"] for c in components.values()),
    "gate_result": {
        "status": gate["status"],
        "all_checks_pass": all(gate["checks"].values()),
        "writes_sent": gate["writes_sent"],
        "bytes_sent": gate["bytes_sent"],
        "first_write_to_receipt_s": gate["first_write_to_receipt_s"],
        "receipt_stream_sha256": gate["receipt"]["stream_sha256"],
        "receipt_file_sha256": gate["receipt"]["file_sha256"],
        "image_src_sha256": gate_image,
        "image_after_sha256": gate_image_after,
        "image_matches_final_candidate": gate_image == components["candidate_image"]["sha256"],
        "image_after_matches_final_candidate": gate_image_after == components["candidate_image"]["sha256"],
    },
    "independent_verification": {
        "all_checks_pass": indep["all_checks_pass"],
        "candidate_image_sha256_now": indep["candidate_image_sha256_now"],
        "matches_final_candidate": indep["candidate_image_sha256_now"] == components["candidate_image"]["sha256"],
    },
    "gate_disk_img_sha256": sha("work/gate/disk.img"),
    "gate_disk_img_matches_final_candidate": sha("work/gate/disk.img") == components["candidate_image"]["sha256"],
}
out["pass"] = bool(
    out["all_components_match"]
    and out["gate_result"]["all_checks_pass"]
    and out["gate_result"]["image_matches_final_candidate"]
    and out["gate_result"]["image_after_matches_final_candidate"]
    and out["independent_verification"]["all_checks_pass"]
    and out["independent_verification"]["matches_final_candidate"]
    and out["gate_disk_img_matches_final_candidate"])
path = os.path.join(BASE, "logs", "final-component-gate-match.json")
with open(path, "w") as f:
    json.dump(out, f, indent=2)
print(json.dumps({"pass": out["pass"], "all_components_match": out["all_components_match"]},
                 indent=2))
for name, c in components.items():
    print(name, c["sha256"], "OK" if c["matches_prior_gate_component"] else
          f"MISMATCH expected {c['expected']}")
raise SystemExit(0 if out["pass"] else 1)
