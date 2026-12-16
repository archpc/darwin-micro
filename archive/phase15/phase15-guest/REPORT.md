# Phase 1.5 workstream 2 — guest usability candidate

Date: 2026-12-16 (EST). Scope: isolated candidate tree
`/Users/sein/Code/phase15-guest/darwin-mu` (copy of `work-vz`, no `.git`).
Canonical Darwin/µ repositories, live Hermes state, firmware, physical disks and
the network were not modified; no `sudo` or package installation was used.
All disposable roots/images/logs/hashes are under
`/Users/sein/Code/phase15-guest/`. Boot results are fixture measurements, not
product guarantees.

## Bottom line

- Integrated the minimal terminfo fix and the five required offline utilities
  (`sha256sum`, `base64`, `cmp`, `cksum`, `od`/`hexdump`) into the candidate
  `support/` staging scripts and `userspace/` sources, and built the candidate
  root tree (`build/root/console-tree`). Optional `screen`/`screen-256color`
  entries, `fsinfo` measurement probe and zsh completions for the new tools are
  also staged; `diff` is deferred (no pinned source; `cmp` + `sha256sum` cover
  exactness).
- Rebuilt disposable 16 MiB and 32 MiB HFS+ roots and ESP images from the
  candidate root. All booted to `darwin#`: 16 MiB baseline 2.348 s, fixed
  16 MiB 2.355 s, fixed 32 MiB 2.355 s. Fixed 16 MiB has **998** free 4 KiB
  blocks (`bavail` 958; 4,087,808 B `bfree`); baseline measurement tree (same
  optional `fsinfo`) had 1,064 free blocks. Footprint delta is **66 blocks =
  270,336 B** (17 new entries; 271,169 B of added file/symlink data).
- Booted 23 tool/terminfo/HF1 checks: all pass; hashes, `cksum`, base64, `od`
  and `hexdump` match host outputs. HF1-like edit/script/hash/save-reopen flow
  works, including reopening after zsh restart in the same boot. Empty-input
  base64 differs from macOS (0 bytes vs one newline), as in the prior
  investigation.
- **Foreground tmux stall root cause is isolated to tmux's Darwin osdep forcing
  libevent `select`**: `EVENT_NOKQUEUE=1`/`EVENT_NOPOLL=1` make the client event
  loop stop after `client loop enter` without dispatching the server reply, so
  the foreground client never returns even though the server creates the
  detached session. The same tmux source with those two `setenv` calls removed
  uses kqueue and completes foreground `new-session -d` in ~0.03–0.05 s.
  Terminfo, PTY allocation, job control, serial RX and terminal capabilities
  were ruled out as causes (details below). Workaround verified: background
  session creation works but leaves the select-mode client process stuck until
  `kill -9` or VM teardown. Minimal fix proposal: apply the existing canonical
  `tmux-allow-kqueue-darwin.patch` (two-line removal in `osdep-darwin.c`) or
  stage the locally built/tested patched binary (`09e5b459…`); no network used.

## 1. Inputs and provenance

