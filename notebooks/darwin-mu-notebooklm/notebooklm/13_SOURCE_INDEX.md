# 13 — Source Index

## Source repositories and snapshots

| Source | Path / ref | Use in packet |
|---|---|---|
| Release repository | `~/Code/darwin-micro-release`, branch `release/0.1.0`, branch head `31be88d` (`release: refresh receipt with container CLI E2E evidence`); annotated tag `v0.1.0` -> `e166a11` | Release docs, scripts, patches, evidence, receipt, container trial harness |
| Development repository | `~/Code/darwin-micro`, `main` at `a0ad856` (snapshot) | Historical development docs/contrib/probes; same 50-commit history; check release branch for current claims |
| Project wiki | `~/wiki/projects/entities/darwin-mu.md` (created/updated 2026-12-15), `~/wiki/projects` project notes | Historical project intent/milestone summary; stale relative to 0.1.0 release (e.g., still lists RX next step; stops at milestone 011) |
| Desktop milestone reports | `~/Desktop/darwin-mu/00*.txt` through `014-*.txt`; snapshots under `~/Desktop/darwin-mu/evidence/` | Historical provenance; report raw SHA matches snapshot SHA for all 14 |
| Desktop delivery receipt | `~/Desktop/darwin-mu/delivery-receipt-2026-12-15.json` | Historical delivery metadata |
| Local Apple Container source | `~/Code/apple/container` at 1.7.1 commit `a15b46097aa4c2325da13c1fb5192b9274aab083`; Containerization 0.54.0 at `baf212e5a8e432e539beee325050aa26443a154d` | Architecture/protocol analysis; installed runtime untouched |
| Hermes telemetry | Read-only `~/.hermes/state.db` snapshot during packet preparation (2026-12-15 ~21:36 EST) | Model/token/cost ledger estimates; active session; see `09` |
| GitHub repository | `https://github.com/archpc/darwin-micro` | Project publication; GitHub visibility private; release notes/receipt updated; maintainer identity omitted |

## Release receipt and key provenance pins

- `release/0.1.0/receipt.json`: `source_commit` `bf55e2a07e33bf1d42ed0f1b0332a9904f98cf7d`; branch `release/0.1.0`; release `0.1.0`; final branch head/receipt commit `31be88d`; tag `v0.1.0` -> `e166a11`.
- XNU base: `0c7ff3823a5e7bc45a6a703fb9484691bfa7b1da` (`xnu-12377.101.15-24-g0c7ff3823`).
- Applied XNU commit: `fe7b2b36b8e01a8e17efb7bcdde305e45053cfdf`; banner `xnu-12377.101.15-25-gfe7b2b36b` (no `-dirty`).
- Kernel artifact: `build/kernel.development.vzgeneric`, 11,510,928 bytes, SHA-256 `807e1cd22ab7b6b205b16c3441683207d29a9c8fe9878b9407b912641a984be4`; two clean builds byte-identical (`release/0.1.0/kernel-builds.json`).
- Image artifact: `build/darwin-mu-vz.img`, 64,000,000 bytes, SHA-256 `2d383b491b89930f7e98d112cf54ac55440ba14c6993a4744992cd40e9453347`.
- Host harness: `host/vzprobe/vzprobe`, SHA-256 `217c2c00a49984a36be84a3ad71746eaa1a993931031054995305c472613ef6a`.
- Runtime plugin: `experiments/apple-container-runtime/darwin-mu-runtime/bin/darwin-mu-runtime`, SHA-256 `6f419fa96a6b4c917ac038221cea7408cb01c84ec8f4135d115b6377959ad05e`.
- `release/0.1.0/evidence/artifacts.sha256` SHA-256 `14608a65dc8c78fff5f5ab75e76e631af7a1e7997caf61a41ca239fa0d6ba744`.

### Patch/contributor hashes

