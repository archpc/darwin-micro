#!/usr/bin/env python3
"""Assemble results.json for the Phase 1.5 stable tmux 3.8a kqueue workstream."""
import hashlib
import json
import os
import statistics
from datetime import datetime, timezone

ROOT = "/Users/sein/Code/phase15-tmux"


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_info(p):
    full = os.path.join(ROOT, p)
    return {"path": p, "size": os.path.getsize(full), "sha256": sha_file(full)}


guest = json.load(open(os.path.join(ROOT, "work", "guest-results.json")))

binary_path = "build/tmux-3.8a-kqueue"
binary_size = os.path.getsize(os.path.join(ROOT, binary_path))
baseline_size = 1186272
prior_size = 1323896
foreground = {}
for img in ("16", "32"):
    vals = []
    for tag in ("fg38-" + img, "timing38-" + img):
        for r in guest[tag]["results"]:
            if r["cmd"].startswith("tmux -L") and "new-session -d -s x /bin/sh" in r["cmd"]:
                vals.append(r["dur"])
    foreground[img] = {
        "samples_s": vals,
        "min_s": min(vals),
        "median_s": statistics.median(vals),
        "mean_s": statistics.mean(vals),
        "max_s": max(vals),
        "count": len(vals),
    }


def out_has(tag, idx, needle):
    return needle in guest[tag]["results"][idx]["out"]


def check_fg(img):
    tag = "fg38-" + img
    rs = guest[tag]["results"]
    return {
        "image": guest[tag]["image_name"],
        "boot_ok": guest[tag]["boot_ok"],
        "boot_time_s": guest[tag]["boot_time"],
        "version_rc": rs[0]["rc"],
        "version_output_is_3_8a": "tmux 3.8a" in rs[0]["out"],
        "foreground_rc": rs[1]["rc"],
        "foreground_timeout": rs[1]["timeout"],
        "foreground_time_s": rs[1]["dur"],
        "jobs_after_foreground_output": rs[2]["out"],
        "no_stuck_shell_job": "running" not in rs[2]["out"],
        "ls_reports_session": "x: 1 windows" in rs[3]["out"],
        "kill_server_rc": rs[4]["rc"],
    }


def check_bg(img):
    tag = "bgjobs38-" + img
    rs = guest[tag]["results"]
    return {
        "shell_background_client_job_done": "done" in rs[1]["out"] and "running" not in rs[1]["out"],
        "jobs_output": rs[1]["out"],
        "session_listed_after_bg_client_exit": "x: 1 windows" in rs[2]["out"],
        "pane_background_job_output": rs[4]["out"].strip(),
        "pane_background_job_ok": "BGOK" in rs[4]["out"],
        "kill_server_rc": rs[5]["rc"],
    }


def check_workflow(img):
    tag = "workflow38-" + img
    rs = guest[tag]["results"]
    return {
        "session_listed": "x: 1 windows" in rs[1]["out"],
        "split_window_rc": rs[2]["rc"],
        "panes": [line.strip() for line in rs[3]["out"].splitlines() if line.strip().startswith("%")],
        "two_panes": "%0" in rs[3]["out"] and "%1" in rs[3]["out"],
        "capture_pane_contains_HELLO": "HELLO" in rs[4]["out"],
        "kill_server_rc": rs[5]["rc"],
        "post_kill_ls_reports_no_server": "no server running" in rs[6]["out"],
    }


def check_pty(img):
    tag = "pty38-" + img
    rs = guest[tag]["results"]
    return {
        "pty_helper_rc": rs[0]["rc"],
        "pty_ok": "PTY_OK" in rs[0]["out"] and "TPTY ok=1 status=0" in rs[0]["out"],
        "session_persists_after_detach": "t: 1 windows" in rs[1]["out"],
        "capture_after_detach_contains_PTY_OK": "PTY_OK" in rs[2]["out"],
        "kill_server_rc": rs[3]["rc"],
    }


