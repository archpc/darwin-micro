# Phase 1.5 curated evidence

This directory is the tracked, text-only evidence subset for the six Phase 1.5
workstreams. The complete workspaces, including large build artifacts, kernel
build copies, disk images, and boot-suite images, remain outside Git in the
compressed project archives:

| Workstream | Full archive (outside Git) | Archive SHA-256 |
|---|---|---|
| Consolidated image | `~/Archive/Code/phase15-final-image.tar.zst` | `88eb931751597df90956b84ed862b01cb8a1e6d72caf128d4ae9f701ad5fc422` |
| Guest usability | `~/Archive/Code/phase15-guest.tar.zst` | `b8c8a6adb19f5ace3699054d9d78661811e226685a88596dd7adfe16f7f97a2e` |
| Reproducibility | `~/Archive/Code/phase15-repro.tar.zst` | `07beb2deafdb55ab43994340f02b5431bec4f9d9ee5ca8faf1e08ecd2b228478` |
| Sticky-bit reproducibility | `~/Archive/Code/phase15-repro-sticky.tar.zst` | `156c5af28808d74918b97ea86ef98e35c2379866b490ec55dffc074fdbd30b42` |
| Serial RX fixes | `~/Archive/Code/phase15-serial.tar.zst` | `2b80c675acbd706917d5e9bc0341ddd97c05ea5ebea71038e36dcbcada9de74a` |
| Pinned tmux 3.8a | `~/Archive/Code/phase15-tmux.tar.zst` | `7f0a0a9feb7ce6f4f14a9bbbc73d20a993c605511914999b20d1372942d913ab` |

Each subdirectory in this repo contains the workstream's `REPORT.md`,
`results.json`, `SHA256SUMS`, `patches/` (where applicable), reproduction
scripts/docs, and selected text logs/evidence. Files are byte-identical to the
archived workspaces; large binaries (ESP/disk images, kernel build trees,
candidate source copies, build outputs, and `vars.bin` files) are excluded.

## Reproduction

Extract the full workspace outside the repository, then verify its original
checksum manifest:

```sh
mkdir -p /tmp/phase15
for n in phase15-final-image phase15-guest phase15-repro phase15-repro-sticky phase15-serial phase15-tmux; do
  tar --zstd -xf "$HOME/Archive/Code/$n.tar.zst" -C /tmp/phase15
done
cd /tmp/phase15/phase15-final-image && shasum -a 256 -c SHA256SUMS
```

Verify the compressed archives first with:

```sh
cd ~/Archive/Code
for f in phase15-*.tar.zst; do /opt/homebrew/bin/zstd -t "$f"; done
```

Workstream entry points:

- `phase15-final-image`: `docs/phase15-consolidated-image.md` has the
  deterministic build recipe, installed-image checksum and rollback map;
  `scripts/` contains the boot, tmux, d9, PTY and sustained-gate drivers.
- `phase15-guest`: `REPORT.md` and `COMMANDS.md` document the utilities,
  terminfo and guest measurement results; `patches/` contains the staged source
  diffs.
- `phase15-repro` and `phase15-repro-sticky`: `ref/` contains the deterministic
  builder and validator scripts; `raw/` contains build logs, manifests,
  commands and validation output. The sticky run is the superseding mode-fix
  verification.
- `phase15-serial`: `patches/` contains the two XNU serial RX patches and the
  combined isolated diff; `scripts/` contains the gate and boundary
  reproduction harnesses.
- `phase15-tmux`: `patches/` contains the pinned tmux 3.8a kqueue patch and
  `scripts/` the reproducible build/test harnesses.

The canonical consolidated image and rollback backup stay in
`~/Code/darwin-micro/build/`; canonical documentation is under
`~/Code/darwin-micro/docs/`.
