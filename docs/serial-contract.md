# VZ serial RX driver patches and bounded host-write contract

## Kernel patches (canonical units)

The XNU kernel source is not tracked in this repository; the canonical units are
these patches plus this contract document:

- `patches/pe_serial-rx-repost-pa.patch` — read the loader-supplied `rx-buf-pa`
  property and use the physical address (not the kernel VA) when reposting
  virtio-console RX descriptors.
- `patches/pe_serial-rx-fifo-no-drop.patch` — if a used RX entry would not fit
  in the remaining 256-byte RX FIFO, leave it pending (break before advancing
  and reposting) instead of dropping tail bytes.
- `patches/pe_serial-rx-combined.diff` — combined isolated diff of both changes
  against `pexpert/arm/pe_serial.c`.

They apply in order to the isolated XNU tree (`xnu/pexpert/arm/pe_serial.c`
only; no loader source change). Phase 1.5 candidate evidence:

- Post-patch `pe_serial.c` SHA-256
  `352276ccf77411780b63f26286fe134e6cf571017320265434dace86afcad730`
- Candidate VZGENERIC kernel SHA-256
  `111d155e9915120a8cbe7972f41c9eeb868d682f7da691c5d18e03213d45943a`
  (11,511,000 B; contains the `vz serial: missing rx-buf-pa` string)
- Candidate 32 MiB-root image SHA-256
  `c8a19401a5e45fe8a51c8295487ef9e99d90003e930b2efc9b14b0b01f38a0c6`
  (64,000,000 B)

The canonical image was not rebuilt or modified during promotion; the next task
builds the consolidated image from these canonical units.

## Bounded host-write contract

Measured on macOS 27.3 with `VZFileHandleSerialPortAttachment` and the polled
VZGENERIC virtio-console driver:

- **Maximum single host write: 1,024 bytes.** A single write of 1,025 bytes or
  more is truncated/silently dropped by the host VZ attachment before reaching
  the guest. Raw tests at 2,048, 4,096 and 8,192 B failed (the 2,048 B case
  proved the final 1,024 B never arrived). Guest RX-ring enlargement did not
  move the cliff.
- **Minimum chunk gap for split writes: 50 ms.** Splitting a transfer into
  chunks of at most 1,024 B with 0, 2 or 5 ms gaps lost data due to host
  coalescing; 10–50 ms gaps completed with exact digests. The controller
  default is a conservative 50 ms.
- **Controller enforcement.** In the Phase 1.5 candidate controller
  (`serial_driver.py`), `MAX_HOST_WRITE_BYTES = 1024` and
  `MIN_CHUNK_DELAY_S = 0.05`. A non-chunked `send(data)` with `len(data) > 1024`
  raises `HostWriteTooLarge` before any bytes are written. `send(data,
  chunked=True, chunk_size=..., chunk_delay=...)` splits into 1..1,024 B chunks
  and rejects invalid chunk sizes or gaps below 50 ms with `ValueError` before
  writing. The sustained gate refuses plans with any write above 1,024 B.

## Regression results (Phase 1.5 candidate `c8a19401…`)

- Single writes: 256, 300 and 1,024 B pass with exact stream and file SHA-256
  receipts; 1,025 / 2,048 / 4,096 / 8,192 B are cleanly rejected with the shell
  remaining healthy.
- Split writes: 2,048 B (2×1,024), 4,096 B (4×1,024), 8,192 B (8×1,024),
  4,096 B (16×256), and 8,192 B (≤300 B chunks) pass with exact SHA-256
  receipts, `write_errors=0`, `read_errors=0`, `termios_ok=1`.
- Sustained-input gate (bit-identical kernel/fixture/image components):
  12,000 host writes, 1,204,800 host→guest bytes, 1,919.915 s first-write to
  receipt, zero drops/errors; guest stream and re-read file SHA-256
  `ba617723cc06bd85391d3ca0e43128adfd661e8487767ebf9e514bbde4933cc3`
  matched the host digest. The gate's 16 checks all pass.

## Residual limits

- The underlying cause is the host VZ serial attachment, so single writes above
  1,024 B remain unsupported even with these kernel patches.
- The driver has `has_irq = false`; verification covers the 16 ms polled
  `serial_keyboard_poll` path only.
- `vz_serial_setup()` still initializes `vz_rx_seen = vz_rx_used->idx`;
  descriptors consumed before setup can be skipped (not patched).
