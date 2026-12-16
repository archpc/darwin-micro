#!/bin/sh
# End-to-end deterministic HFS/ESP image recipe with sticky-bit/mode preservation.
#
# Usage:
#   scripts/deterministic/build-deterministic-full.sh \
#       [--build-dir DIR] [--root-tree DIR] [--kernel FILE] [--loader FILE] \
#       [--root-size SIZE]
#
# Defaults adapt to the canonical repository:
#   build-dir  $ROOT/build/deterministic
#   root-tree  $ROOT/build/root/console-tree
#   root-size  16m (passed to hdiutil; e.g. 32m for a consolidated guest root)
#   kernel     ${KERNEL:-$HOME/Code/darwin-micro-work-vz/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric}
#   loader     $ROOT/probes/xnu-early/loader.c
#
# The environment variables BUILD_DIR, ROOT_TREE, ROOT_SIZE, KERNEL, LOADER and
# LLD_LINK can also be used. Output: root.hfs, esp.img, BOOTAA64.EFI, loader.o,
# kernel copy and canonical content manifests under the build directory.
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ROOT=$(CDPATH= cd -- "$HERE/../.." && pwd)
BUILD_DIR=${BUILD_DIR:-$ROOT/build/deterministic}
ROOT_TREE=${ROOT_TREE:-$ROOT/build/root/console-tree}
ROOT_SIZE=${ROOT_SIZE:-16m}
KERNEL=${KERNEL:-$HOME/Code/darwin-micro-work-vz/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric}
LOADER=${LOADER:-$ROOT/probes/xnu-early/loader.c}
LLD_LINK=${LLD_LINK:-/opt/homebrew/bin/lld-link}

while [ $# -gt 0 ]; do
  case "$1" in
    --build-dir) BUILD_DIR=$2; shift 2 ;;
    --root-tree) ROOT_TREE=$2; shift 2 ;;
    --kernel) KERNEL=$2; shift 2 ;;
    --loader) LOADER=$2; shift 2 ;;
    --root-size) ROOT_SIZE=$2; shift 2 ;;
    -h|--help) sed -n '2,19p' "$0"; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

[ -d "$ROOT_TREE" ] || { echo "missing root tree: $ROOT_TREE" >&2; exit 1; }
[ -f "$KERNEL" ] || { echo "missing kernel: $KERNEL" >&2; exit 1; }
[ -f "$LOADER" ] || { echo "missing loader source: $LOADER" >&2; exit 1; }
[ -x "$LLD_LINK" ] || { echo "missing lld-link: $LLD_LINK" >&2; exit 1; }

BASE=$BUILD_DIR
CM="$HERE/content-manifest.py"
DET="$HERE/determinize.py"
ESP_BUILDER="$HERE/build-esp.py"

mkdir -p "$BASE/logs"
rm -rf "$BASE/root-tree"
cp -Rp "$ROOT_TREE" "$BASE/root-tree"
cp -p "$KERNEL" "$BASE/kernel.development.vzgeneric"
cp -p "$LOADER" "$BASE/loader.c"

echo "== build $(date -u +%Y-%m-%dT%H:%M:%SZ) dir=$BASE" > "$BASE/logs/commands.txt"

# 1. HFS+ root image with deterministic metadata and source-tree mode patch.
python3 "$HERE/root-image.py" --tree "$BASE/root-tree" --output "$BASE/root.raw.hfs" --size "$ROOT_SIZE" \
  > "$BASE/logs/root-image.stdout.log" 2> "$BASE/logs/root-image.stderr.log"
python3 "$DET" hfs "$BASE/root.raw.hfs" --modes-from-tree "$BASE/root-tree" \
  --output "$BASE/root.hfs" > "$BASE/logs/hfs-patch.json"

# 2. Loader object + PE/EFI with fixed COFF TimeDateStamp.
clang -target aarch64-unknown-windows -ffreestanding -fno-stack-protector -fshort-wchar -O2 \
  -c "$BASE/loader.c" -o "$BASE/loader.o" 2> "$BASE/logs/clang.log"
python3 - "$BASE/loader.o" <<'PY'
import struct, sys
p = sys.argv[1]
b = bytearray(open(p, 'rb').read())
if b[:2] != b'\x64\xaa':
    raise SystemExit('unexpected COFF machine')
struct.pack_into('<I', b, 4, 0)  # COFF TimeDateStamp
open(p, 'wb').write(b)
PY
"$LLD_LINK" /subsystem:efi_application /entry:efi_main /nodefaultlib \
  /timestamp:0 /out:"$BASE/BOOTAA64.EFI" "$BASE/loader.o" > "$BASE/logs/lld-link.log" 2>&1

# 3. Pure deterministic GPT+FAT16 ESP image (no host mount).
python3 "$ESP_BUILDER" --efi "$BASE/BOOTAA64.EFI" --kernel "$BASE/kernel.development.vzgeneric" \
  --hfs "$BASE/root.hfs" --output "$BASE/esp.img" > "$BASE/logs/esp-builder.json"
python3 "$DET" check-esp "$BASE/esp.img" > "$BASE/logs/esp-check.txt"

# 4. Canonical manifests.
python3 "$CM" tree "$BASE/root-tree" --output "$BASE/logs/tree.manifest.json" > "$BASE/logs/tree.manifest.summary.json"
python3 "$CM" hfs "$BASE/root.hfs" --output "$BASE/logs/hfs.manifest.json" > "$BASE/logs/hfs.manifest.summary.json"
python3 "$CM" file "$BASE/kernel.development.vzgeneric" --normalize macho --output "$BASE/logs/kernel.manifest.json" > "$BASE/logs/kernel.manifest.summary.json"
python3 "$CM" file "$BASE/BOOTAA64.EFI" --normalize pe-coff --output "$BASE/logs/loader.manifest.json" > "$BASE/logs/loader.manifest.summary.json"
python3 "$CM" esp "$BASE/esp.img" --output "$BASE/logs/esp.manifest.json" > "$BASE/logs/esp.manifest.summary.json"

{
  echo "root.hfs $(shasum -a 256 "$BASE/root.hfs" | awk '{print $1}')"
  echo "esp.img $(shasum -a 256 "$BASE/esp.img" | awk '{print $1}')"
  echo "BOOTAA64.EFI $(shasum -a 256 "$BASE/BOOTAA64.EFI" | awk '{print $1}')"
  echo "loader.o $(shasum -a 256 "$BASE/loader.o" | awk '{print $1}')"
  echo "kernel $(shasum -a 256 "$BASE/kernel.development.vzgeneric" | awk '{print $1}')"
} > "$BASE/logs/hashes.txt"
cat "$BASE/logs/hashes.txt"
echo "== build finished $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$BASE/logs/commands.txt"
