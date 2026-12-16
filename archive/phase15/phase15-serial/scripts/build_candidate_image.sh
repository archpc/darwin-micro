#!/bin/sh
# Stage baseline root + gate fixture, build 32 MiB HFS+ root and disposable
# VZ candidate image via a scratch copy of the canonical ESP builder.
set -eu
OUT=/Users/sein/Code/phase15-serial
ROOT=$OUT/work/candidate-root-tree
CANON_TREE=/Users/sein/Code/darwin-micro/.worktrees/darwin-micro-work/build/root/console-tree
KERNEL=$OUT/darwin-mu/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric
IMGDIR=$OUT/work/candidate-image
mkdir -p "$IMGDIR"
rm -rf "$ROOT"
cp -Rp "$CANON_TREE" "$ROOT"
cp "$OUT/work/gate-build/serial-gate-fixture" "$ROOT/usr/libexec/serial-gate-fixture"
chmod 755 "$ROOT/usr/libexec/serial-gate-fixture"
# Keep tree metadata deterministic-ish for our own manifest.
( cd "$ROOT" && find . -type f -print0 | sort -z | xargs -0 shasum -a 256 ) > "$OUT/logs/candidate-root-tree.sha256"
python3 /Users/sein/Code/darwin-micro/support/root-image.py \
    --tree "$ROOT" --output "$IMGDIR/root32.hfs" --size 32m \
    > "$OUT/logs/build-root32.log" 2>&1
rm -rf "$OUT/work/image-build"
mkdir -p "$OUT/work/image-build/xnu-early"
cp -Rp /Users/sein/Code/darwin-micro/probes/xnu-early/. "$OUT/work/image-build/xnu-early/"
rm -rf "$OUT/work/image-build/xnu-early/build"
( cd "$OUT/work/image-build/xnu-early" && \
  KERNEL="$KERNEL" ROOT_IMAGE="$IMGDIR/root32.hfs" sh build.sh ) \
  > "$OUT/logs/build-candidate-image.log" 2>&1
cp -f "$OUT/work/image-build/xnu-early/build/esp.img" "$IMGDIR/darwin-mu-vz.img"
shasum -a 256 "$KERNEL" "$IMGDIR/root32.hfs" "$OUT/work/image-build/xnu-early/build/BOOTAA64.EFI" "$IMGDIR/darwin-mu-vz.img" \
    > "$OUT/logs/candidate-image-hashes.txt"
cat "$OUT/logs/candidate-image-hashes.txt"