checks = {
    "all_boots_ok": all(v["boot_ok"] for v in guest.values()),
    "all_images_unchanged_after_boot": all(v["image_unchanged"] for v in guest.values()),
    "all_boots_within_rx_budget": all(v["chunks"] <= v["max_chunks"] for v in guest.values()),
    "fg_16": check_fg("16"),
    "fg_32": check_fg("32"),
    "background_16": check_bg("16"),
    "background_32": check_bg("32"),
    "workflow_16": check_workflow("16"),
    "workflow_32": check_workflow("32"),
    "pty_16": check_pty("16"),
    "pty_32": check_pty("32"),
    "baseline_homebrew_3_8a": {
        "16": {
            "version_output": guest["baseline-stall-16"]["results"][0]["out"],
            "foreground_rc": guest["baseline-stall-16"]["results"][1]["rc"],
            "foreground_timeout": guest["baseline-stall-16"]["results"][1]["timeout"],
            "foreground_time_s": guest["baseline-stall-16"]["results"][1]["dur"],
        },
        "32": {
            "version_output": guest["baseline-stall-32"]["results"][0]["out"],
            "foreground_rc": guest["baseline-stall-32"]["results"][1]["rc"],
            "foreground_timeout": guest["baseline-stall-32"]["results"][1]["timeout"],
            "foreground_time_s": guest["baseline-stall-32"]["results"][1]["dur"],
        },
    },
    "prior_next39_patched": {
        "16": {
            "version_output": guest["prior-next39-16"]["results"][0]["out"],
            "foreground_rc": guest["prior-next39-16"]["results"][1]["rc"],
            "foreground_timeout": guest["prior-next39-16"]["results"][1]["timeout"],
            "foreground_time_s": guest["prior-next39-16"]["results"][1]["dur"],
            "session_listed": "x: 1 windows" in guest["prior-next39-16"]["results"][2]["out"],
            "kill_server_rc": guest["prior-next39-16"]["results"][3]["rc"],
        },
        "32": {
            "version_output": guest["prior-next39-32"]["results"][0]["out"],
            "foreground_rc": guest["prior-next39-32"]["results"][1]["rc"],
            "foreground_timeout": guest["prior-next39-32"]["results"][1]["timeout"],
            "foreground_time_s": guest["prior-next39-32"]["results"][1]["dur"],
            "session_listed": "x: 1 windows" in guest["prior-next39-32"]["results"][2]["out"],
            "kill_server_rc": guest["prior-next39-32"]["results"][3]["rc"],
        },
    },
}

