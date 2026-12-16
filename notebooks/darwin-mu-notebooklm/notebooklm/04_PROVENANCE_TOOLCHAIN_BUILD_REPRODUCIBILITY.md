# 04 — Source Provenance, Toolchain, Dependencies, Build Procedures and Reproducibility

## Provenance summary

Darwin/µ separates what is committed from what is local-only. Source patches, acquisition/checksum records, build scripts, verification scripts, documentation, release evidence and receipts are tracked. Apple's SDK/KDK/Xcode toolchain, the XNU source worktree, prebuilt root/runtime trees, and some kernel archives are local inputs outside the repository. `toolchain/` is gitignored and recreated by `scripts/acquire-toolchain.sh`.

### Pinned and tracked sources

| Component | Pin / provenance | Verification notes |
|---|---|---|
| XNU base | `0c7ff3823a5e7bc45a6a703fb9484691bfa7b1da` (`xnu-12377.101.15-24-g0c7ff3823`) | Build script verifies commit exists and creates a detached worktree. |
| XNU patch | `patches/vzgeneric-scaffold.patch`, 55,447 bytes, SHA-256 `ab3f3c39e420c4f4e8664427e54714a8c0dad2cb6e33c4124867e3649d7c3ef6` | Adds `VZGENERIC` scaffold, VZ platform/CPU/GIC/serial/socket stubs and `getMachineName`/`getModelName` fix. |
| Applied XNU commit | Deterministic local commit `fe7b2b36b8e01a8e17efb7bcdde305e45053cfdf` (fixed author/committer and date `2026-12-15T00:00:00Z`) | Kernel banner: `xnu-12377.101.15-25-gfe7b2b36b`; no `-dirty`. |
| Kernel artifact | `build/kernel.development.vzgeneric`, 11,510,928 bytes, SHA-256 `807e1cd22ab7b6b205b16c3441683207d29a9c8fe9878b9407b912641a984be4` | Two clean builds byte-identical (`release/0.1.0/kernel-builds.json`: `byte_identical: true`). |
| EFI image artifact | `build/darwin-mu-vz.img`, 64,000,000 bytes, SHA-256 `2d383b491b89930f7e98d112cf54ac55440ba14c6993a4744992cd40e9453347` | GPT/ESP disk containing loader, kernel, 16 MiB HFS+ root; HFS/FAT metadata not byte-reproducible. |
| Host harness | `host/vzprobe/vzprobe`, SHA-256 `217c2c00a49984a36be84a3ad71746eaa1a993931031054995305c472613ef6a` | Swift/Virtualization.framework, signed. |
| Apple Container runtime plugin | `experiments/apple-container-runtime/darwin-mu-runtime/bin/darwin-mu-runtime`, SHA-256 `6f419fa96a6b4c917ac038221cea7408cb01c84ec8f4135d115b6377959ad05e` | Swift/XPC, ad-hoc signed, experimental. |
| tmux source | `49a37d454c3c79af7799d695d427befc6c36eac9` (`next-3.9`) + `patches/tmux-allow-kqueue-darwin.patch` (SHA-256 `2a67e8a98729fa61ad17fb62a8bd0f9876e2bef5434e06c8a3272cdbf1c83abc`) | Historical binary SHA-256 `09e5b459ee20e047368ac26ddcca8713608964a2bcec86d73a74da6e8ee11ec7` is not attached to 0.1.0 release evidence. |
| HakiOS references | Upstream `oseexgang/hakios-xnu-kernel` commit `e0a081a` branch `common`; vendored under `contrib/hakios-generic/`: `gic_v3_irq.c` (`70e015b5...`), `psci_smp.c` (`6ad34015...`), `generic_arm64_support.c` (`4936afa2...`), `GenericARMPE.cpp` (`f1430523...`), README (`c29dc8a0...`) | `contrib/hakios-generic/README.md` says these are reference/vendored inputs for a VZGENERIC configuration and “are not yet compiled into Darwin/µ”; upstream license/ownership follows HakiOS and its XNU sources. |
| KDK compatibility patch | `patches/kdk-27.3-trustcache-image4-compat.patch`, SHA-256 `f194818582959aa5ab4b21763d64ffb3a620c77254d1b5abb37d17456d78ee87` | Small TrustCache/Image4 header/type compatibility overlay for 27.3 toolchain; applied by toolchain acquisition to local KDK copy. |
| Apple Container source baseline | Local clone of `apple/container` 1.7.1 at `a15b46097aa4c2325da13c1fb5192b9274aab083`; Containerization 0.54.0 at `baf212e5a8e432e539beee325050aa26443a154d` | Used for protocol/source analysis; no Apple Container source was modified. |
| Installed Apple Container binaries | Apple Container CLI/runtime 1.7.1 in `/opt/homebrew/Cellar/container/1.7.1_3` | Trial copies only; installed binaries/app root untouched. |
| Historical retired inputs | `xnu-on-pi` @ `684b06fcabba2983931ee3766a2f47bf776b8327`; KDK 26.5 DMG SHA-256 `90ed319cd1ba6e23d1eefcee89fa1b10743f4cf60b85208ae52aa9f45543c7aa`; Swift snapshot SHA-256 `c45e677102f1ababa36c3727978164337c3aac1eeba71b01469d307d4dd40c90` | Provenance only; retired before VZ pivot. |

