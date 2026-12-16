# Guest usability utilities and terminfo

Promoted from Phase 1.5 workstream 2 into the canonical source build pipeline.
The canonical root is still source-built and offline; no network, compiler,
durable storage or new dylib closure is added to the guest.

## Source changes

- `support/console-build.py`: builds and stages `sha256sum` (custom C +
  BearSSL `sha2small`/`dec32be`/`enc32be`), `base64` (custom C), `cmp` (custom
  C), `cksum` (pinned `file_cmds/cksum`, unmodified), `od` (pinned
  `shell_cmds/hexdump` with `-Dbcmp=memcmp -Dfreopen=guest_freopen` plus
  `guest_freopen.c`), and optional `fsinfo`; installs `/bin/hexdump -> od`;
  adds the new tool names to the zsh completion install set; creates
  `/opt/homebrew/Cellar/ncurses/6.6/share/terminfo -> /usr/share/terminfo` so
  the Homebrew `libncursesw.6.dylib` search path resolves to the source-built
  terminfo tree. It also optionally stages `support/root-overlay` when present
  (the Phase 1.5 candidate used a fixture overlay of baseline Homebrew tmux,
  dylibs, locale and retained probes; those binary fixtures are not promoted
  into this repository).
- `support/session-build.py`: `tic -e` selection now also compiles
  `tmux-256color`, `screen`, `screen-256color` from pinned ncurses
  `terminfo.src` (alongside `vt100,vt102,vt220,xterm,xterm-256color,ansi,dumb`).
- `support/console.mk`: adds `sha256sum base64 cmp cksum od fsinfo` to
  `CONSUMERS`, `CONSOLE_AUDIT` and the instruction-audit inputs.
- New `userspace/` sources: `sha256sum.c`, `base64.c`, `cmp.c`, `fsinfo.c`,
  `guest_freopen.c`.

All five new sources depend only on the guest `libSystem`; `diff`, `du`, `date`,
`expr`, `tar` and `sync` remain absent.

## Measured footprint and verification (Phase 1.5 candidate)

Built tool hashes from the candidate root build (sizes in bytes):

| Path | Size | SHA-256 |
|---|---:|---|
| `/bin/sha256sum` | 36,504 | `7df0c690514c040f08d59e64bbd656f22f0d81501b52621bd7bc35e7748645db` |
| `/bin/base64` | 34,408 | `773b09773dd58db67e14f111732b5e13477632f770c426ef5f06e98d388138fa` |
| `/bin/cmp` | 34,256 | `72256ab4b4c61dfbee7e3c51367a1a7c01b5b59ea150a78c27821b0757844560` |
| `/bin/cksum` | 53,160 | `ed55b3fa6cbfe98f937d7e1faba51c63be9aae6da0c2ac76dbe385cbf0c9e43a` |
| `/bin/od` | 60,096 | `1c272167bd4e01c7b12695128be26c583afd868032302fba11295744146b1b93` |
| `/bin/hexdump` | symlink | -> `od` |
| `/usr/libexec/fsinfo` (optional) | 33,928 | `132f91ee59e9b0b3e009b5ead6650e36fb2c556c7754f83b69014f5b6a966a86` |

Terminfo entries compiled with host `/usr/bin/tic -x`:

- `/usr/share/terminfo/74/tmux-256color` — 2,010 B,
  `034948b69f5d18a18379e0a1443c615c6535c8d5ea5adfd92690be12b0de7414`
- `/usr/share/terminfo/73/screen` — 1,587 B,
  `57c2888ffb9d7632381dc6191657abda998ca5f0958ad5787f848ff2206198f9`
- `/usr/share/terminfo/73/screen-256color` — 1,912 B,
  `13fd658c693283ffb495d7f473bf525422e312e199bff6e64abdb70db5b22f46`

16 MiB footprint delta in the candidate: 17 new entries (five required tools,
`hexdump` symlink, optional `fsinfo`, three terminfo entries, Cellar symlink,
six zsh completion functions), **270,336 B / 66 HFS blocks** (1,064 -> 998 free
4 KiB blocks). Fixed 16 MiB root has ~3.9 MiB `bfree`; the 32 MiB root has
~19.65 MiB `bfree` and is recommended for workspace artifacts.

Verification on the candidate: 23/23 structured checks passed (hashes,
`cksum`, base64, `od`/`hexdump` matched host; `cmp` exit codes; stdin forms;
HF1-like edit/hash/save/reopen flow; all TERM values with `less`/`vim` exited
0); runtime closure audit on the overlay-free root passed (65 ARM64 files,
static dyld, no shared cache or host paths) and user-instruction audit passed.
Compatibility note: empty-input `base64` emits 0 bytes, whereas macOS emits one
newline.