results = {
    "workstream": "Phase 1.5 stable tmux 3.8a kqueue build and guest verification",
    "date_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "status": "success",
    "blockers": [],
    "scope": {
        "writable_scratch": ROOT,
        "canonical_repos_touched": False,
        "sudo_used": False,
        "firmware_or_physical_disk_modified": False,
        "live_hermes_modified": False,
    },
    "source": {
        "project": "tmux",
        "release_tag": "3.8a",
        "annotated_tag_object": "ea54e93f7a70d470a1700883303ea20155857083",
        "commit": "f07aba2f99e150d262f28844c2ccd6a8a34fb809",
        "commit_resolution": "git ls-remote https://github.com/tmux/tmux.git refs/tags/3.8a refs/tags/3.8a^{}",
        "release_url": "https://github.com/tmux/tmux/releases/tag/3.8a",
        "release_published_at": "2026-12-09T14:19:27Z",
        "source_archive": {
            "path": "work/tmux-3.8a.tar.gz",
            "url": "https://github.com/tmux/tmux/releases/download/3.8a/tmux-3.8a.tar.gz",
            "size": 898084,
            "sha256": sha_file(os.path.join(ROOT, "work", "tmux-3.8a.tar.gz")),
            "method": "official release archive downloaded with curl -fsSL; verified against GitHub release asset digest and tar xzf extraction; archive includes generated configure/Makefile.in, so autogen/autoreconf was not needed",
        },
        "patch": {
            "path": "patches/tmux-3.8a-allow-kqueue-darwin.patch",
            "size": os.path.getsize(os.path.join(ROOT, "patches", "tmux-3.8a-allow-kqueue-darwin.patch")),
            "sha256": sha_file(os.path.join(ROOT, "patches", "tmux-3.8a-allow-kqueue-darwin.patch")),
            "change": "remove setenv(EVENT_NOKQUEUE) and setenv(EVENT_NOPOLL) from osdep_event_init() in osdep-darwin.c; retain trailing unsetenv calls",
            "context": "applied cleanly with patch -p1 to 3.8a osdep-darwin.c lines 99-108",
        },
    },
    "build": {
        "script": "scripts/build-tmux-3.8a-kqueue.sh",
        "script_sha256": sha_file(os.path.join(ROOT, "scripts", "build-tmux-3.8a-kqueue.sh")),
        "host": {
            "uname": "Darwin Honk.local 27.3.0 Darwin Kernel Version 27.3.0: Sat Nov 14 16:59:30 PST 2026; root:xnu-13432.61.2~6/RELEASE_ARM64_T6050 arm64",
            "macos": "27.3 (26C62)",
            "compiler": "Apple clang version 21.0.0 (clang-2100.5.3.3)",
        },
        "configure": {
            "argv": "./configure --prefix=/usr/local",
            "environment": "PKG_CONFIG_PATH=/opt/homebrew/Cellar/ncurses/6.6/lib/pkgconfig",
            "version_summary": [
                "libevent 2.1.13-stable", "ncurses 6.6.20251230", "utf8proc 2.12.0",
                "jemalloc 5.4.0_0", "debug: off", "ASAN: off", "SIXEL: off",
            ],
            "notes": [
                "PKG_CONFIG_PATH is pinned to Homebrew ncurses 6.6 because Homebrew pkgconf's default search path hits Homebrew's macOS pkgconfig shim (/opt/homebrew/Library/Homebrew/os/mac/pkgconfig/27/ncursesw.pc), which emits -lncurses and causes the linker to pick the SDK stub /usr/lib/libncurses.5.4.dylib; that library is absent from the guest root.",
                "Attempt 1 linked /usr/lib/libncurses.5.4.dylib and was rejected; logs preserved as logs/attempt1-configure-system-ncurses.log and logs/attempt1-build-system-ncurses.log. The pinned build links /opt/homebrew/opt/ncurses/lib/libncursesw.6.dylib directly (no install_name_tool rewrite needed).",
                "Dependency closure matches baseline Homebrew tmux 3.8a and prior next-3.9 patched binary set exactly (4 Homebrew dylibs + libSystem + libresolv); staged guest dylibs unchanged.",
                "A fresh clean run of scripts/build-tmux-3.8a-kqueue.sh reproduced the identical binary SHA-256 (logs/repro-build.log).",
            ],
        },
        "binary": {
            "path": binary_path,
            "size": binary_size,
            "sha256": sha_file(os.path.join(ROOT, binary_path)),
            "version_output": "tmux 3.8a",
            "reproducible_rebuild_sha256_match": True,
            "otool_closure": [
                {"name": "/opt/homebrew/opt/utf8proc/lib/libutf8proc.3.dylib", "compat": "3.0.0", "current": "3.3.0"},
                {"name": "/opt/homebrew/opt/ncurses/lib/libncursesw.6.dylib", "compat": "6.0.0", "current": "6.0.0"},
                {"name": "/opt/homebrew/opt/libevent/lib/libevent_core-2.1.7.dylib", "compat": "8.0.0", "current": "8.2.0"},
                {"name": "/usr/lib/libSystem.B.dylib", "compat": "1.0.0", "current": "1359.40.3"},
                {"name": "/usr/lib/libresolv.9.dylib", "compat": "1.0.0", "current": "1.0.0"},
                {"name": "/opt/homebrew/opt/jemalloc/lib/libjemalloc.2.dylib", "compat": "0.0.0", "current": "0.0.0"},
            ],
            "closure_matches_baseline_set": True,
            "closure_matches_prior_next39_set": True,
        },
        "size_comparison": {
            "baseline_homebrew_3_8a_bytes": baseline_size,
            "baseline_sha256": "493727cd856ce1ffb57d4f66dcf6d7b26ffe894a3518b3b0fd64c6a57d3ea2a0",
            "new_stable_3_8a_kqueue_bytes": binary_size,
            "new_sha256": sha_file(os.path.join(ROOT, binary_path)),
            "delta_new_minus_baseline_bytes": binary_size - baseline_size,
            "delta_new_minus_baseline_pct": round((binary_size - baseline_size) / baseline_size * 100, 3),
            "prior_next39_kqueue_bytes": prior_size,
            "prior_next39_sha256": "09e5b459ee20e047368ac26ddcca8713608964a2bcec86d73a74da6e8ee11ec7",
            "delta_new_minus_prior_next39_bytes": binary_size - prior_size,
            "delta_new_minus_prior_next39_pct": round((binary_size - prior_size) / prior_size * 100, 3),
        },
        "logs": [
            "logs/configure-3.8a.log", "logs/build-3.8a.log", "logs/repro-build.log",
            "logs/patch-apply.log",
        ],
    },
    "root_and_images": {
        "base": {
            "description": "read-only copy of phase15-guest candidate root tree (no .git metadata) into scratch work/root-base",
            "path_in_phase15_guest": "/Users/sein/Code/phase15-guest/darwin-mu/build/root/console-tree",
            "candidate_fixed_root_file_bytes": 11106738,
        },
        "test_only_staging_changes": [
            "replaced /opt/homebrew/bin/tmux with patched 3.8a binary",
            "added /opt/homebrew/bin/tmux-baseline-3.8a (baseline Homebrew 3.8a)",
            "added /opt/homebrew/bin/tmux-next39-kqueue (prior patched next-3.9)",
            "symlinks /opt/homebrew/bin/tmux-3.8a-kqueue -> tmux and /opt/homebrew/bin/tmux-src -> tmux",
            "added /usr/libexec/tmux-pty-test (from prior phase15-guest diag tree; sha256 aa01604b46978d85660a02ef77e2276eaffa610a266f744e80587d65ea691ca4)",
            "terminfo unchanged; candidate already contains tmux-256color, screen, screen-256color entries",
        ],
        "root_base_files_manifest": "evidence/root-base-files.sha256",
        "root_base_file_count": len(open(os.path.join(ROOT, "evidence", "root-base-files.sha256")).read().splitlines()),
        "images": {
            "tmux16.hfs": file_info("work/imgs/tmux16.hfs"),
            "tmux32.hfs": file_info("work/imgs/tmux32.hfs"),
            "tmux16.img": file_info("work/imgs/tmux16.img"),
            "tmux32.img": file_info("work/imgs/tmux32.img"),
        },
        "image_construction": {
            "hfs": "copied candidate support/root-image.py to scripts/root-image.py; ran with --tree work/root-base --size 16m/32m",
            "esp": "copied phase15-guest work/imgs/fix16.img / fix32.img read-only templates, mounted ESP, replaced EFI/BOOT/ROOT.HFS, removed AppleDouble, unmounted; retained template BOOTAA64.EFI and KERNEL.MACHO",
            "kernel_sha256_in_esp": "fb26a5da5fabc44b75a94470116b82fd06c2c88cd092f6731737be41874288b8",
            "boot_time_s_observed": {
                "16": [guest[t]["boot_time"] for t in sorted(guest) if t.endswith("-16")],
                "32": [guest[t]["boot_time"] for t in sorted(guest) if t.endswith("-32")],
            },
        },
        "guest_free_space": {
            "16MiB": {"bfree_blocks": 358, "bavail_blocks": 318, "bsize": 4096, "free_bytes": 1466368,
                       "note": "test-only root includes baseline+prior+new binaries; HFS LowDisk warning threshold 400 blocks; all 16MiB boots/tests passed"},
            "32MiB": {"bfree_blocks": 4390, "bavail_blocks": 4309, "bsize": 4096, "free_bytes": 17981440},
        },
    },
    "guest_verification": {
        "runner": "scripts/run_guest_tests.py",
        "guest_driver": {
            "path": "scripts/guest.py",
            "sha256": sha_file(os.path.join(ROOT, "scripts", "guest.py")),
            "origin": "verbatim copy of phase15-guest/scripts/guest.py; uses read-only canonical vzprobe and fresh vars.bin copy per boot",
        },
        "vzprobe": "/Users/sein/Code/darwin-micro/host/vzprobe/vzprobe",
        "vzprobe_sha256": sha_file("/Users/sein/Code/darwin-micro/host/vzprobe/vzprobe"),
        "vars_bin_source_sha256": sha_file("/Users/sein/Code/darwin-micro/host/vzprobe/vars.bin"),
        "max_rx_chunks_per_boot": 15,
        "method_notes": [
            "Primary regression command runs without stdio redirection: tmux -L fg new-session -d -s x /bin/sh.",
            "Follow-up non-attach clients (ls, list-panes, capture-pane, kill-server) redirect stdin/stdout/stderr to files, matching the prior phase15-guest harness; unredirected non-attach tmux clients can block on the serial-console TTY separately.",
            "Background shell job test uses & with /dev/null and file redirection; pane background job writes /tmp/bg after sleep 1.",
            "PTY test uses existing /usr/libexec/tmux-pty-test (forkpty, interactive tmux new-session, sends detach bytes 0x02 0x64 / Ctrl-B d after PTY_OK); session persistence and capture are checked afterwards.",
        ],
        "foreground_timing": foreground,
        "checks": checks,
        "raw_logs": "logs/boots/<tag>/serial.raw and results.json; work/boots/<tag>/ also retains raw serial/results (disposable image copies removed)",
        "guest_boots": guest,
    },
    "limits": [
        "Guest results are fixture measurements on the modified VZ developer kernel/vzprobe setup, not a product or hardware guarantee.",
        "Test images are disposable scratch images derived from phase15-guest; candidate/canonical trees were not modified.",
        "No new dylib closure was introduced; the binary still requires the four staged Homebrew dylibs, libSystem and libresolv exactly as baseline.",
        "16MiB test root is test-only and includes baseline+prior+new binaries, leaving 358 free 4KiB blocks; the 32MiB image has 4,390 free blocks.",
        "Non-attach tmux commands on the serial console TTY require stdio redirection in this guest harness; this is separate from the fixed foreground new-session stall.",
    ],
}

with open(os.path.join(ROOT, "results.json"), "w") as f:
    json.dump(results, f, indent=2)
print("wrote results.json", os.path.getsize(os.path.join(ROOT, "results.json")))
