#!/usr/bin/env python3
"""Sustained host->guest serial input gate for the Phase 1.5 candidate.

Boots the candidate image in one VM (fresh image + EFI vars copies), launches
the raw-mode guest fixture, then sends a deterministic byte stream as 12,000
paced host writes (mostly 100 B; every 500th write is 300 B to cross the
256-byte RX FIFO boundary) over >31 minutes. The fixture returns a SHA-256
receipt over the received stream and its written /tmp file; the host verifies
against its independently computed expected digest.
"""
import argparse
import base64
import hashlib
import importlib.util
import json
import os
import re
import select
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

BASE = "/Users/sein/Code/phase15-final-image"
VZPROBE = "/Users/sein/Code/darwin-micro/host/vzprobe/vzprobe"
VARS_SRC = "/Users/sein/Code/darwin-micro/host/vzprobe/vars.bin"
PROMPT = b"\x1b[Jdarwin# \x1b[K\x1b[?2004h"
RECEIPT_RE = re.compile(
    r"GATE_FIXTURE_RESULT received=(\d+) expected=(\d+) stream_sha256=([0-9a-f]{64}) "
    r"file_bytes=(-?\d+) file_sha256=([0-9a-f]{64}) write_errors=(\d+) "
    r"read_errors=(\d+) termios_ok=(\d+)")

spec = importlib.util.spec_from_file_location(
    "serial_driver", os.path.join(BASE, "scripts/serial_driver.py"))
sd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sd)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def pattern_byte(i):
    return (i * 73 + (i >> 8) * 29 + 17) & 0xff


