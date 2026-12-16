#!/bin/sh
# Build the Darwin/µ VZ EFI image from committed loader/probes and the
# existing runtime/rootfs build tree.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
WORK=${DARWIN_MU_WORK:-$HOME/Code/darwin-micro-work}
KERNEL=${KERNEL:-$ROOT/build/kernel.development.vzgeneric}
if [ ! -f "$KERNEL" ]; then
  KERNEL=${DARWIN_MU_KERNEL_FALLBACK:-$HOME/Code/darwin-micro-work-vz/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric}
fi
ROOT_SIZE=${ROOT_SIZE:-16m}
ROOT_TREE=${ROOT_TREE:-$WORK/build/root/console-tree}
OUT=${OUT:-$ROOT/build/darwin-mu-vz.img}
[ -f "$KERNEL" ] || { echo "missing kernel: $KERNEL" >&2; exit 1; }
[ -d "$ROOT_TREE" ] || { echo "missing root tree: $ROOT_TREE" >&2; exit 1; }
mkdir -p "$ROOT/build" "$WORK/build/root"
python3 "$ROOT/support/root-image.py" --tree "$ROOT_TREE" \
  --output "$WORK/build/root/console.hfs" --size "$ROOT_SIZE" >/dev/null
KERNEL="$KERNEL" ROOT_IMAGE="$WORK/build/root/console.hfs" \
  sh "$ROOT/probes/xnu-early/build.sh" >/dev/null
cp -f "$ROOT/probes/xnu-early/build/esp.img" "$OUT"
shasum -a 256 "$OUT" "$KERNEL"
printf 'image: %s (%s root)\n' "$OUT" "$ROOT_SIZE"
