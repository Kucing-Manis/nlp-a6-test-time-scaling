# BCAV vs full-verification accuracy decomposition

Diagnostic only; offline; zero API. Frozen rules, configs, docs, scores,
predictions and labels were not modified.

## Definitions

- **Grouping**: frozen parsed-value answer groups (`scripts/v3_combos_symbolic.py::parsed_groups` / `scripts/run_heldout_blind.py` parse cache). The alternative symbolic-equivalence grouping and the team's core vote grouping are not used.
- **Vote baseline**: majority vote on those groups with the frozen tie-break (earliest candidate index in the group).
- **Gate-triggered T**: frozen per-benchmark G-only verified set at fraction f (buckets tie + near; cap `m_b = ceil(f * Q_b / 100)`; order `(p1, question_id)`); N = all other questions.
- **Verifier selection (V1/V2)**: frozen candidate-level rule (largest usable `raw_score` among parsed candidates, earliest `candidate_index` on ties; missing score is not zero; no usable pick falls back to the vote).
- **Full**: the paper's "Full verification at matched N=10" — the same verifier selection applied to every question with no gate and no cost cap (development all-gate).
- **Per question**: `C_BCAV(q) = vote(q)` if q not in T else `verifier(q)`; `C_Full(q) = verifier(q)`. fix = vote wrong and verifier correct; break = vote correct and verifier wrong; net = fixes - breaks. Correctness always comes from the same labels for BCAV and Full.
- **Identity**: `C_BCAV - C_Full = N_breaks^non-triggered - N_fixes^non-triggered`.

## Baseline reproduction

- **Dev gate table** (`scripts/phase3_gate_per_benchmark.py`, run to a temp directory): acceptance 54/54 PASS; JSON sha256 `04bf4dea694272d41d5c272c9bbfe1479dfd8c12e5d162f6c7b5e3320c0b53ba` and markdown sha256 `57328bd89e02897d58f73233dbd2a1ba0b9eed97b56b48905e754d82f2ef5b3d` match the frozen files byte-identically.
- Dev trigger sets match the frozen gate JSON: 12/12 cells.
- Dev V1/V2 BCAV cells match the frozen per-benchmark G-only table: 24/24 cells.
- Dev V1/V2 full (all-gate) cells match `phase2-n10-b.json`: 6/6 cells.
- **main**: `scripts/run_heldout_blind.py` reproduces `predictions/run1` byte-identically (predictions sha256 `b8972fe65a5defb27b5cf99c2ffedf5bc626e84b1c31def3c0293929153bb9d1`, summary sha256 `9ea333e112fbea244a0aa74a6f47934400b7f6a1cfefc8e972ff989d27656856`); trigger sets 12/12; V1/V2 selections vs frozen predictions: 1200 rows, 0 mismatches.
- **repeat**: `scripts/run_heldout_blind.py` reproduces `predictions/run1` byte-identically (predictions sha256 `3309b519cb302842f74427b6ad86762c02fbf61fc535c2fb955e24343735a957`, summary sha256 `332be64d4eea094d6da104ae783ad7d51c5a6ade17dc7b888a2a790b59bb68d5`); trigger sets 12/12; V1/V2 selections vs frozen predictions: 400 rows, 0 mismatches.

## Development results (labels available)

Cells are `C_BCAV` / `C_Full` out of Q, then LHS, N_fixes, N_breaks, N_net, RHS, difference, PASS/FAIL. `N` is the non-triggered group; `T` is the triggered group (on T, BCAV and Full select the same verifier answer, so `C_BCAV == C_Full`). Overall Full-verifier fixes/breaks/net relative to vote are the sum of the N and T columns; BCAV fixes/breaks/net relative to vote are the T column (BCAV only changes T).

### V1

