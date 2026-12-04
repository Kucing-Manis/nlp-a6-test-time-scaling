# 2026-12-02 — M3-V1 score-extraction correction

## Objective

Recover unambiguous verifier scores from the saved M3-V1 development pilot while preserving the original strict results and measuring protocol compliance separately.

## Work and evidence

The [offline audit](../../artifacts/verifier-audits/m3-v1-score-extraction/audit-report.md) reproduced the strict counts from all 157 responses. The approved `conservative-v2` policy accepts balanced bold and repeated standalone scores when all values agree. It also accepts one canonical score immediately before a single nonempty standalone `FINAL_ANSWER` line. This suffix is flagged as a protocol violation. Its payload is ignored and never graded or added to the candidate pool. The score domain, rejection of truncations and marker-in-prose rejection remain unchanged. All original 107 strict scores were preserved exactly.

## Experimental setup

- **Data** — 10 late-position AIME and 10 OlymMATH-Hard development questions with eight original candidates each. Of 160 candidate slots, 157 received one successful verifier response each.
- **Verifier** — DeepSeek Flash, thinking disabled, temperature 0 and a 4,096-token output cap. The original prompt and all requests were reused unchanged.
- **Reproducibility** — Run `m3-v1-136ebcd32e2844af8a2054ad9e30318f`, strict evaluation `evaluation-522e804dcd4b47b2ba72da24b7e652da` and corrected evaluation `evaluation-0d0e3b0f18944be0a2460faab7f96a91`. Run `scripts/evaluate_m3.py <run> --score-policy conservative-v2` to create a fresh corrected snapshot, or use `--score-policy strict-v1` to replay the strict rule. Both evaluations use identical seed-42 draws at N=1, 2 and 4. [Detailed comparison](../../artifacts/verifier-audits/m3-v1-score-correction/comparison.json)

## Results and findings

| Benchmark | Strict compliance | Corrected recoverability | Identical repeats | Bold repeat | Answer suffix | Remaining failures |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| AIME | 54/79 | 75/79 | 15 | 0 | 6 | 4 truncated |
| OlymMATH-Hard | 53/78 | 60/78 | 2 | 1 | 4 | 17 truncated, 1 prose marker |
| Total | 107/157 | 135/157 | 17 | 1 | 10 | 22 |

Fixed-prefix correctness is identical under both score policies at every integer N. Each entry counts correct answers out of 10. All AIME methods and oracle scored 10/10 at every fixed N under both policies.

| OlymMATH-Hard | N=1 | N=2 | N=3 | N=4 | N=5 | N=6 | N=7 | N=8 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| B1 / M1 | 3 | 3 | 4 | 4 | 4 | 4 | 4 | 4 |
| Highest individual | 3 | 3 | 2 | 2 | 3 | 4 | 5 | 6 |
| Group-score sum | 3 | 3 | 2 | 2 | 3 | 5 | 6 | 7 |
| Group-score mean | 3 | 3 | 2 | 2 | 3 | 4 | 5 | 6 |
| Oracle | 3 | 7 | 7 | 7 | 7 | 8 | 8 | 8 |

At N=8, highest-score selection retained the same OlymMATH-Hard paired outcomes against M1. Three questions were correct for both, three improved, one regressed and three were incorrect for both. The net gain of two recovers half of the four-question oracle gap. At N=3 and 4 the fraction is −2/3 because highest-score selection trails M1. AIME has no fixed-prefix oracle gap. AIME N=1 fallbacks dropped from two to zero; OlymMATH-Hard had one N=1 fallback under either policy. No fallback occurred at N=2–8.

| Benchmark | Candidate AUROC, strict → corrected | Within-question ranking, strict → corrected | Within-question pairs |
| --- | ---: | ---: | ---: |
| AIME | 0.667 → 0.662 | 71.4% → 68.4% | 14 → 19 on 2 questions |
| OlymMATH-Hard | 0.862 → 0.859 | 75.5% → 77.9% | 47 → 52 on 8 questions |

AIME correct scored candidates received a median of 100, also the median for its three scored incorrect candidates. On OlymMATH-Hard, the medians remained 95 for correct and 10 for incorrect candidates. Score histograms and ranking denominators are in the comparison.

| Benchmark and method | N=1 | N=2 | N=4 |
| --- | ---: | ---: | ---: |
| AIME M1 | 93.2% | 96.1% | 100.0% |
| AIME highest individual | 93.2% | 96.2% → 96.7% | 96.1% → 96.2% |
| AIME group sum | 93.2% | 96.2% → 96.7% | 98.0% → 100.0% |
| AIME group mean | 93.2% | 96.2% → 96.7% | 96.1% → 96.2% |
| AIME oracle | 93.2% | 99.0% | 100.0% |
| OlymMATH-Hard M1 | 40.8% | 39.8% | 48.6% |
| OlymMATH-Hard highest individual | 40.8% | 41.2% → 41.1% | 47.5% → 49.0% |
| OlymMATH-Hard group sum | 40.8% | 41.2% → 41.1% | 47.8% → 49.3% |
| OlymMATH-Hard group mean | 40.8% | 41.2% → 41.1% | 48.2% → 49.7% |
| OlymMATH-Hard oracle | 40.8% | 58.4% | 70.3% |

At fixed N=8, AIME questions 1987 #12 and 1999 #14 switched from candidate 2 to candidate 1 at score 100 under all three verifier selection rules. Both candidates were correct in each case. On OlymMATH-Hard row 97, highest-score selection switched from candidate 6 (40) to candidate 8 (95 recovered from the suffix pattern). Both were incorrect. On row 0, group-score mean switched from candidate 2 (10) to candidate 1 (20). Both were incorrect. All fixed-prefix and subsample changes with original and corrected candidate scores are recorded in the [comparison artifacts](../../artifacts/verifier-audits/m3-v1-score-correction/).

All 21 truncations reached 4,096 tokens, accounting for 40.9% of verifier output tokens. AIME had four truncations and a median of 741 output tokens; OlymMATH-Hard had 17 truncations and a median of 801.5. Both P95s reached the cap. The audit documents repeated calculations and conclusions in some truncated responses.

Original generation and verifier resources match at every prefix. The reused 160 generations used 441,388 total tokens and 157 verifier requests used 655,357 total tokens. This correction made zero inference requests and added zero research expenditure. Reported V1 expenditure was CNY 1.28, bringing recorded development expenditure to CNY 13.09, excluding earlier suitability pilots and teammate expenditure. These estimates use reported balance changes without invoice reconciliation.

## Limitations and open questions

The correction recovers explicit scores and leaves incomplete responses unscored. Ranking diagnostics compare expanded scored subsets and remain descriptive. AIME scores are concentrated at 100. The shared subsamples measure behavior within the saved pools. The development sample is small, and the results do not establish a preferred aggregation rule.

## Next steps

Retain both parser versions in the research record. Review concise or structured verifier responses in a separate controlled experiment if approved.
