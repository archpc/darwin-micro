#!/bin/sh
# Build and sign the VZ host probe against the host macOS 27.3 toolchain.
set -eu
cd "$(dirname -- "$0")"
swiftc -O host.swift -framework Virtualization -framework Foundation -o vzprobe
codesign --force --sign - --entitlements entitlements.plist vzprobe