`CHECKSUMS.sha256` pins only the historical KDK 26.5 DMG, the historical Swift snapshot, and four EFI probe `BOOTAA64.EFI` payloads. It does **not** currently pin the active macOS 27.3 SDK/KDK, XNU prebuilt archives, root tree, LibSystem output, or tmux binary. This is a real reproducibility gap, not a docs detail.

## Host and toolchain (documented; not all re-measured by the packet)

| Item | Value |
|---|---|
| Host | Apple Silicon macOS 27.3, build 26C62, arm64 (host name omitted) |
| Xcode | 27.3, build 27C47 |
| Apple clang | 21.0.0 (`clang-2100.5.3.3`) |
| Swift | 6.4.4 (`swiftlang-6.4.4.3.6`) |
| CLT SDK | `/Library/Developer/CommandLineTools/SDKs/MacOSX27.3.sdk` |
| KDK | `/Library/Developer/KDKs/KDK_27.3_26C60.kdk` |
| Project-local toolchain | `toolchain/MacOSX27.3.sdk`, `toolchain/kdk27.3-local/KDK_27.3_26C60.kdk` (gitignored; recreated by `scripts/acquire-toolchain.sh`) |
| Apple Container | CLI/runtime 1.7.1; experimental plugin built separately |
| Xcode build tools | Hard-coded Xcode `make` path and Xcode clang in `scripts/build-kernel.sh`; `xcrun` for LibSystem; Homebrew `lld-link` for EFI loader; Homebrew libevent/ncurses/utf8proc/jemalloc for tmux |

### Local prerequisites (outside repository, not committed)

- XNU source repo at `$HOME/Code/darwin-micro-work-vz/xnu` plus external build tree `$HOME/Code/darwin-micro-work-vz` (overrides `DARWIN_MU_XNU_REPO`, `DARWIN_MU_WORK_VZ`).
- Apple SDK/KDK under local `toolchain/` or `$HOME/Code/darwin-micro/toolchain/` (overrides `KDKROOT`, `DARWIN_MU_SDK`).
- Root tree at `$HOME/Code/darwin-micro-work/build/root/console-tree` containing `/sbin/launchd` (override `ROOT_TREE`).
- LibSystem runtime tree at `$HOME/Code/darwin-micro-work/build/console-runtime-root` and `build/system-runtime/init.o` (overrides `DARWIN_MU_RUNTIME_ROOT`, `DARWIN_MU_INIT_OBJ`).
- Kernel link archives under the external work tree: `libdispatch/dst-a72/usr/local/lib/kernel/libfirehose_kernel.a`, `build/pthread/libpthread_kernel.a`, `build/bearssl/libbearssl_kernel.a`, `build/hfs/libhfs_kernel.a`; headers under libdispatch/bearssl/AvailabilityVersions.
- `git`, `shasum`, `hdiutil`, `diskutil`, `clang`, `/opt/homebrew/bin/lld-link`, Python 3, `swiftc`, `codesign`, Homebrew libraries listed above.

## Build procedures

### Kernel — `scripts/build-kernel.sh`

1. Create detached worktree at pinned base `0c7ff382...`, apply `patches/vzgeneric-scaffold.patch`, `git add -A`, create deterministic local commit with fixed identity/date (`2026-12-15T00:00:00Z`, `commit.gpgsign=false`).
2. Build with:
   - `TARGET_CONFIGS='DEVELOPMENT ARM64 VZGENERIC'`
   - `BUILD_LTO=0 BUILD_DSYM=0 DO_CTFMERGE=0 MAKEJOBS=-j8`
   - `SYSCTL_HW_PHYSICALCPU=1 SYSCTL_HW_LOGICALCPU=1 MEMORY_SIZE=536870912`
   - `KERNEL_BUILD_DATE="Tue Dec 15 00:00:00 UTC 2026"`
   - `OTHER_CFLAGS`/`OTHER_CXXFLAGS`: `-fmacro-prefix-map=$BUILD_DIR/xnu=/darwin-mu-xnu`, `-ffile-prefix-map=$BUILD_DIR/xnu=/darwin-mu-xnu`, include paths, warning suppressions.
   - `LDFLAGS_KERNEL_GEN`: fixed section/segment layout and `-Wl,-no_uuid` to suppress random `LC_UUID`.
   - Environment: `SDKROOT=macosx`, `SDKROOT_RESOLVED=$SDK`, `SDKVERSION=27.3`, `PLATFORMPATH=/Applications/Xcode.app/Contents/Developer/Platforms/MacOSX.platform`, `PLATFORM=MacOSX`, `HOST_SDKROOT=macosx`.
   - Link external `libfirehose_kernel.a`, `libpthread_kernel.a`, `libbearssl_kernel.a`, `libhfs_kernel.a`.
