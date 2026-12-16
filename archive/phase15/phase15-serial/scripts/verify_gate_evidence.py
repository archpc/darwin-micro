#!/usr/bin/env python3
"""Independent post-gate verification and statistics from preserved evidence."""
import hashlib
import json
import os
import subprocess

BASE = "/Users/sein/Code/phase15-serial"
gate = json.load(open(os.path.join(BASE, "logs/gate.result.json")))
pattern_path = os.path.join(BASE, "work/gate/expected-stream.bin")
pattern = open(pattern_path, "rb").read()
host_sha = hashlib.sha256(pattern).hexdigest()
out = {"gate_status": gate["status"], "pattern_bytes_file": len(pattern),
       "pattern_sha256_python": host_sha,
       "pattern_sha256_shasum": subprocess.check_output(
           ["shasum", "-a", "256", pattern_path], text=True).split()[0],
       "guest_stream_sha256": gate["receipt"]["stream_sha256"],
       "guest_file_sha256": gate["receipt"]["file_sha256"],
       "files_match_host": (host_sha == gate["receipt"]["stream_sha256"] ==
                            gate["receipt"]["file_sha256"] == gate["plan"]["expected_sha256"])}
# Analyze write log
writes = []
with open(os.path.join(BASE, "logs/gate.writes.jsonl")) as f:
    for line in f:
        if line.strip():
            writes.append(json.loads(line))
out["write_log_entries"] = len(writes)
out["write_indices_contiguous"] = all(w["i"] == idx for idx, w in enumerate(writes))
out["write_sizes_sum"] = sum(w["size"] for w in writes)
out["write_size_min"] = min(w["size"] for w in writes)
out["write_size_max"] = max(w["size"] for w in writes)
out["sizes_100"] = sum(1 for w in writes if w["size"] == 100)
out["sizes_300"] = sum(1 for w in writes if w["size"] == 300)
out["t_first_write_wall"] = writes[0]["wall_utc"]
out["t_last_write_wall"] = writes[-1]["wall_utc"]
out["span_first_to_last_s"] = round(writes[-1]["t_since_first_s"] - writes[0]["t_since_first_s"], 6)
out["max_send_lag_s"] = max(w["lag_s"] for w in writes)
out["max_write_call_s"] = max(w["write_s"] for w in writes)
out["nonzero_lag_writes"] = sum(1 for w in writes if w["lag_s"] > 0.001)
# Check raw serial log markers
raw = open(os.path.join(BASE, "logs/gate.serial.raw"), "rb").read()
out["raw_has_ready"] = b"GATE_FIXTURE_READY" in raw
out["raw_has_done"] = b"GATE_FIXTURE_DONE" in raw
out["raw_has_result"] = b"GATE_FIXTURE_RESULT" in raw
out["raw_has_post_gate_ok"] = b"POST_GATE_OK" in raw
out["raw_bytes"] = len(raw)
# Image and hashes
img = os.path.join(BASE, "work/candidate-image/darwin-mu-vz.img")
out["candidate_image_sha256_now"] = hashlib.sha256(open(img, "rb").read()).hexdigest()
out["gate_disk_img_after_sha256"] = gate["image_after_sha256"]
out["gate_image_unchanged"] = gate["image_unchanged"]
out["all_checks_pass"] = gate["status"] == "pass" and all(gate["checks"].values())
print(json.dumps(out, indent=2))
