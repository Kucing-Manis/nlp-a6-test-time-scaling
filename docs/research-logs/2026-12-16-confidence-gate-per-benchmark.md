# 2026-12-16 — Per-benchmark low-confidence gate from local ORM 1.7B scores at N=10

## Objective

Recompute the low-confidence gate **per benchmark**. The owner decided on 2026-12-16 that
per-benchmark results are the primary reporting unit and that the gate definition itself is
also per benchmark. The confidence statistic, judge rules and data are unchanged from the
previous (global-order) confidence gate; only the gate's grouping and budget are now per
benchmark: each benchmark sorts its own questions by `(c_q, question_id)` and gates its own
first `m_b = (f * Q_b + 99) // 100` (shared fractions 5/10/30/50%, plus 0% and 100%
references), with a full per-benchmark sweep `k_b = 0..Q_b`. No bucket filter and no
cross-benchmark ranking. V1 is the primary judge, V2 secondary. The existing per-benchmark
bucket+p1 G-only gate is the read-only comparison baseline.

Offline, development-only: no API call, no GPU, no generation, no re-scoring, zero cost.
The held-out archive was not opened and `artifacts/held-out/` does not exist.

## Work and evidence

- New script
  [scripts/phase3_gate_confidence_per_benchmark.py](../../scripts/phase3_gate_confidence_per_benchmark.py)
  imports the existing helpers (`build_confidence`, `build_judge_data`, `stats_for`,
  `BENCHMARKS`, `PROMPTED`, `JUDGES`, `SENSOR`, `AGGREGATION`, `stat_cell`, `fmt_c`,
  `fmt_num`) from `phase3_gate_confidence.py` and builds questions / ORM records / prompted
  data exactly as that script does. No existing script, config, source file, score artifact
  or earlier log was modified.
- Command (repository root, offline):

  ```powershell
  $env:PYTHONPATH = "src"
  .\.venv\Scripts\python.exe scripts\phase3_gate_confidence_per_benchmark.py
  ```

- Result JSON:
  [gate-confidence-per-benchmark-b.json](../../artifacts/extension-scores-n10/phase2-b/gate-confidence-per-benchmark-b.json)
  (definitions, per-benchmark confidence components/order, full sweeps, fraction points,
  milestones, existing-gate reference rows, combined appendix, acceptance results).
- Printed tables:
  [gate-confidence-per-benchmark-b.md](../../artifacts/extension-scores-n10/logs/gate-confidence-per-benchmark-b.md)
  (per benchmark: confidence summary, shared-fraction table, milestones, reference
  comparison, full sweep, confidence order; combined appendix).
- Section 3.3 acceptance: 170/170 PASS. Two consecutive runs gave byte-identical JSON
  (`sha256 b99b5e0de33a714a3c6fd29c4e6db9b30b5a7c44e148f8ca617acf9e82b3db0a`) and markdown
  (`sha256 e09b3b394824c8c74248ff7d22c909689d28d34b35943b60b2ae9e748199e3f0`).
  Pre-existing artifacts (`gate-gonly-per-benchmark-b.json`, `gate-confidence-b.json`,
  `gate-tau-b.json`, `phase2-n10-b.json` and the two earlier markdown logs) hashes unchanged.
  The per-benchmark confidence order equals the global order restricted to the benchmark.

## Experimental setup

- **Data** — 80 development questions at N=10: AIME 50 (500 candidates, 485 parseable
  slots), OlymMATH 30 (300 candidates, 287 parseable slots); total 772 parseable slots.
  Convention B applies. Development only.
- **Method** — Confidence unchanged: `c_q = (s(v) - max{s(g): g != v}) / sigma_q` from ORM
  1.7B under `best`, with `c_q = +inf` when no other parsed group has a score. Per
  benchmark independently: sort its questions ascending by `(c_q, question_id)`; gate the
  first `min(m_b, Q_b)` for shared fractions or the first `k_b` for the full sweep. No
  bucket filter; no cross-benchmark ranking. Non-gated questions output the vote; gated
  questions take the judge answer (V1 primary, V2 secondary, existing candidate-level
  rules via `prompted_records` / `prompted_pick`; no usable pick falls back to the vote).
- **Cost accounting** — one judge call per parseable candidate slot of a gated question
  (`len(parsed_ids)`); non-gated questions cost 0. Per-benchmark cumulative calls; all-gated
  = 485 (AIME) / 287 (OlymMATH) per judge; total 772. ORM sensor free; no CNY estimate.
