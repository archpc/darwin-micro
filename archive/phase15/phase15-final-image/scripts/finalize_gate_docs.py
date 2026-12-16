#!/usr/bin/env python3
"""Fill gate placeholders in workspace/canonical docs from the measured gate result."""
import json, pathlib, statistics

W = pathlib.Path("/Users/sein/Code/phase15-final-image")
g = json.loads((W / "logs/sustained-gate.result.json").read_text())
assert g["status"] == "pass", g.get("failures") or g.get("status")
assert all(g["checks"].values()), g.get("failures")
ws = [json.loads(l) for l in (W / "logs/sustained-gate.writes.jsonl").read_text().splitlines() if l.strip()]
gaps = [b["t_mono_abs"] - a["t_mono_abs"] for a, b in zip(ws, ws[1:])]
sizes = [w["size"] for w in ws]
min_gap, med_gap, max_gap = min(gaps), statistics.median(gaps), max(gaps)
r = g["receipt"]
first_post = g["first_write_to_post_gate_s"]
first_receipt = g["first_write_to_receipt_s"]
stream_sha = r["stream_sha256"]
file_sha = r["file_sha256"]
expected = g["plan"]["expected_sha256"]
assert stream_sha == file_sha == expected, (stream_sha, file_sha, expected)
assert g["image_unchanged"] and g["image_after_sha256"] == g["host_info"]["image_before_sha256"]

summary = (f"status **{g['status']}** — {g['writes_sent']:,} writes, "
           f"{g['bytes_sent']:,} host→guest bytes, {first_post:.3f} s first-write→post-gate "
           f"(receipt at {first_receipt:.3f} s), min actual write gap {min_gap:.6f} s, "
           f"exact stream/re-read file SHA-256 `{stream_sha}` (received=expected="
           f"{r['received']}, write_errors={r['write_errors']}, read_errors={r['read_errors']})")

section = f"""Command (workspace-local copy of the Phase 1.5 gate script with an explicit
actual-gap floor added; one VM; disposable image and fresh vars copies):

```sh
cd /Users/sein/Code/phase15-final-image
python3 scripts/sustained_gate.py --run-name sustained-gate \\
  --image /Users/sein/Code/darwin-micro/build/darwin-mu-vz.img \\
  --writes 12000 --interval 0.16 --burst-every 500 --burst-size 300 \\
  --base-size 100 --lifetime 2400 --min-gap 0.05
```

Result: **{g['status']}**, all {len(g['checks'])} checks true.

| Measurement | Value |
|---|---|
| Host writes sent | {g['writes_sent']:,} |
| Host→guest bytes sent | {g['bytes_sent']:,} |
| Write sizes | {min(sizes)} B, with {max(sizes)} B every 500th write; max {max(sizes)} B (≤1,024 B) |
| Actual inter-write gap | min **{min_gap:.6f} s**, median {med_gap:.6f} s, max {max_gap:.6f} s (all ≥0.05 s) |
| First write → fixture receipt | {first_receipt:.3f} s |
| First write → post-gate shell healthy | **{first_post:.3f} s** (>1,800 s) |
| VM elapsed (spawn → end) | {g['vm_elapsed_s']:.3f} s |
| Guest receipt | `received={r['received']} expected={r['expected']} file_bytes={r['file_bytes']} write_errors={r['write_errors']} read_errors={r['read_errors']} termios_ok={r['termios_ok']}` |
| Stream SHA-256 | `{stream_sha}` |
| Re-read `/tmp/gate-received.bin` SHA-256 | `{file_sha}` |
| Host-computed expected SHA-256 | `{expected}` |
| Post-gate command / prompt return | `post_gate_command_ok={g['post_gate_command_ok']}` |
| Disposable image unchanged | true (before/after `{g['image_after_sha256']}`) |
| Fixture / raw logs | `logs/sustained-gate.serial.raw`, `logs/sustained-gate.serial.events.jsonl`, `logs/sustained-gate.writes.jsonl` |

The submitted stream is deterministic (`byte(i) = (i*73 + (i>>8)*29 + 17) & 0xff`)
and the receipt's stream and re-read-file digests both equal the host's
independently computed digest `{expected}`; zero guest read/write errors and
termios_ok=1. The post-gate `echo POST_GATE_OK` command returned to the shell
prompt.

An initial attempt with the inherited catch-up schedule was stopped after
about 2,100 writes because a delayed write was followed by a catch-up write
with only a 0.0105 s actual gap, violating the ≥50 ms spacing requirement. That
run was not counted and is preserved under
`logs/sustained-gate-aborted-pregap/`; the rerun above hard-enforces a ≥0.05 s
gap between actual host writes (and still 0.16 s planned pacing)."""

report = f"""Command (workspace copy of the gate script with enforced actual gap):

```sh
python3 scripts/sustained_gate.py --run-name sustained-gate \\
  --image /Users/sein/Code/darwin-micro/build/darwin-mu-vz.img \\
  --writes 12000 --interval 0.16 --burst-every 500 --burst-size 300 \\
  --base-size 100 --lifetime 2400 --min-gap 0.05
```

Result: **{g['status']}** (all checks true) in one VM with disposable image and
fresh vars copies: {g['writes_sent']:,} writes, {g['bytes_sent']:,} bytes,
write sizes {min(sizes)} B / {max(sizes)} B every 500th (max ≤1,024 B), actual
inter-write gap min {min_gap:.6f} s (median {med_gap:.6f} s, max {max_gap:.6f} s),
first write → receipt {first_receipt:.3f} s, first write → post-gate command
{first_post:.3f} s (>1,800 s), VM elapsed {g['vm_elapsed_s']:.3f} s. Receipt:
received={r['received']} expected={r['expected']} file_bytes={r['file_bytes']}
write_errors={r['write_errors']} read_errors={r['read_errors']}
termios_ok={r['termios_ok']}; stream and re-read file SHA-256 both
`{stream_sha}` match the independent expected digest `{expected}`. Disposable
image unchanged ({g['image_after_sha256']}). Raw logs:
`logs/sustained-gate.serial.raw`, `.serial.events.jsonl`, `.writes.jsonl`.

A first attempt was aborted after ~2,100 writes when the inherited catch-up
schedule produced a 0.0105 s actual gap between two writes; logs are preserved
in `logs/sustained-gate-aborted-pregap/` and excluded from the result. The
rerun above adds a hard ≥0.05 s actual-gap floor."""

for p in (W / "docs/phase15-consolidated-image.md", W / "REPORT.md"):
    s = p.read_text()
    s = s.replace("@@GATE_SUMMARY@@", summary).replace("@@GATE_SECTION@@", section).replace("@@GATE_REPORT@@", report)
    assert "@@" not in s, p
    p.write_text(s)
print("filled docs; gate", g["status"], g["writes_sent"], g["bytes_sent"], first_receipt, first_post, min_gap, stream_sha)
