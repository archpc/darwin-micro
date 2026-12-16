# Phase 1.5 guest usability candidate — commands and evidence map

All operations were confined to `/Users/sein/Code/phase15-guest/` (candidate
tree `darwin-mu/`, disposable `work/`, logs/evidence/scripts/patches). Read-only
inputs: `/Users/sein/Code/darwin-micro` (vzprobe, vars, tmux patch/source docs,
matching worktree snapshots), `/Users/sein/.hermes/cache/scratch/phase1/inv-guest`
(custom utility sources), `/Users/sein/.hermes/cache/scratch/phase1/inv-serial`
(serial-patched disposable kernel), `/Users/sein/.hermes/cache/scratch/phase0`
(baseline fixture root). No canonical file, live Hermes state, network package,
sudo or physical disk was modified.

## Candidate source integration

```sh
# Copy verified custom sources from the prior investigation into candidate userspace/
cp /Users/sein/.hermes/cache/scratch/phase1/inv-guest/src/{sha256sum.c,base64.c,cmp.c,guest_freopen.c,fsinfo.c} \
   darwin-mu/userspace/

# Edits made in candidate tree (see patches/*.diff):
#   support/session-build.py: tic -e adds tmux-256color,screen,screen-256color
#   support/console-build.py: compile/stage tools + fsinfo, bin/hexdump symlink,
#     support/root-overlay staging, Cellar terminfo symlink, completion names
#   support/console.mk: CONSUMERS / CONSOLE_AUDIT / instruction-audit names

# Preserve baseline fixture-only files (Homebrew tmux bundle, libresolv, locale,
# retained phase-0 probes) as candidate support/root-overlay, copied read-only
# from the baseline root:
cp -Rp /Users/sein/.hermes/cache/scratch/phase0/shared/root-tree /tmp/ref-root
# overlay = files in ref-root not produced by candidate base console-build
# (see evidence/root-overlay.sha256 for exact hashes)
```

## Candidate build

```sh
cd /Users/sein/Code/phase15-guest/darwin-mu

# Read-only matching build inputs copied into candidate build/ because candidate
# has no .git metadata for session-build/apple-sources stamping:
#   build/session and build/console-runtime-root copied from
#   /Users/sein/Code/darwin-micro/.worktrees/darwin-micro-work/build/
# Source snapshots matched (diff -qr clean) and runtime archive hashes matched.

# Regenerate compiled terminfo with the patched tic selection:
rm -rf build/session/ncurses/terminfo
/usr/bin/tic -x -e 'vt100,vt102,vt220,xterm,xterm-256color,ansi,dumb,tmux-256color,screen,screen-256color' \
  -o build/session/ncurses/terminfo ncurses/ncurses/misc/terminfo.src

# Rebuild console objects, link, and stage root tree:
python3 support/console-build.py objects    # logs/candidate-fix-objects.log
python3 support/console-build.py link       # logs/candidate-fix-link.log
python3 support/console-build.py stage-root # logs/candidate-fix-stage.log

# Runtime closure audit (fixture overlay excluded for source-runtime closure):
# see scripts/collect_evidence.py / logs/audit-runtime-no-overlay.log; result:
# Runtime file closure PASS: 65 ARM64 files; static dyld; no shared cache or host paths
```

Baseline candidate root was built before edits (`work/cand-base-tree`) and
combined with `support/root-overlay` + the same optional `fsinfo` probe to form
`work/measure-base-tree`.

## Images

