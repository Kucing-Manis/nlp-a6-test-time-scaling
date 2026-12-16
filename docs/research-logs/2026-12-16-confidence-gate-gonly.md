# 2026-12-16 — Low-confidence gate from local ORM 1.7B scores at N=10 (G only)

## Objective

Build the cost-accuracy curve for a new gate on the 80 development questions. The gate
statistic is a confidence score computed from the existing local ORM 1.7B scores under
convention B: when confidence is low, spend a V1 or V2 judge call on that question (using
the existing candidate-level V1/V2 rules); when confidence is high, output the vote. V1 is
the primary judge, V2 secondary. The curve sweeps k = 0..80 gated questions and reports
judge calls versus accuracy overall and per benchmark, with the existing per-benchmark
bucket+p1 G-only gate and the zero-call / all-call baselines as reference.

Offline, development-only: no API call, no GPU, no generation, no re-scoring, zero cost.
The held-out archive was not opened and `artifacts/held-out/` does not exist.

## Work and evidence

- New script [scripts/phase3_gate_confidence.py](../../scripts/phase3_gate_confidence.py)
  reuses the existing pipeline: `phase2_n10_extras` (`build_pools`, `BENCHMARKS`,
  `PROMPTED`, `COLUMNS`, `prompted_records`), `phase2_buckets` (`load_prompted`,
  `prompted_pick`, `VERIFIERS`), `phase2_n10_b` (`local_score_info`), and
  `phase3_gate_tau` (`build_questions`, `build_records`, `group_scores`). No existing
  script, config, source file, score artifact or earlier log was modified.
- Command (repository root, offline):

  ```powershell
  $env:PYTHONPATH = "src"
  .\.venv\Scripts\python.exe scripts\phase3_gate_confidence.py
  ```

- Result JSON:
  [gate-confidence-b.json](../../artifacts/extension-scores-n10/phase2-b/gate-confidence-b.json)
  (definitions, confidence summary, per-question confidence components and order, every
  k = 0..80 point for V1 and V2 overall and per benchmark with fixes/breaks/changed and
  cumulative calls, the reference block, and the acceptance results).
- Printed tables:
  [gate-confidence-b.md](../../artifacts/extension-scores-n10/logs/gate-confidence-b.md)
  (confidence summary, headline points, full V1 and V2 sweeps, reference block, baselines,
  confidence-order appendix).
- Section 3.3 acceptance: 52/52 PASS. Two consecutive runs gave byte-identical JSON
  (`sha256 22d549bcaee5e269aa5e54d9bc2cf6c98559ae293d32cd9639bc2d6c1c49ec76`) and markdown
  (`sha256 793c0fec4ea36f1669456ab17f28129a5ea87e9fc10fecfc4ed3863a4b805259`).
  Pre-existing artifacts (`gate-gonly-per-benchmark-b.json`, `gate-tau-b.json`,
  `phase2-n10-b.json`, `gate-gonly-per-benchmark-b.md`) hashes unchanged.

## Experimental setup

- **Data** — 80 development questions at N=10 (AIME 50, OlymMATH 30; 800 candidates; 772
  parseable candidate slots = 800 - 28 unparseable). Development only.
- **Method** — Convention B. Sensor: local ORM 1.7B, primary aggregation `best`.
  `s(g)` = max usable candidate score in parsed answer group g; `v` = vote answer group;
  `sigma_q` = population standard deviation of the question's usable candidate scores.
  `c_q = (s(v) - max{s(g): g != v}) / sigma_q`; when no other parsed group has a score,
  `c_q = +inf` (sorts last). Order questions ascending by `(c_q, question_id)`; gate the
  first k (low confidence -> spend).
- **Judge rules** — existing candidate-level V1/V2 rules via `prompted_records` /
  `prompted_pick`: among parsed candidates with a usable prompted score row, largest
  `raw_score`, earliest `candidate_index` on ties; V2 `raw_score` is already the minimum
  step score. No usable pick falls back to the vote. The group-level `pick_group` tie-break
  was deliberately not used; all 80 x 2 picks are parseable (verified).
- **Cost accounting** — one judge call per parseable candidate slot on a gated question
  (`len(parsed_ids)`); non-gated questions cost 0. On dev the 80 questions total 772
  parseable slots; the 22 `c = +inf` questions carry 217 of them. The ORM 1.7B sensor is
  free (already computed). No CNY estimate is added.
- **Measurement conditions** — offline symbolic parsing with the existing 8.0 s timeout;
  deterministic integer/float arithmetic; labels are a scorecard only (joined after each
  selection, never used to order questions or build the signal).

## Results and findings

### Confidence distribution

`s(v)` is defined and `sigma_q > 0` on all 80 questions. `c < 0`: 23; `c == 0`: 0;
`c > 0`: 35; `c = +inf` (one parsed answer group): 22 (21 AIME, 1 OlymMATH; 20 unanimous,
2 clear). The 58 finite questions are 29 AIME + 29 OlymMATH, with `c` in
[-2.4595, 3.6528]; they carry 555 parseable slots, the `+inf` block 217.

### Headline points (judge calls vs accuracy)

