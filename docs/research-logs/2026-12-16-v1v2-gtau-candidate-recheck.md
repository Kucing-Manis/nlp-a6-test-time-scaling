# 2026-12-16 — Correction entry: V1/V2 G+tau recheck under the candidate-level rule

## Objective

Recheck the V1/V2 rows of the 2026-12-16 G/G+tau table
([2026-12-16-n10-strict-b-gate-tau.md](2026-12-16-n10-strict-b-gate-tau.md)) under the
documented candidate-level V1/V2 selection rule (handoff:
[extension-gtau-v1v2-candidate-recheck-task.md](../extension-gtau-v1v2-candidate-recheck-task.md)),
compare with the existing table, and report exactly what changes.

The correction: `phase3_gate_tau.build_records` / `pick_group` groups candidates first and
breaks ties by the earliest candidate index *in the group*; the documented rule is
candidate-level (among parsed candidates with a usable prompted score row, largest
`raw_score`, earliest `candidate_index` on ties). This entry replaces the V1/V2 rows only;
the V3/V4 rows and the secondary `sum` results are unchanged.

## Work and evidence

- New script
  [scripts/phase3_gate_tau_v1v2_candidate.py](../../scripts/phase3_gate_tau_v1v2_candidate.py)
  reuses the existing loaders (`phase2_n10_extras.build_pools`, `phase2_buckets.load_prompted`,
  `phase2_n10_b.local_score_info`, `phase3_gate_tau.build_questions`), the candidate-level
  judge data (`phase3_gate_confidence.build_judge_data`) and the frozen gate helpers
  (`phase3_gate_tau.outcome/summarize/cv_for/sign_test_p`). No existing file was modified.
- Command (repository root, offline):

  ```powershell
  $env:PYTHONPATH = "src"
  .\.venv\Scripts\python.exe scripts\phase3_gate_tau_v1v2_candidate.py
  ```

- Result JSON:
  [gate-tau-v1v2-candidate-b.json](../../artifacts/extension-scores-n10/phase2-b/gate-tau-v1v2-candidate-b.json)
  (definitions, corrected records/outcomes, G-only/G+tau grids, dev-best/plateau/CV/p,
  old-vs-corrected comparison, control cells, pick-difference list, acceptance).
- Printed tables:
  [gate-tau-v1v2-candidate-b.md](../../artifacts/extension-scores-n10/logs/gate-tau-v1v2-candidate-b.md).
- Determinism: two consecutive runs gave byte-identical JSON
  (`sha256 32b7a32ceeaa88ad9675d060d273c406e58befc9cf44f19979cbf6ebbd3bc970`) and markdown
  (`sha256 90cb6c69e32dd7f3af9885ce19bc301704b109ca937800549a0b656a0d0120a7`).
  Pre-existing `gate-tau-b.json`, `gate-gonly-per-benchmark-b.json`, `gate-confidence-b.json`,
  `phase2-n10-b.json` and the earlier logs are unchanged; `artifacts/held-out/` does not
  exist and the held-out zip was never opened.
- Acceptance: **58/59 PASS, 1 FAIL**. The failing row is the handoff's pick-difference count
  for V1 (expected 8, actual 1); see "Pick differences and the 8 V1 mismatch" below. No rule,
  gate, tau grid or CV was adjusted to force a match.

## Experimental setup

- **Data** — 80 development questions at N=10 (AIME 50, OlymMATH 30; 800 candidates; 772
  parseable slots). Convention B; development only.
- **Gate** — the pooled two-level gate from the 2026-12-16 table: buckets `tie` + `near`
  (17 eligible), fractions 30/50/70% with `m = round(f * 80)` = 24/40/56, all verifying the
  same 17 questions (`phase3_gate_tau.verified_sets`).
- **Corrected V1/V2 records** — `score_map = question_scores(name, question, local_info,
  prompted)`; `scores = group_scores(question, score_map, "best")`; `sigma` = population
  standard deviation of `score_map` values; `pick` = candidate-level pick group;
  `pick_correct` = candidate-level `verifier_correct`; `available` = judge data
  `available`; `lead = scores[pick] - scores[vote]` when both groups have a score else None.
  G only uses `pick_correct` when verified and available, else the vote; G+tau overrides
  only when `lead > tau * sigma` and `pick != vote_key`; `tau = "inf"` is the vote endpoint.
  All 160 candidate-level picks are parseable and the vote matches `questions`.
- **Calibration** — same tau grid (`0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 5.0,
  10.0, 100.0, inf`), leave-one-question-out CV (ties pick the larger tau), dev-best tau,
  plateau and one-sided exact sign test vs G only at the dev-best tau.
- **Secondary aggregation** — `sum` is not changed and remains the existing secondary result;
  it was only counted in a diagnostic to explain the handoff's 8 V1 figure.

