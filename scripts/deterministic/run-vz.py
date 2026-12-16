#!/usr/bin/env python3
"""Boot a disk image with vzprobe, preserving raw serial bytes and timing.

Protocol (darwin-mu serial): boot until 'darwin# ', optionally send
'<cmd>; echo __MU_RC=$?\\r' and read until __MU_RC=<n>. If --cmd is omitted, the
VM is stopped right after reaching the prompt (timed boot sample).
"""
import argparse
import hashlib
import json
import os
import pathlib
import re
import select
import subprocess
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
VZPROBE = os.environ.get('VZPROBE', str(ROOT / 'host/vzprobe/vzprobe'))
SRC_VARS = pathlib.Path(os.environ.get('VZPROBE_VARS', str(ROOT / 'host/vzprobe/vars.bin')))


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--image', required=True)
    ap.add_argument('--vars-source', default=str(SRC_VARS))
    ap.add_argument('--name', required=True)
    ap.add_argument('--outdir', required=True)
    ap.add_argument('--cmd', default=None)
    ap.add_argument('--boot-timeout', type=float, default=15.0)
    ap.add_argument('--cmd-timeout', type=float, default=30.0)
    ap.add_argument('--vz-timeout', type=int, default=90)
    args = ap.parse_args()
    if args.cmd is not None and len(args.cmd) > 180:
        raise SystemExit('serial line too long (>180)')

    outdir = pathlib.Path(args.outdir) / args.name
    outdir.mkdir(parents=True, exist_ok=True)
    img = outdir / 'candidate.img'
    vars_path = outdir / 'vars.bin'
    img.write_bytes(pathlib.Path(args.image).read_bytes())
    vars_path.write_bytes(pathlib.Path(args.vars_source).read_bytes())
    img_before = sha256(img)
    vars_before = sha256(vars_path)

    load_before = list(os.getloadavg())
    t0 = time.monotonic()
    p = subprocess.Popen([VZPROBE, str(img), str(vars_path), str(args.vz_timeout)],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    buf = b''

    def read_until(pattern, timeout):
        nonlocal buf
        rx = re.compile(pattern)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            m = rx.search(buf)
            if m:
                return m
            r, _, _ = select.select([p.stdout], [], [], 0.05)
            if r:
                c = os.read(p.stdout.fileno(), 4096)
                if not c:
                    break
                buf += c
            elif p.poll() is not None:
                break
        return rx.search(buf)

    m = read_until(rb'darwin# ', args.boot_timeout)
    boot_s = time.monotonic() - t0
    rc = None
    out = ''
    cmd_s = None
    if not m:
        out = buf.replace(b'\r', b'').decode('utf-8', 'replace')
    elif args.cmd is not None:
        t1 = time.monotonic()
        p.stdin.write((args.cmd + '; echo __MU_RC=$?\r').encode())
        p.stdin.flush()
        m2 = read_until(rb'__MU_RC=(\d+)', args.cmd_timeout)
        cmd_s = time.monotonic() - t1
        self_rc = None
        if m2:
            rc = int(m2.group(1))
            raw = buf.replace(b'\r', b'').decode('utf-8', 'replace')
            lines = [l for l in raw.split('\n') if '__MU_RC=' not in l]
            out = '\n'.join(lines)
        else:
            out = buf.replace(b'\r', b'').decode('utf-8', 'replace')
    else:
        out = buf.replace(b'\r', b'').decode('utf-8', 'replace')
    load_after = list(os.getloadavg())
    try:
        p.terminate()
        p.wait(timeout=5)
    except Exception:
        p.kill()
        p.wait(timeout=5)
    err = p.stderr.read()
    (outdir / 'serial.log').write_bytes(buf)
    (outdir / 'stderr.log').write_bytes(err)
    (outdir / 'stdout.txt').write_text(out)
    img_after = sha256(img)
    vars_after = sha256(vars_path)
    rec = {
        'name': args.name,
        'image': str(args.image),
        'image_sha256': img_before,
        'command': args.cmd,
        'exit_code': rc,
        'boot_reached_prompt': m is not None,
        'seconds_to_prompt': boot_s if m else None,
        'seconds_command': cmd_s,
        'load_before': load_before,
        'load_after': load_after,
        'image_sha256_before': img_before,
        'image_sha256_after': img_after,
        'image_unchanged': img_before == img_after,
        'vars_sha256_before': vars_before,
        'vars_sha256_after': vars_after,
        'vars_mutated': vars_before != vars_after,
        'serial_bytes': len(buf),
        'stderr': err.decode('utf-8', 'replace'),
        'output': out,
    }
    (outdir / 'result.json').write_text(json.dumps(rec, indent=2) + '\n')
    print(json.dumps(rec, indent=2))


if __name__ == '__main__':
    main()
