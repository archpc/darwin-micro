#!/bin/sh
# Build a clean, provenance-accounted VZGENERIC XNU kernel from the pinned
# fork base plus patches/vzgeneric-scaffold.patch.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
XNU_REPO=${DARWIN_MU_XNU_REPO:-$HOME/Code/darwin-micro-work-vz/xnu}
WORK=${DARWIN_MU_WORK_VZ:-$HOME/Code/darwin-micro-work-vz}
BASE_COMMIT=${DARWIN_MU_XNU_BASE:-0c7ff3823a5e7bc45a6a703fb9484691bfa7b1da}
PATCH=$ROOT/patches/vzgeneric-scaffold.patch
KDK=${KDKROOT:-$ROOT/toolchain/kdk27.3-local/KDK_27.3_26C60.kdk}
[ -d "$KDK" ] || KDK=$HOME/Code/darwin-micro/toolchain/kdk27.3-local/KDK_27.3_26C60.kdk
SDK=${DARWIN_MU_SDK:-$ROOT/toolchain/MacOSX27.3.sdk}
[ -d "$SDK" ] || SDK=$HOME/Code/darwin-micro/toolchain/MacOSX27.3.sdk
BUILD_DATE=${KERNEL_BUILD_DATE:-"Tue Dec 15 00:00:00 UTC 2026"}
BUILD_DIR=${DARWIN_MU_KERNEL_BUILD_DIR:-$(mktemp -d "$HOME/.hermes/cache/scratch/xnu-clean.XXXXXX")}
OUT=${DARWIN_MU_KERNEL_OUT:-$ROOT/build/kernel.development.vzgeneric}

[ -d "$XNU_REPO" ] || { echo "missing XNU repository: $XNU_REPO" >&2; exit 1; }
git -C "$XNU_REPO" rev-parse --git-dir >/dev/null 2>&1 || { echo "not a Git repository: $XNU_REPO" >&2; exit 1; }
[ -d "$KDK" ] || { echo "missing KDK: $KDK" >&2; exit 1; }
[ -d "$SDK" ] || { echo "missing SDK: $SDK" >&2; exit 1; }
git -C "$XNU_REPO" cat-file -e "$BASE_COMMIT^{commit}"
mkdir -p "$(dirname "$OUT")" "$HOME/.hermes/cache/scratch"

git -C "$XNU_REPO" worktree add --detach "$BUILD_DIR/xnu" "$BASE_COMMIT" >/dev/null
git -C "$BUILD_DIR/xnu" apply "$PATCH"
git -C "$BUILD_DIR/xnu" add -A
GIT_AUTHOR_NAME='Darwin/mu Release' GIT_AUTHOR_EMAIL='release@darwin-mu.invalid' \
GIT_COMMITTER_NAME='Darwin/mu Release' GIT_COMMITTER_EMAIL='release@darwin-mu.invalid' \
GIT_AUTHOR_DATE='2026-12-15T00:00:00Z' GIT_COMMITTER_DATE='2026-12-15T00:00:00Z' \
  git -C "$BUILD_DIR/xnu" -c commit.gpgsign=false commit -q -m 'vzgeneric: Virtualization.framework platform scaffold'
XNU_COMMIT=$(git -C "$BUILD_DIR/xnu" rev-parse HEAD)
export SDKROOT=macosx
export SDKROOT_RESOLVED="$SDK"
export SDKVERSION=27.3
export PLATFORMPATH=/Applications/Xcode.app/Contents/Developer/Platforms/MacOSX.platform
export PLATFORM=MacOSX
export PLATFORM_FOR_CONFIG=MacOSX
export HOST_SDKROOT=macosx
export HOST_SDKROOT_RESOLVED="$SDK"

/Applications/Xcode.app/Contents/Developer/usr/bin/make -C "$BUILD_DIR/xnu" build \
  KDKROOT="$KDK" \
  TARGET_CONFIGS='DEVELOPMENT ARM64 VZGENERIC' \
  BUILD_LTO=0 BUILD_DSYM=0 DO_CTFMERGE=0 MAKEJOBS=-j8 \
  SYSCTL_HW_PHYSICALCPU=1 SYSCTL_HW_LOGICALCPU=1 MEMORY_SIZE=536870912 \
  KERNEL_BUILD_DATE="$BUILD_DATE" \
  LDFLAGS_KERNEL_GEN='-nostdlib -fapple-kext -Wl,-e,__start -Wl,-sectalign,__TEXT,__text,0x1000 -Wl,-sectalign,__DATA,__common,0x1000 -Wl,-sectalign,__DATA,__bss,0x1000 -Wl,-sectcreate,__PRELINK_TEXT,__text,/dev/null -Wl,-segprot,__PRELINK_TEXT,r-x,r-x -Wl,-sectcreate,__PRELINK_INFO,__info,/dev/null -Wl,-pagezero_size,0x0 -Wl,-version_load_command -Wl,-function_starts -Wl,-headerpad,152 -Wl,-no_uuid' \
  HOST_CC="/Applications/Xcode.app/Contents/Developer/Toolchains/XcodeDefault.xctoolchain/usr/bin/clang -I$WORK/AvailabilityVersions/obj" \
  OTHER_CFLAGS="-fmacro-prefix-map=$BUILD_DIR/xnu=/darwin-mu-xnu -ffile-prefix-map=$BUILD_DIR/xnu=/darwin-mu-xnu -I$WORK/libdispatch/dst-a72/usr/local/include/kernel -I$WORK/bearssl/inc -Wno-missing-include-dirs -Wno-reserved-identifier -Wno-unused-but-set-variable -Wno-pointer-to-int-cast -Wno-void-pointer-to-int-cast -Wno-implicit-int-float-conversion -Wno-gnu-folding-constant -Wno-error=visibility -Wno-error=unused-label" \
  OTHER_CXXFLAGS="-fmacro-prefix-map=$BUILD_DIR/xnu=/darwin-mu-xnu -ffile-prefix-map=$BUILD_DIR/xnu=/darwin-mu-xnu -I$WORK/libdispatch/dst-a72/usr/local/include/kernel -I$WORK/bearssl/inc -Wno-missing-include-dirs -Wno-reserved-identifier -Wno-unused-but-set-variable -Wno-pointer-to-int-cast -Wno-void-pointer-to-int-cast -Wno-implicit-int-float-conversion -Wno-gnu-folding-constant -Wno-error=visibility -Wno-error=unused-label" \
  LD_KERNEL_ARCHIVES="$WORK/libdispatch/dst-a72/usr/local/lib/kernel/libfirehose_kernel.a $WORK/build/pthread/libpthread_kernel.a $WORK/build/bearssl/libbearssl_kernel.a $WORK/build/hfs/libhfs_kernel.a" \
  > "$BUILD_DIR/build.log" 2>&1
cp "$BUILD_DIR/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric" "$OUT"
echo "xnu_commit=$XNU_COMMIT"
echo "patch_sha256=$(shasum -a 256 "$PATCH" | awk '{print $1}')"
echo "kernel_sha256=$(shasum -a 256 "$OUT" | awk '{print $1}')"
echo "kernel=$OUT"
echo "build_dir=$BUILD_DIR"