- **Combined appendix** — per-benchmark independent gates summed at the same shared
  fraction (total correct = AIME + OlymMATH, denominator 80; calls summed); no pooling or
  re-ranking. Per-benchmark numbers remain primary.
- **Measurement conditions** — offline symbolic parsing with the existing 8.0 s timeout;
  labels are a scorecard only (joined after each selection).

## Results and findings

### Confidence summary per benchmark

AIME: finite 29 (`c < 0` 6, `c == 0` 0, `c > 0` 23) + `c = +inf` 21.
OlymMATH: finite 29 (`c < 0` 17, `c == 0` 0, `c > 0` 12) + `c = +inf` 1.
`s(v)` defined and `sigma_q > 0` on all 80 questions.

### AIME shared fractions (Q_b = 50)

| f | m_b | verified k_b | calls | V1 | V2 |
|---:|---:|---:|---:|---|---|
| 0% | 0 | 0 | 0 | 45/50 (0+/0-, ch 0) | 45/50 (0+/0-, ch 0) |
| 5% | 3 | 3 | 30 | 46/50 (1+/0-, ch 2) | 46/50 (1+/0-, ch 2) |
| 10% | 5 | 5 | 49 | 47/50 (2+/0-, ch 4) | 46/50 (1+/0-, ch 2) |
| 30% | 15 | 15 | 145 | 46/50 (3+/2-, ch 7) | 45/50 (2+/2-, ch 5) |
| 50% | 25 | 25 | 240 | 45/50 (3+/3-, ch 8) | 45/50 (2+/2-, ch 5) |
| 100% | 50 | 50 | 485 | 45/50 (3+/3-, ch 8) | 45/50 (2+/2-, ch 5) |

AIME milestones (maximum within the benchmark, first reach): V1 max **47/50 at k_b = 5,
49 calls** (`c` of the last gated question -0.1421; also reached at k_b = 11-14); V2 max
**46/50 at k_b = 2, 20 calls** (`c` -0.6821; also reached at k_b = 2-6 and 11-14).

### OlymMATH shared fractions (Q_b = 30)

| f | m_b | verified k_b | calls | V1 | V2 |
|---:|---:|---:|---:|---|---|
| 0% | 0 | 0 | 0 | 8/30 (0+/0-, ch 0) | 8/30 (0+/0-, ch 0) |
| 5% | 2 | 2 | 18 | 8/30 (0+/0-, ch 0) | 8/30 (0+/0-, ch 0) |
| 10% | 3 | 3 | 27 | 8/30 (0+/0-, ch 1) | 8/30 (0+/0-, ch 0) |
| 30% | 9 | 9 | 85 | 8/30 (2+/2-, ch 6) | 9/30 (1+/0-, ch 2) |
| 50% | 15 | 15 | 144 | 9/30 (3+/2-, ch 9) | 10/30 (2+/0-, ch 4) |
| 100% | 30 | 30 | 287 | 13/30 (7+/2-, ch 17) | 13/30 (5+/0-, ch 9) |

OlymMATH milestones: V1 max **13/30 at k_b = 25, 238 calls** (`c` 1.8780; held through
k_b = 25-30); V2 max **13/30 at k_b = 23, 219 calls** (`c` 1.2673; held through k_b = 23-30).

### Combined appendix (per-benchmark gates summed at the same fraction)

| f | AIME k_b | AIME calls | OlymMATH k_b | OlymMATH calls | total calls | V1 total | V1 AIME | V1 OlymMATH | V2 total | V2 AIME | V2 OlymMATH |
|---:|---:|---:|---:|---:|---:|---|---|---|---|---|---|
| 0% | 0 | 0 | 0 | 0 | 0 | 53/80 | 45/50 | 8/30 | 53/80 | 45/50 | 8/30 |
| 5% | 3 | 30 | 2 | 18 | 48 | 54/80 | 46/50 | 8/30 | 54/80 | 46/50 | 8/30 |
| 10% | 5 | 49 | 3 | 27 | 76 | 55/80 | 47/50 | 8/30 | 54/80 | 46/50 | 8/30 |
| 30% | 15 | 145 | 9 | 85 | 230 | 54/80 | 46/50 | 8/30 | 54/80 | 45/50 | 9/30 |
| 50% | 25 | 240 | 15 | 144 | 384 | 54/80 | 45/50 | 9/30 | 55/80 | 45/50 | 10/30 |
| 100% | 50 | 485 | 30 | 287 | 772 | 58/80 | 45/50 | 13/30 | 58/80 | 45/50 | 13/30 |

