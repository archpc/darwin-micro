# Toolchain and provenance

Host (Honk): macOS 27.3, build 26C62.

- Xcode 27.3, build 27C47
- Apple clang 21.0.0 (clang-2100.5.3.3)
- Swift 6.4.4 (swiftlang-6.4.4.3.6)
- CLT SDK: `/Library/Developer/CommandLineTools/SDKs/MacOSX27.3.sdk`
- KDK: `/Library/Developer/KDKs/KDK_27.3_26C60.kdk`
- Project-local copies: `toolchain/MacOSX27.3.sdk`,
  `toolchain/kdk27.3-local/KDK_27.3_26C60.kdk` (recreated by
  `scripts/acquire-toolchain.sh`)

Pinned external artifacts: see `CHECKSUMS.sha256`.

Historical (retired BCM2711 work, kept for provenance only):

- `xnu-on-pi` @ `684b06fcabba2983931ee3766a2f47bf776b8327`
- XNU fork `0c7ff3823a5e7bc45a6a703fb9484691bfa7b1da`
  (`xnu-12377.101.15`)
- KDK 26.5 (25F71) DMG, SHA-256
  `90ed319cd1ba6e23d1eefcee89fa1b10743f4cf60b85208ae52aa9f45543c7aa`
- Swift snapshot `2026-08-30-a`, SHA-256
  `c45e677102f1ababa36c3727978164337c3aac1eeba71b01469d307d4dd40c90`

Local SDK modifications for the retired 26.5 XNU build were not carried forward
without need. `patches/retired-bcm2711/` records the 27.3 compatibility edits
for reference.
