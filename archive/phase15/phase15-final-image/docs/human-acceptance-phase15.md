# Phase 1.5 consolidated image — human acceptance procedure

Status: **human evaluation NOT yet performed.** This document defines the
procedure a person must execute interactively. No part of this procedure was
performed by a human as of 2026-12-16 (EST), and it must not be marked passed
without a named person performing the checks and recording a disposition.
Machine-run evidence is recorded separately in
`docs/phase15-consolidated-image.md`; it does not replace human acceptance.

Scope: disposable VZ boot of the canonical image
`/Users/sein/Code/darwin-micro/build/darwin-mu-vz.img` (64,000,000 B, SHA-256
`89b8c7e428124f176c3b86d3b053cab4d33a5574d78f6ed228efdb4a9e4a41c8`). No `sudo`,
no physical disk, no firmware change, no live Hermes state, no GUI,
`virtio-blk`, or multi-principal work. The root is a volatile RAM-backed HFS+
volume; a reboot discards guest state.

## 0. Preconditions and safety

- macOS arm64 host with the canonical `host/vzprobe/vzprobe` binary and
  `host/vzprobe/vars.bin` (SHA-256
  `999d6b5dd28fda9c4080fd5af497b7996acbde5c910e383b8ce8ce03df56a4e4`).
- **Never boot the canonical image in place.** Always boot a disposable copy
  and a fresh copy of `vars.bin`.
- One VM at a time on the serial console. All commands below are typed into
  the guest console unless prefixed with `host`.
- Preserve the raw serial stream (for example with `tee`). The human observer
  may use either a terminal running `vzprobe` directly or the helper
  `scripts/human-acceptance-phase15.sh`, which prints this checklist, boots a
  disposable copy, saves raw serial bytes, and collects your own observations.
  The helper never evaluates output and never auto-passes.

### Preparing a disposable session (host)

```sh
cd /Users/sein/Code/darwin-micro
WORK=$HOME/Code/phase15-human-$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p "$WORK"
cp build/darwin-mu-vz.img "$WORK/disk.img"
cp host/vzprobe/vars.bin "$WORK/vars.bin"
shasum -a 256 build/darwin-mu-vz.img "$WORK/disk.img" > "$WORK/hashes.before"
cat "$WORK/hashes.before"
# Boot one disposable VM; 1800 is the VM lifetime in seconds.
host/vzprobe/vzprobe "$WORK/disk.img" "$WORK/vars.bin" 1800 2>"$WORK/vzprobe.stderr" | tee "$WORK/serial.raw"
```

Record the wall-clock time at invocation and at the `darwin# ` prompt (or use
`time host/vzprobe ...`). Exit the VZ session when finished (for example
`Ctrl-C` on the host); then check:

```sh
shasum -a 256 build/darwin-mu-vz.img "$WORK/disk.img" > "$WORK/hashes.after"
cat "$WORK/hashes.after"
```

Both the canonical image and the disposable copy must have the same SHA-256
before and after. Do not edit the canonical image.

## 1. Boot and prompt

- [ ] Guest reaches the `darwin# ` prompt without a panic or hang.
- [ ] Record seconds from launching `vzprobe` to the prompt.
- [ ] Record the raw serial log path and its byte size.

## 2. Baseline probes (11/11)

Run each line at the `darwin# ` prompt and record its exit status (`echo $?`)
and the expected marker:

```sh
/bin/ls /usr/libexec
# expect: console-probe, pty-probe, session-test.sh (among other entries)
/usr/libexec/console-probe                     # CONSOLE probe PASS
/usr/libexec/pty-probe                         # PTY PASS
/usr/libexec/socket-probe                      # SOCKETPAIR PASS and PATHNAME PASS
/usr/libexec/rights-probe                      # RIGHTS PASS
/usr/libexec/select-probe                      # SEL2 PASS
/usr/libexec/kevent-probe                      # KEV PASS
/usr/libexec/ipc-probe                         # IPC PASS
/usr/libexec/random-probe                      # RANDOM APIs PASS
/bin/sh /usr/libexec/shell-commands-test.sh    # COMMANDS PASS: 15 standalone utilities
/bin/sh /usr/libexec/session-test.sh           # SESSION workflow PASS
```

Record 11/11 only if every row exits 0 and prints its marker.

## 3. Terminal shell, modes, and utilities