## Results and findings

### Corrected V1/V2 primary table (`best`; 30/50/70% identical on dev)

| verifier | G only | G+tau tau | G+tau dev | CV | one-sided p vs G only | plateau |
|---|---:|---:|---:|---:|---:|---|
| V1 | 56/80 | 1.25 | 58/80 | 57/80 | 0.3125 | 0.5, 0.75, 1.0, 1.25 |
| V2 | 56/80 | 1.5 | 57/80 | 57/80 | 0.5 | 0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5 |

The corrected table is **identical to the existing table in every cell** at 30/50/70%:
G-only 56/80 for both judges; dev-best tau 1.25 (V1) and 1.5 (V2); dev-best 58/80 (V1) and
57/80 (V2); CV 57/80 both; one-sided p 0.3125 (V1) and 0.5 (V2); full tau grid and plateau
unchanged at every grid point. Changed cells in the 30/50/70% G-only / G+tau grid: **0**.

### All-gate comparison (not part of the gate table)

| verifier | variant | correct | fixes | breaks | changed |
|---|---|---:|---:|---:|---:|
| V1 | group-level | 58/80 | 10 | 5 | 24 |
| V1 | candidate-level | 58/80 | 10 | 5 | 25 |
| V2 | group-level | 57/80 | 6 | 2 | 13 |
| V2 | candidate-level | 58/80 | 7 | 2 | 14 |

The candidate-level rule reproduces the documented all-gate totals: V1 58/80 and V2 58/80
(the group-level rule gives V2 57/80). Vote-only is 53/80.

### Control: existing per-benchmark G-only table under the candidate-level rule

Using the verified sets from `gate-gonly-per-benchmark-b.json` (5/10/30/50%, AIME /
OlymMATH / pooled), all **24/24** V1/V2 `best` cells match the existing JSON exactly
(correct, questions, fixes, breaks, changed). No control cell changes; e.g. V1 30% pooled
56/80 and V2 30% pooled 56/80, V1 5% AIME 46/50, V2 10% pooled 57/80 all unchanged.

### Pick differences and the 8 V1 mismatch

Under primary `best`, the two implementations differ on only two questions:

| judge | question_id | group pick | group pick_correct | candidate pick | candidate pick_correct |
|---|---|---|---|---|---|
| V1 | olymmath-hard:OlymMATH-HARD-33-EN | `\frac{2}{1013}` | False | `\frac{1}{2023}` | False |
| V2 | olymmath-hard:OlymMATH-HARD-18-EN | `\frac{4\sqrt{3}}{3}` | False | `-\frac{4}{\sqrt{3}}` | True |

Counts under `best`: V1 pick group differs on 1 question (correctness differs on 0); V2
pick group differs on 1 question (correctness differs on 1, the documented V2 all-gate
57 -> 58 change). Neither question is in the 17 verified questions, so the G-only / G+tau
table is unchanged.

**Acceptance mismatch.** The handoff expects "8 V1 questions and 1 V2 question"
pick-correctness differences; the actual `best` counts are 1 V1 (correctness unchanged)
and 1 V2 (correctness flips False -> True). Diagnosis: the figure 8 for V1 matches the
secondary `sum` aggregation, where the group-level pick differs from the candidate-level
pick on 8 V1 questions (correctness differs on 3) and 4 V2 questions (correctness differs
on 4). `sum` is out of scope for this recheck and its results are not changed. The
handoff's 8 V1 figure therefore appears to mix the secondary aggregation; the acceptance
row is reported FAIL rather than adjusted. V2's expected 1 matches.

### Does the G-only-vs-G+tau conclusion change?

No. The corrected V1/V2 rows are identical to the existing rows: V1 G+tau dev 58/80 vs
G only 56/80 (one-sided p = 0.3125 > 0.05), V2 G+tau dev 57/80 vs G only 56/80
(p = 0.5 > 0.05). No G+tau row becomes significant at p < 0.05 and no ranking flips; G only
remains the primary candidate and G+tau the secondary alternative.

## Limitations and open questions

- Development-only, in-sample: all numbers are on the same 80 questions used for earlier
  calibration; held-out results are unseen.
- The 220 new candidate labels were produced with the frozen policy by this workstream and
  await the core owner's re-grade; a re-grade would move these numbers.
- The secondary `sum` results are not re-evaluated here; the diagnostic counts only show
  where the handoff's 8 V1 figure likely came from.
- No rule is promoted from this recheck; the correction only aligns the V1/V2 tie-break with
  the documented candidate-level rule.

## Next steps

- Freeze block for the owner (stage 5): freeze the scoring configuration, primary rules,
  gate definition and analysis hashes; only then unseal held-out and run the blind rule.
