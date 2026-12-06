# Research decisions

Working design updated on 4 December 2026. The dated updates below guide current planning. Earlier provisional settings are retained for context.

## Working design

| Area | Decision and rationale |
| --- | --- |
| Research question | How do individual and hybrid test-time scaling strategies trade off mathematical reasoning accuracy, latency, and inference cost? |
| Generator | Start with DeepSeek Flash via API, non-thinking mode and natural CoT; reconsider if pilot accuracy leaves too little headroom or is too low. No training. |
| Data | Existing math benchmark; separate development and held-out test questions; identical question IDs across methods. |
| Methods | B1 single CoT; M1 self-consistency; M2 iterative refinement; M3 verifier-guided selection. Outcome-level and process-level prompted LLM judges are core; pretrained ORM/PRM are conditional. |
| Candidate reuse | Pool A: independent samples shared across voting, verifiers and oracle; score each candidate once per verifier. Pool B: refinement trajectories with reusable prefixes. Reuse initial samples only when settings match. Pool C: optional sampling plus refinement. |
| Evaluation | Deterministic benchmark-compatible answer extraction and equivalence; final-answer accuracy and oracle Best-of-N. Reference answers only for evaluation. Voting and score ties use predetermined candidate order. |
| Failures | Initially allow two retries for transient API failures; count incurred resources. Do not regenerate successfully returned invalid answers. Exclude invalid answers from selection and malformed scores only from the affected verifier. Missing process scores invalidate the score. Keep attempted N and count questions with no valid selection as incorrect. On unrecoverable refinement execution failure, use the last valid solution if available. Report failures. |
| Cost | Record cached input, uncached input and output tokens, prices and retries. Report observed-price and no-cache-equivalent costs. Distinguish actual expenditure with reuse from attributed standalone method cost. |
| Latency | Experiment A: accuracy and cost via stored pools. Experiment B: fresh standalone end-to-end timings on a predetermined 50-question test subset, one question at a time, fixed concurrency K. Report mean, median and descriptive P95. |
| Budget | Compare measured average costs and latencies; identify nondominated configurations. Average-budget filtering is not strict per-question enforcement. Select deployment configurations on development data, not test results. |
| Robustness | Option C: one full test run plus two independent runs on the same predetermined 100-question subset; report full-run results separately from three-run subset mean and sample SD. Upgrade to Option B (three full runs) only on feasibility grounds. Shared seeded subsampling without replacement is conditional on existing pools, not independent generation. |

## Earlier proposals and pilot decisions

- Benchmark: GSM8K, GSM-Symbolic or MATH-500; target 100 development and 500 disjoint test questions.
- N = 1, 2, 4, 8, 16, 32; D = 1, 2, 4, 8 (total calls including initial generation); initially 100 random subsampling rounds for N below Nmax.
- Freeze prompts, temperatures, token limits, answer format, normalization, exact retry behavior, seeds, and concurrency before held-out testing.
- Compare natural and numbered unrestricted CoT on development data; prefer deterministic segmentation if feasible. Compare minimum, mean, product and geometric mean for process scores and freeze the primary rule.
- Confirm primary monetary metric, cache controls, pricing reference, and feasibility threshold for additional independent repetitions.

## Open planning questions

- Freeze the core test protocol and confirm available budget before authorizing execution.
- GPU availability, model/VRAM, suitable pretrained ORM/PRM pair, and local cost/timing protocol. Treat unmatched verifier comparisons as system-level comparisons.
- Hybrid priority: sampling plus refinement, or voting plus verifier. Complete core methods first; do not claim algorithmic novelty without evidence.

## December 1 benchmark and budget update

- Retain DeepSeek Flash in non-thinking mode with late-position AIME and OlymMATH-Hard as the current working benchmarks. The pilots expose complementary levels of answer accuracy and selection headroom. [Verified milestone evidence](research-logs/2026-12-01-experimental-foundation-and-benchmark-selection.md#current-development-results)
- Preserve the 800 late-position AIME and 80 OlymMATH-Hard development responses. AIME N=32 and OlymMATH-Hard N=16 are deferred.
- The provisional held-out allocation is 150 new late-position AIME questions and 50 OlymMATH-Hard questions. Keep development and test disjoint, keep known template groups on one side of the split, and prefer one representative per known test group. Final selection remains pending.
- The team spending ceiling is CNY 100. Prioritize accuracy–cost frontiers and comparable average computational budgets. Use M1 at N=16 as a provisional upper cost anchor, then adjust M2 depth and M3 candidate counts using measured costs. Freeze method settings, repetition plan, and latency protocol after development and before held-out evaluation.

## December 4 core-first execution update

- Finish the core held-out experiments for B1, M1, M2 and M3-V1/V2 first. Existing implementations and results cover development pilots. Freeze and review the held-out question IDs, settings, budgets, repetitions and resource measurement rules before any test calls.
- Optional pretrained ORM/PRM and adaptive comparative verification can proceed independently on development data. Core completion does not depend on either extension.
- Freeze extension methods before any held-out access. Prefer blind execution by the core owner. Reference answers remain with the evaluator, and extension design uses development evidence.
- Keep the 8,192-token refinement cap as the working M2 development baseline. The matched 16,384-token follow-up produced fewer OlymMATH-Hard truncations and lower adjusted D=4 accuracy. Use V1 highest-score and V2-Min as their established primary development rules. Final held-out settings remain subject to protocol freeze. [Team handoff](TEAM_HANDOFF.md)

## Core held-out protocol freeze

- Use 100 late-position AIME and 50 OlymMATH-Hard questions for the main run and fresh independently generated responses for the frozen repeat of 25 from each benchmark. The repeat IDs also define the latency population.
- Share 12 original candidates across B1, M1 and the first ten slots of both verifiers. Reuse candidate 1 as the first of four M2 steps. Keep the development prompts, 8K generator and refiner, and 4K verifiers with corrected extraction policies. Use ten bulk workers by default with a five-worker fallback.
- Reconstruct standalone latency from recorded requests at a fixed concurrency of five. Use versioned reference tariffs for standardized cost comparisons and verify provider pricing and budget before paid execution. [Core held-out schema](data-schema.md#core-held-out-runs)

## History

- [Project initiation](research-logs/2026-11-22-project-initiation.md)
- [Research design milestone](research-logs/2026-11-28-research-design.md)
- [Experimental foundation and benchmark selection](research-logs/2026-12-01-experimental-foundation-and-benchmark-selection.md)

Record substantive changes with date, rationale and evidence; retain earlier decisions when they matter for interpreting prior runs.
