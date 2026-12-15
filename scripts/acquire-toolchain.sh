#!/bin/sh
# Prepare project-local copies of the host macOS 27.3 SDK and KDK.
# Large vendor toolchains are gitignored; only this script and patches are committed.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
SDK_SRC=${SDK_SRC:-/Library/Developer/CommandLineTools/SDKs/MacOSX27.3.sdk}
KDK_SRC=${KDK_SRC:-/Library/Developer/KDKs/KDK_27.3_26C60.kdk}
KDK_NAME=KDK_27.3_26C60.kdk
SDK_DST="$ROOT/toolchain/MacOSX27.3.sdk"
KDK_DST="$ROOT/toolchain/kdk27.3-local/$KDK_NAME"

[ -d "$SDK_SRC" ] || { echo "missing host SDK: $SDK_SRC" >&2; exit 1; }
[ -d "$KDK_SRC" ] || { echo "missing host KDK: $KDK_SRC" >&2; exit 1; }

if [ -d "$ROOT/toolchain/MacOSX27.3.sdk" ]; then
    echo "SDK already present: $SDK_DST"
else
    mkdir -p "$ROOT/toolchain"
    cp -Rc "$SDK_SRC" "$SDK_DST"
    chmod -R u+w "$SDK_DST"
    echo "copied SDK -> $SDK_DST"
fi

if [ -d "$KDK_DST/System/Library/Frameworks/Kernel.framework" ]; then
    echo "KDK overlay already present: $KDK_DST"
else
    mkdir -p "$ROOT/toolchain/kdk27.3-local"
    rm -rf "$KDK_DST"
    mkdir -p "$KDK_DST/System/Library/Frameworks/Kernel.framework/Versions/A" \
             "$KDK_DST/System/Library/CoreServices" \
             "$KDK_DST/usr/local/lib/kernel"
    cp -R "$KDK_SRC/System/Library/Frameworks/Kernel.framework/Versions/A/Headers" \
          "$KDK_SRC/System/Library/Frameworks/Kernel.framework/Versions/A/PrivateHeaders" \
          "$KDK_DST/System/Library/Frameworks/Kernel.framework/Versions/A/"
    chmod -R u+w "$KDK_DST/System/Library/Frameworks/Kernel.framework"
    ln -s "$KDK_SRC/usr/local/lib/kernel/platform" "$KDK_DST/usr/local/lib/kernel/platform"
    ln -s "$KDK_SRC/System/Library/KernelSupport" "$KDK_DST/System/Library/KernelSupport"
    ln -s "$KDK_SRC/System/Library/Kernels" "$KDK_DST/System/Library/Kernels"
    ln -s "$KDK_SRC/System/Library/KernelCollections" "$KDK_DST/System/Library/KernelCollections"
    cp "$KDK_SRC/System/Library/CoreServices/SystemVersion.plist" "$KDK_DST/System/Library/CoreServices/"
    ln -s "$KDK_SRC/System/Library/Extensions/System.kext" "$KDK_DST/System/Library/Extensions/System.kext"
    # XNU 26.5 expects KDK 26.5's img4/firmware.h detection in TrustCache/Image4.h.
    patch -p1 -d "$KDK_DST" < "$ROOT/patches/kdk-27.3-trustcache-image4-compat.patch"
    echo "created KDK overlay -> $KDK_DST"
fi