| Source file | SHA-256 |
|---|---|
| `patches/vzgeneric-scaffold.patch` (55,447 B) | `ab3f3c39e420c4f4e8664427e54714a8c0dad2cb6e33c4124867e3649d7c3ef6` |
| `patches/tmux-allow-kqueue-darwin.patch` | `2a67e8a98729fa61ad17fb62a8bd0f9876e2bef5434e06c8a3272cdbf1c83abc` |
| `patches/kdk-27.3-trustcache-image4-compat.patch` | `f194818582959aa5ab4b21763d64ffb3a620c77254d1b5abb37d17456d78ee87` |
| `contrib/hakios-generic/GenericARMPE.cpp` | `f143052348350cf50854f569686159423a27781b8375d38446a6124a6f908f46` |
| `contrib/hakios-generic/gic_v3_irq.c` | `70e015b5130d44aac3a9862fb4f01b2467312b013d69d2533080a45ec3cccfc9` |
| `contrib/hakios-generic/psci_smp.c` | `6ad3401556f93fa42549d80122d0dbd05f8d6a504ccc2bb870688f0834ef9c26` |
| `contrib/hakios-generic/generic_arm64_support.c` | `4936afa2d728d6bd968c6fb401b6027fa162209cb1e7cc61a845787774a7e72d` |
| `contrib/hakios-generic/README.md` | `c29dc8a081442095c77c95741aae9da8628112aaa6ba3488b9a5b067db1815d2` |

HakiOS upstream: `https://github.com/oosexgang/hakios-xnu-kernel`, commit `e0a081a` branch `common`; vendored README says files are reference/vendored for a VZGENERIC configuration and not yet compiled into Darwin/µ as-is.

## Release evidence files (sizes and SHA-256)

| Evidence file | Bytes | SHA-256 |
|---|---:|---|
| `evidence/artifacts.sha256` | 571 | `14608a65dc8c78fff5f5ab75e76e631af7a1e7997caf61a41ca239fa0d6ba744` |
| `evidence/benchmark.json` | 6,095 | `ea3172852464c6bf9a9dca33f8ddff3ac90f1b700511918f0c45ea645b5ad55d` |
| `evidence/benchmark.log` | 830 | `4cf659ffad34b9a0ecb70588f66ec7c4f7cef48e7bb79e05c060cce26053467f` |
| `evidence/container-cli-e2e.log` | 5,646 | `9d0f71ce0a3b406bca5ecd716df2adb94a4c6f37c96c7a96dfce762625b1b81e` |
| `evidence/host-metrics.json` | 569 | `80acc64bf9ded405a8aa4d242afcf63630b87ad8881d773dcf0f441105ee1a88` |
| `evidence/tests.log` | 99 | `ea6d94dac7fca01f847ffebf209de179c5fc9ea66b5521ab07d824d756dcc875` |
| `evidence/transcript-check.log` | 14 | `efc7b5e590ce93e54164b2b9197f91437851223b8968e68989a1616067883310` |
| `evidence/plugin-selftest.log` | 276 | `7443b6807e2285658eb0b42a21b461a8434760738e1ab0cbfa6f978b9ab74e0b` |
| `evidence/plugin-routes-selftest.log` | 514 | `17d4bcec1ca5fde510125faf8fbd0b8d70387d2ecaf269a4eb98b1b9fcf5ff95` |
| `evidence/verify-release.log` | 1,055 | `b9d0d4c75e8f89ddbf82713e93aa136254f1c6be150a22778177a8b118b704c3` |
| `evidence/workload.log` | 389 | `f71fe9633864ad01a46e3095c4b0dab6431717081d7f377a9b880a6d3399cef0` |
| `evidence/serial-workload.log` | 6,638 | `3fdf885d67d679c81665047699f61eea51e13d05091571644380cf5d16d12baa` |
| `evidence/kernel-build-1.log` | 36,606 | `0723d3001335fee21f5833159aded9042b34b9410d11356459e140c8273a2400` |
| `evidence/kernel-build-2.log` | 36,606 | `ebb9882436caf3866b0a8999c31c66215721d361b9f36f39f873d3dcff8d72dc` |
| `evidence/kernel-build-1.out` | 395 | `8bef7d378d4aa583b8be1291a16ccbf18b3216c1da4fa63901e88d7576d86592` |
| `evidence/kernel-build-2.out` | 395 | `c706dafdca3a1c6cbe8994aefec35d96f54bd8c8aaa54250985102ebb65ab29e` |
| `kernel-builds.json` | 1,020 | `0c880ffb5d964278f5154f3aa77482d115366604b46c9b56717979d8ccb2bd8c`; `byte_identical: true`, shared kernel hash above |
| `receipt.json` | 11,671 | `5a55ae798d43471b337e62e7d57a3933ecda3a6b011dd13c3f1ac0ac08e9587a` |