| Input | SHA-256 / note |
|---|---|
| Baseline kernel (`darwin-mu/xnu/.../kernel.development.vzgeneric`) | `fb26a5da5fabc44b75a94470116b82fd06c2c88cd092f6731737be41874288b8` (11,510,928 B) |
| Serial-patched disposable kernel (read-only from `inv-serial/work/xnu-patched-pa-fifo/...`) | `4c921ea776147412d126f02098eedaeb342371c38f454901726e135229d26de7` (used only for isolation) |
| `vzprobe` (read-only) | `71541ce4dc54edc0dc99b7edbdbb99886e5bbc6063a3ae51e105402e107b745d` |
| `vars.bin` source (fresh copy per boot) | `999d6b5dd28fda9c4080fd5af497b7996acbde5c910e383b8ce8ce03df56a4e4` |
| Baseline fixture root reference (`phase0/shared/root-tree`) | 368 files / 3 symlinks / 408 entries; tree digest `b91e5ad97641e89d8801709c668d5d139ad608a8c09e698e02a15418b73a98d3` |
| Candidate baseline measurement tree (`work/measure-base-tree`) | 369 files / 3 symlinks / 408 entries; 10,869,518 file bytes; digest `893077274527bc15cd89879381bdce62a3a786e9ecd3361bf7e083ba5806be84` |
| Candidate fixed root (`darwin-mu/build/root/console-tree`) | 383 files / 5 symlinks / 430 entries; 11,106,738 file bytes; digest `2fdf00e41724883912d2db282a3e10596b3de5a0f32b022c1c329c8b20763997` |
| Baseline Homebrew tmux 3.8a | `493727cd856ce1ffb57d4f66dcf6d7b26ffe894a3518b3b0fd64c6a57d3ea2a0` (1,186,272 B); strings contain `EVENT_NOKQUEUE` / `EVENT_NOPOLL` |
| Patched tmux `next-3.9` (`tmux-kqueue-orig`) | `09e5b459ee20e047368ac26ddcca8713608964a2bcec86d73a74da6e8ee11ec7` (1,323,896 B) |
| Forced-select tmux `next-3.9` (`tmux-select`) | `7b3dcd302bdf7d0f0c14f49dfc41192e35eb761d20978481c9f643d000455106` (1,323,896 B) |

Candidate build note: the candidate tree has no `.git` metadata, so
`support/apple-sources.py` full source-lock checking and `session-build.py`
git-stamp checks cannot run there. The session/runtime component source
snapshots in candidate match the read-only `darwin-micro-work` worktree
(`ncurses`, `zsh`, `less`, `vim`, `bearssl`, `file_cmds`, `shell_cmds` diff clean
against it), and all runtime component archive hashes matched. Prebuilt
`build/session` and `build/console-runtime-root` were copied read-only from that
matching worktree into candidate `build/`; console binaries and the new tools
were rebuilt in candidate with candidate sources and candidate
`runtime-compat.h`/headers. `support/` diffs were generated against the original
`work-vz` copies and are in `patches/`.

## 2. Candidate integration

Files modified in candidate tree (`/Users/sein/Code/phase15-guest/darwin-mu`):

- `support/session-build.py`: `tic -e` selection now
  `vt100,vt102,vt220,xterm,xterm-256color,ansi,dumb,tmux-256color,screen,screen-256color`.
- `support/console-build.py`: compiles `sha256sum` (custom C + BearSSL
  `sha2small`/`dec32be`/`enc32be`), `base64` (custom C), `cmp` (custom C),
  `cksum` (pinned `file_cmds/cksum`, unmodified), `od` (pinned
  `shell_cmds/hexdump` + `-Dbcmp=memcmp -Dfreopen=guest_freopen` and
  `guest_freopen.c`), and optional `fsinfo`; stages them to `/bin/*`,
  `/usr/libexec/fsinfo`, symlinks `/bin/hexdump -> od`; stages the baseline VZ
  fixture bundle from `support/root-overlay` (Homebrew tmux + four dylibs,
  `usr/lib/libresolv.9.dylib`, `C.UTF-8/LC_CTYPE`, retained phase-0 probes);
  creates `/opt/homebrew/Cellar/ncurses/6.6/share/terminfo -> /usr/share/terminfo`;
  includes new tool names in the zsh completion install set.
- `support/console.mk`: adds new tools/`fsinfo` to `CONSUMERS`,
  `CONSOLE_AUDIT` and instruction-audit inputs.
- New candidate `userspace/` sources copied from the verified prior
  investigation: `sha256sum.c`, `base64.c`, `cmp.c`, `guest_freopen.c`,
  `fsinfo.c` (hashes in `results.json` and `evidence/`).
- New `support/root-overlay/`: exact baseline fixture-only files previously
  staged outside `console-build.py`, copied read-only from the baseline root
  (`evidence/root-overlay.sha256`). This preserves baseline parity; production
  review may choose to keep this fixture overlay separate from core staging.