def plan_sizes(writes, burst_every=500, burst_size=300, base_size=100):
    sizes = []
    for i in range(writes):
        if burst_every and (i + 1) % burst_every == 0:
            sizes.append(burst_size)
        else:
            sizes.append(base_size)
    return sizes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--writes", type=int, default=12000)
    ap.add_argument("--interval", type=float, default=0.16)
    ap.add_argument("--burst-every", type=int, default=500)
    ap.add_argument("--burst-size", type=int, default=300)
    ap.add_argument("--base-size", type=int, default=100)
    ap.add_argument("--run-name", default="gate")
    ap.add_argument("--image", default=os.path.join(BASE, "work/candidate-image/darwin-mu-vz.img"))
    ap.add_argument("--lifetime", type=float, default=2400.0)
    ap.add_argument("--min-gap", type=float, default=0.05)
    args = ap.parse_args()

    run_dir = os.path.join(BASE, "work", args.run_name)
    os.makedirs(run_dir, exist_ok=True)
    log_prefix = os.path.join(BASE, "logs", args.run_name)
    result_path = os.path.join(BASE, "logs", args.run_name + ".result.json")

    if args.min_gap < sd.MIN_CHUNK_DELAY_S:
        raise SystemExit(f"--min-gap {args.min_gap} is below {sd.MIN_CHUNK_DELAY_S} s")

    sizes = plan_sizes(args.writes, args.burst_every, args.burst_size, args.base_size)
    if max(sizes) > sd.MAX_HOST_WRITE_BYTES:
        raise SystemExit(
            f"planned write size {max(sizes)} exceeds proven VZ single-write "
            f"limit {sd.MAX_HOST_WRITE_BYTES} B; use <=1024 B chunks")
    total_bytes = sum(sizes)
    pattern = bytes(pattern_byte(i) for i in range(total_bytes))
    expected_sha = hashlib.sha256(pattern).hexdigest()
    pattern_path = os.path.join(run_dir, "expected-stream.bin")
    with open(pattern_path, "wb") as f:
        f.write(pattern)
    unique_bytes = len(set(pattern))

    # Fresh disposable copies per boot.
    disk_img = os.path.join(run_dir, "disk.img")
    vars_path = os.path.join(run_dir, "vars.bin")
    shutil.copyfile(args.image, disk_img)
    shutil.copyfile(VARS_SRC, vars_path)

    res = {
        "run_name": args.run_name,
        "status": "running",
        "started_utc": utc_now(),
        "host_info": {
            "platform": "macOS arm64 Darwin 27.3",
            "vzprobe": VZPROBE,
            "vzprobe_sha256": sd.sha256_file(VZPROBE),
            "image_src": args.image,
            "image_src_sha256": sd.sha256_file(args.image),
            "image_before_sha256": sd.sha256_file(disk_img),
            "vars_src": VARS_SRC,
            "vars_src_sha256": sd.sha256_file(VARS_SRC),
            "vars_before_sha256": sd.sha256_file(vars_path),
        },
        "plan": {
            "writes": args.writes,
            "pacing_interval_s": args.interval,
            "min_actual_gap_s": args.min_gap,
            "burst_every": args.burst_every,
            "burst_size": args.burst_size,
            "base_size": args.base_size,
            "total_bytes": total_bytes,
            "burst_writes": len(sizes) // args.burst_every if args.burst_every else 0,
            "pattern_formula": "byte(i) = (i*73 + (i>>8)*29 + 17) & 0xff",
            "pattern_distinct_values": unique_bytes,
            "expected_file": pattern_path,
            "expected_sha256": expected_sha,
        },
    }

    raw_f = open(log_prefix + ".serial.raw", "wb")
    events_f = open(log_prefix + ".serial.events.jsonl", "w")
    writes_f = open(log_prefix + ".writes.jsonl", "w")
    stderr_f = open(log_prefix + ".vzprobe.stderr", "wb")
    writes_list_f = writes_f
    t_spawn_mono = time.monotonic()
    res["spawn_monotonic_s"] = t_spawn_mono
    res["spawn_wall_utc"] = utc_now()
    p = subprocess.Popen(
        [VZPROBE, disk_img, vars_path, str(args.lifetime)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr_f, bufsize=0)
    buf = bytearray()
    eof = False
    clock0 = t_spawn_mono

    def mnow():
        return time.monotonic() - clock0

    def record_output(c):
        t = mnow()
        raw_f.write(c)
        raw_f.flush()
        events_f.write(json.dumps({
            "t": t, "wall": utc_now(), "n": len(c),
            "b64": base64.b64encode(c).decode("ascii")}) + "\n")
        events_f.flush()
        buf.extend(c)

    def pump(timeout):
        nonlocal eof
        if eof:
            return False
        r, _, _ = select.select([p.stdout], [], [], timeout)
        if not r:
            if p.poll() is not None:
                eof = True
            return False
        c = os.read(p.stdout.fileno(), 8192)
        if not c:
            eof = True
            return False
        record_output(c)
        return True

    def read_until(pattern_b, timeout):
        end = time.monotonic() + timeout
        while True:
            idx = buf.find(pattern_b)
            if idx >= 0:
                end_i = idx + len(pattern_b)
                data = bytes(buf[:end_i])
                del buf[:end_i]
                return data, mnow(), True
            if time.monotonic() >= end:
                return bytes(buf), mnow(), False
            if eof or (p.poll() is not None and not pump(0)):
                return bytes(buf), mnow(), False
            pump(0.002)

    try:
        data, t_prompt, ok = read_until(PROMPT, timeout=20)
        res["boot_to_prompt_s"] = round(t_prompt, 6)
        res["boot_prompt_ok"] = ok
        if not ok:
            raise RuntimeError(f"boot prompt not seen; tail={data[-300:]!r}")
        res["prompt_seen_wall_utc"] = utc_now()

        cmd = f"/usr/libexec/serial-gate-fixture {total_bytes}\r".encode()
        p.stdin.write(cmd)
        p.stdin.flush()
        data, t_ready, ok = read_until(b"GATE_FIXTURE_READY", timeout=10)
        res["fixture_ready_ok"] = ok
        res["fixture_ready_t_s"] = round(t_ready, 6)
        res["fixture_ready_wall_utc"] = utc_now()
        if not ok:
            raise RuntimeError(f"fixture READY not seen; tail={data[-300:]!r}")

        # Fixed-rate schedule relative to first write.
        t_start = time.monotonic()
        t_first_write_abs = None
        first_write_wall = None
        pos = 0
        send_errors = 0
        stall_free = True
        last_write_mono = t_start
        last_write_abs = None
        last_write_wall = None
        for i, size in enumerate(sizes):
            target = t_start + i * args.interval
            # Enforce the >=50 ms host-write gap even after a delayed write.
            if i > 0 and last_write_abs is not None:
                target = max(target, last_write_abs + args.min_gap)
            now = time.monotonic()
            if target > now:
                time.sleep(target - now)
            if i > 0 and last_write_abs is not None:
                while True:
                    gap_now = time.monotonic() - last_write_abs
                    if gap_now >= args.min_gap:
                        break
                    time.sleep(args.min_gap - gap_now)
            chunk = pattern[pos:pos + size]
            t_before = time.monotonic()
            tw_wall = utc_now()
            try:
                p.stdin.write(chunk)
                p.stdin.flush()
            except Exception as exc:
                send_errors += 1
                res["first_send_error"] = f"write {i}: {exc}"
                break
            t_after = time.monotonic()
            if i == 0:
                t_first_write_abs = t_before
                first_write_wall = tw_wall
            t_last_abs = t_after
            last_write_abs = t_after
            last_write_wall = utc_now()
            last_write_mono = t_after - clock0
            pos += size
            writes_f.write(json.dumps({
                "i": i, "size": size, "offset": pos - size,
                "t_mono_abs": round(t_before, 6),
                "t_mono_since_spawn_s": round(t_before - t_spawn_mono, 6),
                "t_since_first_s": round(t_before - t_start, 6),
                "lag_s": round(t_before - target, 6),
                "write_s": round(t_after - t_before, 6),
                "wall_utc": tw_wall,
            }) + "\n")
            if (i % 100) == 0:
                writes_f.flush()
            # Drain any guest output without blocking.
            while pump(0):
                pass
            if p.poll() is not None and not eof:
                pump(0)
                stall_free = False
                break
        writes_f.flush()
        if t_first_write_abs is not None:
            res["first_write_monotonic_s"] = round(t_first_write_abs, 6)
            res["first_write_t_since_spawn_s"] = round(t_first_write_abs - t_spawn_mono, 6)
            res["first_write_wall_utc"] = first_write_wall
        t_last_write = last_write_mono
        res["writes_sent"] = i + 1 if sizes else 0
        res["bytes_sent"] = pos
        res["send_errors"] = send_errors
        res["last_write_monotonic_s"] = round(last_write_abs, 6) if last_write_abs else None
        res["last_write_t_since_spawn_s"] = round(last_write_mono, 6)
        res["last_write_wall_utc"] = last_write_wall
        res["send_elapsed_s"] = round(last_write_abs - t_first_write_abs, 6) if (last_write_abs and t_first_write_abs) else None
        res["write_process_alive_after_send"] = p.poll() is None

        if send_errors == 0 and pos == total_bytes:
            data, t_done_rel, ok = read_until(b"GATE_FIXTURE_DONE", timeout=60)
            t_done_abs = time.monotonic()
            res["fixture_done_ok"] = ok
            res["fixture_done_t_since_spawn_s"] = round(t_done_rel, 6)
            res["fixture_done_wall_utc"] = utc_now()
            text = data.decode("utf-8", "replace")
            m = RECEIPT_RE.search(text)
            if not m:
                # Receipt may have arrived slightly before/after marker split.
                m = RECEIPT_RE.search(bytes(buf).decode("utf-8", "replace"))
            if m:
                g = m.groups()
                res["receipt"] = {
                    "received": int(g[0]), "expected": int(g[1]),
                    "stream_sha256": g[2], "file_bytes": int(g[3]),
                    "file_sha256": g[4], "write_errors": int(g[5]),
                    "read_errors": int(g[6]), "termios_ok": int(g[7]),
                    "raw_receipt": m.group(0),
                }
            else:
                res["receipt"] = None
            res["receipt_received_monotonic_s"] = round(t_done_abs, 6)
            res["receipt_received_t_since_spawn_s"] = round(t_done_abs - t_spawn_mono, 6)
            res["receipt_wall_utc"] = res["fixture_done_wall_utc"]
            res["first_write_to_receipt_s"] = round(t_done_abs - t_first_write_abs, 6) if (t_first_write_abs and res.get("receipt")) else None
            # Wait for shell prompt to return after fixture restores termios.
            data, t_prompt2, ok = read_until(PROMPT, timeout=10)
            res["prompt_returned_after_fixture"] = ok
            res["prompt_returned_t_since_spawn_s"] = round(t_prompt2, 6)
            # Post-gate shell health check (one extra host write, counted separately).
            t_post = time.monotonic()
            p.stdin.write(b"echo POST_GATE_OK\r")
            p.stdin.flush()
            data, t_post_done, ok_post = read_until(PROMPT, timeout=10)
            t_post_done_abs = time.monotonic()
            post_text = sd.clean_output(data)
            res["post_gate_command_ok"] = ok_post and ("POST_GATE_OK" in post_text)
            res["post_gate_output"] = post_text[-500:]
            res["post_gate_t_since_spawn_s"] = round(t_post_done, 6)
            res["first_write_to_post_gate_s"] = round(t_post_done_abs - t_first_write_abs, 6)
        else:
            res["fixture_done_ok"] = False

        res["end_monotonic_s"] = round(time.monotonic(), 6)
        res["end_t_since_spawn_s"] = round(mnow(), 6)
        res["end_wall_utc"] = utc_now()
        res["vm_elapsed_s"] = round(time.monotonic() - t_spawn_mono, 6)

        # Independent verification.
        receipt = res.get("receipt")
        checks = {
            "boot_prompt": bool(res.get("boot_prompt_ok")),
            "fixture_ready": bool(res.get("fixture_ready_ok")),
            "all_writes_sent": res.get("writes_sent") == args.writes and send_errors == 0 and pos == total_bytes,
            "write_count_gt_10000": res.get("writes_sent", 0) > 10000,
            "bytes_gt_1MiB": res.get("bytes_sent", 0) > 1048576,
            "elapsed_gt_1800s": res.get("first_write_to_post_gate_s") is not None and res["first_write_to_post_gate_s"] > 1800,
            "receipt_present": receipt is not None,
            "receipt_length_match": bool(receipt and receipt["received"] == total_bytes and receipt["expected"] == total_bytes and receipt["file_bytes"] == total_bytes),
            "receipt_stream_sha_match": bool(receipt and receipt["stream_sha256"] == expected_sha),
            "receipt_file_sha_match": bool(receipt and receipt["file_sha256"] == expected_sha),
            "no_guest_read_errors": bool(receipt and receipt["read_errors"] == 0),
            "no_guest_write_errors": bool(receipt and receipt["write_errors"] == 0),
            "termios_ok": bool(receipt and receipt["termios_ok"] == 1),
            "fixture_done_marker": bool(res.get("fixture_done_ok")),
            "prompt_returned": bool(res.get("prompt_returned_after_fixture")),
            "post_gate_ok": bool(res.get("post_gate_command_ok")),
        }
        res["checks"] = checks
        passed = all(checks.values())
        res["status"] = "pass" if passed else "fail"
        res["failures"] = [k for k, v in checks.items() if not v]
        if res.get("send_elapsed_s"):
            res["throughput_bytes_per_s"] = round(res["bytes_sent"] / res["send_elapsed_s"], 3)
            res["throughput_writes_per_s"] = round(res["writes_sent"] / res["send_elapsed_s"], 4)
    except Exception as exc:
        res["status"] = "fail"
        res["error"] = repr(exc)
        res["end_monotonic_s"] = round(mnow(), 6)
        res["end_wall_utc"] = utc_now()
        res["writes_sent"] = res.get("writes_sent", 0)
        res["bytes_sent"] = res.get("bytes_sent", 0)
    finally:
        res["image_after_sha256"] = sd.sha256_file(disk_img)
        res["vars_after_sha256"] = sd.sha256_file(vars_path)
        res["image_unchanged"] = res["image_after_sha256"] == res["host_info"]["image_before_sha256"]
        try:
            p.terminate()
            p.wait(timeout=3)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass
        raw_f.close()
        events_f.close()
        writes_f.close()
        stderr_f.close()
        with open(result_path, "w") as f:
            json.dump(res, f, indent=2)
        print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