3. Copy `BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric` to output; print XNU commit, patch SHA-256, kernel SHA-256, build dir.

Two independent clean builds (`release/0.1.0/evidence/kernel-build-{1,2}.{out,log}`, build dirs under `~/.hermes/cache/scratch/xnu-clean.*`) produced the same kernel SHA-256. `kernel-builds.json` records commit, patch hash, kernel hash, byte_identical true. Note: logs include local scratch paths; they were sanitized in packet summaries.

### VZ image — `scripts/build-image.sh` + `support/root-image.py` + `probes/xnu-early/build.sh`

1. Default `ROOT_SIZE=16m`; `root-image.py --tree "$ROOT_TREE" --output ... --size 16m` creates HFS+ raw volume via `hdiutil create`, checks `H+` signature at offset 1024, reads geometry at 1064, strips container footer, writes aligned `console.hfs`.
2. `probes/xnu-early/build.sh` compiles `loader.c` for `aarch64-unknown-windows` Windows/EFI target with clang and links with `lld-link` as EFI application.
3. Creates 64 MB raw FAT volume with `diskutil`, attaches/copies `BOOTAA64.EFI`, `KERNEL.MACHO`, `ROOT.HFS`, removes AppleDouble files, detaches, rewrites partition type to ESP GUID and recomputes GPT CRCs.
4. Copies final ESP image to `build/darwin-mu-vz.img`.

Image build is **functionally reproducible but not byte-identical**: `hdiutil`/`diskutil` stamp current timestamps and random volume/file identifiers. No deterministic image builder exists in 0.1.0.

### LibSystem — `scripts/build-libsystem.sh`

Compiles committed wrappers (`chkstk.S`, `memsetchk.c`, `vz_socket_wrappers.c`, `vz_libc_wrappers.c`) with `xcrun clang -target arm64-apple-macos14 -isysroot "$SDK" -fno-builtin -fno-stack-protector -D_FORTIFY_SOURCE=0 -Os`; links `libSystem.B.dylib` with `init.o` and reexports Apple system dylibs. Prints an artifact SHA-256, but the release receipt does not record LibSystem's hash.

### tmux — `scripts/build-tmux.sh`

Clones `https://github.com/tmux/tmux.git`, checks out `49a37d454c3c79af7799d695d427befc6c36eac9`, applies `patches/tmux-allow-kqueue-darwin.patch`, runs `./configure --prefix=/usr/local`, `make -j`, rewrites `/usr/lib/libncurses.5.4.dylib` to `/opt/homebrew/opt/ncurses/lib/libncursesw.6.dylib`, strips `-x`. The historical binary hash is documented but not release-evidence-attached.

### Apple Container plugin — `scripts/build-plugin.sh`

`swiftc -swift-version 5 -O main.swift -framework Foundation`, ad-hoc `codesign`. Output `.../bin/darwin-mu-runtime`; final SHA-256 `6f419fa96a6b4c917ac038221cea7408cb01c84ec8f4135d115b6377959ad05e`. The plugin manifest is `experiments/apple-container-runtime/darwin-mu-runtime/config.toml` (`type = "runtime"`).

### Host harness — `bash host/vzprobe/build.sh`

`swiftc -O host.swift -framework Virtualization -framework Foundation`, signs with `entitlements.plist`; output `host/vzprobe/vzprobe`.

### Verification — `scripts/verify-release.sh`

Requires built `host/vzprobe/vzprobe`, kernel, image, `darwin-mu` controller and plugin. Runs `set -euo pipefail`; checks prerequisite artifacts; rejects dirty kernel banner; runs Python unittest suite; records artifact SHA-256; runs fresh-state workload; validates transcript; checks raw serial markers; typechecks Swift plugin contract; runs 20 fresh-state benchmarks; runs plugin serial and route self-tests; writes host metrics; prints `RELEASE_VERIFICATION_PASSED` only at end. Expected evidence: 11 tests, `TRANSCRIPT_OK`, `SERIAL_RAW_CHECK_OK 6638`, 20/20 boots, plugin selftests rc 0.

