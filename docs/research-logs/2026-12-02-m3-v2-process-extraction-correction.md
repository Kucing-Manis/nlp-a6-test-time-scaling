# 2026-12-02 — M3-V2 process extraction correction

## Objective

Audit and recover structurally unambiguous process scores from the saved M3-V2 development pilot, then measure how the correction affects candidate selection and ranking.

## Work and evidence

All 157 saved verifier responses matched their original extraction results. The 14 step-schema failures omitted indices in every step and had valid descriptions, scores and completeness. Both description failures had a 249-character description and otherwise valid fields. The remaining response had malformed JSON. There were no discrepancies with the preliminary audit.

The corrected parser, `process-json-v2`, infers indices from array order only when all steps omit them. It preserves overlength descriptions and records the violation. All other validation rules still apply. The 140 previously valid responses retain identical steps, completeness scores and aggregate values. The malformed response remains unscored. Strict protocol compliance remains 140/157. [Response audit and comparison](../../artifacts/verifier-audits/m3-v2-process-correction/)

## Experimental setup

- **Run** — `m3-v2-8a729918178249a4ace95beab2e57ca2`. DeepSeek Flash with thinking disabled, temperature 0, a 4,096-token output cap, concurrency 5 and a 60-second HTTP timeout.
- **Data** — 10 late-position AIME and 10 OlymMATH-Hard questions. Eight original candidate slots per question and 157 eligible verifier calls. All completed on their first attempt, with zero API failures and zero truncations.
- **Snapshots** — Original `evaluation-25e7c039cac54997b65f3d11769bb55e` and corrected `evaluation-57b28614551e4a5d942c86d438a1bca6`. Both use N=1–8 fixed prefixes and the same 100 seed-42 draws at N=1, 2 and 4. V2-Min remains the primary method. Replay either policy with `evaluate_m3.py <run> --score-policy process-json-v1` or `--score-policy process-json-v2`.

## Results and findings

| Benchmark | Original extracted | Corrected extracted | Inferred indices | Longer description | Remaining |
| --- | ---: | ---: | ---: | ---: | --- |
| AIME | 77/79 | 79/79 | 2 | 0 | 0 |
| OlymMATH-Hard | 63/78 | 77/78 | 12 | 2 | 1 malformed JSON |
| Total | 140/157 (89.2%) | 156/157 (99.4%) | 14 | 2 | 1 |

Fixed-prefix V2-Min accuracy was unchanged at every budget. On AIME it was 10/10 throughout. On OlymMATH-Hard it was 3/10, 5/10 at N=2–6, and 6/10 at N=7–8. At N=8, M1 and corrected V1 scored 4/10 and 6/10, and oracle scored 8/10. V2-Min and M1 both solved four questions, V2-Min alone solved two and both missed four. V2-Min recovered half the oracle gap. Neither benchmark had a fixed-prefix V2-Min fallback under either policy. The OlymMATH-Hard N=8 V2-Min tie count fell from 5 to 4.

The correction changed six OlymMATH-Hard fixed-prefix V2-Min selections without changing their correctness. Across the six V2 aggregations and two group diagnostics there were 66 changed fixed-prefix selections. Four changes affected correctness, all regressions. OlymMATH-Hard arithmetic mean lost one correct selection at N=6, and group mean lost one at each of N=6, 7 and 8. In particular, OlymMATH-Hard row 80 switched from correct candidate 2 to incorrect candidate 6 for arithmetic mean at N=6 and group mean at N=7–8. Row 95 lost one correct group-mean selection at N=6. The saved change records include the selected IDs, aggregates and tie or fallback changes.

| V2-Min subsampled accuracy | N=1 | N=2 | N=4 |
| --- | ---: | ---: | ---: |
| AIME, original → corrected | 93.2% → 93.2% | 94.5% → 95.7% | 96.2% → 96.2% |
| OlymMATH-Hard, original → corrected | 40.8% → 40.8% | 44.3% → 43.6% | 48.7% → 47.6% |

| V2-Min ranking | AIME, original → corrected | OlymMATH-Hard, original → corrected |
| --- | ---: | ---: |
| All-scored AUROC | .637 → .635 | .695 → .688 |
| All-scored within-question pairwise | 56.5% → 58.0% | 60.3% → 57.1% |
| Jointly scored with V1, candidates | 73 → 75 | 49 → 59 |
| Joint-subset AUROC, V1 | .662 → .662 | .859 → .853 |
| Joint-subset AUROC, V2-Min | .540 → .537 | .638 → .655 |
| Joint-subset within-question, V1 | 64.7% → 68.4% | 74.3% → 77.5% |
| Joint-subset within-question, V2-Min | 44.1% → 47.4% | 54.1% → 54.9% |

Mean step count changed from 8.82 to 8.80 on AIME and from 11.05 to 11.29 on OlymMATH-Hard. Medians and maxima stayed at 8 and 17 for AIME, and 11 and 24 for OlymMATH-Hard. The [full comparison](../../artifacts/verifier-audits/m3-v2-process-correction/comparison.json) records all methods, prefix and subsample results, distributions, shared-support rankings and paired transitions.

The original verifier used 31,232 cached input tokens, 434,259 uncached input tokens and 73,502 output tokens, for 538,993 total. Recorded logical latency had a median of 2.563 seconds and P95 of 4.031 seconds. Original generation and verification resource totals matched at every prefix. The correction made zero requests and incurred zero additional inference expenditure.

Reported V2 expenditure was CNY 1.39, bringing recorded cumulative development expenditure to CNY 14.48. These estimates use reported balance changes without invoice reconciliation and exclude earlier suitability pilots and teammate expenditure.

## Limitations and open questions

Some ranking metrics move because the scored population expands, including the subset jointly scored with V1. The repeated draws reuse the same candidate pool. Final-answer labels cannot establish step-level correctness, and the verifier defines its own step boundaries. One malformed response remains unscored.

## Next steps

Retain both parser versions and their snapshots. Keep V2-Min fixed for primary comparisons.
