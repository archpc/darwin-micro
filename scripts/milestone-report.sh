#!/bin/sh
# Emit a Darwin/mu milestone report on the Desktop and open it.
# Usage: milestone-report.sh NUM SLUG KERNEL_COMMIT BOOT_TIME SERIAL_LOG VERIFY_FILE
# Raw evidence is read-only: it is hashed and copied once into evidence/.
set -eu
if [ "$#" -ne 6 ]; then
    echo "usage: $0 NUM SLUG KERNEL_COMMIT BOOT_TIME SERIAL_LOG VERIFY_FILE" >&2
    exit 2
fi
NUM=$1; SLUG=$2; KERNEL_COMMIT=$3; BOOT_TIME=$4; LOG=$5; VERIFY=$6
OUTDIR="${HOME}/Desktop/darwin-mu"
EVID="${OUTDIR}/evidence"
mkdir -p "$EVID"
OUT="${OUTDIR}/${NUM}-${SLUG}.txt"
SNAP="${EVID}/${NUM}-${SLUG}.serial.log"

[ -f "$LOG" ] || { echo "missing serial log: $LOG" >&2; exit 1; }
[ -f "$VERIFY" ] || { echo "missing verification file: $VERIFY" >&2; exit 1; }
# Snapshot raw evidence once; never overwrite an existing snapshot.
if [ ! -e "$SNAP" ]; then
    cp "$LOG" "$SNAP"
    chmod 444 "$SNAP"
fi
RAW_SHA=$(shasum -a 256 "$LOG" | awk '{print $1}')
SNAP_SHA=$(shasum -a 256 "$SNAP" | awk '{print $1}')

{
    echo "Darwin/mu milestone ${NUM}: ${SLUG}"
    echo "Date: $(date)"
    echo "Kernel commit: ${KERNEL_COMMIT}"
    echo "Elapsed boot time: ${BOOT_TIME}"
    echo "Raw serial log: ${LOG} (untouched)"
    echo "Raw serial sha256: ${RAW_SHA}"
    echo "Evidence snapshot: ${SNAP} (sha256 ${SNAP_SHA})"
    echo "---- exact serial output ----"
    cat -v "$LOG"
    echo
    echo "---- verification conditions ----"
    cat "$VERIFY"
} > "$OUT"
echo "$OUT"
open "$OUT"
