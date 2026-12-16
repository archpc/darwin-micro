#!/bin/sh
# Rebuild the VZGENERIC kernel from the isolated Phase 1.5 candidate source.
set -eu
OUT=/Users/sein/Code/phase15-serial
ROOT=$OUT/darwin-mu
CLANG=/Applications/Xcode.app/Contents/Developer/Toolchains/XcodeDefault.xctoolchain/usr/bin/clang
KDKROOT=/Users/sein/Code/darwin-micro/toolchain/kdk27.3-local/KDK_27.3_26C60.kdk
WARNINGS='-Wno-missing-include-dirs -Wno-reserved-identifier -Wno-unused-but-set-variable -Wno-pointer-to-int-cast -Wno-void-pointer-to-int-cast -Wno-implicit-int-float-conversion -Wno-gnu-folding-constant -Wno-error=visibility -Wno-error=unused-label'
OTHER="$WARNINGS -I$ROOT/libdispatch/dst-a72/usr/local/include/kernel"
ARCHIVES="$ROOT/libdispatch/dst-a72/usr/local/lib/kernel/libfirehose_kernel.a $ROOT/build/pthread/libpthread_kernel.a $ROOT/build/bearssl/libbearssl_kernel.a $ROOT/build/hfs/libhfs_kernel.a"
exec make -C "$ROOT/xnu" build SDKROOT=macosx KDKROOT="$KDKROOT" \
    TARGET_CONFIGS='DEVELOPMENT ARM64 VZGENERIC' \
    BUILD_LTO=0 BUILD_DSYM=0 DO_CTFMERGE=0 MAKEJOBS=-j8 \
    SYSCTL_HW_PHYSICALCPU=8 SYSCTL_HW_LOGICALCPU=8 MEMORY_SIZE=17179869184 \
    HOST_CC="$CLANG -I$ROOT/AvailabilityVersions/obj" \
    OTHER_CFLAGS="$OTHER" OTHER_CXXFLAGS="$OTHER" \
    LD_KERNEL_ARCHIVES="$ARCHIVES"