| scope | f | Q | verified | C_BCAV | C_Full | LHS | N_fixes | N_breaks | N_net | RHS | diff | PASS | T C_BCAV/C_Full | T fixes/breaks/net |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| aime | 5% | 50 | 3 | 46 | 45 | 1 | 1 | 2 | -1 | 1 | 0 | PASS | 2/2 | 2/1/1 |
| olymmath | 5% | 30 | 2 | 8 | 13 | -5 | 6 | 1 | 5 | -5 | 0 | PASS | 1/1 | 1/1/0 |
| pooled | 5% | 80 | 5 | 54 | 58 | -4 | 7 | 3 | 4 | -4 | 0 | PASS | 3/3 | 3/2/1 |
| aime | 10% | 50 | 5 | 47 | 45 | 2 | 0 | 2 | -2 | 2 | 0 | PASS | 3/3 | 3/1/2 |
| olymmath | 10% | 30 | 3 | 9 | 13 | -4 | 5 | 1 | 4 | -4 | 0 | PASS | 2/2 | 2/1/1 |
| pooled | 10% | 80 | 8 | 56 | 58 | -2 | 5 | 3 | 2 | -2 | 0 | PASS | 5/5 | 5/2/3 |
| aime | 30% | 50 | 8 | 46 | 45 | 1 | 0 | 1 | -1 | 1 | 0 | PASS | 5/5 | 3/2/1 |
| olymmath | 30% | 30 | 9 | 10 | 13 | -3 | 3 | 0 | 3 | -3 | 0 | PASS | 5/5 | 4/2/2 |
| pooled | 30% | 80 | 17 | 56 | 58 | -2 | 3 | 1 | 2 | -2 | 0 | PASS | 10/10 | 7/4/3 |
| aime | 50% | 50 | 8 | 46 | 45 | 1 | 0 | 1 | -1 | 1 | 0 | PASS | 5/5 | 3/2/1 |
| olymmath | 50% | 30 | 9 | 10 | 13 | -3 | 3 | 0 | 3 | -3 | 0 | PASS | 5/5 | 4/2/2 |
| pooled | 50% | 80 | 17 | 56 | 58 | -2 | 3 | 1 | 2 | -2 | 0 | PASS | 10/10 | 7/4/3 |

### V2

| scope | f | Q | verified | C_BCAV | C_Full | LHS | N_fixes | N_breaks | N_net | RHS | diff | PASS | T C_BCAV/C_Full | T fixes/breaks/net |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| aime | 5% | 50 | 3 | 46 | 45 | 1 | 1 | 2 | -1 | 1 | 0 | PASS | 2/2 | 1/0/1 |
| olymmath | 5% | 30 | 2 | 9 | 13 | -4 | 4 | 0 | 4 | -4 | 0 | PASS | 2/2 | 1/0/1 |
| pooled | 5% | 80 | 5 | 55 | 58 | -3 | 5 | 2 | 3 | -3 | 0 | PASS | 4/4 | 2/0/2 |
| aime | 10% | 50 | 5 | 47 | 45 | 2 | 0 | 2 | -2 | 2 | 0 | PASS | 3/3 | 2/0/2 |
| olymmath | 10% | 30 | 3 | 10 | 13 | -3 | 3 | 0 | 3 | -3 | 0 | PASS | 3/3 | 2/0/2 |
| pooled | 10% | 80 | 8 | 57 | 58 | -1 | 3 | 2 | 1 | -1 | 0 | PASS | 6/6 | 4/0/4 |
| aime | 30% | 50 | 8 | 46 | 45 | 1 | 0 | 1 | -1 | 1 | 0 | PASS | 5/5 | 2/1/1 |
| olymmath | 30% | 30 | 9 | 10 | 13 | -3 | 3 | 0 | 3 | -3 | 0 | PASS | 5/5 | 2/0/2 |
| pooled | 30% | 80 | 17 | 56 | 58 | -2 | 3 | 1 | 2 | -2 | 0 | PASS | 10/10 | 4/1/3 |
| aime | 50% | 50 | 8 | 46 | 45 | 1 | 0 | 1 | -1 | 1 | 0 | PASS | 5/5 | 2/1/1 |
| olymmath | 50% | 30 | 9 | 10 | 13 | -3 | 3 | 0 | 3 | -3 | 0 | PASS | 5/5 | 2/0/2 |
| pooled | 50% | 80 | 17 | 56 | 58 | -2 | 3 | 1 | 2 | -2 | 0 | PASS | 10/10 | 4/1/3 |

Per-question identity (Dev): 640 rows checked (80 questions x 2 verifiers x 4 fractions); violations: 0. On every triggered row BCAV and Full selected the same answer; on every non-triggered row BCAV selected the vote answer.