```sh
echo SHELL_PROMPT_OK
[ -t 0 ] && [ -t 1 ] && echo IS_TTY
ls -ld /tmp /var/tmp                 # both drwxrwxrwt (mode 1777)
ls /usr/share/terminfo/74/tmux-256color \
   /usr/share/terminfo/73/screen /usr/share/terminfo/73/screen-256color
ls -ld /opt/homebrew/Cellar/ncurses/6.6/share/terminfo   # symlink to /usr/share/terminfo
echo -n abc | sha256sum              # ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
echo -n abc | base64                 # YWJj
echo -n abc | cksum                  # 1219131554 4
printf 'abc\n' | od -An -tx1         # 61  62  63  0a (spacing may vary)
printf 'abc\n' > /tmp/a; printf 'abc\n' > /tmp/b; cmp /tmp/a /tmp/b && echo SAME
zsh -c 'echo ZSH_OK; echo $((3*7))'  # ZSH_OK and 21
sleep 1 & wait; echo WAIT_OK         # WAIT_OK
ls /usr/libexec/d9 /usr/libexec/serial-gate-fixture /usr/libexec/d9-guest-workflow.sh
```

Notes: there is no `tty` utility in this root (its absence is not a failure);
use the `[ -t 0 ]` test. `diff`, `du`, `date`, `expr`, `tar`, and `sync` were
previously documented as absent. Record each unexpected result verbatim.

## 4. tmux 3.8a foreground, jobs, panes, and capture

Usage of non-attach tmux clients on the serial TTY requires stdio redirection
(`</dev/null >/tmp/out 2>&1`); the foreground `new-session` command must be run
without redirection. Record wall-clock duration for the foreground command
using a stopwatch (the expected result is well under 1 second).

```sh
tmux -V
tmux -L fg new-session -d -s x /bin/sh        # unredirected; must return promptly (<1 s)
jobs                                            # expect no job output
tmux -L bg new-session -d -s y /bin/sh &
sleep 1; jobs -l                               # expect [1] + done ...
tmux -L bg ls </dev/null >/tmp/bgls 2>&1; cat /tmp/bgls     # y: 1 windows
tmux -L bg send-keys -t y 'sleep 1; echo BGOK > /tmp/bg' Enter </dev/null >/tmp/o 2>&1
sleep 2; cat /tmp/bg                           # BGOK
tmux -L fg split-window -t x -h /bin/sh </dev/null >/tmp/o 2>&1
tmux -L fg list-panes -t x -F '#{pane_id}' </dev/null >/tmp/panes 2>&1; cat /tmp/panes
# expect %0 and %1
tmux -L cap new-session -d -s p /bin/sh </dev/null >/tmp/o 2>&1
tmux -L cap send-keys -t p 'echo HELLO' Enter </dev/null >/tmp/o 2>&1
sleep 1
tmux -L cap capture-pane -p -t p </dev/null >/tmp/cap 2>&1; cat /tmp/cap   # contains HELLO
tmux -L cap kill-server </dev/null >/tmp/o 2>&1
tmux -L cap ls </dev/null >/tmp/e 2>&1; cat /tmp/e          # no server running (exit 1)
```

Checklist:

- [ ] `tmux -V` prints `tmux 3.8a`.
- [ ] Foreground `new-session -d` returns with status 0 in under 1 second.
- [ ] `jobs` is empty after the foreground command.
- [ ] Background client job is reported `done`; pane background job writes `BGOK`.
- [ ] Split window shows panes `%0` and `%1`; `capture-pane` contains `HELLO`.
- [ ] `kill-server` succeeds; a later `ls` reports `no server running`.

## 5. tmux interactive attach/detach (human judgment required)

From the real serial console, without redirection:

```sh
tmux -L it new-session -s it /bin/sh
```

- [ ] Observe whether the attached client draws the pane and status line and
  accepts input. If it does, type `echo IT_ATTACHED` and press Enter; then press
  `Ctrl-B` followed by `d` (detach).
- [ ] Observe whether the outer `darwin# ` prompt returns after detach.
- [ ] If attach works, verify from a separate non-attach client, then clean up:
  `tmux -L it ls </dev/null`, `tmux -L it capture-pane -p -t it </dev/null`
  (expect `IT_ATTACHED`), `tmux -L it kill-server </dev/null`.
