# 2026-12-16 — Per-benchmark G-only gate at N=10 (convention B)

## Objective

Compute the G-only gate table on the 80 development questions under the owner's
2026-12-16 per-benchmark gate definition. The pooled two-level gate capped the verified
count as `m = round(f * 80)`; the new definition keeps the bucket filter and the ordering
but applies the cost cap **per benchmark**: for benchmark b with `Q_b` questions,
`m_b = ceil(f * Q_b / 100)`, `f` in 5, 10, 30, 50 percent (70% is removed). Per benchmark,
eligible questions (`tie` + `near`) are sorted ascending by `(p1, question_id)` and at most
`m_b` of them are verified. Pooled numbers use the union of the two per-benchmark verified
sets. The gate family is **G only**; `G+tau` is secondary and out of scope for this task.

## Work and evidence

- New script [scripts/phase3_gate_per_benchmark.py](../../scripts/phase3_gate_per_benchmark.py)
  imports the convention-B pipeline from `phase2_n10_extras` (`BENCHMARKS`, `PROMPTED`,
  `COLUMNS`, `build_pools`), `phase2_n10_b` (`local_score_info`), `phase2_buckets`
  (`load_prompted`, `VERIFIERS`) and `phase3_gate_tau` (`build_questions`,
  `question_scores`, `build_records`, `group_scores`, `pick_group`, `outcome`,
  `summarize`). No existing script, config, source file, score artifact or earlier log was
  modified.
- Command (repository root, offline, no API / GPU / re-scoring / download):

  ```powershell
  $env:PYTHONPATH = "src"
  .\.venv\Scripts\python.exe scripts\phase3_gate_per_benchmark.py
  ```

- Result JSON:
  [gate-gonly-per-benchmark-b.json](../../artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b.json)
  (gate definition and counts, verified question IDs per benchmark and fraction, and the
  per-verifier x per-aggregation x per-benchmark x per-fraction and pooled statistics).
- Printed tables:
  [gate-gonly-per-benchmark-b.md](../../artifacts/extension-scores-n10/logs/gate-gonly-per-benchmark-b.md).
- The old pooled tables under `artifacts/extension-scores-n10/phase2-b/gate-tau-b.json` and
  `docs/research-logs/2026-12-16-n10-strict-b-gate-tau.md` are left as history.
- Section 3.3 acceptance: 46/46 PASS. Counts (`Q_b`, eligible, `m_b`, verified) match; at
  30% and 50% all 17 eligible questions are verified and the pooled `best` G-only numbers
  reproduce the existing pooled table exactly (ORM 0.6B 51/80, ORM 1.7B 53/80, PRM min
  48/80, V1 56/80, V2 56/80), as does `sum` (55/54/54/58/58).
- Determinism: two consecutive runs produced byte-identical JSON
  (`sha256 51d5aff40fc45b299f0411e5cc5d05c792d6508a095bf1d0ac7fff8127e1e0b4`) and markdown
  (`sha256 798d6edf548a541964f776c172ff325a0c658316fa9c10f3091c31b04dfbf2bd`).
- Read-only checks: pre-existing `gate-tau-b.json`, `phase2-n10-b.json`, `n10-b-gate-tau.md`
  and `n10-b-tables.md` hashes unchanged; `artifacts/held-out/` does not exist; the held-out
  zip was never opened.

## Experimental setup

- **Data** — 80 development questions at N=10 (AIME 50, OlymMATH 30; 800 candidates).
  Development only; the held-out archive stays sealed.
- **Method and budget** — Convention B (2026-12-16): V1/V2 unchanged (only parsed candidates
  are selectable; missing judge scores are missing, never zero); V3/V4 selectable only when
  the final answer parses and the local score row is usable (`status == "scored"`,
  `truncated` false, score/min present). Unparseable and truncated candidates stay in the
  vote and in the denominators 50 / 30 / 80. After the gate fires, G only adopts the
  verifier's answer group unconditionally: the parsed answer group with the highest group
  score under the aggregation (`best` primary, `sum` secondary), exact ties broken to the
  group containing the earliest candidate index. A verified question with no usable verifier
  pick falls back to the vote; non-verified questions use the vote.
- **Reproducibility** — deterministic integer caps `m_b = (f * Q_b + 99) // 100`; fixed
  ordering `(p1, question_id)`; no randomness; labels are a scorecard only (joined after
  selection, never used to build a signal, pick a threshold or order questions).
- **Measurement conditions** — offline symbolic answer parsing with the existing 8.0 s
  timeout; no network.

## Results and findings

### Gate counts

