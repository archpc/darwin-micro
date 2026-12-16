#!/bin/sh
# End-to-end deterministic image recipe candidate (Phase 1 inv-repro scratch test).
# Usage: build-deterministic-full.sh <build-dir> <source-root-tree> <kernel> <loader.c>
set -eu
BASE=$(CDPATH= cd -- "$1" && pwd)
TREE_SRC=$2
KERNEL_SRC=$3
LOADER_C=$4
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
CM="$HERE/content-manifest.py"
DET="$HERE/determinize.py"
ESP_BUILDER="$HERE/build-esp.py"

mkdir -p "$BASE/logs"
cp -Rp "$TREE_SRC" "$BASE/root-tree"
cp -p "$KERNEL_SRC" "$BASE/kernel.development.vzgeneric"
cp -p "$LOADER_C" "$BASE/loader.c"

echo "== build $(date -u +%Y-%m-%dT%H:%M:%SZ) dir=$BASE" > "$BASE/logs/commands.txt"

# 1. HFS+ root image with deterministic metadata patch.
python3 "$HERE/root-image.py" --tree "$BASE/root-tree" --output "$BASE/root.raw.hfs" --size 16m \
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
/opt/homebrew/bin/lld-link /subsystem:efi_application /entry:efi_main /nodefaultlib \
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
