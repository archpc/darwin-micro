# Phase 1.5 workstream — pinned stable tmux 3.8a with Darwin kqueue fix

Date: 2026-12-16 (UTC). Scope: isolated scratch worktree
`/Users/sein/Code/phase15-tmux` only. Canonical repositories, prior
`phase15-guest` artifacts, live Hermes state, firmware, and physical disks were
read but not modified; no `sudo` or package installation was used. Guest results
are fixture measurements on the disposable VZ/vzprobe setup, not product
guarantees.

## Bottom line

- Built official **tmux 3.8a** (annotated tag object
  `ea54e93f7a70d470a1700883303ea20155857083`, peeled commit
  `f07aba2f99e150d262f28844c2ccd6a8a34fb809`) from the official GitHub release
  archive `tmux-3.8a.tar.gz` (898,084 B, SHA-256
  `fabf29af2d69e2760f3d07aed912f281907290a25ec4459e31e4b8cff154d0c9`) with the
  minimal two-line kqueue patch in `osdep-darwin.c`.
- Resulting binary: `build/tmux-3.8a-kqueue`, **1,244,296 B**, SHA-256
  `8938eb3c60ee66f4a7aba78afe5c2cd26f27813ef0a57f4b68a9912080aa2ea8`.
  A clean rerun of the build script reproduced the same SHA-256.
- Closure is unchanged from baseline Homebrew tmux 3.8a and prior patched
  `next-3.9`: four staged Homebrew dylibs (`utf8proc`, `ncursesw.6`,
  `libevent_core-2.1.7`, `jemalloc.2`) plus `/usr/lib/libSystem.B.dylib` and
  `/usr/lib/libresolv.9.dylib`. No new closure and no `install_name_tool`
  rewrite.
- Boot-tested on disposable **16 MiB** and **32 MiB** roots derived read-only
  from the phase15-guest candidate root: foreground
  `tmux -L fg new-session -d -s x /bin/sh` returns rc 0 in **0.034 s** on both
  (4-trial foreground range 0.026–0.034 s), `jobs` is empty, background client
  jobs finish (`done`), pane background jobs complete (`BGOK`), detached
  sessions / split panes (`%0`, `%1`) / `capture-pane` (`HELLO`) /
  `kill-server` work, and PTY-backed interactive attach/detach passes
  (`PTY_OK`, `TPTY ok=1 status=0`) with session persistence after detach.
- Same-image baseline Homebrew 3.8a still stalls on foreground `new-session -d`
  (timeout after 4.049 s / 4.019 s); prior patched `next-3.9` completes in
  ~0.037–0.038 s. Binary is **+58,024 B (+4.89%)** vs baseline and **−79,600 B
  (−6.01%)** vs prior `next-3.9`.
- No blocker for 3.8a. One build-recipe caveat found and resolved: a first
  configure without pinned `PKG_CONFIG_PATH` selected Homebrew's macOS pkgconf
  shim and linked the SDK stub `/usr/lib/libncurses.5.4.dylib`; the final recipe
  pins Homebrew ncurses 6.6 so it links `/opt/homebrew/opt/ncurses/lib/libncursesw.6.dylib`
  directly.

## 1. Pinned source and patch

| Item | Value |
|---|---|
| Release tag | `3.8a` |
| Tag object / peeled commit | `ea54e93f7a70d470a1700883303ea20155857083` / `f07aba2f99e150d262f28844c2ccd6a8a34fb809` |
| Tag resolution | `git ls-remote https://github.com/tmux/tmux.git refs/tags/3.8a refs/tags/3.8a^{}` |
| Release metadata | published `2026-12-09T14:19:27Z`, `target_commitish` `master` |
| Source archive | `work/tmux-3.8a.tar.gz` (898,084 B), GitHub release asset `https://github.com/tmux/tmux/releases/download/3.8a/tmux-3.8a.tar.gz` |
| Archive SHA-256 | `fabf29af2d69e2760f3d07aed912f281907290a25ec4459e31e4b8cff154d0c9` (matches GitHub release asset digest) |
| Extraction method | `tar xzf`; release archive includes generated `configure`/`Makefile.in` (no autoreconf needed) |
| Patch | `patches/tmux-3.8a-allow-kqueue-darwin.patch`, SHA-256 `89156174982afbd64e32b4b68c98d28566192094af5276bd5ed7215bb2a73046` |
| Build script | `scripts/build-tmux-3.8a-kqueue.sh` |

Patch applies cleanly with `patch -p1` to 3.8a `osdep-darwin.c` and removes only:

```c
setenv("EVENT_NOKQUEUE", "1", 1);
setenv("EVENT_NOPOLL", "1", 1);
```

The trailing `unsetenv("EVENT_NOKQUEUE")` / `unsetenv("EVENT_NOPOLL")` calls,
and all other code, are unchanged. The build script checks the two `setenv`
lines are gone before invoking configure.

## 2. Reproducible build

