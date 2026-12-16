#!/usr/bin/env python3
"""Boot-measure disposable candidate images and record guest statfs."""
import hashlib
import json
import os
import shutil
import sys
import time
sys.path.insert(0, os.path.dirname(__file__))
from guest import Guest

WORK = "/Users/sein/Code/phase15-guest/work"
IMGS = os.path.join(WORK, "imgs")
BOOTS = os.path.join(WORK, "boots")
resources = {}
out = []
for tag, image in [("measure-base16", "base16.img"),
                   ("measure-fix16", "fix16.img"),
                   ("measure-fix32", "fix32.img")]:
    boot_dir = os.path.join(BOOTS, tag)
    os.makedirs(boot_dir, exist_ok=True)
    img_copy = os.path.join(boot_dir, "image.img")
    shutil.copyfile(os.path.join(IMGS, image), img_copy)
    sha_before = hashlib.sha256(open(img_copy, "rb").read()).hexdigest()
    t0 = time.monotonic()
    g = Guest(img_copy, boot_dir, log_prefix=os.path.join(boot_dir, "serial.raw"),
              timeout=20, lifetime=60)
    assert g.boot_ok, f"{tag}: boot failed"
    boot_time = g.boot_time
    r = g.run("/usr/libexec/fsinfo", timeout=10)
    s = g.close()
    sha_after = hashlib.sha256(open(img_copy, "rb").read()).hexdigest()
    entry = {"tag": tag, "source_image": image, "image_sha256_before": sha_before,
             "image_sha256_after": sha_after, "image_unchanged": sha_before == sha_after,
             "boot_time": boot_time, "fsinfo": r}
    out.append(entry)
    print(json.dumps(entry, indent=2))
with open(os.path.join(WORK, "measure-results.json"), "w") as f:
    json.dump(out, f, indent=2)
