# Darwin/µ documentation

- [README](../README.md) — project summary, verified 0.1.0 baseline,
  measurements, build and verification commands, limitations.
- [Architecture](architecture.md) — components, boot path, build pipeline,
  Apple Container plugin boundary, and repository invariants.
- [Verification](verification.md) — release gate, tests, raw evidence,
  reproducible kernel builds, and expected results.
- [Release 0.1.0](release-0.1.0.md) — release summary, milestone audit,
  evidence reconciliation, and limitations.
- [Toolchain and provenance](toolchain.md) — host/toolchain versions, pinned
  XNU base and patch, deterministic build details.
- [VZGenericPlatform contract](vz-contract.md) — Virtualization.framework
  hardware, EFI, virtio-console, GIC/timer and PSCI probe results.
- [EFI loader boundary](xnu-early.md) — loader-to-XNU entry probe details.
- [tmux kqueue patch](tmux-kqueue.md) — Darwin kqueue rationale, pinned source,
  verified scope and caveat.
- [Apple Container runtime](apple-container.md) — plugin protocol analysis,
  experimental runtime implementation, and isolation/limitation boundary.
- [End-to-end Apple Container CLI test](container-cli-e2e.md) — isolated trial
  namespace method, verified `container run` results, and trial boundaries.
- [Decision 0001](decisions/0001-vz-generic-efi.md) — VZGenericPlatform +
  VZEFIBootLoader decision record.
- Historical experiment notes remain under `support/`; they are provenance,
  not current target claims.