`scripts/build-tmux-3.8a-kqueue.sh` is offline-capable if the verified archive
is present under `work/`, otherwise downloads the pinned release asset. It
verifies the archive SHA-256, extracts to a clean `build/tmux-3.8a-src`, applies
the patch, configures with `--prefix=/usr/local`, builds, checks the dependency
closure, and verifies the binary SHA-256.

Host/toolchain: macOS 27.3 (26C62) arm64, Apple clang 21.0.0
(`clang-2100.5.3.3`), Homebrew `libevent 2.1.13_1`, `ncurses 6.6`,
`utf8proc 2.12.0`, `jemalloc 5.4.0`.

Configure environment: `PKG_CONFIG_PATH=/opt/homebrew/Cellar/ncurses/6.6/lib/pkgconfig`
(pinned). Configure summary: libevent 2.1.13-stable, ncurses 6.6.20251230,
utf8proc 2.12.0, jemalloc 5.4.0_0, debug off, ASAN off.

**Closure caveat:** without pinning `PKG_CONFIG_PATH`, Homebrew pkgconf selects
`/opt/homebrew/Library/Homebrew/os/mac/pkgconfig/27/ncursesw.pc`, which emits
`-lncurses` and links the SDK stub `/usr/lib/libncurses.5.4.dylib` (absent from
the guest root). That attempt was rejected; logs are preserved as
`logs/attempt1-configure-system-ncurses.log` and
`logs/attempt1-build-system-ncurses.log`. Pinning ncurses 6.6 emits
`-lncursesw` with `-L/opt/homebrew/Cellar/ncurses/6.6/lib` and links the staged
Homebrew `/opt/homebrew/opt/ncurses/lib/libncursesw.6.dylib`.

Binary closure (`otool -L`):

```
/opt/homebrew/opt/utf8proc/lib/libutf8proc.3.dylib (compat 3.0.0, current 3.3.0)
/opt/homebrew/opt/ncurses/lib/libncursesw.6.dylib (compat 6.0.0, current 6.0.0)
/opt/homebrew/opt/libevent/lib/libevent_core-2.1.7.dylib (compat 8.0.0, current 8.2.0)
/usr/lib/libSystem.B.dylib (compat 1.0.0, current 1359.40.3)
/usr/lib/libresolv.9.dylib (compat 1.0.0, current 1.0.0)
/opt/homebrew/opt/jemalloc/lib/libjemalloc.2.dylib (compat 0.0.0, current 0.0.0)
```

Size comparison:

| Binary | Size (B) | SHA-256 | Delta vs new stable |
|---|---:|---|---:|
| Baseline Homebrew tmux 3.8a | 1,186,272 | `493727cd856ce1ffb57d4f66dcf6d7b26ffe894a3518b3b0fd64c6a57d3ea2a0` | −58,024 (−4.89%) |
| **New stable 3.8a kqueue** | **1,244,296** | **`8938eb3c60ee66f4a7aba78afe5c2cd26f27813ef0a57f4b68a9912080aa2ea8`** | — |
| Prior patched next-3.9 | 1,323,896 | `09e5b459ee20e047368ac26ddcca8713608964a2bcec86d73a74da6e8ee11ec7` | −79,600 (−6.01%) |

Clean rebuild verification: `logs/repro-build.log` records the script rebuild
producing the identical binary hash.

## 3. Disposable roots and images

- Base: read-only copy of `/Users/sein/Code/phase15-guest/darwin-mu/build/root/console-tree`
  into `work/root-base` (candidate fixed root; terminfo already contains
  `tmux-256color`, `screen`, `screen-256color`).
- Test-only staging: `/opt/homebrew/bin/tmux` = patched 3.8a;
  `/opt/homebrew/bin/tmux-baseline-3.8a` = baseline Homebrew 3.8a;
  `/opt/homebrew/bin/tmux-next39-kqueue` = prior patched next-3.9;
  symlinks `tmux-3.8a-kqueue -> tmux`, `tmux-src -> tmux`; added
  `/usr/libexec/tmux-pty-test` (prior helper, SHA-256
  `aa01604b46978d85660a02ef77e2276eaffa610a266f744e80587d65ea691ca4`)
  for the PTY attach/detach check. Manifest: `evidence/root-base-files.sha256`
  (386 regular files).
- HFS roots built with copied `scripts/root-image.py`:
  - `work/imgs/tmux16.hfs` (16,777,216 B) SHA-256 `ca0344748bdfc7d3c31e6f9f37b067cc8456ae2e2d4c2d77cf051917e60b988a`
  - `work/imgs/tmux32.hfs` (33,554,432 B) SHA-256 `b1f067746e175b2443afe659942d8ef19b8258a0b32b7ad3a10dc68db8ca6c9e`
- ESP images built by copying `phase15-guest/work/imgs/fix16.img` and
  `fix32.img` read-only templates and replacing `EFI/BOOT/ROOT.HFS`
  (`KERNEL.MACHO` sha256 `fb26a5da5fabc44b75a94470116b82fd06c2c88cd092f6731737be41874288b8`):
  - `work/imgs/tmux16.img` SHA-256 `7dd60dcb40335cf65466a5c523d7711dffab89a16b6601d9e85526e0b9767c33`
  - `work/imgs/tmux32.img` SHA-256 `b61be5c1be31ea7d8990716bc68ab58ef943090bdfd682bc480e7e18dbbb0a75`
