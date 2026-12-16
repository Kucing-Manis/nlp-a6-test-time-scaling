# 2026-12-16 — Convention B, G/G+τ at N=10, and M2 at 80 questions

## Objective

1. Fix the candidate rule for the local verifiers (V3/V4) so that they are compared with
   V1/V2 on the same terms: only final answers that parse are answer groups the verifier
   may choose, and a local score computed on a truncated input is missing, not a score.
   This is **convention B**, chosen by the owner on 2026-12-16.
2. Compute the six frozen gate configurations: G only and G+τ × 30/50/70%, under the
   N=10 two-level gate.
3. Evaluate M2 at the full 80 development questions, if the offline cost is low.

All work here is development-only, offline, and adds no API call. The held-out archive
remains unopened. Old outputs in `artifacts/extension-scores-n10/phase2/` are untouched.

## Convention B

- V1/V2 are unchanged: only candidates whose final answer parses are scored; the judges'
  own output truncations/format failures are missing scores; a missing score is never
  treated as zero.
- V3/V4: a candidate is selectable only when (i) its final answer parses and (ii) the
  local score row is usable (`status == "scored"`, `truncated` false, score/min present).
- Unparseable and truncated candidates stay in the vote and in the 80-question
  denominator; they are not removed from the pool.
- The local verifiers have no output failures: all 800 rows are `status == "scored"` with
  no error and no null score/min. The only local loss is input truncation:
  ORM 0.6B/1.7B: 19/800 `truncated=True` each; PRM: 37/800 `truncated=True`
  (= `steps_dropped > 0`). PRM `chars_capped` is the selected per-step cap value, not an
  actual-cut flag; it is not used here.
- Unparseable candidates overlap the truncated rows (ORM 13, PRM 4), so coverage is not
  `800 - 28 - truncated`.

Coverage under B:

| verifier | usable slots | unparseable | truncated | other output failures |
|---|---:|---:|---:|---:|
| V1 | 651/800 | 28 | — | 121 |
| V2 | 771/800 | 28 | — | 1 |
| ORM 0.6B | 766/800 | 28 | 19 | 0 |
| ORM 1.7B | 766/800 | 28 | 19 | 0 |
| PRM min | 739/800 | 28 | 37 | 0 |

Command: `python scripts/phase2_n10_b.py` (run from the repository root with the repo
`.venv` and `PYTHONPATH=src`). Result:
[phase2-n10-b.json](../../artifacts/extension-scores-n10/phase2-b/phase2-n10-b.json) and
the printed tables [n10-b-tables.md](../../artifacts/extension-scores-n10/logs/n10-b-tables.md).

### Pooled buckets under B

Cells are accuracy (fixes+ / breaks−) against the vote. Vote is 53/80, oracle 67/80.

| bucket | questions | vote | ORM 0.6B | ORM 1.7B | PRM min | V1 | V2 |
|---|---:|---:|---|---|---|---|---|
| unanimous | 20 | 19/20 | 19/20 (0+/0-) | 19/20 (0+/0-) | 19/20 (0+/0-) | 19/20 (0+/0-) | 19/20 (0+/0-) |
| tie | 6 | 2/6 | 1/6 (1+/2-) | 2/6 (1+/1-) | 0/6 (0+/2-) | 3/6 (3+/2-) | 2/6 (0+/0-) |
| near | 11 | 5/11 | 4/11 (1+/2-) | 5/11 (1+/1-) | 2/11 (0+/3-) | 7/11 (4+/2-) | 8/11 (4+/1-) |
| clear | 43 | 27/43 | 27/43 (3+/3-) | 26/43 (2+/3-) | 23/43 (1+/5-) | 29/43 (3+/1-) | 29/43 (3+/1-) |
| **total** | **80** | **53/80** | **51/80 (5+/7-)** | **52/80 (4+/5-)** | **44/80 (1+/10-)** | **58/80 (10+/5-)** | **58/80 (7+/2-)** |

The V1/V2 columns and the common-support table are unchanged from the 2026-12-10 log.
The old local numbers (ORM 51/52, PRM 42) are the previous convention; under B the
PRM total is 44/80 and the ORM totals are unchanged.

### Two-level gate under B

Allowed buckets `tie` + `near`; eligible 17 (AIME 8, OlymMATH 9). The cost caps are
m = 24/40/56 at 30/50/70%; all are larger than 17, so all three fractions verify the
same 17 questions and have identical results.

| fraction | verified | ORM 0.6B | ORM 1.7B | PRM min | V1 | V2 |
|---:|---:|---:|---:|---:|---:|---:|
| 30% | 17 | 51/80 | 53/80 | 48/80 | 56/80 | 56/80 |
| 50% | 17 | 51/80 | 53/80 | 48/80 | 56/80 | 56/80 |
| 70% | 17 | 51/80 | 53/80 | 48/80 | 56/80 | 56/80 |

## G only vs G+τ

