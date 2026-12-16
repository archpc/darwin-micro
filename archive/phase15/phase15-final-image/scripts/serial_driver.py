#!/usr/bin/env python3
"""Self-contained serial driver for disposable Darwin/mu VZ boots.

Uses the canonical read-only vzprobe binary and a fresh EFI vars copy per boot.
Captures raw serial bytes and optional timestamped events.
"""
import base64
import hashlib
import json
import os
import re
import select
import shutil
import subprocess
import time
from datetime import datetime, timezone

VZPROBE = "/Users/sein/Code/darwin-micro/host/vzprobe/vzprobe"
VARS_SRC = "/Users/sein/Code/darwin-micro/host/vzprobe/vars.bin"
DEFAULT_PROMPT = b"\x1b[Jdarwin# \x1b[K\x1b[?2004h"
ANSI = re.compile(rb"\x1b\[[0-9;?]*[A-Za-z]|\x1b[\(\)][A-Za-z0-9]|\x1b[=>]|\[\?2004[hl]")
# Measured VZ FileHandle serial attachment limit (macOS 27.3): a single host
# write >1024 B is truncated by the host before the guest RX ring (even with
# enlarged descriptors/queue), and excess bytes are silently dropped.
MAX_HOST_WRITE_BYTES = 1024
# Proven-safe spacing between <=1024 B chunks (10-20 ms passed once; 0-5 ms
# coalesced and lost data). Keep a 2.5x margin by default.
MIN_CHUNK_DELAY_S = 0.05


class HostWriteTooLarge(ValueError):
    """Raised when a single host write exceeds MAX_HOST_WRITE_BYTES."""


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def clean_output(raw):
    data = ANSI.sub(b"", raw)
    out = bytearray()
    for b in data:
        if b == 8:
            if out:
                out.pop()
        elif b != 13:
            out.append(b)
    return out.decode("utf-8", "replace")


