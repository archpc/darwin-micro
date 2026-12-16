#!/bin/sh
# Build the isolated experimental Apple Container runtime plugin.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
SRC="$ROOT/experiments/apple-container-runtime/darwin-mu-runtime/Sources/main.swift"
BIN="$ROOT/experiments/apple-container-runtime/darwin-mu-runtime/bin/darwin-mu-runtime"
mkdir -p "$(dirname "$BIN")"
swiftc -swift-version 5 -O "$SRC" -framework Foundation -o "$BIN"
codesign --force --sign - "$BIN" >/dev/null 2>&1 || true
shasum -a 256 "$BIN"
echo "built $BIN"
