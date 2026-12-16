# tmux on Darwin/µ: pinned stable 3.8a with Darwin kqueue patch

## Rationale

Upstream tmux's `osdep_event_init()` (in `osdep-darwin.c`) sets
`EVENT_NOKQUEUE=1` and `EVENT_NOPOLL=1` before calling `event_init()`, forcing
libevent's `select` backend on Darwin. On Darwin/µ, XNU kqueue/kevent was
verified against libevent's own `kq_init()` probe and directly: socketpair
readiness, listening-socket readiness/accept, SCM_RIGHTS fd passing, forkpty,
select read/write, and readv/writev all pass.

Under the forced-select backend, tmux's initial client/server protocol stalls:
the client queues identify and command messages, but its event loop does not
dispatch the peer write callback. With kqueue enabled, detached sessions,
external non-tty clients, and PTY-backed interactive sessions, panes,
attach/detach and server shutdown work. On stable 3.8a, foreground
`tmux -L fg new-session -d -s x /bin/sh` also completes cleanly.

## Patch

`patches/tmux-allow-kqueue-darwin.patch` is the minimal Darwin/µ-specific
change for tmux 3.8a: remove the two `setenv("EVENT_NOKQUEUE"/"EVENT_NOPOLL",
...)` calls in `osdep_event_init()`. It does not modify libevent, does not alter
libevent's validation checks, and preserves tmux behavior on other platforms.
The existing `unsetenv()` calls remain harmless. Patch SHA-256:
`89156174982afbd64e32b4b68c98d28566192094af5276bd5ed7215bb2a73046`.

## Stable 3.8a provenance and pin

| Item | Value |
|---|---|
| Release tag | `3.8a` (annotated tag object `ea54e93f7a70d470a1700883303ea20155857083`) |
| Peeled commit | `f07aba2f99e150d262f28844c2ccd6a8a34fb809` |
| Source archive | `tmux-3.8a.tar.gz` (898,084 B), `https://github.com/tmux/tmux/releases/download/3.8a/tmux-3.8a.tar.gz` |
| Archive SHA-256 | `fabf29af2d69e2760f3d07aed912f281907290a25ec4459e31e4b8cff154d0c9` |
| Tested binary | `build/tmux-3.8a-kqueue`, 1,244,296 B |
| Binary SHA-256 | `8938eb3c60ee66f4a7aba78afe5c2cd26f27813ef0a57f4b68a9912080aa2ea8` |
| Build host | macOS 27.3 (26C62) arm64, Apple clang 21.0.0 (`clang-2100.5.3.3`), Homebrew libevent 2.1.13_1, ncurses 6.6, utf8proc 2.12.0, jemalloc 5.4.0 |

The release archive contains generated `configure`/`Makefile.in`; no
`autogen.sh` or network clone is required. The build pins
`PKG_CONFIG_PATH=/opt/homebrew/Cellar/ncurses/6.6/lib/pkgconfig` so configure
links `/opt/homebrew/opt/ncurses/lib/libncursesw.6.dylib` directly. Without
that pin, Homebrew pkgconf resolves ncurses to the SDK stub
`/usr/lib/libncurses.5.4.dylib` (absent from the guest root), so the final
recipe requires the pinned ncursesw. A clean rerun reproduced the same binary
SHA-256.

Binary dependency closure (`otool -L`), unchanged from baseline Homebrew 3.8a:
`libutf8proc.3.dylib`, `libncursesw.6.dylib`, `libevent_core-2.1.7.dylib`,
`libjemalloc.2.dylib` (all under `/opt/homebrew/opt/...`),
`/usr/lib/libSystem.B.dylib`, `/usr/lib/libresolv.9.dylib`. No new closure and
no `install_name_tool` rewrite.

## Reproducible build

Use `scripts/build-tmux.sh` (offline-capable if `build/tmux-3.8a.tar.gz` is
present; override paths with `TMUX_ARCHIVE`, `TMUX_SRC_DIR`, `TMUX_OUT`):

1. Download (if absent) the official `tmux-3.8a.tar.gz` and verify its SHA-256
   against the pinned archive digest.
2. Extract to a clean source directory and apply
   `patches/tmux-allow-kqueue-darwin.patch` with `patch -p1`; the script
   verifies both `setenv("EVENT_NOKQUEUE"/"EVENT_NOPOLL")` lines are removed.
3. Configure with `PKG_CONFIG_PATH` pinned to ncurses 6.6 and
   `--prefix=/usr/local`, then `make -j`.
4. Copy the unstripped `tmux` binary to `build/tmux-3.8a-kqueue`, verify the
   recorded SHA-256 (warning on mismatch) and verify the six-library closure.

## Verified behavior (stable 3.8a candidate)

- Foreground `tmux -L fg new-session -d -s x /bin/sh` returns rc 0 in
  **0.034 s** on both disposable 16 MiB and 32 MiB roots (4-trial range
  0.026–0.034 s); `jobs` is empty afterwards.
- Background client jobs finish (`done`), pane background jobs complete
  (`BGOK`), detached sessions / split panes (`%0`, `%1`) / `capture-pane`
  (`HELLO`) / `kill-server` work.
- PTY-backed interactive attach/detach passes (`PTY_OK`,
  `TPTY ok=1 status=0`) with session persistence after detach.
- Same-image baseline Homebrew 3.8a still stalls on foreground
  `new-session -d` (timeout after 4.049 s / 4.019 s).
- Size comparison: 3.8a kqueue binary is +58,024 B (+4.89%) vs baseline
  Homebrew 3.8a (1,186,272 B,
  `493727cd856ce1ffb57d4f66dcf6d7b26ffe894a3518b3b0fd64c6a57d3ea2a0`) and
  −79,600 B (−6.01%) vs prior patched `next-3.9` (1,323,896 B).

## Prior next-3.9 provenance (historical)

Before the stable 3.8a pin, this patch was verified against tmux `master`
commit `49a37d454c3c79af7799d695d427befc6c36eac9` (version string `next-3.9`),
built on Honk against Homebrew libevent 2.1.13, ncurses 6.6, utf8proc 2.12.0
and jemalloc 5.4.0. That stripped patched binary (via `install_name_tool` to
`libncursesw.6.dylib` and `strip -x`) had SHA-256
`09e5b459ee20e047368ac26ddcca8713608964a2bcec86d73a74da6e8ee11ec7`
(1,323,896 B). The 3.8a patch differs only in its hunk line offset
(`osdep-darwin.c` line 99 vs 104) and both remove the same two `setenv` lines.

## Known caveat

Non-attach tmux clients whose stdio is the serial `/dev/console` TTY can still
block separately on terminal-client handling; use `</dev/null >/tmp/out 2>&1`
for `ls`/`capture-pane`/`kill-server` in that harness. PTY-backed interactive
sessions and foreground `new-session -d` are the verified working paths.
