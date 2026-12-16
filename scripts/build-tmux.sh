#!/bin/bash
# Reproducible build of pinned stable tmux 3.8a with the minimal Darwin kqueue fix.
# Requires macOS arm64 with Homebrew libevent 2.1.13_1, ncurses 6.6,
# utf8proc 2.12.0, jemalloc 5.4.0, Xcode command line tools, curl and python3/sh.
set -euo pipefail
LC_ALL=C

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TAG="3.8a"
COMMIT="f07aba2f99e150d262f28844c2ccd6a8a34fb809"
ARCHIVE_URL="https://github.com/tmux/tmux/releases/download/3.8a/tmux-3.8a.tar.gz"
EXPECTED_ARCHIVE_SHA256="fabf29af2d69e2760f3d07aed912f281907290a25ec4459e31e4b8cff154d0c9"
EXPECTED_BINARY_SHA256="8938eb3c60ee66f4a7aba78afe5c2cd26f27813ef0a57f4b68a9912080aa2ea8"

ARCHIVE="${TMUX_ARCHIVE:-$ROOT/build/tmux-3.8a.tar.gz}"
SRC_DIR="${TMUX_SRC_DIR:-$ROOT/build/tmux-3.8a-src}"
OUT_BIN="${TMUX_OUT:-$ROOT/build/tmux-3.8a-kqueue}"
PATCH="$ROOT/patches/tmux-allow-kqueue-darwin.patch"
JOBS="${JOBS:-$(sysctl -n hw.ncpu)}"

# Pinned dependency closure (same staged Homebrew dylibs as prior guest tmux).
# PKG_CONFIG_PATH is pinned so pkgconf sees Homebrew's ncursesw.pc (6.6) rather
# than Homebrew's macOS shim that resolves ncurses to the SDK stub
# /usr/lib/libncurses.5.4.dylib (not present in the guest root).
export PKG_CONFIG_PATH="${PKG_CONFIG_PATH:-/opt/homebrew/Cellar/ncurses/6.6/lib/pkgconfig}"
LIBS=(/opt/homebrew/Cellar/libevent/2.1.13_1/lib/libevent_core-2.1.7.dylib
      /opt/homebrew/Cellar/ncurses/6.6/lib/libncursesw.6.dylib
      /opt/homebrew/Cellar/utf8proc/2.12.0/lib/libutf8proc.3.dylib
      /opt/homebrew/Cellar/jemalloc/5.4.0/lib/libjemalloc.2.dylib)
for lib in "${LIBS[@]}"; do
  [ -f "$lib" ] || { echo "missing pinned dependency: $lib" >&2; exit 1; }
done

if [ ! -f "$ARCHIVE" ]; then
  echo "downloading official release archive: $ARCHIVE_URL"
  mkdir -p "$(dirname "$ARCHIVE")"
  curl -fsSL -o "$ARCHIVE" "$ARCHIVE_URL"
fi
archive_sha="$(shasum -a 256 "$ARCHIVE" | awk '{print $1}')"
if [ "$archive_sha" != "$EXPECTED_ARCHIVE_SHA256" ]; then
  echo "source archive SHA-256 mismatch: got $archive_sha, expected $EXPECTED_ARCHIVE_SHA256" >&2
  exit 1
fi
echo "source tag=$TAG commit=$COMMIT archive_sha256=$archive_sha"

rm -rf "$SRC_DIR"
mkdir -p "$(dirname "$SRC_DIR")" "$(dirname "$OUT_BIN")"
tar -xzf "$ARCHIVE" -C "$(dirname "$SRC_DIR")"
mv "$(dirname "$SRC_DIR")/tmux-$TAG" "$SRC_DIR"
cd "$SRC_DIR"
patch -p1 --forward < "$PATCH"
if grep -qE '^[[:space:]]*setenv\("EVENT_(NOKQUEUE|NOPOLL)"' osdep-darwin.c; then
  echo "patch did not remove EVENT_NOKQUEUE/EVENT_NOPOLL setenv calls" >&2
  exit 1
fi

./configure --prefix=/usr/local
make -j"$JOBS"
cp tmux "$OUT_BIN"
chmod 0755 "$OUT_BIN"

bin_sha="$(shasum -a 256 "$OUT_BIN" | awk '{print $1}')"
echo "binary_sha256=$bin_sha"
if [ "$bin_sha" != "$EXPECTED_BINARY_SHA256" ]; then
  echo "WARNING: binary hash differs from recorded reproducible build hash $EXPECTED_BINARY_SHA256" >&2
fi

closure="$(otool -L "$OUT_BIN" | awk '/^\t/{print $1}' | sort)"
expected_closure="$(printf '%s\n' \
  /opt/homebrew/opt/jemalloc/lib/libjemalloc.2.dylib \
  /opt/homebrew/opt/libevent/lib/libevent_core-2.1.7.dylib \
  /opt/homebrew/opt/ncurses/lib/libncursesw.6.dylib \
  /opt/homebrew/opt/utf8proc/lib/libutf8proc.3.dylib \
  /usr/lib/libSystem.B.dylib \
  /usr/lib/libresolv.9.dylib | sort)"
if [ "$closure" != "$expected_closure" ]; then
  echo "dependency closure differs from pinned closure:" >&2
  echo "$closure" >&2
  exit 1
fi
echo "dependency_closure=OK"
printf 'built: %s\n' "$OUT_BIN"
