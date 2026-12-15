#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
WORK=${TMUX_BUILD_DIR:-/tmp/darwin-mu-tmux}
COMMIT=49a37d454c3c79af7799d695d427befc6c36eac9
REPO=https://github.com/tmux/tmux.git
rm -rf "$WORK"
git clone -q "$REPO" "$WORK"
git -C "$WORK" checkout -q "$COMMIT"
patch -p1 -d "$WORK" < "$ROOT/patches/tmux-allow-kqueue-darwin.patch"
cd "$WORK"
if [ ! -x ./configure ]; then ./autogen.sh >/dev/null; fi
./configure --prefix=/usr/local >/dev/null
make -j"$(sysctl -n hw.ncpu)" >/dev/null
install_name_tool -change /usr/lib/libncurses.5.4.dylib \
  /opt/homebrew/opt/ncurses/lib/libncursesw.6.dylib tmux
strip -x tmux
shasum -a 256 tmux
printf 'built: %s/tmux\n' "$WORK"