- Built `build/root/console-tree`, 16 MiB and 32 MiB HFS+ roots and ESP images.
- `patches/`: `session-build.py.diff`, `console-build.py.diff`,
  `console.mk.diff`, and `tmux-allow-kqueue-darwin.patch`.

New built tool files in fixed root (all depend only on
`/usr/lib/libSystem.B.dylib`, loaders `/usr/lib/dyld`; undefined symbol counts
16/12/13/21/57 and fsinfo 5):

| Install path | Size (B) | SHA-256 |
|---|---:|---|
| `/bin/sha256sum` | 36,504 | `7df0c690514c040f08d59e64bbd656f22f0d81501b52621bd7bc35e7748645db` |
| `/bin/base64` | 34,408 | `773b09773dd58db67e14f111732b5e13477632f770c426ef5f06e98d388138fa` |
| `/bin/cmp` | 34,256 | `72256ab4b4c61dfbee7e3c51367a1a7c01b5b59ea150a78c27821b0757844560` |
| `/bin/cksum` | 53,160 | `ed55b3fa6cbfe98f937d7e1faba51c63be9aae6da0c2ac76dbe385cbf0c9e43a` |
| `/bin/od` | 60,096 | `1c272167bd4e01c7b12695128be26c583afd868032302fba11295744146b1b93` |
| `/bin/hexdump` | symlink -> `od` | — |
| `/usr/libexec/fsinfo` (optional) | 33,928 | `132f91ee59e9b0b3e009b5ead6650e36fb2c556c7754f83b69014f5b6a966a86` |

Terminfo entries compiled from candidate `ncurses/ncurses/misc/terminfo.src`
with host `/usr/bin/tic -x`: 12 entries total, baseline 9 plus
`/usr/share/terminfo/74/tmux-256color` (2,010 B,
`034948b69f5d18a18379e0a1443c615c6535c8d5ea5adfd92690be12b0de7414`),
`/usr/share/terminfo/73/screen` (1,587 B,
`57c2888ffb9d7632381dc6191657abda998ca5f0958ad5787f848ff2206198f9`),
`/usr/share/terminfo/73/screen-256color` (1,912 B,
`13fd658c693283ffb495d7f473bf525422e312e199bff6e64abdb70db5b22f46`);
Cellar symlink
`/opt/homebrew/Cellar/ncurses/6.6/share/terminfo -> /usr/share/terminfo`.

Runtime closure audit on the root with baseline Homebrew overlay removed:
`Runtime file closure PASS: 65 ARM64 files; static dyld; no shared cache or
host paths` (`logs/audit-runtime-no-overlay.log`,
`evidence/audit-runtime-no-overlay.json`). User-instruction audit passes for all
staged binaries including new tools (`logs/candidate-audit-instructions.log`).
The full tree including the baseline Homebrew fixture overlay fails
`audit-runtime.py` only with the expected unreferenced-dylib list (the four
Homebrew dylibs plus `libresolv.9.dylib`), because those fixture files are not
part of the source-runtime closure (`logs/candidate-audit-runtime.log`,
preserved).

## 3. Images, footprint, boot and free space

Images built under `work/imgs/` with candidate `support/root-image.py` and the
read-only VZ loader recipe (`work/loader/build.sh`); ESPs are 64,000,000 B.

| Image | Root tree | Image SHA-256 | Boot to prompt (s) | `fsinfo /` |
|---|---|---|---:|---|
| `base16.img` | `work/measure-base-tree` (candidate baseline + fixture overlay + fsinfo) | `8aff6ad056a62bb2d1f4462e49b0943c47d31af2d69196b18382c653721935e6` | 2.348 | `blocks=4096 bsize=4096 bfree=1064 bavail=1024 free_bytes=4358144` |
| `fix16.img` | candidate fixed root | `ab8673b4fe07055762d881c70be968fac897836d705f039ab733b651ff5e7194` | 2.355 | `blocks=4096 bsize=4096 bfree=998 bavail=958 free_bytes=4087808` |
| `fix32.img` | candidate fixed root | `4073fe83c90a1851a9540a0d90bb51c8669a10a1dcbd8459d8fd29a6984d7227` | 2.355 | `blocks=8192 bsize=4096 bfree=5030 bavail=4949 free_bytes=20602880` |

