#!/bin/sh
# Human acceptance helper for the Phase 1.5 consolidated Darwin/mu image.
#
# Prints the human checklist, boots a DISPOSABLE copy of the canonical image
# with fresh EFI vars, preserves the raw serial stream, and records the human's
# own observations in a Markdown file. It does not parse guest output, does not
# evaluate any check, and NEVER marks acceptance as passed. A person must enter
# the final disposition; without a person the result is "NOT PERFORMED".
#
# Usage:
#   scripts/human-acceptance-phase15.sh [--print-only] [WORKDIR]
#
# The canonical image is only read (copied); it is never booted in place.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
IMAGE=${PHASE15_IMAGE:-$ROOT/build/darwin-mu-vz.img}
VZPROBE=${VZPROBE:-$ROOT/host/vzprobe/vzprobe}
VARS_SRC=${VZPROBE_VARS:-$ROOT/host/vzprobe/vars.bin}
PRINT_ONLY=0
WORK=""

for arg in "$@"; do
  case "$arg" in
    --print-only) PRINT_ONLY=1 ;;
    -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
    *) WORK=$arg ;;
  esac
done

[ -f "$IMAGE" ] || { echo "missing image: $IMAGE" >&2; exit 1; }
[ -x "$VZPROBE" ] || { echo "missing vzprobe: $VZPROBE" >&2; exit 1; }
[ -f "$VARS_SRC" ] || { echo "missing EFI vars source: $VARS_SRC" >&2; exit 1; }

if [ -z "$WORK" ]; then
  WORK=$HOME/Code/darwin-micro-acceptance-$(date -u +%Y%m%dT%H%M%SZ)
fi
mkdir -p "$WORK"

IMAGE_SHA_BEFORE=$(shasum -a 256 "$IMAGE" | awk '{print $1}')

cat <<EOF
Phase 1.5 consolidated image — HUMAN acceptance checklist
=========================================================
Canonical image: $IMAGE
Image SHA-256:   $IMAGE_SHA_BEFORE
Host:            $(uname -a)
Date (UTC):      $(date -u +%Y-%m-%dT%H:%M:%SZ)
Work directory:  $WORK

A person must perform and judge every step below. There is no automated
evaluation here and no automatic pass. If a step cannot be performed, record
"NOT PERFORMED", not "pass". Full instructions:
  $ROOT/docs/human-acceptance-phase15.md

CHECKLIST (perform in the guest serial console after boot):
 1. Boot reaches the "darwin# " prompt; record seconds to prompt.
 2. Baseline probes: run the 11-command suite (or verify 11/11 separately):
      /bin/ls /usr/libexec; console-probe; pty-probe; socket-probe;
      rights-probe; select-probe; kevent-probe; ipc-probe; random-probe;
      /bin/sh /usr/libexec/shell-commands-test.sh;
      /bin/sh /usr/libexec/session-test.sh
    (Exactly: see docs/human-acceptance-phase15.md for the probe commands.)
 3. Terminal shell: echo SHELL_PROMPT_OK; [ -t 0 ] && [ -t 1 ] && echo IS_TTY;
    ls -ld /tmp /var/tmp (expect drwxrwxrwt); echo -n abc | sha256sum
    (ba7816bf...15ad); echo -n abc | base64 (YWJj); cmp/od/cksum/zsh; job
    control.
 4. tmux: tmux -V (tmux 3.8a); foreground
    tmux -L fg new-session -d -s x /bin/sh  (must return in < 1 s);
    jobs (empty); background client with & then sleep 1; jobs -l (done);
    pane background job; split-window; list-panes (%0 %1);
    capture-pane (expected text); kill-server.
 5. tmux interactive attach/detach: from the real serial console run
    tmux -L it new-session -s it /bin/sh, type inside the pane, then press
    Ctrl-B d. Record exactly what happened. (The automated harness observed
    that attaching directly on the serial console stalled; this is not
    pre-judged and must not be marked pass without a person.)
 6. d9 full offline workflow: /bin/sh /usr/libexec/d9-guest-workflow.sh
    Observe WF COMPLETE; init/actors/spaces/CAS/records/obligations/grants/
    approvals/gate/verify/idempotent retry; recovery: torn-tail repair,
    corrupt CAS refusal, copied-store restart verify, cross-process lock.
 7. Record hashes of the disposable copy before/after the session; the copy
    and the canonical image must remain byte-identical.
 8. Optional (machine-verified separately, >32 min): sustained bounded-input
    gate. Do not repeat interactively unless necessary.

EOF

