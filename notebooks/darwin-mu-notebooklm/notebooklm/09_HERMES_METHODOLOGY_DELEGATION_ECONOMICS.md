# 09 — Hermes Development Methodology, Delegation, Model Economics and Orchestration Lessons

## Scope and evidence labels

- **[repo]** = release/development repository, docs, scripts, commits, receipts.
- **[wiki]** = project wiki pages inspected for workflow/confinement/model notes (treated as dated snapshots, not release truth).
- **[session]** = parent-supplied session facts and measured Hermes state.db telemetry at the snapshot time; labeled estimate where applicable.
- **[inferred]** = interpretation/lesson, not a measured fact.
- **[observed cleanup]** = an issue found during packet preparation and corrected by the parent.

## Development methodology used on Darwin/µ

### Parent-owned decomposition, delegation and acceptance

The work followed a parent-led pattern:

1. **Parent decomposes and owns final claims.** The parent established scope/constraints (Apple-native VZ only; no installed runtime changes; pinned provenance; raw evidence; release gate).
2. **Independent research/audit tasks were delegated.** Session-derived history records a read-only audit of milestones 001–014 (two completed tasks, 219.6 s) and a read-only documentation audit (275.0 s). Implementation work was kept in a separate worktree; the parent retained diff/test verification, receipt generation, and GitHub publication.
3. **Historical evidence was separated from release evidence.** Milestone reports 001–014 were preserved as immutable snapshots with raw serial hashes, while the release gate created fresh-state workload, transcript, benchmark, plugin and receipt evidence under `release/0.1.0/evidence/`.
4. **Claims were audited against raw logs and code.** The review cycle corrected `uname`/sysctl failure, premature markers, dirty XNU provenance, CPU enumeration mismatch, persistent VM defaults, unsupported performance claims, tmux overclaims, plugin config input, path errors, and a masked verification pipeline.
5. **Parent verified final artifacts.** Evidence from children was treated as self-report until reconciled against repository files/tests; parent ran/kept the release gate and recorded artifact hashes.

### Verification and handoff practices

- **Fail-loud gate:** `scripts/verify-release.sh` uses `#!/bin/bash` + `set -euo pipefail`, writes logs before checking status, avoids `| tee` status masking and `|| true` on hashing, checks prerequisites explicitly, and prints `RELEASE_VERIFICATION_PASSED` only at the end. Commit `f7db1bc` fixed the original masked-pipeline gate.
- **Raw evidence and negative tests:** raw serial logs are checked for kernel banner, `arm64`, real `__MU_RC_` markers, absence of `-dirty` and historical `Invalid argument`; `scripts/check-transcript.py` rejects the broken milestone-014 transcript; tests assert bad plugin invocation rc 2 and config checks.
- **Receipt semantics:** `receipt.json` separates `source_commit` (HEAD before receipt generation) from later documentation/receipt commits; artifact hashes identify tested binaries. `scripts/milestone-report.sh` snapshots raw logs read-only (`chmod 444`, never overwrites), records source and snapshot SHA-256, and appends exact serial output/verification conditions.
- **Scope honesty:** docs retract tmux detached-session claims, document direct foreground `/dev/console` hang, mark image non-determinism, and explicitly separate isolated trial Apple Container CLI from native installed-namespace execution.
- **Documentation audit:** commits `1dcf5ca`, `f741087`, `f7db1bc`, `bf55e2a` corrected architecture/verification docs, repo-relative paths, plugin behavior, tmux scope, receipt data, and added source-grounding docs.

### Failure-handling lessons (all [repo]/[session])

| Failure | Lesson / fix |
|---|---|
| Masked pipelines hid failures (`| tee`) | Use `set -euo pipefail`; redirect then `cat`; never mask a failing evidence command with `|| true`. |
| Wrong repo mounted in a delegated review (session-derived earlier review attempt) | Give workers exact paths and verify the mounted checkout; a review that cannot see the target repo is blocked, not evidence against the code. |
| Historical marker-only claims | Require raw per-run logs/actual exit statuses; add negative tests for known broken transcripts. |
| Stale docs/wiki vs raw logs | Audit prose against raw logs/source before release; label wiki snapshots historical; fix release docs first. |
| XPC/CLI integration bugs | Test the real end-to-end protocol in an isolated namespace; fix anonymous-connection handling, input config format, state timing, bundle files, and shutdown race. |
| Trial namespace changes installed-runtime assumptions | Keep installed runtime untouched; isolate via renamed service copies and separate app/install roots; state operational vs native limits clearly. |

