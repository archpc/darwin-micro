#!/bin/sh
# Build the VZ EFI loader and an ESP image with a Mach-O XNU kernel.
set -eu
cd "$(dirname -- "$0")"
REPO=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
KERNEL=${KERNEL:-$REPO/../darwin-micro-work-vz/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric}
ROOT_IMAGE=${ROOT_IMAGE:-$REPO/../darwin-micro-work/build/root/console.hfs}
[ -f "$KERNEL" ] || { echo "missing kernel: $KERNEL" >&2; exit 1; }
mkdir -p build
clang -target aarch64-unknown-windows -ffreestanding -fno-stack-protector \
    -fshort-wchar -O2 -c loader.c -o build/loader.o
/opt/homebrew/bin/lld-link /subsystem:efi_application /entry:efi_main \
    /nodefaultlib /out:build/BOOTAA64.EFI build/loader.o
IMG=build/esp.img
rm -f "$IMG"
diskutil image create blank --format RAW --fs MS-DOS --size 64m \
    --volumeName EFI "$IMG" >/dev/null
ATTACH=$(hdiutil attach -nobrowse -readwrite "$IMG" 2>/dev/null | tail -1)
DEV=$(printf '%s\n' "$ATTACH" | awk '{print $1}')
VOL=/Volumes/EFI
mkdir -p "$VOL/EFI/BOOT"
COPYFILE_DISABLE=1 cp build/BOOTAA64.EFI "$VOL/EFI/BOOT/BOOTAA64.EFI"
COPYFILE_DISABLE=1 cp "$KERNEL" "$VOL/EFI/BOOT/KERNEL.MACHO"
if [ -f "$ROOT_IMAGE" ]; then COPYFILE_DISABLE=1 cp "$ROOT_IMAGE" "$VOL/EFI/BOOT/ROOT.HFS"; fi
rm -f "$VOL/EFI/BOOT/._"*
sync
diskutil unmount "$VOL" >/dev/null 2>&1 || true
hdiutil detach "$DEV" >/dev/null 2>&1 || true
python3 - "$IMG" <<'PY'
import struct, sys, zlib
p = sys.argv[1]; d = bytearray(open(p, 'rb').read()); h = 512
assert d[h:h+8] == b'EFI PART'
hsize = struct.unpack_from('<I', d, h+12)[0]
poff = struct.unpack_from('<Q', d, h+72)[0] * 512
num = struct.unpack_from('<I', d, h+80)[0]; esize = struct.unpack_from('<I', d, h+84)[0]
basic = bytes.fromhex('a2a0d0ebe5b9334487c068b6b72699c7')
esp = bytes.fromhex('28732ac11ff8d211ba4b00a0c93ec93b')
if d[poff:poff+16] == basic: d[poff:poff+16] = esp
parts = d[poff:poff+num*esize]
struct.pack_into('<I', d, h+88, zlib.crc32(parts) & 0xffffffff)
hdr = bytearray(d[h:h+hsize]); hdr[16:20] = b'\0'*4
struct.pack_into('<I', d, h+16, zlib.crc32(hdr) & 0xffffffff)
open(p, 'wb').write(d)
PY
echo "built build/BOOTAA64.EFI and $IMG"
