# 2026-12-01 — Experimental foundation and benchmark selection

## Objective

Track A6 investigates how test-time scaling changes mathematical reasoning accuracy, inference cost, and latency. **B1** uses a single generation. **M1** selects an answer by self-consistency voting over separately generated candidates. **M2** iteratively refines a solution. **M3** selects among candidates using a verifier. This milestone establishes B1, M1, and the evidence for retaining DeepSeek Flash in non-thinking mode with late-position AIME and OlymMATH-Hard. M2, M3, and the proposed methodological contribution remain under development. [Previous research design](2026-11-28-research-design.md)

## Work and evidence

- The client records each API attempt, including model identifiers, retry and terminal status, cached and uncached input tokens, output tokens, and durations. Unknown usage stays unknown. Immutable configuration and candidate plans bind the data and slot order to the run. Resume fills untouched slots and preserves responses, terminal failures, and ambiguous reservations. [Request and run schemas](../data-schema.md) · [API infrastructure milestone](2026-11-30-api-infrastructure.md)
- Dataset preparation pins source revisions, subset selections, and local sampling seeds. Reference audits check parser support and self-equivalence. The evaluator extracts the marked final answer and uses benchmark-specific equivalence. M1 groups parsed answers in candidate order, requires compatibility with every group member, and breaks ties by the earliest candidate. Audited MATH-format groups use bidirectional symbolic comparison. References remain separate from generation, voting, and future verification and refinement prompts. Grading and Oracle Best-of-N use references offline. [Dataset and evaluation schemas](../data-schema.md#pilot-questions-and-manifest)
- Shared pools support fixed-prefix B1 and M1, Oracle Best-of-N, and repeated subsampling. The oracle indicates whether a scored prefix contains any correct candidate. Its gap from M1 is measured on questions where both outcomes are resolved. Subsampling reuses saved responses and preserves the original candidate order within each draw. [Pilot evaluation schema](../data-schema.md#comparative-pilot-runs)

## Experimental setup and benchmark exploration

The recorded generator was `deepseek-flash` with thinking disabled in every run. Except for the smoke test, runs used temperature 0.7, concurrency up to 5, a configured 60-second HTTP timeout, and up to two transient retries. The comparative, Level 5, and OlymMATH runs used natural reasoning prompts with a boxed final answer for symbolic tasks. AIME used the single-integer final-answer protocol. Dataset seed 42 and later subsampling seed 42 control local selections. Provider generation randomness was not fixed by those seeds.

The November 30 smoke test checked the live API path with one arithmetic request at temperature 0, a 128-token output cap, concurrency 1, and zero retries. The response was correct and finished with `stop`. It recorded 0 cached input, 29 uncached input, 15 output tokens, and 1.078 seconds for both attempt duration and logical request latency. The miniature validated the end-to-end path with six responses, zero retries, and zero truncations. [Smoke-test request log](../../artifacts/smoke-tests/deepseek-smoke-7f624a8e903b4409a344a740a539cb75/requests.jsonl) · [Miniature request log](../../artifacts/pilot-runs/pilot-d8a948ed44c2432fafa2c1563443a6e4/requests.jsonl)

### Earlier suitability pilots

Cells report correct questions over automatically resolved questions. The oracle column follows ascending budget order and coverage is resolved questions over all questions at every listed budget. The miniature used one question per benchmark. The comparative run used 20 per benchmark, including 20 distinct GSM-Symbolic templates. Level 5 used the filtered MATH train source that excludes MATH-500. The stratified AIME pilot sampled 5, 5, and 10 questions from positions 1–5, 6–10, and 11–15.

| Development pilot | Questions | Output cap | Budgets | B1 | M1 in ascending budget order | Oracle in ascending budget order | Coverage |
| --- | ---: | ---: | --- | ---: | --- | --- | ---: |
| Miniature, corrected | 3 | 2,048 | 1, 2 | 3/3 | 3/3 | 3/3, 3/3 | 3/3 |
| GSM8K | 20 | 2,048 | 1, 2, 4 | 20/20 | 20/20, 20/20 | 20/20, 20/20, 20/20 | 20/20 |
| GSM-Symbolic | 20 | 2,048 | 1, 2, 4 | 20/20 | 20/20, 20/20 | 20/20, 20/20, 20/20 | 20/20 |
| MATH, corrected | 20 | 2,048 | 1, 2, 4 | 19/20 | 20/20, 20/20 | 19/20, 20/20, 20/20 | 20/20 |
| MATH Level 5 | 20 | 4,096 | 1, 2, 4 | 17/17 | 17/17, 17/17 | 17/17, 17/17, 17/17 | 17/20 |
| AIME, stratified | 20 | 4,096 | 1, 2, 4 | 16/20 | 16/20, 18/20 | 16/20, 17/20, 18/20 | 20/20 |

The comparative GSM baselines were already at the ceiling. Corrected MATH had a one-question baseline deficit and no oracle gap at N=2 or 4. Level 5 was also at the ceiling on its 17 automatically resolved questions. The other three references remain unscored, so this is 85% coverage rather than an accuracy estimate over all 20. The stratified AIME run had eight truncated candidates out of 80 and five timeout attempts that recovered on retry. Its largest fixed-prefix oracle gap was one question at N=2. The recorded maximum attempt duration was 797.078 seconds despite the 60-second HTTP timeout setting. These durations describe the observed client records. They do not establish an enforced wall-clock limit.

### Evaluation correctness and dataset integrity

- **Extraction corrections.** In the original miniature evaluation, the MATH reference for `math:default:train:409` was unsupported and one candidate was rejected because an ordinary prose label was counted as another marker. The corrected evaluation counted only the protocol marker and used explicit question wording to enable numerical-list parsing. Both MATH candidates then parsed and matched their reference, raising combined coverage from 2/3 to 3/3. The independent full-pilot formatting correction recovered 13 MATH answers enclosed by inline LaTeX parentheses and two bold-marker answers, one MATH and one GSM-Symbolic. On identical responses, MATH B1 changed from 15/20 to 19/20 and M1 at N=2 from 19/20 to 20/20. The three MATH truncations and two parsed but incorrect GSM8K candidates remained in the counts.
- **Reference and candidate status.** Level 5 references `math:default:train:501`, `math:default:train:2986`, and `math:default:train:3099` were unsupported in the saved evaluator. At N=4, 12 responses belonged to those unresolved questions, including four candidates with unsupported syntax. Of the other 68 responses, 67 matched and one differed. Truncations, marker failures, unsupported references, and evaluator failures are tracked separately from parsed mathematical mismatches. Correct candidates that lose the vote indicate a selection opportunity. An empty oracle-correct pool indicates limited sampled coverage, with truncation and parse status relevant to interpreting that limit.
- **AIME amendment.** The frozen audit retained 932 questions, including 308 at positions 11–15. Manual review found that `aime:1997:aime:13` omitted its defining equation, confirmed against the published competition statement. The v2 amendment left 931 eligible and 307 at positions 11–15. It retained 49 proposed questions, including the 10 late-position questions used in the stratified pilot, and selected `aime:2000:aime-ii:11` with a fresh seed-42 draw. The replacement statement and reference were checked against the published contest record and key. All 50 corrected references parsed and passed self-equivalence. The 800-response run used a fresh candidate pool from the corrected manifest. [AIME amendment](../../artifacts/dataset-audits/aime/eligibility-amendment-v2.json) · [Corrected subset validation](../../artifacts/pilot-data/aime-late-dev50-seed-42-v2/validation.json)
- **OlymMATH screen.** Manual review and automated checks retained 90 of 100 rows. The exclusions included one incomplete statement, five material wording ambiguities, three unsupported angle expressions, and an open interval parsed as a tuple despite passing self-equivalence. The approved 10 references are scalars. The pilot uses boxed MATH-style evaluation and rejects collections before grading or voting. The audit found no exact or normalized text overlaps with prepared development subsets or the full pinned AIME source. Rows 38 and 54 share a known template and are outside development. Keep known groups on one side of any split and prefer one representative per test group. [Audit summary](../../artifacts/dataset-audits/olymmath-hard/audit-summary.json) · [Development validation](../../artifacts/pilot-data/olymmath-hard-seed-42/validation.json)

Automated parsing, self-equivalence, and text matching establish compatibility with the recorded protocol. Manual statement review checks coherence and obvious visual dependencies. Published-key verification for the AIME replacement is a separate source check. The pilots do not independently establish the mathematical correctness of every dataset key or rule out paraphrases and unrecognized shared templates.

## Current development results

The corrected late-position AIME subset contains 50 questions. Stage 8 completed 400 responses, and extension to Stage 16 added another 400. The Stage 16 snapshot reproduced every N≤8 fixed-prefix result from Stage 8. OlymMATH-Hard completed 80 responses across 10 questions. Both used an 8,192-token cap with their respective answer protocols. Automatic B1, M1, and oracle coverage was **50/50 for AIME and 10/10 for OlymMATH** at every available budget.

### Fixed prefixes

| Benchmark and maximum pool | Method at N=1, 2, 4, 8, 16 | Oracle at N=1, 2, 4, 8, 16 | Oracle gap in percentage points |
| --- | --- | --- | --- |
| Late AIME, Stage 8 | 41/50, 41/50, 44/50, 45/50, — | 41/50, 45/50, 47/50, 49/50, — | 0, 8, 6, 8, — |
| Late AIME, Stage 16 | 41/50, 41/50, 44/50, 45/50, 45/50 | 41/50, 45/50, 47/50, 49/50, 49/50 | 0, 8, 6, 8, 8 |
| OlymMATH-Hard, N=8 | 3/10, 3/10, 4/10, 4/10, — | 3/10, 7/10, 7/10, 8/10, — | 0, 40, 30, 40, — |

### Subsampled estimates

Each smaller budget uses 100 saved seed-42 draws without replacement within a draw. Table entries give method accuracy, oracle accuracy, and their paired gap in percentage points. Each estimate gives equal weight to the per-question averages. There are 5,000 resolved question-draw records per AIME budget and 1,000 per OlymMATH budget. Draws share responses from the specified maximum pool and do not increase the number of independent questions or generation runs.

| Saved pool | N=1, B1 | N=2, M1 | N=4, M1 | N=8, M1 |
| --- | --- | --- | --- | --- |
| Late AIME, Stage 8 | 74.60% / 74.60% / 0 | 77.90% / 86.38% / 8.48 | 85.32% / 93.52% / 8.20 | — |
| Late AIME, Stage 16 | 74.56% / 74.56% / 0 | 77.22% / 86.06% / 8.84 | 83.56% / 92.92% / 9.36 | 89.70% / 97.00% / 7.30 |
| OlymMATH-Hard, N=8 | 40.80% / 40.80% / 0 | 39.80% / 58.40% / 18.60 | 48.60% / 70.30% / 21.70 | — |

### Candidate correctness and agreement

| Completed pool | Responses | Correct | Parsed, incorrect | Marker rejection outside truncation | Truncated | Unsupported candidate syntax |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Late AIME, Stage 8 | 400 | 301 | 88 | 5 | 5 | 1 |
| Late AIME, Stage 16 | 800 | 596 | 175 | 13 | 11 | 5 |
| OlymMATH-Hard, N=8 | 80 | 32 | 46 | 1 | 1 | 0 |

The saved extraction-failure totals are 10, 24, and 2 respectively because each truncated response in these pools also lacks the final marker. The table partitions candidate outcomes and counts each truncation once. No grading or grouping errors or timeouts remained in these evaluations.

| Fixed prefix | Mean largest-group fraction among valid answers | Full-budget valid unanimous, correct among those | Unanimous among valid answers, correct among those |
| --- | ---: | --- | --- |
| Late AIME, N=8 | 77.64% | 21/50, 21/21 correct | 23/50, 23/23 correct |
| Late AIME, N=16 | 77.30% | 17/50, 17/17 correct | 19/50, 19/19 correct |
| OlymMATH-Hard, N=4 | 72.50% | 1/10, 1/1 correct | 2/10, 1/2 correct |
| OlymMATH-Hard, N=8 | 61.07% | 0/10, — | 0/10, — |

Full-budget valid unanimity requires all N slots to parse into one group. Valid-only unanimity requires one nonempty group and allows invalid slots. All questions had at least one valid answer at the budgets in this table. Correctness is based on the saved representative grade, joined to group sizes offline.

**Interpretation.** At the matched fixed N=8 budget, late AIME achieved 90% M1 with a 98% oracle, while OlymMATH-Hard achieved 40% M1 with an 80% oracle. This gives a high-accuracy regime with a measurable selection gap and a stronger disagreement regime with greater potential gains from selection. The samples are small, token caps differed in earlier pilots, and the benchmarks use different answer protocols. The observed gaps are conditional on this generator, these prompts, these pools, and this evaluator. An oracle gap bounds opportunities within the observed pool and supplies no evidence of a practical verifier gain.

## Resource expenditure and timing

The balance changes below are **user-reported** account observations. Usage totals were recomputed from request attempts. Stage 16 additional means candidate indices 9–16. The five Stage 8 connection failures recovered on retry and had no recorded token usage.

| Increment | Completed responses / attempts | Retries | Cached input | Uncached input | Output | Known total | Reported CNY balance reduction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AIME Stage 8 | 400 / 405 | 5 | 896 | 62,488 | 1,070,179 | 1,133,563 | 4.39, from 17.05 to 12.66 |
| AIME Stage 16 additional | 400 / 400 | 0 | 1,024 | 62,360 | 1,104,167 | 1,167,551 | 3.99, from 12.66 to 8.67 |
| OlymMATH-Hard N=8 | 80 / 80 | 0 | 0 | 12,416 | 284,022 | 296,438 | 1.64, from 8.67 to 7.03 |
| **Combined** | **880 / 885** | **5** | **1,920** | **137,264** | **2,458,368** | **2,597,552** | **10.02** |

| Increment or pool | Attempt duration, mean / median / P95 in seconds | Terminal logical latency, mean / median / P95 in seconds |
| --- | --- | --- |
| AIME Stage 8 | 14.99 / 13.17 / 32.19, n=405 | 15.18 / 13.15 / 32.19, n=400 |
| AIME Stage 16 additional | 14.96 / 13.32 / 31.39, n=400 | 14.96 / 13.32 / 31.39, n=400 |
| AIME Stage 16 cumulative | 14.97 / 13.23 / 32.125, n=805 | 15.07 / 13.20 / 32.125, n=800 |
| OlymMATH-Hard N=8 | 19.49 / 18.71 / 30.33, n=80 | 19.49 / 18.71 / 30.33, n=80 |

These are recorded generation timings at configured concurrency up to five. Logical timing includes the recorded retry path. Standalone end-to-end method latency remains to be measured. OlymMATH averaged about 3,550 output tokens per completed response versus about 2,718 for cumulative AIME. Additional AIME Stage 16 logged more output tokens than Stage 8 while the reported balance reduction was smaller. These observations do not reconcile provider billing. The CNY 10.02 excludes earlier suitability pilots, and neither a provider invoice nor a timestamped tariff reconciliation was available. The combined team spending ceiling is CNY 100, with a preference to minimize unnecessary calls.

## Current working experimental design

Retain DeepSeek Flash in non-thinking mode with 50 late-position AIME questions at 16 candidates and 10 OlymMATH-Hard questions at 8 candidates. Preserve and reuse the 880 saved responses wherever settings match. AIME N=32 and OlymMATH-Hard N=16 are deferred. The proposed held-out allocation is 150 new late-position AIME questions and 50 OlymMATH-Hard questions, disjoint from development.

Compare methods at equal candidate counts where scientifically appropriate. Prioritize accuracy–cost frontiers and comparable average computational budgets. Use M1 at N=16 as a provisional upper cost anchor, then adjust M2 refinement depth and M3 candidate counts using measured costs. Freeze configurations before held-out testing. The final allocation, repetition plan, and standalone latency protocol remain provisional. [Working decisions](../decisions.md#december-1-benchmark-and-budget-update)

## Proposed research direction

**A — When to verify.** Test whether the number of distinct valid answers, largest-group fraction, margin between leading groups, invalid-answer count, and agreement across candidate budgets can identify when additional computation is worthwhile. Any theoretical account should state its probability assumptions and allow correlated candidate errors, including cases where high agreement accompanies a shared error.

**B — How to verify.** Compare candidate reasoning paths jointly to identify discrepancies, unsupported assumptions, and mathematical errors, then turn the diagnoses into feedback for refinement. Use independent scalar verifier scoring as a comparison. Adaptive verification, comparative diagnostic feedback, and guided refinement are separable hypotheses. Their combination has yet to demonstrate a gain or an established novel contribution.

## Limitations and next steps

The development samples are small and there is no final held-out evaluation. Current results do not demonstrate an improvement from M2, M3, or the proposed method. Model errors may be correlated. Exact and normalized matching leave paraphrases and shared templates unresolved. Symbolic grading is bounded by supported syntax and equivalence rules. Billing remains unreconciled, and repeated subsampling measures sensitivity to draws from one saved pool. Literature review and controlled ablations are needed before making novelty or improvement claims.

1. Implement M2 iterative refinement with reference-free prompts and per-call resource logging.
2. Implement M3 verifier-guided selection over shared candidate pools.
3. Develop and test the proposed components with separate and combined ablations.
4. Revisit the experimental design using development results and measured budgets.
5. Freeze configurations and conduct held-out evaluation.

## Evidence index

Run manifests provide exact configurations, prompts, subset identities, and plan hashes. Evaluation directories contain the summaries and the candidate-level, question-level, and where applicable subsampling records used here. Fixed-prefix counts, oracle results, agreement, subsampled outcomes, attempt usage, and recorded timing were independently aggregated from these records. The supporting artifacts are local and ignored by Git.

| Experiment | Exact run evidence | Evaluation used here |
| --- | --- | --- |
| Miniature | [Run manifest](../../artifacts/pilot-runs/pilot-d8a948ed44c2432fafa2c1563443a6e4/manifest.json) | [Corrected evaluation](../../artifacts/pilot-runs/pilot-d8a948ed44c2432fafa2c1563443a6e4/evaluation-1d2652d8a996425ba5e6af460a8d46dc/summary.json) · [Superseded evaluation](../../artifacts/pilot-runs/pilot-d8a948ed44c2432fafa2c1563443a6e4/evaluation-819d7c0bdb6c40eea942c242416ac6af/summary.json) |
| Comparative | [Run manifest](../../artifacts/pilot-runs/pilot-13970049a06c41e7a98f27d7ae297b38/manifest.json) | [Corrected evaluation](../../artifacts/pilot-runs/pilot-13970049a06c41e7a98f27d7ae297b38/evaluation-afcbee53a24b401ca48eafc4070776be/summary.json) · [Superseded evaluation](../../artifacts/pilot-runs/pilot-13970049a06c41e7a98f27d7ae297b38/evaluation-640e3297ee0044ca88e18b2adc2503be/summary.json) |
| MATH Level 5 | [Run manifest](../../artifacts/pilot-runs/pilot-2e2c339506be42a7ae3722594cbfd7a6/manifest.json) | [Saved evaluation, partial reference coverage](../../artifacts/pilot-runs/pilot-2e2c339506be42a7ae3722594cbfd7a6/evaluation-2b216ff79e714c7580ade07da16e1508/summary.json) |
| Stratified AIME | [Run manifest](../../artifacts/pilot-runs/pilot-9fb6e33dbb0d41ec9434773d128f03c5/manifest.json) | [Saved N=4 evaluation](../../artifacts/pilot-runs/pilot-9fb6e33dbb0d41ec9434773d128f03c5/evaluation-176c16cdab20487aa5d8792829b299f7/summary.json) |
| Late-position AIME | [Run manifest](../../artifacts/pilot-runs/pilot-ac8fffa00b9f42cc9995e7dc398d02a4/manifest.json) · [Attempts](../../artifacts/pilot-runs/pilot-ac8fffa00b9f42cc9995e7dc398d02a4/requests.jsonl) | [Stage 8 snapshot](../../artifacts/pilot-runs/pilot-ac8fffa00b9f42cc9995e7dc398d02a4/evaluation-b324c36b10824581817b626dbd8ff217/summary.json) · [Stage 16 snapshot](../../artifacts/pilot-runs/pilot-ac8fffa00b9f42cc9995e7dc398d02a4/evaluation-f2659d6ce0e94b9bb38ed55bfeba1cf6/summary.json) |
| OlymMATH-Hard | [Run manifest](../../artifacts/pilot-runs/pilot-8498fa5f49ee4ff4b10a20151254a292/manifest.json) · [Attempts](../../artifacts/pilot-runs/pilot-8498fa5f49ee4ff4b10a20151254a292/requests.jsonl) | [Saved N=8 evaluation](../../artifacts/pilot-runs/pilot-8498fa5f49ee4ff4b10a20151254a292/evaluation-df4c13ac303843baa99c98bf44757232/summary.json) |

| Source snapshot | Pinned revision | Subset evidence |
| --- | --- | --- |
| `openai/gsm8k`, main/train | `740312add88f781978c0658806c59bc2815b9866` | [Comparative manifest](../../artifacts/pilot-data/seed-42/manifest.json) |
| `apple/GSM-Symbolic`, main/test | `93b5b3758d9d9841ffe81d6cd2ae2b030685b078` | [Comparative manifest](../../artifacts/pilot-data/seed-42/manifest.json) |
| `rasbt/math_full_minus_math500`, default/train | `7c5daab419a8d9bf26dd81cd3cdf6693cd94648c` | [Comparative manifest](../../artifacts/pilot-data/seed-42/manifest.json) · [Level 5 manifest](../../artifacts/pilot-data/math-level5-seed-42/manifest.json) |
| `Pandores/aime-1983-2025`, default/train | `8836c8d579b5b303336c0ce12b91288ee2a8b0cf` | [Stratified manifest](../../artifacts/pilot-data/aime-seed-42/manifest.json) · [Corrected late-position manifest](../../artifacts/pilot-data/aime-late-dev50-seed-42-v2/manifest.json) |
| `RUC-AIBOX/OlymMATH`, en-hard/test | `b30d1a2812371c1675d3f1ea28b9026a3b0b4eea` | [Development manifest](../../artifacts/pilot-data/olymmath-hard-seed-42/manifest.json) · [Pinned source metadata](../../artifacts/dataset-audits/olymmath-hard/source-metadata.json) |

Git records the smoke-test implementation in `51f8dc0`, the comparative runner in `16be39c`, the evaluator corrections in `0d10829` and `0fb9d86`, and the staged AIME runner in `4ad110c`. These are implementation milestones. The saved run manifests pin the configuration and inputs and do not record an exact Git revision for each invocation. [Run commands](../../README.md#run-the-comparative-development-pilot)