Command: `python scripts/phase3_gate_tau.py`. Result:
[gate-tau-b.json](../../artifacts/extension-scores-n10/phase2-b/gate-tau-b.json) and
[n10-b-gate-tau.md](../../artifacts/extension-scores-n10/logs/n10-b-gate-tau.md).

Definition used: after the gate fires, the verifier answer is the answer group with the
highest group score; group score is the best candidate score (`best`, pre-declared
primary) or the sum of candidate scores (`sum`, secondary). Lead = verifier group score
minus vote group score. σ is the population standard deviation of usable candidate
scores in that question. G+τ overrides only when lead > τ·σ. τ is chosen by
leave-one-question-out on the 80 questions (ties pick the more conservative, larger τ);
the full grid and the max-accuracy plateau are reported in the JSON/log. The grid includes
τ = ∞, which is the vote endpoint.

Primary aggregation (`best`); 30/50/70% are identical on dev. The τ column is the CV
mode; G+τ is shown at that τ. "CV" is the leave-one-question-out accuracy.

| verifier | G only | G+τ τ | G+τ dev | CV | one-sided p vs G only |
|---|---:|---:|---:|---:|---:|
| V1 | 56/80 | 1.25 | 58/80 | 57/80 | 0.3125 |
| V2 | 56/80 | 1.5 | 57/80 | 57/80 | 0.5 |
| ORM 0.6B | 51/80 | ∞ | 53/80 | 52/80 | 0.3438 |
| ORM 1.7B | 53/80 | ∞ | 53/80 | 51/80 | 0.6875 |
| PRM min | 48/80 | ∞ | 53/80 | 53/80 | 0.0312 |

The PRM G+τ row at τ=∞ is the vote endpoint: the "gain" is simply not using the
verifier (vote 53/80), not a useful verifier signal. For the local verifiers the best
τ is ∞; no finite τ beats the vote level. For V1/V2 the gain over G only is 1–2
questions and is not significant. Under the pre-declared "ship the simpler family if
they tie" rule, G only remains the primary candidate; G+τ stays secondary.

Secondary aggregation (`sum`) changes the local numbers substantially (G only:
ORM 0.6B 55, ORM 1.7B 54, PRM 54, V1 58, V2 58; see the JSON for the full τ grid).
`sum` is a secondary aggregation under the extension plan and is not promoted here.

## M2 at 80 questions

The 180 new M2 refinements (60 questions × D=2,3,4) were already generated in stage 2;
the 20 previously covered questions reuse the accepted M2 run. The extension run has its
own cohort/selection config, so the core `evaluate_m2` identity check rejects it; the
new offline evaluator loads it with the extension config and merges the already accepted
20-question evaluation. No API call: 60 s of local symbolic grading.

Command: `python scripts/evaluate_extension_m2.py`. New 60-question evaluation:
`artifacts/refinement-runs/m2-865627ecd028416a8bb97d48b9a9c239/evaluation-61a5745e8a954f248890398f3221080c/`.
Merged result:
[m2-80.json](../../artifacts/extension-scores-n10/m2-eval/m2-80.json) and
[m2-80-eval.log](../../artifacts/extension-scores-n10/logs/m2-80-eval.log).

| benchmark | D | raw | fallback-adjusted | truncated | fallbacks |
|---|---:|---:|---:|---:|---:|
| AIME | 1 | 41/50 | 41/50 | 0 | 0 |
| AIME | 2 | 42/50 | 43/50 | 4 | 4 |
| AIME | 3 | 43/50 | 45/50 | 4 | 4 |
| AIME | 4 | 45/50 | 47/50 | 4 | 5 |
| OlymMATH-Hard | 1 | 5/30 | 5/30 | 2 | 0 |
| OlymMATH-Hard | 2 | 5/30 | 7/30 | 13 | 15 |
| OlymMATH-Hard | 3 | 12/30 | 13/30 | 7 | 7 |
| OlymMATH-Hard | 4 | 13/30 | 14/30 | 10 | 10 |
| all | 1 | 46/80 | 46/80 | 2 | 0 |
| all | 2 | 47/80 | 50/80 | 17 | 19 |
| all | 3 | 55/80 | 58/80 | 11 | 11 |
| all | 4 | 58/80 | 61/80 | 14 | 15 |

Validation: the 60 new and 20 old question sets are disjoint and cover 80; every D=1
outcome agrees with the candidate-1 label (0 mismatches). The 220 new development labels
are still ours and await the core owner's re-grade.

## Limitations and next steps

- The local numbers in the 2026-12-10 log use the old convention (truncated inputs and
  unparseable candidates could be selected); use this entry for the freeze.
- B changes analysis availability, not the raw score files; no re-scoring or API calls.
- τ was calibrated on the same 80 development questions; the CV column is the
  leave-one-question-out estimate. Held-out results are still unseen.
- Next: freeze the scoring configuration, primary rules, gate and analysis hashes;
  then unseal held-out and run the blind rule. The one remaining open rule decision is
  whether the frozen gate family is G only (simpler, not beaten significantly) or G+τ.
