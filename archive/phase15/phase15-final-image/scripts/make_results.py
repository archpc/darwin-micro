#!/usr/bin/env python3
"""Aggregate measured evidence from the Phase 1.5 consolidated workspace into results.json."""
import hashlib, json, pathlib, statistics

W = pathlib.Path("/Users/sein/Code/phase15-final-image")
DM = pathlib.Path("/Users/sein/Code/darwin-micro")
def load(p): return json.loads(pathlib.Path(p).read_text())
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()
def info(p):
    p = pathlib.Path(p)
    return {"path": str(p), "bytes": p.stat().st_size, "sha256": sha(p)}

R = {"phase": "1.5-consolidated-image", "workspace": str(W), "host": "macOS 27.3 arm64 (26C62), clang 21.0.0, LLD 23.1.7, Python 3.9.6"}
R["canonical_image"] = info(DM / "build/darwin-mu-vz.img")
R["rollback"] = {"image": info(DM / "build/rollback/darwin-mu-vz-a0ad856.img"),
                 "tag": "rollback-pre-phase15-a0ad856"}

tree = W / "artifacts/root-tree"
R["components"] = {
    "tmux": info(tree / "opt/homebrew/bin/tmux"),
    "d9": info(tree / "usr/libexec/d9"),
    "d9_workflow_script": info(tree / "usr/libexec/d9-guest-workflow.sh"),
    "serial_gate_fixture": info(tree / "usr/libexec/serial-gate-fixture"),
    "root_tree": {"path": str(tree), "entries": load(W / "artifacts/build1/logs/tree.manifest.summary.json")["entries"]},
    "d9_symbols": {"audit": str(W / "evidence/d9-symbol-audit.txt"),
                   "external": 29, "resolved": 29, "missing": 0},
}

builds = {}
for b in ("build1", "build2", "build3-mtime"):
    h = {}
    for line in (W / f"artifacts/{b}/logs/hashes.txt").read_text().splitlines():
        k, v = line.split()
        h[k] = v
    builds[b] = h
R["determinism"] = {
    "builds": builds,
    "all_builds_identical": builds["build1"] == builds["build2"] == builds["build3-mtime"],
    "manifests_equal": (W / "evidence/manifests.sha256").read_text(),
    "root_hfs": info(W / "artifacts/build1/root.hfs"),
    "esp_img": info(W / "artifacts/build1/esp.img"),
}

vi = load(W / "evidence/build1/validate-image.txt")
vh = load(W / "evidence/build1/validate-host.json")
me = load(W / "evidence/build1/mode-equality.json")
R["validation"] = {
    "check_esp": (W / "evidence/build1/check-esp.txt").read_text().strip(),
    "validate_image": {"checks_total": vi["checks_total"], "checks_failed": vi["checks_failed"],
                       "all_pass": vi["all_pass"], "problems": vi["problems"]},
    "mode_equality": {k: me[k] for k in ("entries_equal", "tree_entries", "hfs_entries",
                                         "sticky_modes_equal", "sticky_entries", "entry_diffs")},
    "validate_host": {"all_pass": vh["all_pass"], "problems": vh["problems"],
                      "fsck_msdos": vh["result"]["fsck_msdos"],
                      "image_unchanged": vh["result"]["image_unchanged"],
                      "hfs_unchanged": vh["result"]["hfs_unchanged"],
                      "hfs_tree_diff": vh["result"]["hfs_tree_diff"]},
}

bs = load(W / "evidence/boot-suite/results.json")
bt = load(W / "evidence/boot-suite/timed.json")
R["boot_suite"] = {"passed": bs["passed"], "total": bs["total"], "all_pass": bs["suite_all_pass"],
                   "timed_seconds": bt["samples_seconds"],
                   "timed_mean_seconds": statistics.mean(bt["samples_seconds"]),
                   "timed_all_pass": bt["all_pass"]}

def simple_summary(p, extra_keys=()):
    r = load(p)
    out = {"all_pass": r.get("all_pass"), "checks": r.get("checks")}
    for k in extra_keys:
        if k in r: out[k] = r[k]
    return out