```sh
cd /Users/sein/Code/phase15-guest
python3 darwin-mu/support/root-image.py --tree work/measure-base-tree --output work/imgs/base16.hfs --size 16m
python3 darwin-mu/support/root-image.py --tree darwin-mu/build/root/console-tree --output work/imgs/fix16.hfs --size 16m
python3 darwin-mu/support/root-image.py --tree darwin-mu/build/root/console-tree --output work/imgs/fix32.hfs --size 32m

K=/Users/sein/Code/phase15-guest/darwin-mu/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric
for n in base16 fix16 fix32; do
  KERNEL="$K" ROOT_IMAGE="$PWD/work/imgs/$n.hfs" sh work/loader/build.sh > logs/loader-$n.log 2>&1
  cp work/loader/build/esp.img work/imgs/$n.img
done

# Diagnostic image with patched kqueue tmux + tmux-pty-test (not product staging):
rm -rf work/diag-tree && cp -Rp darwin-mu/build/root/console-tree work/diag-tree
cp work/tmux-build/tmux-kqueue-orig work/diag-tree/opt/homebrew/bin/tmux-src
cp work/tmux-select work/diag-tree/opt/homebrew/bin/tmux-select
cp /Users/sein/Code/darwin-micro/.worktrees/darwin-micro-work/build/console/tmux-pty-test work/diag-tree/usr/libexec/tmux-pty-test
python3 darwin-mu/support/root-image.py --tree work/diag-tree --output work/imgs/diag16.hfs --size 16m
KERNEL="$K" ROOT_IMAGE="$PWD/work/imgs/diag16.hfs" sh work/loader/build.sh > logs/loader-diag16.log 2>&1
cp work/loader/build/esp.img work/imgs/diag16.img

# Serial-patched diagnostic ESP (read-only disposable kernel from inv-serial):
PK=/Users/sein/.hermes/cache/scratch/phase1/inv-serial/work/xnu-patched-pa-fifo/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric
KERNEL="$PK" ROOT_IMAGE="$PWD/work/imgs/fix16.hfs" sh work/loader/build.sh > logs/loader-fix16-serialpatched.log 2>&1
cp work/loader/build/esp.img work/imgs/fix16-serialpatched.img
```

## Guest boots and tests

Driver `scripts/guest.py` invokes read-only canonical vzprobe with a fresh
`vars.bin` copy per boot; tracks 15-chunk RX budget by default, allows raised
limit only for the serial-patched disposable kernel. Raw serial bytes and
per-boot `results.json` are under `work/boots/<tag>/` and copied to
`logs/boots/<tag>/`.

```sh
python3 scripts/run_measure.py             # baseline/fix16/fix32 boots + fsinfo
python3 scripts/run_tools.py               # tools-a, tools-b, terminfo-a, hf1-a, hf1-reopen
python3 scripts/run_tmux.py                # tmux matrix cases (all tags; incremental JSON)
python3 scripts/run_tmux.py <tag...>       # subset re-runs (e.g. diag cases)
python3 scripts/run_tmux_recover.py        # foreground Ctrl-C / session probe
python3 scripts/collect_evidence.py        # manifests, delta CSV, results.json
```

Boot tags present under `work/boots/`: `measure-base16`, `measure-fix16`,
`measure-fix32`, `tools-a`, `tools-b`, `terminfo-a`, `hf1-a`, `hf1-reopen`,
`pty-probe`, `env-check`, `serialpatched-smoke`, and tmux cases:
`tmux-base-fg`, `tmux-base-fg-env`, `tmux-base-bg`, `tmux-fix-fg`,
`tmux-fix-fg-redirboth`, `tmux-fix-fg-redirin`, `tmux-fix-fg-redirout`,
`tmux-fix-bg-noredir`, `tmux-fix-bg-workaround`, `tmux-fix-bg-jobs`,
`tmux-fix-bg-killclient`, `tmux-fix-bg-kill9`, `tmux-fix-term-dumb`,
`tmux-fix-term-vt100`, `tmux-fix-term-xterm`, `tmux-fix-term-tmux`,
`tmux-fix-serial-fg`, `tmux-fix-serial-fg-redirboth`, `tmux-kq-fg`,
`tmux-kq-fg-redirboth`, `tmux-kq-bg`, `tmux-kq-bg-jobs`, `tmux-kq-bg-v`,
`tmux-kq-pty`, `tmux-kq-workflow`, `tmux-select-fg`,
`tmux-select-fg-redirboth`, `tmux-select-bg`, `tmux-select-bg-jobs`,
`tmux-select-bg-v`, `tmux-fix-fg-recover`, `tmux-select-fg-recover`.

Representative guest commands (fresh VM; lines <180 B, <=15 chunks):