All three booted and images were byte-unchanged after VM teardown
(`work/measure-results.json`; raw logs `work/boots/measure-*/serial.raw`,
copied to `logs/boots/`).

- **16 MiB footprint delta:** 1,064 -> 998 free blocks = **66 blocks
  (270,336 B)** consumed. `bavail` 1,024 -> 958. File-level delta: **17 new
  entries**, 271,169 B file/symlink data (HFS allocated 299,008 B before
  filesystem packing/slack effects). Breakdown: five required tool binaries
  218,424 B; `hexdump` symlink 2 B; optional `fsinfo` 33,928 B; three terminfo
  entries 5,509 B; Cellar symlink 19 B; six new zsh completion functions
  13,287 B (`evidence/delta-files.csv`).
- Prior inv-guest reference measured 1,065 -> 1,004 free blocks (61 blocks) on
  its baseline/fix trees, without the six completion files. Candidate values
  differ by one block on the baseline (candidate relink/debug-path byte
  differences) and include the six added completion files (6 blocks),
  consistent with 66 vs 61.
- 16 MiB fixed has ~3.90 MiB `bfree` (~3.74 MiB `bavail`), **not enough for a
  4 MiB workspace artifact**; 32 MiB fixed has 5,030 free blocks (~19.65 MiB
  `bfree`, 4,949 `bavail`), boot-verified. Keep 32 MiB for HF1 workspace work,
  16 MiB as boot/fallback.

## 4. Guest verification

Raw serial bytes and structured results are under `work/boots/<tag>/` and
copied to `logs/boots/<tag>/`; runner scripts are in `scripts/`. Every test
used a fresh `vars.bin` copy and stayed within the unpatched kernel's 15-chunk
RX budget (except the explicitly labelled serial-patched smoke/tmux tests).

### Tools (fix16, `tools-a`/`tools-b`)

- `sha256sum /w/n` (`ALPHA\nbeta\n`) = `95bf16ee…f0834  /w/n`; `cksum` =
  `3514532312 11 /w/n`; `base64` = `QUxQSEEKYmV0YQo=`; `od -An -tx1` and
  `hexdump -C` byte-for-byte match host.
- Binary decode test (`AAEC/w==` -> `00 01 02 ff`) round-trips through
  `base64 -d`/`base64`/`od`/`sha256sum`/`cksum`, matching host.
- `cmp` returns 1 with `differ: byte 2, line 1`; `cmp -s` silent rc 1; equal
  files return 0. `command -v diff` rc 1 (deferred).
- stdin forms (`sha256sum <`, `base64 <`, `printf | base64 -d`) and error
  paths (missing file rc 1; invalid base64 char rc 1) work. Empty-input base64
  emits 0 bytes vs macOS one newline (documented compatibility difference).

### Terminfo / editors (fix16, `terminfo-a`)

- All three new terminfo files and the Cellar symlink exist.
- `TERM=tmux-256color less -F`, `TERM=tmux-256color vim -es`,
  `TERM=screen less -F`, `TERM=screen vim -es`, `TERM=vt100 vim -es`,
  `TERM=xterm-256color less -F` all exit 0 (vim emits only the known
  `host_statistics64()` warning).
- zsh completion files `_base64`, `_cksum`, `_cmp`, `_hexdump`, `_md5sum`,
  `_od` are staged from the source tree.

### HF1-like offline flow (fix16, `hf1-a`/`hf1-reopen`)

- `printf 'ALPHA\nbeta\n' > /w/n`; `sed -i '' 's/ALPHA/DERIVED/' /w/n` produces
  `DERIVED\nbeta\n`; written shell script `/w/h` runs `sha256sum` and `cksum`
  producing `4896e370…3731f  /w/n` and `334976697 13 /w/n` (match host).
