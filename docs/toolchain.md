# Toolchain and provenance

Host (Honk): macOS 27.3, build 26C62, arm64.

- Xcode 27.3, build 27C47
- Apple clang 21.0.0 (clang-2100.5.3.3)
- Swift 6.4.4 (swiftlang-6.4.4.3.6)
- CLT SDK: `/Library/Developer/CommandLineTools/SDKs/MacOSX27.3.sdk`
- KDK: `/Library/Developer/KDKs/KDK_27.3_26C60.kdk`
- Project-local copies: `toolchain/MacOSX27.3.sdk`,
  `toolchain/kdk27.3-local/KDK_27.3_26C60.kdk` (recreated by
  `scripts/acquire-toolchain.sh`)
- Apple Container: CLI/runtime 1.7.1; experimental plugin source is built
  separately by `scripts/build-plugin.sh`.

Pinned external artifacts: see `CHECKSUMS.sha256`.

## XNU source lock

The active VZGENERIC kernel starts from the public Honk XNU fork tag/base:

- base commit: `0c7ff3823a5e7bc45a6a703fb9484691bfa7b1da`
  (`xnu-12377.101.15-24-g0c7ff3823`)
- applied patch: `patches/vzgeneric-scaffold.patch` (SHA-256 recorded in the
  release receipt; includes the VZGenericPlatform scaffold and the VZ platform
  `getMachineName`/`getModelName` fix so `hw.machine` and `uname -a` work)
- `scripts/build-kernel.sh` creates a detached worktree at the base commit,
  applies the patch, creates a deterministic local commit, and builds the
  kernel with a fixed `KERNEL_BUILD_DATE`, path-prefix mapping for `__FILE__`
  strings, and `-Wl,-no_uuid` so two clean builds produce the same kernel
  SHA-256. The resulting kernel banner has no `-dirty` suffix and its commit
  is printed by the build script.

The kernel worktree is reproducible from the pinned base commit plus the
tracked patch; no uncommitted XNU changes are required.

Historical (retired BCM2711 work, kept for provenance only):

- `xnu-on-pi` @ `684b06fcabba2983931ee3766a2f47bf776b8327`
- KDK 26.5 (25F71) DMG, SHA-256
  `90ed319cd1ba6e23d1eefcee89fa1b10743f4cf60b85208ae52aa9f45543c7aa`
- Swift snapshot `2026-08-30-a`, SHA-256
  `c45e677102f1ababa36c3727978164337c3aac1eeba71b01469d307d4dd40c90`

Local SDK modifications for the retired 26.5 XNU build were not carried forward
without need. `patches/kdk-27.3-trustcache-image4-compat.patch` records the
27.3 compatibility edit retained for provenance.