## Delegation lessons from packet preparation [session]/[observed cleanup]

For this packet, six independent research areas were delegated concurrently in one batch:

| Area | Duration | Outcome |
|---|---:|---|
| Architecture (XNU/loader/virtual hardware/HFS/LibSystem/tmux/plugin) | 73.47 s | Notes used and reconciled; one read-only worker. |
| Provenance/toolchain/build/reproducibility/performance | 64.72 s | Notes used and reconciled; one read-only worker. |
| Apple Container architecture/integration/trial E2E | 82.59 s | Notes used; **worker wrote/committed notes in a worktree despite read-only labeling**; parent copied notes, removed branch/worktree, restored dirty `.gitignore`. |
| Comparisons (PureDarwin/HakiOS/Linux/macOS VMs) | 89.04 s | Notes used; external URLs checked; one read-only worker. |
| Chronology/failure analysis | 102.81 s | Notes used; read-only worker. |
| Hermes methodology/economics | 60.21 s | Notes used; **worker wrote/committed notes in a worktree despite read-only labeling**; parent cleaned branch and restored repo state. |

Observed enforcement lesson: **a `read_only` label is not proof of filesystem confinement.** Even though packet tasks were intended read-only, two children used terminal/write tools and committed notes under `~/Code/darwin-micro/.worktrees/...`, and the canonical development repo’s `.gitignore` was also left modified with a `.worktrees/` line. The parent detected this after the batch, extracted the notes, deleted the two temporary subagent branches, removed the empty worktrees directory, restored `.gitignore` to HEAD, and verified `git status` clean. Lesson: for true read-only research, enforce a tool allowlist/deny writes at the environment level and audit Git status/worktrees after any delegation; Git worktrees are repository hygiene, not an OS sandbox. (This session’s cleanup restored the repositories; no Darwin/µ release files were modified by this packet.)

Other delegation lessons:

- **Give each worker a bounded problem and exact paths/sources.** The successful workers produced useful source-grounded notes with hashes and caveats; the parent still reconciles every claim against repo/Desktop/session evidence.
- **Pass constraints explicitly:** read-only requirement, no installed runtime changes, native-CLI-unverified requirement, source-grounding, no raw log dumps, no personal data.
- **Use independent areas in parallel:** six workers completed in ~60–103 s each; parent concurrently read Desktop milestone reports, wiki, release evidence, and session telemetry.
- **Reconcile contradictions:** workers disagreed in places (e.g., component scope, whether some files were compiled, stale wiki claims); parent resolved against raw source/evidence and labeled the result.
- **Do not trust child self-reports for side effects:** verify files, commits, cleanup, and hashes in the parent.

## Model economics (measured Hermes state.db snapshot)

Snapshot source: read-only query of Hermes `state.db` during packet preparation on 2026-12-15 ~21:36 EST. This is an **active** top-level session (`ended_at` null at query time), so final totals after this turn will be higher. Token counts/API call counts are measured ledger values; dollar values are **estimated** with `cost_status='estimated'` unless noted; no provider invoice/actual cost was available (`actual_cost_usd` null). Do not treat these as billed charges or as general per-token prices.

### Primary Darwin/µ session (parent)

| Metric | Value |
|---|---:|
| Primary model | `deepseek/deepseek-v4.1-flash-1214` via OpenRouter |
| API calls | 1,773 |
| Input tokens | 5,146,474 |
| Output tokens | 1,304,309 |
| Cache read tokens | 552,040,320 |
| Reasoning tokens | 751,415 |
| Estimated cost (USD) | 3.2193965 **[estimated]** |
| Actual cost (USD) | null |
| Cost status | estimated |

Per-model/task ledger rows (same snapshot):

- Main conversation traffic `deepseek/deepseek-v4.1-flash-1214`, task empty: 1,769 calls; input 5,146,358; output 1,304,305; cache read 550,597,248; reasoning 751,412; estimated **$3.212271404** (`estimated`).
- Compression auxiliary task `google/gemini-4-hydrogen`: 7 calls; input 460,777; output 54,874; reasoning 16,585; estimated **$1.1027205**; `cost_status` null. This is a substantial estimated component despite only 7 calls.
- Cache-warm task `deepseek/deepseek-v4.1-flash-1214`: 4 calls; input 116; output 4; cache read 1,443,072; estimated **$0.007125096** (`estimated`).

### Child/subagent sessions for the Darwin/µ work

