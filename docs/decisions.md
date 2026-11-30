# Research decisions

Status: working design as of 30 November 2026, pending teammate confirmation, TA feedback, and pilot results. This file summarizes the shared proposal; it is not a record of completed experiments.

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

## Provisional settings and pilot decisions

- Benchmark: GSM8K, GSM-Symbolic or MATH-500; target 100 development and 500 disjoint test questions.
- N = 1, 2, 4, 8, 16, 32; D = 1, 2, 4, 8 (total calls including initial generation); initially 100 random subsampling rounds for N below Nmax.
- Freeze prompts, temperatures, token limits, answer format, normalization, exact retry behavior, seeds, and concurrency before held-out testing.
- Compare natural and numbered unrestricted CoT on development data; prefer deterministic segmentation if feasible. Compare minimum, mean, product and geometric mean for process scores and freeze the primary rule.
- Confirm primary monetary metric, cache controls, pricing reference, and feasibility threshold for additional independent repetitions.

## Pending team and TA decisions

- Scope, novelty expectations, strict budget requirements, task division, milestones and total budget.
- GPU availability, model/VRAM, suitable pretrained ORM/PRM pair, and local cost/timing protocol. Treat unmatched verifier comparisons as system-level comparisons.
- Hybrid priority: sampling plus refinement, or voting plus verifier. Complete core methods first; do not claim algorithmic novelty without evidence.

## History

- [Project initiation](research-logs/2026-11-22-project-initiation.md)
- [Research design milestone](research-logs/2026-11-28-research-design.md)

Record substantive changes with date, rationale and evidence; retain earlier decisions when they matter for interpreting prior runs.