Separate opt-in E2E: `python3 scripts/e2e-container-cli.py --log release/0.1.0/evidence/container-cli-e2e.log`; stages trial namespace and runs stock CLI `container run`; isolated trial only, native stock namespace unverified.

## Artifact hash table (from `release/0.1.0/evidence/artifacts.sha256`)

| Artifact | SHA-256 | Size |
|---|---|---|
| Kernel `build/kernel.development.vzgeneric` | `807e1cd22ab7b6b205b16c3441683207d29a9c8fe9878b9407b912641a984be4` | 11,510,928 B |
| Image `build/darwin-mu-vz.img` | `2d383b491b89930f7e98d112cf54ac55440ba14c6993a4744992cd40e9453347` | 64,000,000 B |
| Host harness `host/vzprobe/vzprobe` | `217c2c00a49984a36be84a3ad71746eaa1a993931031054995305c472613ef6a` | not stated in artifact list |
| Runtime plugin `.../bin/darwin-mu-runtime` | `6f419fa96a6b4c917ac038221cea7408cb01c84ec8f4135d115b6377959ad05e` | not stated in artifact list |
| Root filesystem (configuration/README) | 16 MiB (`16,777,216` bytes) | not a separate hash in receipt |
| Root tree (metrics) | 371 files, 13,519,726 content bytes | local build input |

## Release receipt and evidence semantics

- `release/0.1.0/receipt.json` records `source_commit: bf55e2a07e33bf1d42ed0f1b0332a9904f98cf7d`, branch `release/0.1.0`, release `0.1.0`. `source_commit` is the repository HEAD immediately before receipt generation; the receipt commit `31be88d` and documentation commits can follow. The artifact hashes identify the tested binaries.
- Receipt keys: `app_container`, `artifacts`, `benchmark`, `branch`, `host`, `known_limitations`, `release`, `source_commit`, `source_commit_note`, `verification`, `xnu`.
- Evidence directory includes: `artifacts.sha256`, `benchmark.json`, `benchmark.log`, `container-cli-e2e.log`, `host-metrics.json`, `kernel-build-{1,2}.{log,out}`, `plugin-routes-selftest.log`, `plugin-selftest.log`, `serial-workload.log`, `tests.log`, `transcript-check.log`, `verify-release.log`, `workload.log`, `workload.stdout`.
- `release/0.1.0/kernel-builds.json` records two clean builds and byte-identical result. `release/0.1.0/receipt.json` is the release aggregation. `scripts/make-release-receipt.py` builds it from git state, benchmark, host metrics, artifact hashes and kernel builds.

## Reproducibility matrix

| Claim | Status | Details |
|---|---|---|
| Kernel reproducible from pinned base + patch on same host/toolchain | **Verified** | Two clean builds same SHA-256; fixed date/path maps/no UUID. |
| Kernel build independent of external prebuilt archives | **Not verified / false** | Links external `libfirehose_kernel.a`, `libpthread_kernel.a`, `libbearssl_kernel.a`, `libhfs_kernel.a`; headers from external work tree; SDK/KDK external. |
| HFS/FAT image byte-reproducible | **No** | `hdiutil`/`diskutil` timestamps/random IDs; functionally similar. |
| Clean-machine reproduction from repository alone | **No** | Root tree, runtime tree, SDK/KDK, XNU repo and archives are local inputs; `CHECKSUMS.sha256` pins historical items/probes only. |
| LibSystem artifact hash recorded in release | **No** | Build computes/prints hash but receipt lacks it. |
| tmux binary hash attached to release | **No** | Historical binary hash exists in docs; 0.1.0 evidence does not attach it. |
| Root tree content hash/pin recorded | **Partial** | Host metrics records 371 files and content bytes; no digest in receipt, no pinned source tree. |
| Build environment versions documented | **Yes (docs)** | Toolchain versions listed in `docs/toolchain.md` and receipt host metadata; not independently re-audited for every tool. |

## Reproducibility / provenance gaps and roadmap

1. Pin active SDK/KDK checksums, XNU archive/header inputs, root/runtime trees, LibSystem output and tmux binary hashes in `CHECKSUMS.sha256`/receipt.
2. Make root/runtime trees fetchable or buildable from committed recipes, or commit a minimal reproducible seed tree (if permitted) and lock it with hashes.
3. Build deterministic HFS/FAT/ESP images (controlled timestamps/volume IDs, or reproducible image builder) while preserving bootability.
4. Record exact host/tool versions and environment in receipt (already partly present); keep `source_commit` semantics explicit.
5. Keep kernel reproducibility claim scoped to same toolchain/inputs; do not generalize to any host.
6. Preserve trial-namespace provenance and never conflate it with native installed-runtime execution.
