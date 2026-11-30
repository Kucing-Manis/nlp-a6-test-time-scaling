# 2026-11-28 — Research design

## Objective

Establish a working experimental design for comparing individual and hybrid test-time scaling strategies on mathematical reasoning tasks.

## Work and evidence

The research design was consolidated into a team discussion draft, including a detailed decision log. The design remains subject to teammate confirmation, TA feedback, and pilot results.

## Results and findings

**Working research question:** How do individual and hybrid test-time scaling strategies trade off mathematical reasoning accuracy, latency, and inference cost?

The proposed framework uses DeepSeek Flash in non-thinking mode initially, with a common single-CoT baseline, self-consistency, iterative refinement, and verifier-guided selection. Outcome-level and process-level prompted LLM judges form the core verifier comparison; pretrained ORM/PRM evaluation is conditional on hardware and model availability. Oracle Best-of-N provides an evaluation reference, not a deployable selector.

Independent candidates will be reused across compatible selection methods; refinement trajectories will be evaluated using prefixes. The provisional data targets are 100 development and 500 disjoint test questions. Candidate counts of 1, 2, 4, 8, 16, and 32 and refinement depths of 1, 2, 4, and 8 total generation calls will be evaluated for feasibility.

The evaluation design separates accuracy and cost measurements using stored pools from standalone end-to-end latency measurements on a predetermined 50-question test subset. API accounting includes cached input, uncached input, and output tokens. The proposed monetary metrics are observed-price and no-cache-equivalent cost. Comparisons focus on measured-cost and latency Pareto frontiers rather than strict per-question budget guarantees.

Robustness will initially use one full test run plus two fresh runs on the same predetermined 100-question subset (Option C), with an upgrade to three full runs (Option B) if feasible. Repeated candidate subsampling is supplementary and does not replace independent generations.

These are design decisions and provisional settings, not experimental findings.

## Limitations and open questions

Benchmark choice, generator suitability, prompts, answer evaluation, process-score aggregation, scaling ranges, concurrency, and repetition feasibility require pilot validation. Primary monetary metric and cache controls remain open.

TA feedback is needed on scope, novelty expectations, hybrid extensions, and strict budget enforcement. Teammate responsibilities, GPU availability, pretrained verifier selection, project budget, and milestones are not finalized.

## Next steps

Develop a shared evaluation foundation, including configurable generation, request logging, deterministic answer evaluation, and reusable candidate storage. Conduct a small development-only baseline pilot before committing to full-scale experiments. Freeze final configurations before held-out testing.