## Main and Repeat status: BLOCKED on missing labels

Per-question/per-candidate correctness labels for Main and Repeat are not in the repository. The task requires the core author's returned grading file covering both BCAV and Full selections; it was not found, so accuracy counts and the accuracy identity are not computed and no labels were inferred from aggregate tables, the team review PDF, or prediction files.

### main

- Status: `blocked_missing_labels`
- Questions: 150 (aime=100, olymmath-hard=50); gate trigger sets reproduce run1 summary.
- Selection identity (no labels needed): 1200 rows checked, 0 violations (triggered BCAV == Full; non-triggered BCAV == vote).
- Verifier availability: {'v1': '150/150', 'v2': '150/150'}.
- Fallback verified questions: 0 (all frozen fractions).
- Missing labels searched at:
  - `artifacts\held-out\grading\main\candidate-evaluations.jsonl`
  - `artifacts\held-out\grading\main\question-grades.jsonl`
  - `artifacts\held-out\labels\main\candidate-evaluations.jsonl`
  - `artifacts\held-out\main-candidate-evaluations.jsonl`
  - `artifacts\held-out\main-question-grades.jsonl`

### repeat

- Status: `blocked_missing_labels`
- Questions: 50 (aime=25, olymmath-hard=25); gate trigger sets reproduce run1 summary.
- Selection identity (no labels needed): 400 rows checked, 0 violations (triggered BCAV == Full; non-triggered BCAV == vote).
- Verifier availability: {'v1': '50/50', 'v2': '50/50'}.
- Fallback verified questions: 0 (all frozen fractions).
- Missing labels searched at:
  - `artifacts\held-out\grading\repeat\candidate-evaluations.jsonl`
  - `artifacts\held-out\grading\repeat\question-grades.jsonl`
  - `artifacts\held-out\labels\repeat\candidate-evaluations.jsonl`
  - `artifacts\held-out\repeat-candidate-evaluations.jsonl`
  - `artifacts\held-out\repeat-question-grades.jsonl`

### Exact missing input

A single grading version covering every selected answer used by BCAV and Full, for both V1 and V2, for main (150 questions) and repeat (50 questions), on the N=10 prefix. Either of these is sufficient:

1. **Per-candidate grading** (jsonl): `candidate_id`, `question_id`, `candidate_index`, `correct` (bool) for all 1,500 main and 500 repeat N=10 candidates; group correctness follows the frozen rule `any(candidate correct in the parsed-value group)`.
2. **Per-question grading** (jsonl): `question_id` plus boolean correctness of the vote answer, the V1 full-pick answer and the V2 full-pick answer (`vote_correct`, `v1_correct`, `v2_correct`), for all 150 main and 50 repeat questions.

Because fallback verified questions are 0 everywhere and the selection identity holds, every BCAV answer is one of these three answers, so either schema covers BCAV and Full for all fractions. Labels must refer to the frozen parsed-value grouping, not the core vote grouping or the alternative symbolic-equivalence grouping. The aggregate PDF table is not sufficient and was not used.

## Reproduction commands

```bash
cd "D:/my_world/学习/NLP/a6"
PYTHONPATH=src ./.venv/Scripts/python.exe scripts/bcav_full_consistency.py --out artifacts/bcav-full-consistency
# baseline checks run separately to a temp directory:
PYTHONPATH=src ./.venv/Scripts/python.exe scripts/phase3_gate_per_benchmark.py --out /tmp/bcav-repro/dev --markdown /tmp/bcav-repro/dev/gate.md
PYTHONPATH=src ./.venv/Scripts/python.exe scripts/run_heldout_blind.py --out-root /tmp/bcav-repro/heldout
```

## Frozen file integrity

- `configs/v3-orm-qwen3-0.6b.json`: `e849f1f6abee05a74f54817505208e161f30b0ae05e23943c10c4b9162984b74` (unchanged)
- `configs/v3-orm-qwen3-1.7b.json`: `3124556dc75ddd70c42befc5f5124486e2cae1abc0ad20725ff1b7326b280f22` (unchanged)
- `configs/v4-prm-sharp-step.json`: `6ff9efe475fde7c93de240bcd1fc775a8d32a27055219869fcc02e7ca4adbd60` (unchanged)

