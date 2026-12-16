#!/bin/sh
# Host-cross build of the serial sustained-input gate guest fixture using the
# proven Phase-0 / inv-guest console probe recipe and pinned BearSSL SHA-2.
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
WORK=/Users/sein/Code/darwin-micro/.worktrees/darwin-micro-work
XNU=/Users/sein/Code/darwin-micro/.worktrees/darwin-micro-work-vz/xnu
SDK=/Users/sein/Code/darwin-micro/toolchain/MacOSX27.3.sdk
COMPAT=/Users/sein/Code/darwin-micro/support/runtime-compat.h
RTH=$WORK/build/runtime-headers/usr/include
XBUILD=$XNU/BUILD/obj
RUNTIME=$WORK/build/console-runtime-root
OUT=$HERE/work/gate-build
mkdir -p "$OUT"
CFLAGS="-target arm64-apple-macos14 -mcpu=cortex-a72 -isysroot $SDK -include $COMPAT -DXNU_PLATFORM_MacOSX=1 -DTARGET_OS_EXCLAVECORE=0 -DTARGET_OS_EXCLAVEKIT=0 -DXNU_ON_PI=1 -I$RTH -idirafter $XBUILD/EXPORT_HDRS/bsd -idirafter $XBUILD/EXPORT_HDRS/osfmk -idirafter $XNU/libsyscall -Os -g -std=gnu11 -fblocks -fno-stack-check -Wno-deprecated-declarations"
xcrun clang $CFLAGS -I"$WORK/bearssl/inc" -I"$WORK/bearssl/src" -c "$HERE/scripts/serial_gate_fixture.c" -o "$OUT/serial_gate_fixture.o"
xcrun clang $CFLAGS -I"$WORK/bearssl/inc" -I"$WORK/bearssl/src" -c "$WORK/bearssl/src/hash/sha2small.c" -o "$OUT/sha2small.o"
xcrun clang $CFLAGS -I"$WORK/bearssl/inc" -I"$WORK/bearssl/src" -c "$WORK/bearssl/src/codec/dec32be.c" -o "$OUT/dec32be.o"
xcrun clang $CFLAGS -I"$WORK/bearssl/inc" -I"$WORK/bearssl/src" -c "$WORK/bearssl/src/codec/enc32be.c" -o "$OUT/enc32be.o"
xcrun ld -arch arm64 -platform_version macos 14.0 14.0 -e _main -dead_strip \
    -syslibroot "$RUNTIME" -o "$OUT/serial-gate-fixture" \
    "$OUT/serial_gate_fixture.o" "$OUT/sha2small.o" "$OUT/dec32be.o" "$OUT/enc32be.o" \
    "$RUNTIME/usr/lib/libSystem.B.dylib"
nm -u "$OUT/serial_gate_fixture.o" > "$OUT/serial_gate_fixture.nm_undef.txt"
nm -g "$OUT/serial-gate-fixture" > "$OUT/serial-gate-fixture.nm.txt"
file "$OUT/serial-gate-fixture"
shasum -a 256 "$OUT/serial-gate-fixture"
