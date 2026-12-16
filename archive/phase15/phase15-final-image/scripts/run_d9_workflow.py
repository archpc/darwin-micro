#!/usr/bin/env python3
"""Boot the consolidated image (disposable copy + fresh vars) and run the
complete guest d9 workflow from /usr/libexec/d9-guest-workflow.sh."""
import importlib.util, json, os
W = "/Users/sein/Code/phase15-final-image"
IMAGE = "/Users/sein/Code/darwin-micro/build/darwin-mu-vz.img"
spec = importlib.util.spec_from_file_location("serial_driver", os.path.join(W, "scripts/serial_driver.py"))
sd = importlib.util.module_from_spec(spec); spec.loader.exec_module(sd)
res = {"image": IMAGE, "image_sha256": sd.sha256_file(IMAGE)}
boot_dir = os.path.join(W, "work/boots-d9", "workflow")
os.makedirs(boot_dir, exist_ok=True)
vm = sd.SerialVM(IMAGE, boot_dir, lifetime=180, log_prefix=os.path.join(W, "evidence/d9/workflow"), events=True)
try:
    res["boot_to_prompt_s"] = vm.boot(20)
    res["boot_prompt_ok"] = True
    rec = vm.run("/bin/sh /usr/libexec/d9-guest-workflow.sh", 120)
    res.update({"rc": rec["rc"], "timeout": rec["timeout"], "dur": rec["dur"],
                "output": rec["out"], "raw_hex_len": len(rec["raw_hex"])})
    # Additional probes after workflow.
    post = []
    for name, cmd, expect in [
        ("status_after", "/usr/libexec/d9 --root /tmp/d9store --json status", ["ok\":true"]),
        ("verify_after", "/usr/libexec/d9 --root /tmp/d9store --json verify", ["ok\":true"]),
        ("torn_tail_still_repaired", "/usr/libexec/d9 --root /tmp/d9crash --json verify", ["ok\":true"]),
    ]:
        r = vm.run(cmd, 15)
        post.append({"name": name, "rc": r["rc"], "out": r["out"], "timeout": r["timeout"]})
    res["post_probes"] = post
finally:
    res["vm_close"] = vm.close()
    res["image_unchanged"] = res["vm_close"].get("image_after_sha256") == res["image_sha256"]
out = res["output"]
checks = {
    "rc_zero": res["rc"] == 0 and not res["timeout"],
    "complete_marker": "WF COMPLETE" in out,
    "init_ok": "WF STEP 1 init" in out,
    "actors_spaces": "WF STEP 2 actor-space" in out,
    "cas": "WF STEP 3 cas" in out and "WF CAS_HASH=" in out,
    "records": "WF STEP 4 record-owner" in out,
    "default_deny": "WF STEP 5 default-deny" in out,
    "grants": "WF STEP 6 grants" in out,
    "obligations": "WF STEP 7 obligation" in out and "WF OBL=" in out,
    "approvals_gate": "WF STEP 8 approval-gate-record" in out and "WF APR=" in out,
    "obligation_transition": "WF STEP 9 obligation-transition" in out,
    "verify": "WF STEP 10 verify" in out,
    "cross_process_lock": "WF STEP 11 cross-process-lock" in out,
    "restart_copy": "WF STEP 12 restart-copy" in out,
    "torn_tail": "WF STEP 13 torn-tail" in out,
    "corrupt_cas": "WF STEP 14 corrupt-cas" in out,
    "post_status_ok": '"initialized":"true"' in post[0]["out"].replace(" ", ""),
    "post_verify_ok": '"ok":"true"' in post[1]["out"].replace(" ", ""),
    "torn_tail_verify_ok": '"ok":"true"' in post[2]["out"].replace(" ", ""),
    "image_unchanged": res["image_unchanged"],
}
res["checks"] = checks
res["all_pass"] = all(checks.values())
with open(os.path.join(W, "evidence/d9/results.json"), "w") as f:
    json.dump(res, f, indent=2)
print(json.dumps({k: v for k, v in res.items() if k != "output"}, indent=2))
print("--- output head ---")
print("\n".join(out.splitlines()[:200]))
print("ALL_PASS" if res["all_pass"] else "FAIL")
