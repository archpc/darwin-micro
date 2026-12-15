# HakiOS generic ARM64 sources (reference/vendored for VZGENERIC)

Upstream: https://github.com/oosexgang/hakios-xnu-kernel
Commit: e0a081a (branch `common`), cloned 2026-12-15.

Vendored files:
- `gic_v3_irq.c` — HakiOS GICv3 Group 1 IRQ support
- `psci_smp.c` — PSCI CPU_ON / secondary startup
- `generic_arm64_support.c` — generic ARM64 board helpers
- `GenericARMPE.cpp` — generic ARM64 platform expert pieces

License/ownership follows the HakiOS repository and its upstream XNU sources.
These files are inputs for a VZGENERIC machine configuration; they are not yet
compiled into Darwin/µ.