Note: The table records full hashes from the packet scan. Always recompute from the source repository when verifying; the release repository is the source of truth.

## Desktop milestone reports and raw snapshot hashes

All 14 reports verified: reported raw serial SHA-256 equals immutable evidence snapshot SHA-256. Reports include report date, kernel provenance, elapsed/boot timing, raw serial path/hash, snapshot path/hash, exact serial output and verification conditions. Report paths: `~/Desktop/darwin-mu/`; snapshot paths: `~/Desktop/darwin-mu/evidence/`.

| Report | Raw snapshot SHA-256 |
|---|---|
| `001-efi-xnu-boundary.txt` | `d783486c673306214cb359486dfbc80fe108db2cf681d97bf742f00e46a50893` |
| `002-vzgeneric-xnu-kprintf.txt` | `f4c6b0a765d6585a8e8f4221c81e747d49b765e65e371901681114292e6ff8de` |
| `003-vzgeneric-single-core-boot.txt` | `64a6b09f964894b278ef9e2a2bbd830acec24fdd9d95cb8febcd37a62bee5c96` |
| `004-vzgeneric-ramdisk-root.txt` | `740c44927106d5454913ff0a489b717fdde316a3dc8ec231b2014000c66f7c7d` |
| `005-vzgeneric-userspace-shell.txt` | `10064041e484e62a85c35c150c7b8f9ebfa4bd942fe4ce106d28fc156510c145` |
| `006-vzgeneric-console-rx.txt` | `479a29b9449d33f452e06fc7c1681f971d2c8408f524400631a232631c613ae5` |
| `007-vzgeneric-pty.txt` | `9152f64459117aeceabc57465770857a6b8f58f52c8be4b9fc53fdcbd61c3bf7` |
| `008-vzgeneric-userspace-tests.txt` | `2a8150255deb4a6a037c4d36c8d45972bb8430e87406efa3a593004bae7d5a99` |
| `009-vzgeneric-af-unix-socketpair.txt` | `a774b03b0ad288098c398fba8c2b4dbc0c329c073c850fa2bb4f4168e8b9f5e9` |
| `010-vzgeneric-af-unix-pathname.txt` | `352c1d0a1ddf793a1c15ad763cd41c10a6d41f1d07ad28de80579f828f6f9603` |
| `011-vzgeneric-libsystem-sockets.txt` | `5de6534190adf5ef871414bea106f6b34ccef5571411c8ae7a784e44b9bb4974` |
| `012-tmux-pty-interactive.txt` | `6e38da02f7a5a62c5352ed07a20b671ee4c4cb8fab81833db48d122f772df143` |
| `013-baseline-measurements.txt` | `e4936208c53a3d103a0c7a2fb620f8df46bc30dc38e7f76ed2a0fc71d475ca8f` |
| `014-guest-controller-workload.txt` | `cd22f51329be162575891d854b6655ab525542d6786023b6c877849a3e2f4fcf` |

## Repository documents and scripts used

