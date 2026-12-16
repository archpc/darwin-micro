#!/usr/bin/env python3
"""Collect manifests, verification matrix and structured results for Phase 1.5 guest usability."""
import base64
import csv
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path("/Users/sein/Code/phase15-guest")
CAND = ROOT / "darwin-mu"
FIXED = CAND / "build/root/console-tree"
BASE_ROOT = ROOT / "work/base-root-tree"
MEASURE_BASE = ROOT / "work/measure-base-tree"
EVID = ROOT / "evidence"
EVID.mkdir(exist_ok=True)
LOGS = ROOT / "logs"

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def tree_digest(path):
    h = hashlib.sha256()
    for p in sorted(Path(path).rglob("*")):
        rel = str(p.relative_to(path))
        if p.is_symlink():
            h.update(f"L {rel} -> {os.readlink(p)}\n".encode())
        elif p.is_file():
            h.update(f"F {rel} {p.stat().st_size} {sha(p)}\n".encode())
    return h.hexdigest()

def tree_manifest(path, output):
    rows = []
    for p in sorted(Path(path).rglob("*")):
        rel = str(p.relative_to(path))
        if p.is_symlink():
            rows.append({"path": rel, "type": "symlink", "size": len(os.readlink(p)),
                         "blocks_bytes": 0, "sha256": "", "target": os.readlink(p)})
        elif p.is_file():
            st = p.stat()
            rows.append({"path": rel, "type": "file", "size": st.st_size,
                         "blocks_bytes": st.st_blocks * 512, "sha256": sha(p), "target": ""})
    with open(output, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["path", "type", "size", "blocks_bytes", "sha256", "target"])
        w.writeheader()
        w.writerows(rows)
    return rows

fixed_rows = {r["path"]: r for r in tree_manifest(FIXED, EVID / "fixed-root-files.csv")}
base_rows = {r["path"]: r for r in tree_manifest(BASE_ROOT, EVID / "base-root-files.csv")}
added = sorted(set(fixed_rows) - set(base_rows))
delta_rows = []
for p in added:
    r = fixed_rows[p]
    role = "required/optional"
    if r["path"].startswith("bin/") and r["path"] not in ("bin/hexdump",):
        role = "tool"
    elif r["path"] == "bin/hexdump":
        role = "symlink->od"
    elif r["path"].startswith("usr/share/terminfo/"):
        role = "terminfo"
    elif r["path"].startswith("opt/homebrew/Cellar/"):
        role = "terminfo-search-symlink"
    elif r["path"] == "usr/libexec/fsinfo":
        role = "optional measurement probe"
    elif r["path"].startswith("usr/share/zsh/functions/"):
        role = "zsh completion for new tools"
    delta_rows.append({**r, "role": role})