- [ ] If the client stalls with no pane output (the automated harness observed
  this on the serial console for a direct attach), record exactly what was
  observed. This is **not** pre-judged: do not mark it passed without actually
  seeing attach and detach work. Machine evidence for the PTY path was obtained
  only on a derived test image using the prior `/usr/libexec/tmux-pty-test`
  helper; see `docs/phase15-consolidated-image.md`.

## 6. d9 complete offline workflow and recovery

Run the consolidated workflow script from the console; it performs init,
actors/spaces, CAS, records, obligations, grants, approvals, gate, verify,
idempotent retry, cross-process lock, copied-store restart, torn-tail repair,
and corrupt-CAS refusal:

```sh
/bin/sh /usr/libexec/d9-guest-workflow.sh
```

Checklist:

- [ ] Workflow reaches `WF COMPLETE` and the shell prompt returns.
- [ ] All normal steps print `WF RC: 0`; expected non-zero steps are: default
  deny (step 5), self-approval refused (step 8), concurrent lock busy (step
  11), and corrupt-CAS verify refusal (step 14).
- [ ] CAS put is deduped and `cas verify` passes; the printed CAS hash is
  `3ca18fb072324f4ccc1cf90adf3d9bb8c26f53c5608f218d44ef122a39c71912`.
- [ ] Approval gate: self-approval is denied (`decider must not be subject`);
  owner approval succeeds; the agent record add returns a committed receipt,
  and the idempotent retry reports `idempotent_replay: true` without adding a
  second record.
- [ ] Final verify: `{"type":"verify","ok":"true","events":"13",...}`.
- [ ] Recovery, observable in the same run:
  - torn-tail copy `/tmp/d9crash`: first verify reports `ok:true` with
    `torn_tail_truncated: 34`; a second verify reports `torn_tail_truncated: 0`.
  - corrupt-CAS copy `/tmp/d9bad`: verify exits non-zero with
    `error: cas corruption: hash mismatch for ...` (refuses committed
    corruption).
  - copied store `/tmp/d9store-copy`: fresh-process verify returns `ok:true`,
    `events: 13`.
  - cross-process lock: `lock-hold --ms 2000` prints
    `type=lock ok=true held_ms=2000`; concurrent status exits 1 with
    `steward lock busy`; status succeeds after the hold ends.

Optional manual re-checks after the workflow (all fresh processes):

```sh
/usr/libexec/d9 --root /tmp/d9store --json verify          # ok true, events 13
/usr/libexec/d9 --root /tmp/d9store-copy --json verify     # ok true, events 13
/usr/libexec/d9 --root /tmp/d9crash --json verify          # ok true, truncated 0 now
/usr/libexec/d9 --root /tmp/d9bad --json verify            # expect rc 1 corruption error
```

## 7. Optional sustained-input gate

The machine-run sustained gate (12,000 bounded writes, 1,204,800 B, >1,800 s,
exact stream and re-read file SHA-256) is evidence in
`docs/phase15-consolidated-image.md`; it takes over 32 minutes in one VM.
A human need not repeat it interactively; if they do, record only what was
actually observed and never reuse the machine result as a human result.

## 8. Record fields (must be filled by a person)

Copy these fields into the acceptance record (the helper writes them to
`human-acceptance-record.md`):

| Field | Entry required |
|---|---|
| Observer name (a person) | |
| Date/time and host | |
| Canonical image SHA-256 before/after | |
| Disposable copy SHA-256 before/after | |
| Fresh EFI vars SHA-256 before/after | |
| Raw serial log path and byte size | |
| Boot: prompt reached, seconds to prompt | |
| Baseline probes: result and any failure | |
| Terminal shell / utilities: result | |
| tmux `-V`, foreground duration, `jobs`, background job | |
| tmux panes / `capture-pane` / `kill-server` | |
| tmux interactive attach/detach: exact observation | |
| d9 workflow: rc, `WF COMPLETE`, final verify | |
| Recovery: torn-tail, corrupt CAS refusal, copied store, lock | |
| Any deviations, anomalies, or steps not performed | |
| **Final disposition (human-entered: PASS / FAIL / INCOMPLETE / NOT PERFORMED)** | |

**Explicit statement:** as of 2026-12-16, human evaluation of the consolidated
image has **NOT** been performed. This procedure must not be marked passed, and
no field above may be filled in, without a person performing the steps. The
helper script prints the checklist and records human-entered text only; it
computes no verdict and has no auto-pass path.
