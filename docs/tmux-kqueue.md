# tmux on Darwin/µ: Darwin-specific kqueue patch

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
attach/detach and server shutdown work.

## Patch

`patches/tmux-allow-kqueue-darwin.patch` is the minimal Darwin/µ-specific
change: remove the two `setenv("EVENT_NOKQUEUE"/"EVENT_NOPOLL", ...)` calls in
`osdep_event_init()`. It does not modify libevent, does not alter libevent's
validation checks, and preserves tmux behavior on other platforms. The
existing `unsetenv()` calls remain harmless.

Tested source: tmux `master` commit `49a37d454c3c79af7799d695d427befc6c36eac9`
(version string `next-3.9`), built on Honk against Homebrew libevent 2.1.13,
ncurses 6.6, utf8proc 2.12.0 and jemalloc 5.4.0.

## Reproducible build

Use `scripts/build-tmux.sh`:

1. Clone tmux at the pinned commit `49a37d454c3c79af7799d695d427befc6c36eac9`.
2. Apply `patches/tmux-allow-kqueue-darwin.patch` with `patch -p1`.
3. Run `./configure --prefix=/usr/local`, `make -j`, then
   `install_name_tool -change /usr/lib/libncurses.5.4.dylib
   /opt/homebrew/opt/ncurses/lib/libncursesw.6.dylib tmux` (the build host
   links `-lncurses` to the system stub; Darwin/µ stages `libncursesw.6.dylib`).
4. Strip the binary (`strip -x`) and record its SHA-256. On Honk, the resulting binary SHA-256 is `09e5b459ee20e047368ac26ddcca8713608964a2bcec86d73a74da6e8ee11ec7`.

The binary is staged into `build/root/console-tree/opt/homebrew/bin/tmux-src`
for tests only; the baseline root image remains tmux-free. The stripped patched
binary plus `probes/userspace/tmux-pty-test.c` produced milestone 012.

## Verified behavior

- `tmux-pty-test`: `forkpty` on `/dev/ttys000`; interactive `new-session`
  rendered status bar; pane printed `PTY_OK`; `C-b d` detached; client exited 0;
  server persisted; `capture-pane -p` returned `PTY_OK`; `kill-server`
  succeeded.
- `tmux new-session -d` works in the guest.
- External `tmux ls` / `capture-pane` work with stdin/stdout redirected away
  from the serial console (`</dev/null >/tmp/out 2>&1`).
- Pane workflow verified: `split-window` creates `%1`, `list-panes` reports
  `%0:sh` and `%1:sh`, and `capture-pane -p -t t:0.1` returns `PANE1`;
  `kill-server` succeeds.

## Known caveat

Direct foreground tmux client commands whose stdio is `/dev/console` still
hang in terminal-client handling; this is isolated from kqueue, select, socket
transport, forkpty, and libevent's checks. PTY-backed interactive sessions and
redirected/non-tty external clients are the verified working paths.