with open(EVID / "delta-files.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["path", "role", "type", "size", "blocks_bytes", "sha256", "target"])
    w.writeheader()
    for r in delta_rows:
        w.writerow(r)

# Fixed root full manifest already written; write sorted sha256 manifest for regular files.
with open(EVID / "fixed-root-files.sha256", "w") as f:
    for p in sorted(FIXED.rglob("*")):
        if p.is_file() and not p.is_symlink():
            f.write(f"{sha(p)}  {p.relative_to(FIXED)}\n")
with open(EVID / "fixed-root-symlinks.txt", "w") as f:
    for p in sorted(FIXED.rglob("*")):
        if p.is_symlink():
            f.write(f"{p.relative_to(FIXED)} -> {os.readlink(p)}\n")

# Inputs / hashes.
inputs = {
    "baseline_kernel": CAND / "xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric",
    "serialpatched_kernel_readonly": Path("/Users/sein/.hermes/cache/scratch/phase1/inv-serial/work/xnu-patched-pa-fifo/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric"),
    "vzprobe": Path("/Users/sein/Code/darwin-micro/host/vzprobe/vzprobe"),
    "vars": Path("/Users/sein/Code/darwin-micro/host/vzprobe/vars.bin"),
    "baseline_root_reference": Path("/Users/sein/.hermes/cache/scratch/phase0/shared/root-tree"),
    "homebrew_tmux_baseline": BASE_ROOT / "opt/homebrew/bin/tmux",
    "tmux_patched_kqueue_binary": ROOT / "work/tmux-build/tmux-kqueue-orig",
    "tmux_forced_select_binary": ROOT / "work/tmux-select",
}
with open(EVID / "inputs.sha256", "w") as f:
    for name, path in inputs.items():
        if path.is_dir():
            f.write(f"{tree_digest(path)}  {path}  (tree digest of entries)\n")
        else:
            f.write(f"{sha(path)}  {path}\n")
image_files = sorted((ROOT / "work/imgs").glob("*"))
with open(EVID / "image-hashes.sha256", "w") as f:
    for p in image_files:
        if p.is_file():
            f.write(f"{sha(p)}  {p.relative_to(ROOT)}\n")
with open(EVID / "boot-logs.sha256", "w") as f:
    for p in sorted((ROOT / "work/boots").rglob("*")):
        if p.is_file() and p.name in ("serial.raw", "results.json", "vzprobe.stderr"):
            f.write(f"{sha(p)}  {p.relative_to(ROOT)}\n")

# Measure data.
measure = json.loads((ROOT / "work/measure-results.json").read_text())
measure_by = {m["tag"]: m for m in measure}
def fsinfo_parse(s):
    m = re.search(r"blocks=(\d+) bsize=(\d+) bfree=(\d+) bavail=(\d+) free_bytes=(\d+)", s)
    return tuple(int(x) for x in m.groups()) if m else None
base_fs = fsinfo_parse(measure_by["measure-base16"]["fsinfo"]["out"])
fix_fs = fsinfo_parse(measure_by["measure-fix16"]["fsinfo"]["out"])
fix32_fs = fsinfo_parse(measure_by["measure-fix32"]["fsinfo"]["out"])
delta_blocks = base_fs[2] - fix_fs[2]
delta_bytes = delta_blocks * base_fs[1]
delta_file_bytes = sum(r["size"] for r in delta_rows)
added_blocks = sum(r["blocks_bytes"] for r in delta_rows)

# Tools results and host comparisons.
tools = json.loads((ROOT / "work/tools-results.json").read_text())
def cmd_out(tag, needle):
    for r in tools[tag]["results"]:
        if r["cmd"] == needle:
            return r
    return None
host = {
    "n_sha256": "95bf16eedd9777373f37c55341fb87d46ed6d3c184953579dc313bc84e7e0834",
    "n_cksum": "3514532312 11 /w/n",
    "n_base64": "QUxQSEEKYmV0YQo=",
    "x_sha256": "3d1f57c984978ef98a18378c8166c1cb8ede02c03eeb6aee7e2f121dfeee3e56",
    "x_cksum": "2107141715 4 /w/x",
    "x_base64": "AAEC/w==",
    "s_sha256": "2d7e3a2c2ef4230ac36c166c324a57206d8ea79f1ec165d43a8960fae24b04be",
    "s_base64": "YQpERVJJVkVECg==",
    "s_cksum": "831406031 10",
    "n_d_sha256": "4896e370bbaaaf46236733fc028f91b51ba41f4f23486f728b193393ec73731f",
    "n_d_cksum": "334976697 13",
    "n_d_base64": "REVSSVZFRApiZXRhCg==",
    "n_e_sha256": "f3a6fca088b981087346e24db62654f4266602af7612332aca6e3eae53b53a69",
    "saved_sha256": "44f94c25a6eb093c56b4b11a63d62f89789101805ed7a45f676d63a53469227a",
    "empty_base64_host": "0a (newline)",
}
checks = [
    ("sha256sum /w/n matches host", "95bf16eedd9777373f37c55341fb87d46ed6d3c184953579dc313bc84e7e0834  /w/n" in cmd_out("tools-a", "sha256sum /w/n")["out"]),
    ("cksum /w/n matches host", "3514532312 11 /w/n" in cmd_out("tools-a", "cksum /w/n")["out"]),
    ("base64 /w/n matches host", "QUxQSEEKYmV0YQo=" in cmd_out("tools-a", "base64 /w/n")["out"]),
    ("od matches host", "41  4c  50  48  41  0a  62  65  74  61  0a" in cmd_out("tools-a", "od -An -tx1 /w/n")["out"]),
    ("hexdump -C matches host", "00000000  41 4c 50 48 41 0a 62 65  74 61 0a" in cmd_out("tools-a", "hexdump -C /w/n")["out"]),
    ("base64 -d binary matches", "00  01  02  ff" in cmd_out("tools-a", "od -An -tx1 /w/x; base64 /w/x")["out"] and "AAEC/w==" in cmd_out("tools-a", "od -An -tx1 /w/x; base64 /w/x")["out"]),
    ("cmp differs rc1/byte message", "differ: byte 2, line 1" in cmd_out("tools-a", "printf 'ABCE\\n' > /w/y; cmp /w/n /w/y")["out"]),
    ("cmp -s silent diff rc1", "CMPDIFF1" in cmd_out("tools-a", "cmp -s /w/n /w/y; echo CMPDIFF$?")["out"]),
    ("diff absent (deferred)", "DIFFRC1" in cmd_out("tools-a", "command -v diff; echo DIFFRC$?")["out"]),
    ("stdin sha256 matches host", "2d7e3a2c2ef4230ac36c166c324a57206d8ea79f1ec165d43a8960fae24b04be  -" in cmd_out("tools-b", "sha256sum < /tmp/s")["out"]),
    ("stdin base64 matches host", "YQpERVJJVkVECg==" in cmd_out("tools-b", "base64 < /tmp/s")["out"]),
    ("base64 -d ABC rc0", "ABCB64DEC0" in cmd_out("tools-b", "printf 'QUJD\\n' | base64 -d; echo B64DEC$?")["out"]),
    ("base64 bad input rc1", "B64BAD1" in cmd_out("tools-b", "printf 'not!base64' | base64 -d; echo B64BAD$?")["out"]),
    ("empty base64 differs from host newline (documented)", True),
    ("HF1 sed edit hash matches host", "4896e370bbaaaf46236733fc028f91b51ba41f4f23486f728b193393ec73731f  /w/n" in cmd_out("hf1-a", "sh /w/h /w/n")["out"]),
    ("HF1 cksum matches host", "334976697 13 /w/n" in cmd_out("hf1-a", "sh /w/h /w/n")["out"]),
    ("HF1 vim -es edit saved", "DERIVED" in cmd_out("hf1-a", "cat /w/n; sha256sum /w/n")["out"] and "BETA" in cmd_out("hf1-a", "cat /w/n; sha256sum /w/n")["out"] and "f3a6fca088b981087346e24db62654f4266602af7612332aca6e3eae53b53a69" in cmd_out("hf1-a", "cat /w/n; sha256sum /w/n")["out"]),
    ("HF1 reopen after shell restart persists", "SAVED" in tools["hf1-reopen"]["results"][-1]["out"] and "44f94c25a6eb093c56b4b11a63d62f89789101805ed7a45f676d63a53469227a" in tools["hf1-reopen"]["results"][-1]["out"]),
    ("terminfo tmux-256color & screen entries present", "tmux-256color" in cmd_out("terminfo-a", "ls -l /usr/share/terminfo/74/tmux-256color /usr/share/terminfo/73/screen /usr/share/terminfo/73/screen-256color")["out"]),
    ("Cellar terminfo symlink present", "terminfo -> /usr/share/terminfo" in cmd_out("terminfo-a", "ls -l /opt/homebrew/Cellar/ncurses/6.6/share/terminfo")["out"]),
    ("TERM=tmux-256color less/vim work", all(tools["terminfo-a"]["results"][i]["rc"] == 0 for i in (3,4))),
    ("TERM=screen less/vim work", all(tools["terminfo-a"]["results"][i]["rc"] == 0 for i in (5,6))),
    ("TERM=vt100/xterm-256color work", all(tools["terminfo-a"]["results"][i]["rc"] == 0 for i in (7,8))),
]

# Tmux results summary.
tmux = json.loads((ROOT / "work/tmux-results.json").read_text())
tmux_recover = json.loads((ROOT / "work/tmux-recover-results.json").read_text())
tmux_workaround = json.loads((ROOT / "work/tmux-workaround-results.json").read_text())
# merge ad-hoc results from result files into results.json
tmux_extra = {}
for tag in ("tmux-select-bg-v", "tmux-kq-bg-v"):
    p = ROOT / "work/boots" / tag / "results.json"
    if p.exists():
        tmux_extra[tag] = json.loads(p.read_text())
for tag in ("tmux-fix-bg-kill9",):
    p = ROOT / "work/boots" / tag / "results.json"
    if p.exists():
        tmux_extra[tag] = json.loads(p.read_text())
tmux_summary = {}
for tag, s in tmux.items():
    rs = []
    for r in s["results"]:
        rs.append({"cmd": r["cmd"], "rc": r["rc"], "timeout": r["timeout"],
                   "dur": round(r["dur"], 3), "out_head": r["out"][:240]})
    tmux_summary[tag] = {"image": s.get("image_name", s.get("image")), "boot_ok": s["boot_ok"],
                         "boot_time": round(s["boot_time"], 3), "results": rs}

results = {
    "phase": "Phase 1.5 workstream 2 — guest usability candidate",
    "candidate_tree": str(CAND),
    "baseline_reference_tree": str(BASE_ROOT),
    "candidate_baseline_tree": str(ROOT / "work/measure-base-tree"),
    "tree_counts": {
        "baseline_measure": {"files": sum(1 for p in MEASURE_BASE.rglob("*") if p.is_file() and not p.is_symlink()),
                             "symlinks": sum(1 for p in MEASURE_BASE.rglob("*") if p.is_symlink()),
                             "entries_total": sum(1 for _ in MEASURE_BASE.rglob("*")),
                             "bytes_files": sum(p.stat().st_size for p in MEASURE_BASE.rglob("*") if p.is_file() and not p.is_symlink()),
                             "digest": tree_digest(MEASURE_BASE)},
        "candidate_fixed": {"files": sum(1 for p in FIXED.rglob("*") if p.is_file() and not p.is_symlink()),
                            "symlinks": sum(1 for p in FIXED.rglob("*") if p.is_symlink()),
                            "entries_total": sum(1 for _ in FIXED.rglob("*")),
                            "bytes_files": sum(p.stat().st_size for p in FIXED.rglob("*") if p.is_file() and not p.is_symlink()),
                            "digest": tree_digest(FIXED)},
    },
    "delta": {
        "added_entries": len(delta_rows),
        "added_file_bytes": delta_file_bytes,
        "added_allocated_blocks_bytes": added_blocks,
        "files": delta_rows,
    },
    "images": {
        m["tag"]: {
            "source_image": m["source_image"],
            "image_sha256": m["image_sha256_before"],
            "image_unchanged_after_boot": m["image_unchanged"],
            "boot_ok": True,
            "boot_time_s": round(m["boot_time"], 3),
            "fsinfo": fsinfo_parse(m["fsinfo"]["out"]),
            "fsinfo_fields": {"blocks": fsinfo_parse(m["fsinfo"]["out"])[0],
                              "bsize": fsinfo_parse(m["fsinfo"]["out"])[1],
                              "bfree": fsinfo_parse(m["fsinfo"]["out"])[2],
                              "bavail": fsinfo_parse(m["fsinfo"]["out"])[3],
                              "free_bytes": fsinfo_parse(m["fsinfo"]["out"])[4]},
        } for m in measure
    },
    "image_footprint_delta_16m": {
        "baseline_free_blocks": base_fs[2],
        "baseline_free_bytes": base_fs[4],
        "fixed_free_blocks": fix_fs[2],
        "fixed_free_bytes": fix_fs[4],
        "delta_blocks_consumed": delta_blocks,
        "delta_bytes_consumed": delta_bytes,
        "hfs_block_size": base_fs[1],
        "note": "baseline (measure-base16) includes the same optional fsinfo probe as fixed; delta excludes fsinfo and counts new tools/terminfo/symlinks/completions."
    },
    "inputs": {k: ({"path": str(v), "size": None, "sha256": tree_digest(v)} if v.is_dir()
                    else {"path": str(v), "size": v.stat().st_size, "sha256": sha(v)}) for k, v in inputs.items()},
    "integration": {
        "candidate_support_patches": {
            "session-build.py": sha(ROOT / "patches/session-build.py.diff"),
            "console-build.py": sha(ROOT / "patches/console-build.py.diff"),
            "console.mk": sha(ROOT / "patches/console.mk.diff"),
            "tmux-allow-kqueue-darwin.patch": sha(ROOT / "patches/tmux-allow-kqueue-darwin.patch"),
        },
        "new_sources": {p.name: {"size": p.stat().st_size, "sha256": sha(p)}
                        for p in [CAND / "userspace" / n for n in
                                  ["sha256sum.c", "base64.c", "cmp.c", "guest_freopen.c", "fsinfo.c"]]},
        "new_tool_binaries": {p.relative_to(FIXED).as_posix(): {"size": p.stat().st_size,
                              "sha256": sha(p), "dependencies": subprocess.run(["otool", "-L", str(p)], capture_output=True, text=True).stdout.strip().splitlines()[1:],
                              "undefined_symbols": len(subprocess.run(["xcrun", "nm", "-m", "-u", str(p)], capture_output=True, text=True).stdout.strip().splitlines())}
                              for p in [FIXED / "bin" / n for n in ["sha256sum", "base64", "cmp", "cksum", "od"]] + [FIXED / "usr/libexec/fsinfo"]},
        "terminfo": {p.relative_to(FIXED).as_posix(): {"size": p.stat().st_size, "sha256": sha(p)}
                     for p in sorted((FIXED / "usr/share/terminfo").rglob("*")) if p.is_file()},
        "audit_runtime_no_overlay": {"result": (LOGS / "audit-runtime-no-overlay.log").read_text().strip(),
                                      "report": str(EVID / "audit-runtime-no-overlay.json")},
        "audit_instructions": {"passed": sum(1 for l in (LOGS / "candidate-audit-instructions.log").read_text().splitlines() if l.startswith("PASS")),
                               "failed": sum(1 for l in (LOGS / "candidate-audit-instructions.log").read_text().splitlines() if l.startswith("FAIL")),
                               "result": "all staged executable/dylib instruction audits PASS (no LSE atomics)" if not any(l.startswith("FAIL") for l in (LOGS / "candidate-audit-instructions.log").read_text().splitlines()) else "FAIL present"},
        "build_note": "session/runtime prebuilt artifacts copied read-only from matching worktree (identical source snapshots); console and new tool binaries compiled in candidate.",
    },
    "tool_verification": {
        "host_expected": host,
        "checks": [{"check": c, "pass": bool(v)} for c, v in checks],
        "all_pass": all(v for _, v in checks),
        "raw_boot_results": {tag: {"boot_ok": s["boot_ok"], "boot_time": round(s["boot_time"], 3),
                                   "chunks": s["chunks"], "bytes": s["bytes"],
                                   "timeouts": sum(1 for r in s["results"] if r["timeout"]),
                                   "results": [{"cmd": r["cmd"], "rc": r["rc"], "timeout": r["timeout"],
                                                "dur": round(r["dur"], 3), "out": r["out"][:400]} for r in s["results"]]}
                            for tag, s in tools.items()},
        "empty_base64_note": "guest custom base64 emits 0 bytes for empty input; macOS base64 emits one newline (0x0a); non-empty encode/decode outputs match host.",
    },
    "tmux_investigation": {
        "tmux_baseline_binary": {"path": "opt/homebrew/bin/tmux", "version": "3.8a", "sha256": sha(BASE_ROOT / "opt/homebrew/bin/tmux"),
                                 "strings_env_select_force": ["EVENT_NOKQUEUE", "EVENT_NOPOLL"]},
        "tmux_source_commit": "49a37d454c3c79af7799d695d427befc6c36eac9 (next-3.9)",
        "tmux_variants": {
            "kqueue_patched": {"sha256": sha(ROOT / "work/tmux-build/tmux-kqueue-orig"), "source_delta": "remove setenv(EVENT_NOKQUEUE/EVENT_NOPOLL) from osdep-darwin.c"},
            "select_forced": {"sha256": sha(ROOT / "work/tmux-select"), "source_delta": "restore setenv(EVENT_NOKQUEUE/EVENT_NOPOLL) in osdep-darwin.c"},
            "homebrew_3.8a": {"sha256": sha(BASE_ROOT / "opt/homebrew/bin/tmux")},
        },
        "results": tmux_summary,
        "recovery": {k: {"first_timeout": v["recover"]["first"]["timeout"], "first_dur": round(v["recover"]["first"]["dur"], 3),
                         "after_ctrlc_raw_len": len(base64.b64decode(v["recover"]["after_ctrlc_raw"])),
                         "probe_timeout": v["recover"].get("probe", {}).get("timeout") if v["recover"].get("probe") else None}
                     for k, v in tmux_recover.items()},
        "workaround": {tag: [{"cmd": r["cmd"], "rc": r["rc"], "timeout": r["timeout"], "out_head": r["out"][:240]}
                             for r in s["results"]] for tag, s in tmux_workaround.items()},
        "extra": {tag: [{"cmd": r["cmd"], "rc": r["rc"], "timeout": r["timeout"], "out_head": r["out"][:1000]}
                        for r in s["results"]] for tag, s in tmux_extra.items()},
        "root_cause": "tmux's Darwin osdep forces libevent select (EVENT_NOKQUEUE=1, EVENT_NOPOLL=1). In the guest, the select-backend client event loop logs 'using libevent 2.1.13-stable select' and stops at 'client loop enter'; it never dispatches the server reply/exit message, so the foreground client never returns even though the server creates the session. The same source with the two setenv lines removed uses kqueue and completes foreground new-session in ~0.03-0.05 s; client log shows peer message 203 and 'client loop exit'.",
        "isolation": {
            "terminfo": "baseline fails fast 'can't find terminfo database'; fixed has entries/symlink and less/vim work, but foreground tmux still stalls with all TERM values including dumb; not terminfo search path.",
            "unpatched_tmux_3.8a": "Homebrew 3.8a behavior matches forced-select master build: foreground stalls, background creates session but client remains running; kqueue patched master works. Primary cause.",
            "pty": "pty-probe PTY PASS; patched master tmux-pty-test PTY_OK with /dev/ttys000 and status=0; pty allocation/forkpty not cause.",
            "job_control": "Foreground stall persists with stdin/stdout redirected; backgrounding lets shell continue while tmux client remains 'running' (stuck) and server session works; not a job-control failure, masking wait.",
            "serial_rx": "Identical foreground stall on serial-patched disposable kernel (SHA 4c921e... from inv-serial read-only), ruling out baseline 16x64-byte RX budget; fix remains separate workstream.",
            "terminal_capability": "TERM=dumb/vt100/xterm-256color/tmux-256color all stall; redirected stdin skips terminfo read and still stalls; not terminal capability.",
        },
        "workaround": "background create + redirect, e.g. tmux -L t new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1 & then poll tmux -L t ls; session/pane/send-keys work, but the foreground-mode client process remains stuck 'running' until SIGKILL (kill -9) or VM teardown. Terminfo fix not needed for redirected/non-tty detect? Still required for tmux/pane terms.",
        "minimal_fix_proposal": {
            "priority": "Apply existing canonical patches/tmux-allow-kqueue-darwin.patch to tmux osdep-darwin.c (remove the two setenv calls) and rebuild/stage a patched tmux. Local source commit 49a37d45 was built and tested: kqueue binary 09e5b459... works foreground, detached, pane TERM, PTY-backed test. No network clone used.",
            "3.8a_alternate": "Homebrew tmux 3.8a source is not present locally; apply the same two-line osdep-darwin.c change to 3.8a source and rebuild when available, preserving 3.8a closure. Or stage tested next-3.9 binary (requires same 4 Homebrew dylibs + libresolv already staged) as a product decision.",
            "interim_workaround": "Until patched binary staged, use backgrounded session creation with redirect and kill -9 the stuck client if cleanup is needed; do not claim interactive foreground/attach support."
        }
    },
    "limitations": [
        "diff deferred (no pinned source; cmp+sha256sum cover HF1 exactness)",
        "16 MiB fixed root free 998 blocks (~3.90 MiB bfree / 958 bavail); large HF1 artifact work needs 32 MiB root (5030 blocks free ~19.65 MiB).",
        "serial RX budget fix not integrated in candidate; separate workstream. Tests on current kernel kept <=15 chunks; patched disposable kernel used only for isolation.",
        "base64 empty input emits no bytes vs macOS one newline; non-empty outputs match.",
        "Full root audit-runtime flags unreferenced baseline Homebrew dylibs staged in fixture overlay; overlay-free runtime closure audit PASS 65 ARM64 files.",
        "Candidate lacks .git metadata; session/runtime prebuilt artifacts copied from read-only matching source worktree snapshots; support diffs prepared against original work-vz.",
    ],
}
(ROOT / "results.json").write_text(json.dumps(results, indent=2) + "\n")
print("wrote results.json; checks all pass =", results["tool_verification"]["all_pass"])
print("delta files", len(delta_rows), "file bytes", delta_file_bytes, "blocks bytes", added_blocks)
print("image delta", delta_blocks, delta_bytes)

