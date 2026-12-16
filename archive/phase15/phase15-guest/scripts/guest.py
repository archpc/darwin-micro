#!/usr/bin/env python3
"""Disposable guest serial driver for the Phase 1.5 guest-usability candidate.

Drives the read-only canonical vzprobe with a fresh copy of vars.bin for every
boot. Raw serial bytes and per-command results are written under the requested
log directory. The unpatched baseline kernel accepts only 16x64-byte host->guest
RX writes; max_chunks defaults to 15 and can be raised only for a serial-patched
disposable kernel image.
"""
import json
import os
import re
import select
import shutil
import subprocess
import time

VZPROBE = "/Users/sein/Code/darwin-micro/host/vzprobe/vzprobe"
VARS_SRC = "/Users/sein/Code/darwin-micro/host/vzprobe/vars.bin"
ANSI = re.compile(rb"\x1b\[[0-9;?]*[A-Za-z]|\x1b[\(\)][A-Za-z0-9]|\x1b[=>]|\[\?2004[hl]")


def clean(raw):
    data = ANSI.sub(b"", raw)
    res = bytearray()
    for b in data:
        if b == 8:
            if res:
                res.pop()
        elif b != 13:
            res.append(b)
    return res.decode("utf-8", "replace")


class Guest:
    def __init__(self, image, boot_dir, timeout=30, lifetime=120, log_prefix=None,
                 max_chunks=15, vars_src=VARS_SRC, vzprobe=VZPROBE):
        self.boot_dir = boot_dir
        os.makedirs(boot_dir, exist_ok=True)
        self.image = image
        self.raw_log = (log_prefix or os.path.join(boot_dir, "serial.raw"))
        self.budget_chunks = 0
        self.budget_bytes = 0
        self.max_chunks = max_chunks
        self.vars_src = vars_src
        self.vars_path = os.path.join(boot_dir, "vars.bin")
        shutil.copyfile(vars_src, self.vars_path)
        self.buf = bytearray()
        self.t0 = time.monotonic()
        self.fh = open(self.raw_log, "wb")
        self.stderr_fh = open(os.path.join(boot_dir, "vzprobe.stderr"), "wb")
        self.p = subprocess.Popen(
            [vzprobe, image, self.vars_path, str(lifetime)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=self.stderr_fh,
        )
        self.boot_ok = False
        self.boot_time = None
        self.results = []
        chunk = self._read_until(b"darwin# ", timeout=timeout)
        if chunk is not None:
            self.boot_ok = True
            self._read_until(b"\x1b[?2004h", timeout=3)
            self.boot_time = time.monotonic() - self.t0

    def _read_until(self, marker, timeout=20):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if marker in self.buf:
                i = self.buf.index(marker) + len(marker)
                out = bytes(self.buf[:i])
                del self.buf[:i]
                return out
            r, _, _ = select.select([self.p.stdout], [], [], 0.02)
            if r:
                c = os.read(self.p.stdout.fileno(), 4096)
                if not c:
                    break
                self.buf.extend(c)
                self.fh.write(c)
                self.fh.flush()
            elif self.p.poll() is not None:
                break
        return None

    def run(self, cmd, timeout=15, marker=True, record=True):
        line = cmd if not marker else cmd + ";echo Z$?"
        if len(line) > 180:
            raise ValueError("serial line too long (%d): %s" % (len(line), line))
        raw_line = (line + "\r").encode()
        chunks = (len(raw_line) - 1) // 64 + 1
        self.budget_chunks += chunks
        self.budget_bytes += len(raw_line)
        if self.max_chunks is not None and self.budget_chunks > self.max_chunks:
            raise RuntimeError("RX budget exceeded: %d chunks" % self.budget_chunks)
        start = time.monotonic()
        self.p.stdin.write(raw_line)
        self.p.stdin.flush()
        pat = re.compile(rb"Z(\d+)\r")
        end = time.monotonic() + timeout
        rc_val = None
        chunk = None
        while time.monotonic() < end:
            m = pat.search(self.buf)
            if m:
                rc_val = int(m.group(1))
                chunk = bytes(self.buf[:m.end()])
                del self.buf[:m.end()]
                self._read_until(b"\x1b[?2004h", timeout=2)
                break
            r, _, _ = select.select([self.p.stdout], [], [], 0.02)
            if r:
                c = os.read(self.p.stdout.fileno(), 4096)
                if not c:
                    break
                self.buf.extend(c)
                self.fh.write(c)
                self.fh.flush()
            elif self.p.poll() is not None:
                break
        dur = time.monotonic() - start
        if chunk is None:
            result = {"cmd": cmd, "rc": None, "dur": dur, "timeout": True,
                      "raw_b64": "", "out": "", "chunks": chunks}
        else:
            result = {"cmd": cmd, "rc": rc_val, "dur": dur, "timeout": False,
                      "raw_b64": __import__("base64").b64encode(chunk).decode(),
                      "out": clean(chunk), "chunks": chunks}
        if record:
            self.results.append(result)
        return result

    def send_raw(self, data, timeout=5):
        if isinstance(data, str):
            data = data.encode()
        chunks = (len(data) - 1) // 64 + 1
        self.budget_chunks += chunks
        self.budget_bytes += len(data)
        if self.max_chunks is not None and self.budget_chunks > self.max_chunks:
            raise RuntimeError("RX budget exceeded: %d chunks" % self.budget_chunks)
        self.p.stdin.write(data)
        self.p.stdin.flush()
        end = time.monotonic() + timeout
        out = bytearray()
        while time.monotonic() < end:
            r, _, _ = select.select([self.p.stdout], [], [], 0.02)
            if r:
                c = os.read(self.p.stdout.fileno(), 4096)
                if not c:
                    break
                out.extend(c)
                self.fh.write(c)
                self.fh.flush()
        return bytes(out)

    def drain(self, timeout=1.0, quiet=0.05):
        end = time.monotonic() + timeout
        last = time.monotonic()
        out = bytearray()
        while time.monotonic() < end:
            r, _, _ = select.select([self.p.stdout], [], [], 0.02)
            if r:
                c = os.read(self.p.stdout.fileno(), 4096)
                if not c:
                    break
                out.extend(c)
                self.fh.write(c)
                self.fh.flush()
                last = time.monotonic()
            elif time.monotonic() - last >= quiet:
                break
        return bytes(out)

    def close(self, write_results=True):
        try:
            self.p.terminate()
            self.p.wait(timeout=2)
        except Exception:
            try:
                self.p.kill()
            except Exception:
                pass
        self.fh.close()
        self.stderr_fh.close()
        summary = {"image": self.image, "boot_ok": self.boot_ok,
                   "boot_time": self.boot_time, "chunks": self.budget_chunks,
                   "bytes": self.budget_bytes, "results": self.results,
                   "vars_sha256": __import__("hashlib").sha256(
                       open(self.vars_path, "rb").read()).hexdigest()}
        if write_results:
            with open(os.path.join(self.boot_dir, "results.json"), "w") as f:
                json.dump(summary, f, indent=2)
        return summary