| k | calls | V1 total | V1 AIME | V1 OlymMATH | V2 total | V2 AIME | V2 OlymMATH |
|---:|---:|---|---|---|---|---|---|
| 0 | 0 | 53/80 | 45/50 | 8/30 | 53/80 | 45/50 | 8/30 |
| 5 | 47 | 52/80 | 45/50 | 7/30 | 53/80 | 45/50 | 8/30 |
| 8 | 75 | 54/80 | 45/50 | 9/30 | 54/80 | 45/50 | 9/30 |
| 17 | 164 | 55/80 | 46/50 | 9/30 | 56/80 | 46/50 | 10/30 |
| 31 | 297 | 58/80 | 47/50 | 11/30 | 58/80 | 46/50 | 12/30 |
| 43 | 411 | 58/80 | 45/50 | 13/30 | 58/80 | 45/50 | 13/30 |
| 58 | 555 | 58/80 | 45/50 | 13/30 | 58/80 | 45/50 | 13/30 |
| 80 | 772 | 58/80 | 45/50 | 13/30 | 58/80 | 45/50 | 13/30 |

The full k = 0..80 sweep is in the linked markdown/JSON. At k = 80 (all gated): V1 58/80
(fixes 10, breaks 5, changed 25), V2 58/80 (fixes 7, breaks 2, changed 14), 772 calls each;
both equal the no-gate V1/V2 totals (58/80 each).

### First reach of the 58/80 ceiling and non-monotonicity

- **V1** first reaches 58/80 at **k = 31, 297 calls** (`c` of the last gated question
  0.7552); **V2** also first reaches 58/80 at **k = 31, 297 calls**. At that point V1 is
  47/50 AIME + 11/30 OlymMATH and V2 is 46/50 AIME + 12/30 OlymMATH.
- Accuracy is not monotone as k grows. After k = 31, V1 falls to 57/80 at k = 36-37 and
  56/80 at k = 38-40 before returning to 58/80 at k = 43; V2 falls to 57/80 at k = 36-40
  and returns to 58/80 at k = 41. The dip is on AIME (V1 AIME 47 -> 45, V2 46 -> 45);
  OlymMATH keeps improving to 13/30. At k = 80 the total is again 58/80 with a different
  composition (AIME 45/50 + OlymMATH 13/30) than at k = 31.
- All 58 finite-confidence questions are gated at k = 58 (555 calls); the last 22
  `c = +inf` questions add 217 calls (to 772) and change accuracy by 0 questions for both
  judges. Gating them only adds calls.

### Comparison with the existing per-benchmark bucket+p1 G-only gate

The reference block reproduces `gate-gonly-per-benchmark-b.json` (24/24 cells match; 30%
and 50% pooled V1 56/80, V2 56/80). Judge-call cost uses the same parseable-slot rule.

| existing gate | k | calls | V1 | V2 | confidence at same k (calls; V1 / V2) | confidence within same calls (k; calls; V1 / V2) |
|---|---:|---:|---:|---:|---|---|
| 5% | 5 | 44 | 54/80 | 55/80 | k=5, 47 calls: 52/80 / 53/80 | k=4, 37 calls: 53/80 / 53/80 |
| 10% | 8 | 73 | 56/80 | 57/80 | k=8, 75 calls: 54/80 / 54/80 | k=7, 66 calls: 54/80 / 54/80 |
| 30% | 17 | 162 | 56/80 | 56/80 | k=17, 164 calls: 55/80 / 56/80 | k=16, 154 calls: 55/80 / 56/80 |
| 50% | 17 | 162 | 56/80 | 56/80 | k=17, 164 calls: 55/80 / 56/80 | k=16, 154 calls: 55/80 / 56/80 |

At equal call budgets the existing bucket+p1 gate is ahead on dev by 1-3 questions; the
confidence gate only exceeds 56/80 at k >= 21 (V1) and reaches 58/80 at k = 31 (297 calls),
which is more calls than the existing gate's 162 calls at 56/80 but a higher accuracy.
Baselines: vote only 0 calls 53/80 (AIME 45/50, OlymMATH 8/30); all-call V1/V2 772 calls
58/80 each (AIME 45/50, OlymMATH 13/30).

### Per-benchmark notes

- AIME (50): vote 45/50. The confidence gate peaks at 47/50 (V1) and 46/50 (V2) around
  k = 31, above the all-call 45/50, then loses those gains as more AIME questions are
  gated and ends at 45/50 at k = 80.
- OlymMATH (30): vote 8/30. The confidence gate improves steadily: 11/30 (V1) and 12/30
  (V2) at k = 31, 13/30 at k = 43/41 and at k = 80. Most low-confidence questions are
  OlymMATH (ranks 1-5 are all OlymMATH).
- The 22 `c = +inf` questions are 21 AIME + 1 OlymMATH; they sit at ranks 59-80, all with
  one parsed group, so the judge's answer equals the vote answer group and gating them
  cannot change accuracy.

## Limitations and open questions

- Development-only: all numbers are on the same 80 questions used for all earlier
  calibration; in-sample. Held-out results are unseen.
- The 220 new candidate labels were produced with the frozen policy by this workstream and
  await the core owner's re-grade; a re-grade would move these numbers.
- Accuracy is non-monotone in k; the ceiling is reached at k = 31, dips, and returns at
  k = 41-43. No threshold, rule or judge is promoted from this exploratory curve.
- At the existing bucket-gate call budgets the new confidence gate is behind on dev; it
  only overtakes the 56/80 operating point with more calls (297 vs 162). Any choice between
  the two gates needs the freeze discussion, not this log.
- No CNY estimate is attached (the task asked only for judge calls; no clean frozen-tariff
  estimate was added).

## Next steps

- Freeze block for the owner (stage 5): freeze the scoring configuration, primary rules,
  gate definition and analysis hashes; only then unseal held-out and run the blind rule.