class SerialVM:
    def __init__(self, image, boot_dir, lifetime=120, log_prefix=None,
                 copy_image=True, events=False):
        os.makedirs(boot_dir, exist_ok=True)
        self.boot_dir = boot_dir
        self.image = os.path.join(boot_dir, "disk.img")
        if copy_image:
            shutil.copyfile(image, self.image)
        else:
            self.image = image
        self.vars_path = os.path.join(boot_dir, "vars.bin")
        shutil.copyfile(VARS_SRC, self.vars_path)
        prefix = log_prefix or os.path.join(boot_dir, "serial")
        self.raw_path = prefix + ".raw"
        self.events_path = prefix + ".events.jsonl"
        self.stderr_path = prefix + ".vzprobe.stderr"
        self.raw_f = open(self.raw_path, "wb")
        self.events_f = open(self.events_path, "w") if events else None
        self.stderr_f = open(self.stderr_path, "wb")
        self.t0 = time.monotonic()
        self.wall0 = datetime.now(timezone.utc).isoformat()
        self.p = subprocess.Popen(
            [VZPROBE, self.image, self.vars_path, str(lifetime)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=self.stderr_f, bufsize=0)
        self.buf = bytearray()
        self.eof = False

    def now(self):
        return time.monotonic() - self.t0

    def _pump(self, timeout):
        if self.eof:
            return False
        r, _, _ = select.select([self.p.stdout], [], [], timeout)
        if not r:
            if self.p.poll() is not None:
                self.eof = True
            return False
        c = os.read(self.p.stdout.fileno(), 8192)
        if not c:
            self.eof = True
            return False
        t = self.now()
        self.raw_f.write(c)
        self.raw_f.flush()
        if self.events_f is not None:
            self.events_f.write(json.dumps({
                "t": round(t, 6), "n": len(c),
                "b64": base64.b64encode(c).decode("ascii")}) + "\n")
            self.events_f.flush()
        self.buf.extend(c)
        return True

    def read_until(self, pattern, timeout=20.0):
        if isinstance(pattern, str):
            pattern = pattern.encode()
        end = time.monotonic() + timeout
        while True:
            idx = self.buf.find(pattern)
            if idx >= 0:
                end_i = idx + len(pattern)
                data = bytes(self.buf[:end_i])
                del self.buf[:end_i]
                return data, self.now(), True
            if time.monotonic() >= end:
                return bytes(self.buf), self.now(), False
            if self.eof or (self.p.poll() is not None and not self._pump(0)):
                return bytes(self.buf), self.now(), False
            self._pump(0.001)

    def drain(self, quiet=0.03, timeout=1.0):
        got = bytearray()
        if self.buf:
            got.extend(self.buf)
            self.buf.clear()
        end = time.monotonic() + timeout
        last = time.monotonic()
        while time.monotonic() < end:
            if self._pump(min(quiet, 0.01)):
                last = time.monotonic()
                if self.buf:
                    got.extend(self.buf)
                    self.buf.clear()
            elif (time.monotonic() - last) >= quiet:
                break
        return bytes(got)

    def boot(self, timeout=20.0):
        data, t, ok = self.read_until(DEFAULT_PROMPT, timeout)
        if not ok:
            raise TimeoutError(f"boot: no prompt; tail={data[-300:]!r}")
        return t

    def send(self, data, chunked=False, chunk_size=MAX_HOST_WRITE_BYTES,
             chunk_delay=MIN_CHUNK_DELAY_S):
        """Write host->guest input under the bounded serial contract.

        A single write larger than MAX_HOST_WRITE_BYTES is rejected before
        touching the VM unless chunked=True is passed, in which case it is
        split into <=1024 B chunks separated by at least MIN_CHUNK_DELAY_S.
        """
        if isinstance(data, str):
            data = data.encode()
        if chunk_size <= 0 or chunk_size > MAX_HOST_WRITE_BYTES:
            raise ValueError(
                f"chunk_size must be 1..{MAX_HOST_WRITE_BYTES}, got {chunk_size}")
        if len(data) > MAX_HOST_WRITE_BYTES and not chunked:
            raise HostWriteTooLarge(
                f"single host write of {len(data)} B exceeds proven limit "
                f"{MAX_HOST_WRITE_BYTES} B; pass chunked=True to split it")
        chunks = [data[i:i + chunk_size]
                  for i in range(0, len(data), chunk_size)] or [b""]
        if len(chunks) > 1 and chunk_delay < MIN_CHUNK_DELAY_S:
            raise ValueError(
                f"chunk_delay must be >= {MIN_CHUNK_DELAY_S} s between chunks")
        t = self.now()
        for idx, chunk in enumerate(chunks):
            if idx:
                time.sleep(chunk_delay)
            self.p.stdin.write(chunk)
            self.p.stdin.flush()
        return t

    def run(self, cmd, timeout=20.0):
        line = cmd + "; echo Z$?"
        if len(line) > 180:
            raise ValueError(f"command too long: {len(line)}")
        t_send = self.send(line + "\r")
        end = time.monotonic() + timeout
        pat = re.compile(rb"(?:^|[\r\n])Z(\d+)[\r\n]")
        match = None
        chunk = None
        while time.monotonic() < end:
            m = pat.search(self.buf)
            if m:
                match = int(m.group(1))
                chunk = bytes(self.buf[:m.end()])
                del self.buf[:m.end()]
                self.read_until(DEFAULT_PROMPT, timeout=5)
                break
            if self.eof or (self.p.poll() is not None and not self._pump(0)):
                break
            self._pump(0.003)
        dur = self.now() - t_send
        if chunk is None:
            return {"cmd": cmd, "rc": None, "timeout": True, "dur": dur,
                    "out": clean_output(bytes(self.buf)), "raw_hex": bytes(self.buf).hex()}
        return {"cmd": cmd, "rc": match, "timeout": False, "dur": dur,
                "out": clean_output(chunk), "raw_hex": chunk.hex()}

    def close(self):
        try:
            self.p.terminate()
            self.p.wait(timeout=2)
        except Exception:
            try:
                self.p.kill()
            except Exception:
                pass
        try:
            self.raw_f.close()
        except Exception:
            pass
        if self.events_f is not None:
            self.events_f.close()
        try:
            self.stderr_f.close()
        except Exception:
            pass
        return {
            "image_after_sha256": sha256_file(self.image) if os.path.exists(self.image) else None,
            "vars_after_sha256": sha256_file(self.vars_path) if os.path.exists(self.vars_path) else None,
        }
