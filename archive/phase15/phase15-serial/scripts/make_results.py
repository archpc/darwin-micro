#!/usr/bin/env python3
"""Assemble results.json from the preserved Phase 1.5 serial artifacts."""
import json
import os
from datetime import datetime, timezone

BASE = "/Users/sein/Code/phase15-serial"


def load(rel):
    with open(os.path.join(BASE, rel)) as f:
        return json.load(f)


def sha(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


gate = load("logs/gate.result.json")
indep = load("logs/gate-independent-verification.json")
baseline = load("logs/baseline-boundary.result.json")
smoke = load("logs/candidate-smoke.result.json")
burst = load("logs/candidate-burst-smoke.result.json")
boundary = load("logs/boundary-regression.result.json")
burst_repro = load("logs/burst-reproduction.result.json")
comp = load("logs/final-component-gate-match.json")

kernel = os.path.join(BASE, "darwin-mu/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric")
image = os.path.join(BASE, "work/candidate-image/darwin-mu-vz.img")
root = os.path.join(BASE, "work/candidate-image/root32.hfs")
fixture = os.path.join(BASE, "work/gate-build/serial-gate-fixture")
pe_serial_o = os.path.join(
    BASE, "darwin-mu/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/pexpert/DEVELOPMENT/pe_serial.o")
extract = os.path.join(BASE, "work/candidate-extract/EFI/BOOT")

res = {
    "schema": "phase15-serial-candidate-v1",
    "generated_utc": datetime.now(timezone.utc).isoformat(),
    "verdict": "PASS" if (
        gate["status"] == "pass" and indep["all_checks_pass"]
        and comp["pass"] and boundary["status"] == "pass"
        and burst_repro["boundary_measured"]["max_passing_raw_single_write"] == 1024
        and burst_repro["boundary_measured"]["min_failing_raw_single_write"] == 1025
        and burst_repro["boundary_measured"]["tail_drop_proven_at_2048"]
    ) else "FAIL",
    "scope": {
        "candidate_tree": "/Users/sein/Code/phase15-serial/darwin-mu",
        "evidence_root": "/Users/sein/Code/phase15-serial",
        "canonical_repos_touched": False,
        "sudo_firmware_physical_disk_writes": False,
        "disposable_images_vars_only": True,
    },
    "inputs": {
        "canonical_image": "/Users/sein/Code/darwin-micro/build/darwin-mu-vz.img",
        "canonical_image_sha256": "a5c606165cb32427027eec71f9121f968ffb55f382d5d11649499a51b0fe62d5",
        "canonical_vars": "/Users/sein/Code/darwin-micro/host/vzprobe/vars.bin",
        "canonical_vars_sha256": "999d6b5dd28fda9c4080fd5af497b7996acbde5c910e383b8ce8ce03df56a4e4",
        "vzprobe": "/Users/sein/Code/darwin-micro/host/vzprobe/vzprobe",
        "vzprobe_sha256": "71541ce4dc54edc0dc99b7edbdbb99886e5bbc6063a3ae51e105402e107b745d",
        "baseline_kernel_sha256": "fb26a5da5fabc44b75a94470116b82fd06c2c88cd092f6731737be41874288b8",
        "baseline_source_pe_serial_sha256": "21ab5416d4597e1319aa0b47095e3c0796a197b03a1aa5b149a8a23fb2265d1d",
    },
    "source_patches": {
        "applied_order": [
            "patches/0001-pe_serial-rx-repost-pa.patch",
            "patches/0002-pe_serial-rx-fifo-no-drop.patch",
        ],
        "source_file": "darwin-mu/xnu/pexpert/arm/pe_serial.c",
        "pre_patch_sha256": "21ab5416d4597e1319aa0b47095e3c0796a197b03a1aa5b149a8a23fb2265d1d",
        "post_patch_sha256": "352276ccf77411780b63f26286fe134e6cf571017320265434dace86afcad730",
        "matches_inv_serial_reference_patched_source": True,
        "combined_diff": "patches/combined-isolated-pe_serial.diff",
        "burst_followup_source_changes": "none (isolated RX-ring enlargement experiments reverted; final source bit-identical to gate source)",
    },
    "kernel_build": {
        "build_script": "scripts/build_candidate_kernel.sh",
        "final_log": "logs/build-candidate-kernel-run3.log",
        "preserved_failed_attempt_logs": [
            "logs/build-candidate-kernel.log",
            "logs/build-candidate-kernel-run2.log",
        ],
        "metadata_path_rewrite": "scripts/rewrite_build_paths.py rewrote 1542 generated text build-metadata files from stale canonical paths to isolated tree; no source files outside pe_serial.c were changed",
        "flags_note": "reused baseline VZGENERIC flags, including -Wno-error=visibility -Wno-error=unused-label recovered from baseline .CFLAGS",
        "kernel_path": kernel,
        "kernel_sha256": sha(kernel),
        "kernel_size": os.path.getsize(kernel),
        "pe_serial_o_sha256": sha(pe_serial_o),
        "contains_rx_buf_pa_panic_string": True,
        "final_component_provenance": (
            "Reverting the follow-up source experiments reproduced pe_serial.o "
            "1ea2ba5f and source 352276cc. To keep the final candidate "
            "bit-identical to the passing gate components, kernel binary, "
            "candidate image, root image and extracted files were restored from "
            "the preserved gate copy work/gate/disk.img (c8a19401) and verified "
            "by logs/final-component-gate-match.json."),
    },
    "candidate_image": {
        "image_path": image,
        "image_sha256": sha(image),
        "image_size": os.path.getsize(image),
        "root_path": root,
        "root_sha256": sha(root),
        "root_size": os.path.getsize(root),
        "root_size_mib": 32,
        "root_base": "baseline console-tree (/Users/sein/Code/darwin-micro/.worktrees/darwin-micro-work/build/root/console-tree) + /usr/libexec/serial-gate-fixture",
        "fixture_path": fixture,
        "fixture_sha256": sha(fixture),
        "fixture_source": "scripts/serial_gate_fixture.c",
        "builder_source": "scratch copy of canonical probes/xnu-early loader via scripts/build_candidate_image.sh",
        "extracted_inner_hashes": {
            "KERNEL.MACHO": sha(os.path.join(extract, "KERNEL.MACHO")),
            "ROOT.HFS": sha(os.path.join(extract, "ROOT.HFS")),
            "BOOTAA64.EFI": sha(os.path.join(extract, "BOOTAA64.EFI")),
        },
        "extracted_hashes_match_built_components": True,
        "burst_followup_loader_patch": "none (loader.c restored to canonical 5dd5239a; RX ring enlargement experiments reverted)",
    },
    "baseline_boundary_reproduction": baseline,
    "candidate_baseline_probes": smoke,
    "burst_smoke": burst,
    "burst_reproduction": burst_repro,
    "bounded_serial_contract": {
        "documented_max_single_host_write_bytes": 1024,
        "documented_min_chunk_delay_s": 0.05,
        "cause": (
            "Host-side VZ FileHandle serial attachment truncates/drops bytes "
            "beyond 1024 B in a single host write. Guest RX descriptor/FIFO "
            "enlargement experiments (16x1024 B descriptors = 16 KiB ring; "
            "16x2048 B = 32 KiB ring; 64x64 B descriptors = 4 KiB ring) left "
            "the 1024/1025 B cliff unchanged, so the cause is host serial input "
            "chunking, not the guest fixture read size (4096 B) or RX FIFO. "
            "The unavoidable tail drop was proven at 2048 B: guest received "
            "first 1024 B of the original write + a later 1024 B extra, with "
            "exact SHA a0503562..."),
        "evidence": {
            "raw_reproduction": "logs/burst-reproduction.result.json",
            "raw_single_write_results": {
                "1024": "pass, exact receipt",
                "1025": "fail (no receipt within 3 s)",
                "2048": "fail (only first 1024 B delivered; tail drop proven)",
                "4096": "fail (no receipt within 3 s)",
                "8192": "fail (no receipt within 3 s)",
            },
            "controller_regression": "logs/boundary-regression.result.json",
            "controller_regression_status": boundary["status"],
            "single_passes": ["256", "300", "1024", "1024_repeat"],
            "single_rejections": ["1025", "2048", "4096", "8192"],
            "split_passes": [
                "2048_2x1024", "4096_4x1024", "8192_8x1024",
                "4096_16x256", "8192_chunk300"],
            "pacing_observed": (
                "1000 B chunks: 0/2/5 ms gaps lost data; 10/15/20/30/50 ms "
                "gaps completed with exact SHA. Default 50 ms used for safety."),
        },
        "enforcement": (
            "scripts/serial_driver.py rejects any single send() >1024 B with "
            "HostWriteTooLarge before writing to the VM; send(..., chunked=True) "
            "splits into <=1024 B chunks and requires chunk_delay >= 0.05 s. "
            "Over-limit writes therefore neither corrupt the guest nor hang the "
            "fixture/VM. Fixture and kernel are unchanged from the gate, so the "
            "prior 12,000-write sustained gate remains valid and is matched by "
            "logs/final-component-gate-match.json."),
        "regression_script": "scripts/serial_boundary_regression.py",
        "reproduction_script": "scripts/burst_reproduction.py",
        "gate_script_guard": "scripts/sustained_gate.py rejects planned writes >1024 B",
    },
    "final_component_gate_match": comp,
    "sustained_gate": gate,
    "gate_independent_verification": indep,
    "residual_issues": [
        "Bounded serial single-write contract: a single host write >1024 B is silently truncated/dropped by the host VZ FileHandle serial attachment on macOS 27.3 (raw reproduction: 1024 B passes; 1025, 2048, 4096 and 8192 B fail; 2048 B tail drop proven by SHA). Guest RX descriptor/queue enlargement (16x1024 B, 16x2048 B, 64x64 B) did not move the 1024 B cliff, so an in-guest fix is not possible for a single >1024 B write. The controller now rejects >1024 B single writes before transmission and performs larger transfers as <=1024 B chunks with >=0.05 s spacing; regression passes single 256/300/1024 B, rejects 1025/2048/4096/8192 B cleanly, and passes split 2048/4096/8192 B with exact digests.",
        "Candidate image uses a 32 MiB HFS+ RAM root (baseline tree + gate fixture); root contents are ephemeral per boot and image SHA-256 stayed unchanged across boots while EFI vars mutated as expected.",
        "Candidate kernel banner timestamp still reads Tue Dec 15 19:38:06 EST 2026; kernel binary is bit-identical to the gate kernel and contains the new rx-buf-pa path, but version.c was not regenerated during the isolated make.",
        "Sustained gate was not rerun because kernel, fixture, source and image are bit-identical to the passing gate components (logs/final-component-gate-match.json verifies every component hash); only controller/evidence scripts changed and added the bounded write guard.",
        "Sustained gate itself exercised 12,000 writes (11,976 x 100 B, 24 x 300 B); boundary regression extends verified single-write coverage to 1024 B and split coverage to 8 KiB.",
        "No IRQ path exists (has_irq=false); verification covers only the polled serial_keyboard_poll path.",
        "Known latent issue not changed (out of scope): vz_serial_setup() sets vz_rx_seen = vz_rx_used->idx, which could skip descriptors consumed between loader init and XNU setup.",
        "Loader binary was rebuilt from unchanged canonical loader.c; its hash differs from the canonical image loader (build timestamp/identity), so the candidate image is not byte-identical to the canonical image even apart from kernel/root.",
        "SHA-256 guest verification uses the pinned BearSSL SHA-2 core compiled into the disposable fixture; no guest sha256sum/cksum utility was added to the root tree.",
        "Split chunks must be paced; 0/2/5 ms gaps between 1024 B chunks coalesced and lost data, while 10/20/30/50 ms completed. The controller requires >=50 ms spacing; callers bypassing serial_driver.py send() are outside the enforced contract.",
    ],
    "proposed_integration": {
        "commit_subject": "xnu: fix VZGENERIC virtio-console RX repost PA and FIFO overflow",
        "patch_list_in_order": [
            "0001-pe_serial-rx-repost-pa.patch",
            "0002-pe_serial-rx-fifo-no-drop.patch",
        ],
        "files": ["xnu/pexpert/arm/pe_serial.c"],
        "notes": "Apply to pinned XNU source; no loader change required (loader already emits rx-buf-pa). 0001 fixes descriptor repost VA->PA; 0002 leaves an over-capacity used entry pending instead of dropping bytes from the 256-byte RX FIFO. Host-side single-write contract is bounded at 1024 B and enforced by the controller/evidence scripts, not by a kernel change.",
    },
    "artifacts": {
        "report": "REPORT.md",
        "results": "results.json",
        "sha256_manifest": "SHA256SUMS",
        "patches_dir": "patches/",
        "scripts_dir": "scripts/",
        "logs_dir": "logs/",
        "raw_gate_logs": [
            "logs/gate.serial.raw",
            "logs/gate.serial.events.jsonl",
            "logs/gate.writes.jsonl",
            "logs/gate.vzprobe.stderr",
            "logs/gate.result.json",
        ],
        "boundary_logs": [
            "logs/boundary-regression.result.json",
            "logs/boundary-regression.raw",
            "logs/boundary-regression.events.jsonl",
            "logs/burst-reproduction.result.json",
            "logs/final-component-gate-match.json",
        ],
    },
}
with open(os.path.join(BASE, "results.json"), "w") as f:
    json.dump(res, f, indent=2)
print("wrote results.json", os.path.getsize(os.path.join(BASE, "results.json")))