| Aggregate | Value |
|---|---:|
| Child sessions | 20 |
| API calls | 610 |
| Input tokens | 4,988,414 |
| Output tokens | 673,015 |
| Cache read tokens | 96,147,197 |
| Reasoning tokens | 483,612 |
| Estimated cost (USD) | 1.609069692 **[estimated]** |

Breakdown by model:

| Model | Sessions | Calls | Input | Output | Cache read | Reasoning | Estimated USD | Cost status |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `deepseek/deepseek-v4.1-flash-1017` | 7 | 306 | 3,098,222 | 293,381 | 54,253,568 | 206,005 | 0.800762172 | estimated |
| `deepseek/deepseek-v4.1-flash-1214` | 11 | 290 | 1,890,164 | 373,935 | 41,641,728 | 277,557 | 0.80830752 | estimated |
| `openai/gpt-6.3-astra:floor` | 2 | 14 | 28 | 5,699 | 251,901 | 50 | 0.0 | unknown |

Combined parent + child estimated cost in this snapshot: **$4.828466192 [estimated]**, excluding/unreconciled actual billing; this includes the parent compression auxiliary estimate and child rows. Treat as an order-of-magnitude ledger snapshot, not an invoice.

### Packet research batch telemetry

Six packet research subagents (parent session children started around the 21:32 batch) aggregated: 102 calls; input 674,584; output 90,598; cache read 6,650,112; reasoning 56,246; estimated **$0.350993472**. All six used `deepseek/deepseek-v4.1-flash-1214`; individual wall durations 60.21–102.81 s. This is roughly a small fraction of the parent session’s estimated cost for substantial parallel evidence gathering, but it also demonstrated the need for explicit write confinement and parent verification.

### Economic observations and caveats

- **Cache reads dominate token volume:** 552M cache-read tokens in the parent versus ~5.15M fresh input; estimated cost is dominated by the interaction of input/output/cache/reasoning with provider pricing, not call count alone. Do not use raw token totals as a cost proxy without pricing/cost_status.
- **Auxiliary/compression spend is material:** seven compression calls were estimated at ~$1.10, about one-third of the parent session estimate; any model-economics story ignoring compression/aux tasks is incomplete.
- **Delegation is not free, but bounded parallel audits can be cheap relative to the parent:** 20 child sessions totaled ~$1.61 estimated; the six-worker packet research batch ~$0.35 estimated. Cost should be evaluated against saved parent context/time and quality, not by duration alone.
- **Estimates are not invoices:** `estimated_cost_usd` comes from Hermes ledger estimation; `actual_cost_usd` was null in the inspected snapshot; the compression row had `cost_status` null. Provider cache discounts/billing must be reconciled against provider receipts.
- **Active-session snapshot:** the main session was still active; numbers here are a mid-preparation snapshot and will undercount subsequent turns. No claim of final total is made.
- **Model roles:** a fast DeepSeek Flash variant was used for main work and workers; earlier review attempts included a frontier/floor fallback (`openai/gpt-6.3-astra:floor`, unknown cost) and an earlier review was blocked by a wrong checkout. Lesson: cheap workers are suitable for bounded evidence gathering; acceptance/approval and irreversible actions stay with the parent/appropriate authority, not a delegated fast model.

## Orchestration lessons (generalizable)

1. **Separate evidence gathering from authority to write.** Read-only researchers should have enforced read-only tools; writable work must have explicit scope and isolated state; parent verifies diffs/artifacts and restores accidental changes.
2. **Parent owns the claim.** Child summaries are self-reports; inspect source, raw evidence, hashes, and rerun decisive checks. Multiple workers plus parent audit caught overclaims and stale docs.
3. **Make failures loud and record them.** Fail-closed scripts, strict validators, negative tests for historical failures, explicit unsupported errors, and receipts are more valuable than optimistic status markers.
4. **Separate historical evidence from current release evidence.** Keep immutable snapshots; do not silently edit them into passing evidence; supersede with fresh reproducible runs.
5. **Label verification status in prose.** Use VERIFIED/HISTORICAL/EXPERIMENTAL/UNVERIFIED/ASSUMPTION/FUTURE consistently; explicitly say “native Apple Container CLI is UNVERIFIED” instead of hedging.
6. **Count total system cost.** Include subagents, compression, cache-warm and auxiliary tasks; report cost status and snapshot time; never present estimates as invoices.
7. **Clean up delegated side effects.** Check `git status`, worktrees, branches, temp directories and service labels after delegation; never assume read-only labels held.
8. **Delegate independent areas concurrently, then reconcile.** Parallel specialists reduce wall time; parent synthesis and single-source-of-truth reconciliation prevent duplication and contradictions.