- `sha256sum > /w/n.sha`, `base64 > /w/n.b64`, `vim -es` substitution
  `beta` -> `BETA` saved; final file hash
  `f3a6fca088b981087346e24db62654f4266602af7612332aca6e3eae53b53a69` matches
  host. Shell `exit` respawns a fresh zsh in the same boot; `/w/saved`,
  `sha256sum` (`44f94c25…4227a`) and base64 reopen intact.
- 23/23 structured verification checks pass (`results.json`
  `tool_verification.checks`).

## 5. Foreground tmux stall investigation

All tmux cases and raw logs are in `work/tmux-results.json`,
`work/tmux-recover-results.json`, `work/tmux-workaround-results.json`,
`work/boots/tmux-*/`, and `logs/run-tmux-*.log`.

### Reproduction and isolation matrix

| Case | Image/condition | Outcome |
|---|---|---|
| baseline `tmux -L b new -d -s x 'echo hi'` | base16 | rc 1 in 0.032 s: `can't find terminfo database` |
| baseline with `TERMINFO=/usr/share/terminfo` | base16 | **timeout 5.037 s** (stall remains after path override) |
| baseline background redirected + `tmux ls` | base16 | session `x` listed (`x: 1 windows`); server path works |
| fixed foreground `tmux -L fg new-session -d -s x /bin/sh` | fix16 | **timeout 6.003 s** |
| fixed foreground, stdin+stdout redirected | fix16 | **timeout 6.013 s** |
| fixed foreground, stdin only / stdout only redirected | fix16 | **timeout ~6.02 s** each |
| fixed foreground `TERM=dumb/vt100/xterm-256color/tmux-256color` | fix16 | **timeout ~6.02 s** each |
| fixed foreground on serial-patched kernel | fix16-serialpatched | **timeout 6.029 s** |
| fixed foreground redirected on serial-patched kernel | fix16-serialpatched | **timeout 6.073 s** |
| fixed background create (`&`, no redirect) | fix16 | shell returns, session `x` listed; `jobs -l` shows client **still running** |
| fixed background workaround + `send-keys` pane | fix16 | session, `ls` and pane `P_tmux-256color` work; background job remains running until `kill -9` (`tmux-fix-bg-kill9`: job `killed`, session persists) |
| patched kqueue master foreground `tmux-src -L fg new-session -d` | diag16 | **rc 0 in 0.047 s** |
| patched kqueue master foreground redirected | diag16 | **rc 0 in 0.040 s** |
| patched kqueue master background + `jobs` | diag16 | job `done`; session works |
| patched kqueue master pane workflow | diag16 | `P_tmux-256color`, `kill-server` rc 0 |
| patched kqueue master PTY test | diag16 | `TPTY pty=/dev/ttys000 pid=28`, `PTY_OK`, `TPTY ok=1 status=0` |
| forced-select master foreground (`tmux-select`) | diag16 | **timeout 6.009 s** |
| forced-select master foreground redirected | diag16 | **timeout 6.029 s** |
| forced-select master background + `jobs` | diag16 | session listed; job **still running** (client stuck) |
| `pty-probe` | fix16 | `PTY_DEVICE /dev/ttys000`, `PTY_CHILD_OK`, `PTY PASS` |
| environment (`stty`) | fix16 | `TERM=vt100`, `/dev/console` and `/dev/tty` present, 24x80 standard console termios |

### Root cause evidence

The `-v` client debug log (`evidence/tmux-client-log-excerpt.txt`) shows the
forced-select client uses `libevent 2.1.13-stable select`, sends messages and
reaches `client loop enter`, then **never logs the server reply or loop exit**
(`jobs` still `running`). The kqueue build of the same source logs
`using libevent 2.1.13-stable kqueue`, `peer … message 203` (server exit/ready),
and `client loop exit`; its background job becomes `done` and foreground returns
in ~0.03–0.05 s. Homebrew tmux 3.8a contains `EVENT_NOKQUEUE`/`EVENT_NOPOLL`
strings and exhibits the same foreground stall as the forced-select master
build, while the patched kqueue master does not.

Component isolation conclusions:

