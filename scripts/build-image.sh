#!/bin/sh
# Build the Darwin/µ VZ EFI image from committed loader/probes and the
# existing runtime/rootfs build tree.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
WORK=${DARWIN_MU_WORK:-$HOME/Code/darwin-micro-work}
KERNEL=${KERNEL:-$HOME/Code/darwin-micro-work-vz/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric}
ROOT_SIZE=${ROOT_SIZE:-16m}
ROOT_TREE=${ROOT_TREE:-$WORK/build/root/console-tree}
OUT=${OUT:-$ROOT/build/darwin-mu-vz.img}
mkdir -p "$ROOT/build" "$WORK/build/root"
python3 "$WORK/support/root-image.py" --tree "$ROOT_TREE" \
  --output "$WORK/build/root/console.hfs" --size "$ROOT_SIZE" >/dev/null
KERNEL="$KERNEL" ROOT_IMAGE="$WORK/build/root/console.hfs" \
  sh "$ROOT/probes/xnu-early/build.sh" >/dev/null
cp -f "$ROOT/probes/xnu-early/build/esp.img" "$OUT"
shasum -a 256 "$OUT"
printf 'image: %s (%s root)\n' "$OUT" "$ROOT_SIZE"