| benchmark | Q_b | eligible_b | 5% m_b | 5% verified | 10% m_b | 10% verified | 30% m_b | 30% verified | 50% m_b | 50% verified |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AIME | 50 | 8 | 3 | 3 | 5 | 5 | 15 | 8 | 25 | 8 |
| OlymMATH | 30 | 9 | 2 | 2 | 3 | 3 | 9 | 9 | 15 | 9 |
| pooled | 80 | 17 | n/a | 5 | n/a | 8 | n/a | 17 | n/a | 17 |

### Primary aggregation `best` (G only)

Cells are accuracy against the vote with `(fixes+ / breaks-)`. Denominators are 50 / 30 / 80.
Vote baseline: AIME 45/50, OlymMATH 8/30, pooled 53/80. No-gate per-benchmark accuracy
(AIME / OlymMATH): ORM 0.6B 42/9, ORM 1.7B 44/8, PRM 39/5, V1 45/13, V2 45/13.

**f = 5%** (AIME m_b = 3, verified 3; OlymMATH m_b = 2, verified 2; pooled verified 5)

| verifier | AIME (50) | OlymMATH (30) | Total (80) |
|---|---:|---:|---:|
| ORM 0.6B | 44/50 (0+/1-) | 7/30 (0+/1-) | 51/80 (0+/2-) |
| ORM 1.7B | 45/50 (0+/0-) | 7/30 (0+/1-) | 52/80 (0+/1-) |
| PRM min | 44/50 (0+/1-) | 7/30 (0+/1-) | 51/80 (0+/2-) |
| V1 | 46/50 (2+/1-) | 8/30 (1+/1-) | 54/80 (3+/2-) |
| V2 | 46/50 (1+/0-) | 9/30 (1+/0-) | 55/80 (2+/0-) |

**f = 10%** (AIME m_b = 5, verified 5; OlymMATH m_b = 3, verified 3; pooled verified 8)

| verifier | AIME (50) | OlymMATH (30) | Total (80) |
|---|---:|---:|---:|
| ORM 0.6B | 45/50 (1+/1-) | 7/30 (0+/1-) | 52/80 (1+/2-) |
| ORM 1.7B | 46/50 (1+/0-) | 7/30 (0+/1-) | 53/80 (1+/1-) |
| PRM min | 44/50 (0+/1-) | 7/30 (0+/1-) | 51/80 (0+/2-) |
| V1 | 47/50 (3+/1-) | 9/30 (2+/1-) | 56/80 (5+/2-) |
| V2 | 47/50 (2+/0-) | 10/30 (2+/0-) | 57/80 (4+/0-) |

**f = 30%** (AIME m_b = 15, verified 8; OlymMATH m_b = 9, verified 9; pooled verified 17)

| verifier | AIME (50) | OlymMATH (30) | Total (80) |
|---|---:|---:|---:|
| ORM 0.6B | 44/50 (1+/2-) | 7/30 (1+/2-) | 51/80 (2+/4-) |
| ORM 1.7B | 46/50 (1+/0-) | 7/30 (1+/2-) | 53/80 (2+/2-) |
| PRM min | 43/50 (0+/2-) | 5/30 (0+/3-) | 48/80 (0+/5-) |
| V1 | 46/50 (3+/2-) | 10/30 (4+/2-) | 56/80 (7+/4-) |
| V2 | 46/50 (2+/1-) | 10/30 (2+/0-) | 56/80 (4+/1-) |

**f = 50%** (AIME m_b = 25, verified 8; OlymMATH m_b = 15, verified 9; pooled verified 17)

Identical to 30%: the eligible sets saturate (AIME 8 of 8, OlymMATH 9 of 9).

| verifier | AIME (50) | OlymMATH (30) | Total (80) |
|---|---:|---:|---:|
| ORM 0.6B | 44/50 (1+/2-) | 7/30 (1+/2-) | 51/80 (2+/4-) |
| ORM 1.7B | 46/50 (1+/0-) | 7/30 (1+/2-) | 53/80 (2+/2-) |
| PRM min | 43/50 (0+/2-) | 5/30 (0+/3-) | 48/80 (0+/5-) |
| V1 | 46/50 (3+/2-) | 10/30 (4+/2-) | 56/80 (7+/4-) |
| V2 | 46/50 (2+/1-) | 10/30 (2+/0-) | 56/80 (4+/1-) |

### Secondary aggregation `sum` (appendix)

Pooled totals per fraction:

| verifier | 5% (5 verified) | 10% (8) | 30% (17) | 50% (17) |
|---|---:|---:|---:|---:|
| ORM 0.6B | 53/80 (1+/1-) | 53/80 (1+/1-) | 55/80 (3+/1-) | 55/80 (3+/1-) |
| ORM 1.7B | 53/80 (1+/1-) | 53/80 (1+/1-) | 54/80 (2+/1-) | 54/80 (2+/1-) |
| PRM min | 52/80 (1+/2-) | 53/80 (2+/2-) | 54/80 (3+/2-) | 54/80 (3+/2-) |
| V1 | 55/80 (3+/1-) | 57/80 (5+/1-) | 58/80 (7+/2-) | 58/80 (7+/2-) |
| V2 | 55/80 (2+/0-) | 57/80 (4+/0-) | 58/80 (5+/0-) | 58/80 (5+/0-) |

Per-benchmark `sum` cells (AIME / OlymMATH):

| verifier | f | AIME (50) | OlymMATH (30) |
|---|---:|---:|---:|
| ORM 0.6B | 5% | 46/50 (1+/0-) | 7/30 (0+/1-) |
| ORM 0.6B | 10% | 46/50 (1+/0-) | 7/30 (0+/1-) |
| ORM 0.6B | 30% | 46/50 (1+/0-) | 9/30 (2+/1-) |
| ORM 0.6B | 50% | 46/50 (1+/0-) | 9/30 (2+/1-) |
| ORM 1.7B | 5% | 46/50 (1+/0-) | 7/30 (0+/1-) |
| ORM 1.7B | 10% | 46/50 (1+/0-) | 7/30 (0+/1-) |
| ORM 1.7B | 30% | 46/50 (1+/0-) | 8/30 (1+/1-) |
| ORM 1.7B | 50% | 46/50 (1+/0-) | 8/30 (1+/1-) |
| PRM min | 5% | 45/50 (1+/1-) | 7/30 (0+/1-) |
| PRM min | 10% | 46/50 (2+/1-) | 7/30 (0+/1-) |
| PRM min | 30% | 46/50 (2+/1-) | 8/30 (1+/1-) |
| PRM min | 50% | 46/50 (2+/1-) | 8/30 (1+/1-) |
| V1 | 5% | 46/50 (2+/1-) | 9/30 (1+/0-) |
| V1 | 10% | 47/50 (3+/1-) | 10/30 (2+/0-) |
| V1 | 30% | 47/50 (3+/1-) | 11/30 (4+/1-) |
| V1 | 50% | 47/50 (3+/1-) | 11/30 (4+/1-) |
| V2 | 5% | 46/50 (1+/0-) | 9/30 (1+/0-) |
| V2 | 10% | 47/50 (2+/0-) | 10/30 (2+/0-) |
| V2 | 30% | 47/50 (2+/0-) | 11/30 (3+/0-) |
| V2 | 50% | 47/50 (2+/0-) | 11/30 (3+/0-) |

### Observations

- At 30% and 50% the per-benchmark gate verifies all 17 eligible questions and reproduces
  the pooled G-only table exactly, in both aggregations.
- At 5% and 10% the per-benchmark caps verify 5 and 8 questions in total, split 3+2 and 5+3
  across AIME / OlymMATH. Accuracy is not monotone in `f`: pooled `best` V2 is 57/80 at 10%
  and 56/80 at 30%; V1 is 54/80 at 5% and 56/80 at 10% and 30%. The verified sets are
  nested, but the marginal question can lose a fix.
- At 5% the two OlymMATH verified questions cost V1 and V2 accuracy relative to their
  no-gate OlymMATH baseline (8/30 and 9/30 vs 13/30), while the three AIME verified
  questions gain one to two questions; pooled `best` at 5% is 54/80 (V1) and 55/80 (V2)
  against vote 53/80. Differences of one to two questions on 5-8 verified questions are
  descriptive, not evidence of a rule improvement; no threshold or rule is promoted.

## Limitations and open questions

- Development-only: all numbers are on the same 80 questions used to calibrate earlier
  signals and gates, so they are in-sample. Held-out results are unseen.
- The 220 new candidate labels were produced with the frozen policy by this workstream and
  still await the core owner's re-grade; a re-grade would move these numbers.
- Per-benchmark caps change which questions are verified at 5% and 10% relative to a pooled
  cap; the table reports the owner's definition as fixed, with no tuning of fractions,
  ordering or buckets.
- Accuracy differences on 5-8 verified questions are within sampling noise; no significance
  claim is made.

## Next steps

- Freeze block for the owner (stage 5): freeze the scoring configuration, primary rules,
  per-benchmark G-only gate definition and analysis hashes; only then unseal held-out and
  run the blind rule.