- **terminfo:** baseline fails fast on database lookup; after symlink + entries
  all TERM values resolve and editors work, but tmux foreground still stalls
  even with `TERM=dumb` or fully redirected stdin. Not the cause.
- **unpatched tmux 3.8a / libevent select:** forced-select master reproduces the
  exact stall; same source with kqueue allowed works. Primary cause.
- **PTY/pty allocation:** `pty-probe` and `tmux-pty-test` (forkpty on
  `/dev/ttys000`, pane output, detach, `PTY_OK`) pass; not PTY allocation.
- **job control:** redirecting stdio does not help; backgrounding only hides
  the wait—the select-mode client remains stuck `running` while the server
  creates the session. Not a job-control failure; background masks the stalled
  client.
- **serial RX/input:** identical stall on the read-only serial-patched disposable
  kernel (`4c921e…`), and the serial-patched kernel accepts 21 commands in a
  smoke boot (`serialpatched-smoke`, all rc 0). The baseline 16x64-byte RX bug
  is not the tmux cause and its fix remains a separate workstream, not
  integrated here.
- **terminal capability:** all tested TERM values (including `dumb`) stall;
  redirected stdin skips terminfo loading and still stalls. Not capability.

### Workaround and minimal fix proposal

- **Temporary workaround (verified):** create detached sessions in the shell
  background with redirected stdio, e.g.
  `tmux -L t new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1 &`, then poll
  `tmux -L t ls` and use `send-keys`/external redirected clients. The session and
  pane (`P_tmux-256color`) work, but the tmux client process remains stuck
  (`jobs` shows `running`) until SIGKILL (`kill -9 $p`) or VM teardown; Ctrl-C
  does not recover the foreground shell in our probe.
- **Minimal product fix proposal:** apply the existing canonical patch
  `patches/tmux-allow-kqueue-darwin.patch` (remove
  `setenv("EVENT_NOKQUEUE", "1", 1)` and `setenv("EVENT_NOPOLL", "1", 1)` from
  `osdep-darwin.c`) and rebuild/stage a patched tmux. Verified locally on
  source commit `49a37d454c3c79af7799d695d427befc6c36eac9` (`next-3.9`): the
  patched binary `09e5b459…` works foreground, detached, pane, and PTY-backed
  interactive test with the existing four Homebrew dylibs + `libresolv`.
  Homebrew tmux 3.8a source is not present locally and network clone was
  prohibited; applying the same two-line change to 3.8a source and rebuilding
  would preserve 3.8a closure/size, or staging the tested `next-3.9` binary
  (+137,624 B, same dylib closure) is an explicit product decision. Until then,
  do not claim interactive foreground tmux attach support; use the background
  workaround only with the client-cleanup caveat.

## 6. Limits, retained ceilings and evidence map

- No compiler, networking, durable storage, service, new dylib closure or
  persistent-storage claim was added. `diff`, `du`, `date`, `expr`, `tar`,
  `sync` remain absent; `diff` deferred. Root remains volatile RAM-backed HFS+.
- 16 MiB fixed root free space is 998 blocks / 4,087,808 B; 32 MiB root is
  recommended for HF1 workspace artifacts and boot-verified.
- Serial RX budget/fix is unchanged in this candidate; tests on current kernel
  used <=15 chunks and raw logs preserve the baseline constraint.
- Full `audit-runtime.py` over the candidate root with the baseline fixture
  overlay flags the four Homebrew dylibs + `libresolv.9.dylib` as unreferenced
  by the source-runtime closure (expected fixture-only exception); the
  overlay-free audit passes 65 ARM64 files and instruction audit passes.
- Evidence index: `results.json` (structured measurements, file delta, checks,
  tmux matrix, root cause/proposal); `evidence/` (tree/file manifests, hashes,
  images, audit, tmux log excerpt); `logs/` (build/run logs, raw boot logs under
  `logs/boots/`); `scripts/` (guest driver, runners, evidence collector);
  `patches/` (candidate support diffs + tmux kqueue patch); `work/imgs/` and
  `work/boots/` (disposable images and raw serial bytes).
