# Research logs

Record research milestones, experimental runs, and findings that inform subsequent work. Entries should provide enough context for a teammate to understand the evidence and reproduce the relevant results. Routine setup notes and personal learning notes do not belong here.

## Create an entry

1. Copy [TEMPLATE.md](TEMPLATE.md) to `YYYY-MM-DD-short-topic.md`, using the date of the work and a descriptive lowercase topic.
2. Record the objective, work completed, evidence, findings, and next steps. Distinguish working decisions, proposals, pilot observations, and final results. Omit experiment-specific sections for planning or literature-only entries.
3. Link supporting code, configurations, and result artifacts. Use relative paths for repository files. Record durable decisions and their rationale in [decisions.md](../decisions.md) and literature notes in [literature.md](../literature.md), rather than duplicating them in every log.

## Experimental records

- Identify the benchmark, split, question IDs or subset manifest, model/version, configuration, method, run ID, and relevant seeds. Distinguish local sampling seeds from provider-side generation randomness.
- Record the attempted candidate count `N` or total generation calls `D`, as applicable, and any verification or refinement calls. Identify shared candidate pools, trajectories, and subsamples. Keep development and held-out test results separate.
- Report final-answer accuracy, oracle accuracy where applicable, and extraction, scoring, or execution failures. Include sample counts and denominators.
- Record cached input, uncached input, and output tokens; observed-price and no-cache-equivalent API costs; pricing date; and incurred retry resources. Distinguish actual research expenditure from attributed standalone method cost. For local verifiers, document the applicable hardware and measurement protocol.
- Distinguish measured standalone end-to-end latency from estimates based on stored requests. Record concurrency, sample count, timing conditions, and summary statistics when relevant.
- Link the run command, code revision, configuration, and result artifacts. Document deviations and limitations that affect comparisons. Keep raw outputs in appropriate artifacts rather than duplicating them in the log. Never include credentials or API keys.

These fields apply only where relevant. A small smoke test does not require a full experimental report.

## Maintain the record

Fix typos and broken links in place. For a correction that changes a result or interpretation, add a dated explanation and link the evidence. Record new experiments or reruns in new entries and link related work.

Review this guide and the template together after the first baseline pilot. Revise them when practical reproducibility requirements become clearer.

## Entries

- [2026-11-22 — Project initiation](2026-11-22-project-initiation.md): initial scope and research questions.
- [2026-11-28 — Research design](2026-11-28-research-design.md): working design and unresolved decisions before development.
- [2026-11-30 — API infrastructure](2026-11-30-api-infrastructure.md): completed request infrastructure and live DeepSeek smoke-test results.
- [2026-12-01 — Experimental foundation and benchmark selection](2026-12-01-experimental-foundation-and-benchmark-selection.md) — verified suitability evidence, current AIME and OlymMATH-Hard development results, and next method work.
- [2026-12-02 — M2 pilot and output token limit](2026-12-02-m2-output-token-limit.md) — verified integer-depth results, completed OlymMATH follow-up, and the pre-publication regression investigation.
- [2026-12-02 — M3-V1 score-extraction correction](2026-12-02-m3-v1-score-extraction-correction.md) — strict and corrected coverage, selection results and ranking diagnostics.
- [2026-12-02 — M3-V2 process extraction correction](2026-12-02-m3-v2-process-extraction-correction.md) — process-score audit, corrected results and resource checkpoint.
- [2026-12-08 — Local verifier pilots (V3 ORM, V4 PRM)](2026-12-08-local-verifier-pilots.md) — optional extension pilots: local reward models score the same development candidates at zero API cost, compared against majority vote.
- [2026-12-09 — Nightly re-run of the local verifier exports](2026-12-09-nightly-timing.md) — clean idle-machine timings for the six exports, the canary and staging discipline, and the score-equality reproducibility check.
- [2026-12-10 — N=10 buckets and the recalibrated gate](2026-12-10-n10-buckets.md) — the 80-question pool at N=10: prompted judges in the bucket table, the V1/V2 common-support comparison, and gate thresholds recomputed from the N=10 `p1` distribution.
- [2026-12-16 — Convention B, G/G+τ at N=10, and M2 at 80 questions](2026-12-16-n10-strict-b-gate-tau.md) — local verifier candidates restricted to parseable, non-truncated rows; six gate configurations under the frozen two-level gate; M2 evaluated at all 80 development questions.
- [2026-12-16 — Freeze preflight: clean-checkout verification, verification rate vs call counts, held-out protocol](2026-12-16-freeze-preflight-and-heldout-protocol.md) — frozen entrypoints reproduce byte-identically from clean `74b02e9`; per-benchmark verification rate and per-verifier call accounting (saved-score replay, zero new calls); confirmed 100 AIME + 50 OlymMATH-Hard main and 25+25 repeat held-out protocol.
- [2026-12-17 — Integrity check: CRLF/mixed line endings and the hash convention](2026-12-17-hash-convention-eol-recheck.md) — 7 tracked table mismatches are line-ending/format only (5 pure CRLF + 2 mixed CRLF); LF-normalized bytes equal commit blobs; clean vs working-tree checks and tests byte-identical; hash convention now Git blob bytes for tracked files and disk bytes for local-only artifacts.
- [2026-12-17 — Held-out unseal, local V3/V4 scoring, and blind predictions](2026-12-17-heldout-unseal-and-blind-predictions.md) — 484ddba approved as frozen; sanitized held-out archive verified and unsealed; local V3/V4 scored on the gate-verified union; main (150) and repeat (50) blind predictions generated twice byte-identically, no labels.
- [2026-12-24 — BCAV vs full-verification accuracy decomposition](2026-12-24-bcav-full-consistency.md) — Dev identity `C_BCAV - C_Full = N_breaks - N_fixes` PASS in 24/24 cells with 0 per-question identity violations; Main/Repeat baselines and selection identity reproduce, but accuracy decomposition is blocked on the missing core-author per-question/per-candidate grading file.