R["shell"] = simple_summary(W / "evidence/shell/results.json", ("boot_to_prompt_s", "image_unchanged"))
tm = load(W / "evidence/tmux/results.json")
R["tmux"] = {"all_pass": tm["all_pass"], "checks": tm["checks"],
             "foreground_durations_s": [t["dur"] for t in tm["tests"] if t["name"].startswith("foreground_new_session")],
             "jobs_out": tm.get("jobs_out"), "background_jobs_out": tm.get("background_jobs_out"),
             "panes_out": tm.get("panes_out"), "capture_out": tm.get("capture_out"),
             "images_unchanged": tm.get("image_unchanged"),
             "direct_serial_attach_observed": tm.get("direct_serial_attach_observed")}
pty = load(W / "evidence/pty/results.json")
R["pty_derived_test_image"] = {"all_pass": pty["all_pass"], "checks": pty["checks"],
                               "image_sha256": pty["image_sha256"], "note": pty["note"]}
d9 = load(W / "evidence/d9/results.json")
R["d9"] = {"all_pass": d9["all_pass"], "checks": d9["checks"], "rc": d9["rc"],
           "timeout": d9["timeout"], "dur": d9["dur"], "boot_to_prompt_s": d9["boot_to_prompt_s"],
           "image_unchanged": d9["image_unchanged"], "raw_serial": str(W / "evidence/d9/workflow.raw")}

gate_path = W / "logs/sustained-gate.result.json"
if gate_path.exists():
    g = load(gate_path)
    writes = [json.loads(l) for l in (W / "logs/sustained-gate.writes.jsonl").read_text().splitlines() if l.strip()]
    gaps = [b["t_mono_abs"] - a["t_mono_abs"] for a, b in zip(writes, writes[1:])]
    sizes = [w["size"] for w in writes]
    # Independent expected stream digest from the documented formula.
    def pattern_byte(i): return (i * 73 + (i >> 8) * 29 + 17) & 0xff
    total = sum(sizes)
    indep = hashlib.sha256(bytes(pattern_byte(i) for i in range(total))).hexdigest()
    G = {
        "status": g.get("status"), "checks": g.get("checks"), "failures": g.get("failures"),
        "writes_sent": g.get("writes_sent"), "bytes_sent": g.get("bytes_sent"),
        "first_write_to_receipt_s": g.get("first_write_to_receipt_s"),
        "first_write_to_post_gate_s": g.get("first_write_to_post_gate_s"),
        "vm_elapsed_s": g.get("vm_elapsed_s"), "send_elapsed_s": g.get("send_elapsed_s"),
        "receipt": g.get("receipt"), "expected_stream_sha256": g.get("plan", {}).get("expected_sha256"),
        "expected_stream_sha256_independent": indep,
        "image_unchanged": g.get("image_unchanged"),
        "image_src_sha256": g.get("host_info", {}).get("image_src_sha256"),
        "image_before_sha256": g.get("host_info", {}).get("image_before_sha256"),
        "image_after_sha256": g.get("image_after_sha256"),
        "write_sizes": {"min": min(sizes), "max": max(sizes), "distinct": sorted(set(sizes)),
                        "all_le_1024": max(sizes) <= 1024},
        "inter_write_gap_s": {"min": min(gaps), "median": statistics.median(gaps),
                              "max": max(gaps), "all_ge_50ms": min(gaps) >= 0.05},
        "planned_interval_s": g.get("plan", {}).get("pacing_interval_s"),
        "raw_serial": str(W / "logs/sustained-gate.serial.raw"),
        "writes_log": str(W / "logs/sustained-gate.writes.jsonl"),
        "result_json": str(gate_path),
    }
    R["sustained_gate"] = G
else:
    R["sustained_gate"] = {"status": "not_complete_at_results_generation"}

R["human_acceptance"] = {"performed": False, "procedure": str(DM / "docs/human-acceptance-phase15.md"),
                         "helper": str(DM / "scripts/human-acceptance-phase15.sh")}
R["evidence_dir"] = str(W / "evidence")
R["logs_dir"] = str(W / "logs")

(W / "results.json").write_text(json.dumps(R, indent=2) + "\n")
print(json.dumps({"determinism": R["determinism"]["all_builds_identical"],
                  "gate_status": R["sustained_gate"].get("status"),
                  "gate_checks": R["sustained_gate"].get("checks"),
                  "gate_gap": R["sustained_gate"].get("inter_write_gap_s"),
                  "gate_sizes": R["sustained_gate"].get("write_sizes"),
                  "gate_indep": R["sustained_gate"].get("expected_stream_sha256_independent"),
                  "gate_expected": R["sustained_gate"].get("expected_stream_sha256")}, indent=2))