if [ "$PRINT_ONLY" -eq 1 ]; then
  echo "print-only: no VM booted, no acceptance recorded."
  exit 0
fi

DISK="$WORK/disk.img"
VARS="$WORK/vars.bin"
RAW="$WORK/serial.raw"
cp "$IMAGE" "$DISK"
cp "$VARS_SRC" "$VARS"
DISK_SHA_BEFORE=$(shasum -a 256 "$DISK" | awk '{print $1}')
VARS_SHA_BEFORE=$(shasum -a 256 "$VARS" | awk '{print $1}')

echo "Disposable boot copy: $DISK (SHA-256 $DISK_SHA_BEFORE)"
echo "Fresh EFI vars copy:  $VARS (SHA-256 $VARS_SHA_BEFORE)"
printf 'Press Enter to boot the disposable copy in VZ (interact in this terminal; exit the VZ session when finished): '
read -r _ || true
# The human drives the guest console. Raw serial bytes are preserved verbatim.
"$VZPROBE" "$DISK" "$VARS" 1800 2>"$WORK/vzprobe.stderr" | tee "$RAW" || true

DISK_SHA_AFTER=$(shasum -a 256 "$DISK" | awk '{print $1}')
VARS_SHA_AFTER=$(shasum -a 256 "$VARS" | awk '{print $1}')
IMAGE_SHA_AFTER=$(shasum -a 256 "$IMAGE" | awk '{print $1}')

ask() {
  # ask <label> -> prints human's answer to stdout
  printf '%s: ' "$1" >&2
  IFS= read -r answer || answer=""
  [ -n "$answer" ] || answer="NOT RECORDED"
  printf '%s' "$answer"
}

echo
echo "Enter your own observations (blank = NOT RECORDED). Nothing is auto-graded."
OBSERVER=$(ask "Observer name (a person)")
BOOT=$(ask "Boot: prompt reached? seconds to prompt?")
PROBES=$(ask "Baseline 11 probes: result and any failure")
SHELL=$(ask "Terminal shell/utilities: result")
TMUX_FG=$(ask "tmux: -V, foreground new-session duration, jobs, background job, panes/capture/kill-server")
TMUX_PTY=$(ask "tmux interactive attach/detach: exact observation")
D9=$(ask "d9 workflow: rc, WF COMPLETE, final verify ok/events")
RECOVERY=$(ask "Recovery: torn-tail, corrupt CAS refusal, copied-store verify, lock")
HASHES=$(ask "Image/copy hashes before/after unchanged?")
DEVIATIONS=$(ask "Deviations, anomalies, or steps not performed")
DISPOSITION=$(ask "Final disposition entered by the human (PASS / FAIL / INCOMPLETE / NOT PERFORMED)")

RECORD="$WORK/human-acceptance-record.md"
cat > "$RECORD" <<EOF
# Human acceptance record — Phase 1.5 consolidated image

- Recorded (UTC): $(date -u +%Y-%m-%dT%H:%M:%SZ)
- Observer (human-entered): $OBSERVER
- Host: $(uname -a)
- Canonical image: $IMAGE
- Canonical image SHA-256 before/after: \`$IMAGE_SHA_BEFORE\` / \`$IMAGE_SHA_AFTER\`
- Disposable copy SHA-256 before/after: \`$DISK_SHA_BEFORE\` / \`$DISK_SHA_AFTER\`
- Fresh EFI vars SHA-256 before/after: \`$VARS_SHA_BEFORE\` / \`$VARS_SHA_AFTER\`
- Raw serial log: $RAW
- vzprobe stderr: $WORK/vzprobe.stderr

This record was collected by a helper that does not evaluate guest output or
compute a verdict. All observation and disposition fields below were entered
by the human observer.

| Field | Human-entered observation |
|---|---|
| Boot | $BOOT |
| Baseline 11 probes | $PROBES |
| Terminal shell / utilities | $SHELL |
| tmux foreground / jobs / background / panes / capture / kill-server | $TMUX_FG |
| tmux interactive attach/detach | $TMUX_PTY |
| d9 offline workflow | $D9 |
| Recovery checks | $RECOVERY |
| Image / copy hashes unchanged | $HASHES |
| Deviations / not performed | $DEVIATIONS |
| **Disposition (human-entered)** | **$DISPOSITION** |

No automated pass/fail was computed. Acceptance exists only if a person
performed the checks and entered a disposition above.
EOF

echo "Record written to $RECORD"
echo "No automatic verdict was computed; the disposition above is the human's."
exit 0
