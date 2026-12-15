#!/bin/sh
# Rebuild the Darwin/µ custom libSystem.B.dylib from committed wrapper sources
# and the existing runtime build tree's init.o/system libraries.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
WORK=${DARWIN_MU_WORK:-$HOME/Code/darwin-micro-work}
SDK=${DARWIN_MU_SDK:-$ROOT/toolchain/MacOSX27.3.sdk}
RUNTIME_ROOT=${DARWIN_MU_RUNTIME_ROOT:-$WORK/build/console-runtime-root}
INIT_OBJ=${DARWIN_MU_INIT_OBJ:-$WORK/build/system-runtime/init.o}
TMP=${TMPDIR:-/tmp}/darwin-mu-libsystem-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT
CFLAGS="-target arm64-apple-macos14 -isysroot $SDK -fno-builtin -fno-stack-protector -D_FORTIFY_SOURCE=0 -Os"
xcrun clang $CFLAGS -c "$ROOT/probes/userspace/chkstk.S" -o "$TMP/chkstk.o"
xcrun clang $CFLAGS -c "$ROOT/probes/userspace/memsetchk.c" -o "$TMP/memsetchk.o"
xcrun clang $CFLAGS -c "$ROOT/probes/userspace/vz_socket_wrappers.c" -o "$TMP/socket.o"
xcrun clang $CFLAGS -c "$ROOT/probes/userspace/vz_libc_wrappers.c" -o "$TMP/libc.o"
LIB="$RUNTIME_ROOT/usr/lib"
OUT=${DARWIN_MU_LIBSYSTEM_OUT:-$TMP/libSystem.B.dylib}
xcrun ld -arch arm64 -platform_version macos 14.0 14.0 -dylib \
  -install_name /usr/lib/libSystem.B.dylib -o "$OUT" \
  "$TMP/chkstk.o" "$TMP/memsetchk.o" "$TMP/socket.o" "$TMP/libc.o" "$INIT_OBJ" \
  -reexport_library "$LIB/system/libsystem_kernel.dylib" \
  -reexport_library "$LIB/system/libsystem_platform.dylib" \
  -reexport_library "$LIB/system/libsystem_pthread.dylib" \
  -reexport_library "$LIB/system/libsystem_malloc.dylib" \
  -reexport_library "$LIB/system/libsystem_c.dylib" \
  -reexport_library "$LIB/system/libsystem_blocks.dylib" \
  -reexport_library "$LIB/system/libdyld.dylib" \
  -reexport_library "$LIB/system/libsystem_info.dylib" \
  -reexport_library "$LIB/system/libsystem_terminal.dylib"
if [ -z "${DARWIN_MU_LIBSYSTEM_OUT:-}" ]; then
  cp -f "$OUT" "$RUNTIME_ROOT/usr/lib/libSystem.B.dylib"
  if [ -d "$WORK/build/root/console-tree/usr/lib" ]; then
    cp -f "$OUT" "$WORK/build/root/console-tree/usr/lib/libSystem.B.dylib"
  fi
fi
shasum -a 256 "$OUT"