```sh
ls -l /usr/share/terminfo/74/tmux-256color /usr/share/terminfo/73/screen*
ls -l /opt/homebrew/Cellar/ncurses/6.6/share/terminfo
printf 'ALPHA\nbeta\n' > /w/n
sha256sum /w/n; cksum /w/n; base64 /w/n
base64 /w/n > /w/b; base64 -d /w/b > /w/r; cmp /w/n /w/r && echo CMPOK
od -An -tx1 /w/n; hexdump -C /w/n
printf 'AAEC/w==' | base64 -d > /w/x; od -An -tx1 /w/x; base64 /w/x
sed -i '' 's/ALPHA/DERIVED/' /w/n
sha256sum /w/n > /w/n.sha; base64 /w/n > /w/n.b64; cat /w/n.sha; cat /w/n.b64
TERM=tmux-256color less -F /w/n </dev/null
printf 'q!\n' | TERM=tmux-256color vim -es /w/n
/usr/libexec/fsinfo
```

## tmux stall experiments

```sh
# Local source copy (preserves /tmp/darwin-mu-tmux read-only; commit 49a37d45):
cp -Rp /tmp/darwin-mu-tmux work/tmux-build
cp work/tmux-build/tmux work/tmux-build/tmux-kqueue-orig  # SHA 09e5b459...

# Forced-select variant (same source, restore two setenv lines in osdep-darwin.c):
cp -Rp work/tmux-build work/tmux-select-build
# edit osdep-darwin.c to add setenv("EVENT_NOKQUEUE","1",1); setenv("EVENT_NOPOLL","1",1);
make -C work/tmux-select-build -j8
install_name_tool -change /usr/lib/libncurses.5.4.dylib \
  /opt/homebrew/opt/ncurses/lib/libncursesw.6.dylib work/tmux-select-build/tmux
strip -x work/tmux-select-build/tmux
cp work/tmux-select-build/tmux work/tmux-select            # SHA 7b3dcd30...
```

Representative guest tmux commands:

```sh
tmux -L fg new-session -d -s x /bin/sh                         # hangs (select)
tmux -L fg new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1 # hangs
TERM=dumb tmux -L d new-session -d -s x /bin/sh                # hangs
tmux -L t new-session -d -s x /bin/sh </dev/null >/tmp/o 2>&1 & p=$!; echo P$p
sleep 1; jobs -l; tmux -L t ls </dev/null >/tmp/l 2>&1; cat /tmp/l
kill -9 $p                                                     # cleans stuck client; session survives
tmux -L t send-keys -t x 'echo P_$TERM >/tmp/p' Enter </dev/null >/tmp/s 2>&1
sleep 1; cat /tmp/p                                            # P_tmux-256color

# Diagnostic image:
/opt/homebrew/bin/tmux-src -L fg new-session -d -s x /bin/sh   # rc 0 ~0.03-0.05s
/opt/homebrew/bin/tmux-select -L fg new-session -d -s x /bin/sh # hangs ~6s
/usr/libexec/tmux-pty-test                                     # PTY_OK, ok=1 status=0
/usr/libexec/pty-probe                                         # PTY PASS
```

## Evidence map

- `REPORT.md`, `COMMANDS.md`, `results.json`, `SHA256SUMS`.
- `patches/`: `session-build.py.diff`, `console-build.py.diff`,
  `console.mk.diff`, `tmux-allow-kqueue-darwin.patch`.
- `evidence/`: `fixed-root-files.csv`, `base-root-files.csv`,
  `delta-files.csv`, `fixed-root-files.sha256`, `fixed-root-symlinks.txt`,
  `root-overlay.sha256`, `inputs.sha256`, `image-hashes.sha256`,
  `boot-logs.sha256`, `audit-runtime-no-overlay.json`,
  `tmux-client-log-excerpt.txt`.
- `logs/`: candidate build/audit logs, `run-tools.log`, `run-tmux*.log`,
  `measure-boots.log`, `collect_evidence.log`, and raw per-boot
  `logs/boots/<tag>/{serial.raw,results.json,vzprobe.stderr}`.
- `scripts/`: `guest.py`, `run_measure.py`, `run_tools.py`, `run_tmux.py`,
  `run_tmux_recover.py`, `collect_evidence.py`.
- `work/`: disposable trees/images (`work/imgs/{base16,fix16,fix32,diag16,fix16-serialpatched}.{hfs,img}`),
  `work/boots/`, `work/tmux-build/`, `work/tmux-select-build/`, loader scratch,
   and host fixture files.