- Booted free space: 16 MiB test root `bfree=358 bavail=318` blocks
  (1,466,368 B) after test-only triple-binary staging; HFS emits a LowDisk
  warning (threshold 400) but all boots/tests pass. 32 MiB root
  `bfree=4390 bavail=4309` blocks (17,981,440 B). All 14 boot images were
  byte-unchanged after VM teardown.

## 4. Guest verification (16 MiB and 32 MiB)

Runner `scripts/run_guest_tests.py` uses verbatim-copied `scripts/guest.py`,
read-only canonical vzprobe, fresh `vars.bin` per boot, and stays within the
15×64-byte serial RX budget (max 12 chunks observed). Primary foreground
`tmux -L fg new-session -d -s x /bin/sh` is run **without** stdio redirection.
Follow-up non-attach clients (`ls`, `list-panes`, `capture-pane`, `kill-server`)
use `</dev/null >/tmp/... 2>&1`, matching the prior phase15-guest harness; on
this serial-console TTY an unredirected non-attach client can block separately.

| Check | 16 MiB result | 32 MiB result |
|---|---|---|
| Boot to `darwin#` | OK (2.33 s) | OK (2.33 s) |
| `tmux -V` | `tmux 3.8a` rc 0 | `tmux 3.8a` rc 0 |
| Foreground `tmux -L fg new-session -d -s x /bin/sh` | rc 0, timeout false, **0.034 s** | rc 0, timeout false, **0.034 s** |
| Shell `jobs` after foreground | empty (no stuck client) | empty |
| Foreground timing trials (4/img) | 0.026–0.034 s, median 0.031 s | 0.026–0.034 s, median 0.030 s |
| Background client job (`&`) | `jobs -l` shows `[1] + done`, session `x: 1 windows` | same, `done` |
| Pane background job | `/tmp/bg` = `BGOK` after sleep | `BGOK` |
| Detached session list | `x: 1 windows (created ?)` | same |
| Split window + list panes | rc 0; panes `%0`, `%1` | same |
| Capture pane pane 0 | `HELLO` | `HELLO` |
| `kill-server` / post-kill `ls` | rc 0; `no server running on /tmp/tmux-0/w` | same |
| PTY attach/detach (`tmux-pty-test`) | `PTY_OK`, `TPTY ok=1 status=0`, rc 0 | same |
| Post-detach session/capture | `t: 1 windows`; capture contains `PTY_OK`; kill-server rc 0 | same |
| Baseline Homebrew 3.8a foreground | **stall: timeout 4.049 s**, rc None | **stall: timeout 4.019 s**, rc None |
| Prior next-3.9 kqueue foreground | rc 0, 0.037 s | rc 0, 0.038 s |

The PTY helper (`/usr/libexec/tmux-pty-test`) drives an interactive
`tmux new-session` over a forkpty `/dev/ttys000`, observes `PTY_OK`, sends the
detach bytes (`Ctrl-B d`), and exits status 0; the detached session persists
and its pane capture still contains `PTY_OK`.

Raw serial bytes and per-boot JSON are preserved under `logs/boots/<tag>/`
(mirrored in `work/boots/<tag>/`), with command outputs, rc, timeout, duration,
chunk counts, boot time, and image hashes in `results.json`. All boot outcomes
passed (`results.json` → `guest_verification.checks`).

## 5. Limits and evidence map

- No blockers for 3.8a; no new dependency closure; no stub/install_name patch
  needed in final build.
- No compiler, networking, service, or storage behavior was added to the guest;
  test images remain volatile RAM-backed HFS+ fixtures.
- The 16 MiB test image is test-only (includes baseline + prior + new binaries
  for comparison) and therefore has only 358 free 4 KiB blocks; 32 MiB is the
  comfortable fixture size.
- Non-attach tmux clients on the serial TTY require stdio redirection in this
  harness; this is separate from the fixed foreground `new-session -d` stall.
- Deliverables: `REPORT.md`, `results.json`, `SHA256SUMS`,
  `build/tmux-3.8a-kqueue`, `patches/tmux-3.8a-allow-kqueue-darwin.patch`,
  `scripts/build-tmux-3.8a-kqueue.sh`, `scripts/run_guest_tests.py`,
  `scripts/guest.py`, `scripts/root-image.py`, `scripts/collect_results.py`.
- Evidence: `evidence/provenance.txt`, `evidence/root-base-files.sha256`,
  `evidence/binary-3.8a-kqueue.sha256`, `logs/` (configure/build/repro/build
  logs and `logs/boots/` raw serial), `work/imgs/` (disposable HFS/ESP images),
  `work/tmux-3.8a.tar.gz` (pinned source archive), `work/guest-results.json`.