### Comparison with the existing per-benchmark bucket+p1 G-only gate

The reference rows match `gate-gonly-per-benchmark-b.json` (16/16 cells; calls by the same
parseable-slot rule).

AIME:

| f | existing verified | existing calls | existing V1 | existing V2 | confidence k_b | confidence calls | confidence V1 | confidence V2 |
|---:|---:|---:|---|---|---:|---:|---|---|
| 5% | 3 | 26 | 46/50 | 46/50 | 3 | 30 | 46/50 | 46/50 |
| 10% | 5 | 46 | 47/50 | 47/50 | 5 | 49 | 47/50 | 46/50 |
| 30% | 8 | 75 | 46/50 | 46/50 | 15 | 145 | 46/50 | 45/50 |
| 50% | 8 | 75 | 46/50 | 46/50 | 25 | 240 | 45/50 | 45/50 |

OlymMATH:

| f | existing verified | existing calls | existing V1 | existing V2 | confidence k_b | confidence calls | confidence V1 | confidence V2 |
|---:|---:|---:|---|---|---:|---:|---|---|
| 5% | 2 | 18 | 8/30 | 9/30 | 2 | 18 | 8/30 | 8/30 |
| 10% | 3 | 27 | 9/30 | 10/30 | 3 | 27 | 8/30 | 8/30 |
| 30% | 9 | 87 | 10/30 | 10/30 | 9 | 85 | 8/30 | 9/30 |
| 50% | 9 | 87 | 10/30 | 10/30 | 15 | 144 | 9/30 | 10/30 |

### Observations

- On AIME the per-benchmark confidence gate is equal to the existing bucket+p1 gate at 5%
  (46/50 both judges) and close at 10% (V1 equal 47/50, V2 one behind); at 30% and 50% it
  gates more AIME questions (15/25 vs 8) for equal or lower accuracy (46/45 and 45/45 vs
  46/46) because the confidence order includes `clear` questions that the bucket filter
  excludes.
- On OlymMATH the existing bucket+p1 gate is ahead at every shared fraction (e.g. 30%:
  10/30 both judges at 87 calls vs 8/30 V1 and 9/30 V2 at 85 calls). The confidence gate
  needs k_b = 23-25 (219-238 calls) to reach 13/30, whereas the existing gate reaches 10/30
  at 87 calls.
- Accuracy is non-monotone: on AIME V1 rises 45 -> 47 at k_b = 5, drops to 46 at k_b = 6
  and 45 from k_b = 16 onward; V2 peaks at k_b = 2 (46/50), drops to 45 at k_b = 7. On
  OlymMATH the confidence curve improves to 13/30 at k_b = 23-25 and holds. The last 21
  AIME and 1 OlymMATH `c = +inf` questions sit at the tail of each benchmark order; gating
  them adds calls without changing accuracy (AIME stays 45/50, OlymMATH stays 13/30).
- Baselines: k_b = 0 gives vote 45/50 (AIME) and 8/30 (OlymMATH), 53/80 combined, 0 calls;
  k_b = Q_b gives V1/V2 45/50 AIME (485 calls) and 13/30 OlymMATH (287 calls), 58/80
  combined at 772 calls.

## Limitations and open questions

- Development-only: all numbers are on the same 80 questions used for all earlier
  calibration; in-sample. Held-out results are unseen.
- The 220 new candidate labels were produced with the frozen policy by this workstream and
  await the core owner's re-grade; a re-grade would move these numbers.
- Accuracy is non-monotone in k_b; maxima are descriptive first-reach points, not promoted
  thresholds. No rule, fraction or judge is promoted from this exploratory table.
- The confidence gate has no bucket filter and no cross-benchmark ranking by design; it is
  compared with the existing bucket+p1 gate only as a read-only reference.
- No CNY estimate is attached (the task asked only for judge calls).

## Next steps

- Freeze block for the owner (stage 5): freeze the scoring configuration, primary rules,
  gate definition and analysis hashes; only then unseal held-out and run the blind rule.