| Path | Purpose |
|---|---|
| `README.md` | Standing constraints, verified baseline, measurements, layout, build/verify commands, limitations |
| `docs/README.md` | Documentation index |
| `docs/architecture.md` | Architecture overview, invariants, component/route summaries |
| `docs/vz-contract.md` | VZ generic hardware/EFI/virtio-console/XNU direction and probe results |
| `docs/xnu-early.md` | EFI-loader-to-XNU entry boundary contract and notify/load details |
| `docs/toolchain.md` | Host/toolchain versions, XNU source lock, historical retired inputs |
| `docs/tmux-kqueue.md` | tmux select/kqueue rationale, patch, historical evidence scope, foreground defect |
| `docs/apple-container.md` | Apple Container guest contract, Darwin runtime path, implementation status |
| `docs/container-cli-e2e.md` | Isolated trial namespace method, verified CLI results, trial boundaries |
| `docs/verification.md` | Release gate, evidence map, reproducibility, expected readings, boundaries |
| `docs/release-0.1.0.md` | Release summary, audit fixes, milestone reconciliation, artifact list, limitations |
| `docs/decisions/0001-vz-generic-efi.md` | ADR choosing VZGenericPlatform + EFIBootLoader |
| `support/next-steps.md` | Archived historical BCM2711/Pi/QEMU-era planner (not active target) |
| `scripts/build-kernel.sh`, `build-image.sh`, `build-libsystem.sh`, `build-tmux.sh`, `build-plugin.sh` | Component builds |
| `host/vzprobe/build.sh`, `host/vzprobe/host.swift` | Host harness |
| `scripts/verify-release.sh`, `check-transcript.py`, `benchmark-boots.py`, `collect-host-metrics.py`, `make-release-receipt.py`, `milestone-report.sh` | Verification/evidence/receipt |
| `scripts/prepare-trial-container.py`, `scripts/e2e-container-cli.py` | Isolated Apple Container trial namespace and CLI E2E |
| `tests/test_guest_release.py`, `tests/plugin_client.swift` | Regression tests / XPC typecheck |
| `support/root-image.py`, `probes/xnu-early/loader.c`, `probes/xnu-early/build.sh` | HFS+ root/ESP/EFI loader |

## Release receipt limitations (verbatim scope summary)

- Serial transport command envelope is 180 characters.
- HFS/FAT image builds functionally reproducible but not byte-identical due host `hdiutil`/`diskutil` timestamps/IDs.
- Direct foreground tmux on `/dev/console` remains a known nonblocking defect.
- Installed Apple Container runtime untouched; CLI E2E verified in isolated `com.apple.containex` trial namespace; stock singleton coexistence blocked by launchd names and fixed DNS ports; trial uses `--network none`.
- Runtime plugin `resize`/`clean` no-ops, `statistics` minimal stub, non-init `kill` records local exit 137 without guest signal.
- Host mounts and guest networking not implemented; only `dial`/`copyIn`/`copyOut`/`snapshotDisk` return explicit unsupported errors.
- Native stock installed-namespace Apple Container CLI execution remains **UNVERIFIED**.

## External sources (public context; accessed 2026-12-15)

- Apple Virtualization: VZGenericPlatformConfiguration — https://developer.apple.com/documentation/virtualization/vzgenericplatformconfiguration
- Apple Virtualization: VZEFIBootLoader — https://developer.apple.com/documentation/virtualization/vzefibootloader
- Apple Virtualization: Virtualize macOS on a Mac — https://developer.apple.com/documentation/virtualization/virtualize-macos-on-a-mac
- Linux namespaces(7) — https://man7.org/linux/man-pages/man7/namespaces.7.html
- Apple Container README — https://github.com/apple/container/blob/main/README.md
- Apple Container technical overview — https://github.com/apple/container/blob/main/docs/technical-overview.md
- PureDarwin handbook — https://puredarwin.org/handbook/_Handbook.html
- PureDarwin GitHub — https://github.com/PureDarwin/PureDarwin
- HakiOS XNU kernel README — https://github.com/oosexgang/hakios-xnu-kernel
- Darling README — https://github.com/darlinghq/darling
- Darling build docs — https://docs.darlinghq.org/build-instructions.html
- QEMU `vmapple` documentation — https://www.qemu.org/docs/master/system/arm/vmapple.html

## Redaction and privacy handling

- Home paths are written as `~/...`; original absolute paths contained a local username and were sanitized.
- The macOS host name, local username in kernel banners, commit-author names/emails, and personal identifiers are omitted or replaced with `<user>`/generic descriptions.
- No secrets, credentials, API keys, tokens, private keys, `.env` files, or auth stores were copied. No raw full logs or source trees are embedded; only exact key lines, hashes, and measurements are quoted.
- Session telemetry is aggregate only (model names, call/token counts, estimate status) from read-only `state.db`; session titles and personal context are omitted.
