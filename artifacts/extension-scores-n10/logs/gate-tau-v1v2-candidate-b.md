## V1/V2 G+tau recheck under the candidate-level rule at N=10 (convention B, `best`)

Documented V1/V2 rule: candidate-level (largest usable raw_score among parsed candidates, earliest candidate_index on ties; V2 raw_score is the minimum step score). The existing `phase3_gate_tau` records use a group-level pick tie-break. Same gate (pooled, buckets tie + near, 17 eligible, 30/50/70% all verify the same 17 questions), same tau grid, leave-one-question-out CV and one-sided sign test. Primary aggregation `best`; the secondary `sum` result is not changed.

### Corrected V1/V2 primary table (`best`; 30/50/70% are identical on dev)

| verifier | G only | G+tau tau | G+tau dev | CV | one-sided p vs G only | plateau |
|---|---:|---:|---:|---:|---:|---|
| V1 | 56/80 | 1.25 | 58/80 | 57/80 | 0.3125 | 0.5, 0.75, 1.0, 1.25 |
| V2 | 56/80 | 1.5 | 57/80 | 57/80 | 0.5000 | 0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5 |

### Corrected per-verifier tables (G only and G+tau at the dev-best tau)

#### V1

| aggregation | fraction | family | tau | correct | fixes | breaks | changed |
|---|---:|---|---:|---:|---:|---:|---:|
| best | 30% | G only | - | 56/80 | 7 | 4 | 14 |
| best | 30% | G+tau | 1.25 | 58/80 | 6 | 1 | 9 |
| best | 50% | G only | - | 56/80 | 7 | 4 | 14 |
| best | 50% | G+tau | 1.25 | 58/80 | 6 | 1 | 9 |
| best | 70% | G only | - | 56/80 | 7 | 4 | 14 |
| best | 70% | G+tau | 1.25 | 58/80 | 6 | 1 | 9 |

#### V2

| aggregation | fraction | family | tau | correct | fixes | breaks | changed |
|---|---:|---|---:|---:|---:|---:|---:|
| best | 30% | G only | - | 56/80 | 4 | 1 | 7 |
| best | 30% | G+tau | 1.5 | 57/80 | 4 | 0 | 6 |
| best | 50% | G only | - | 56/80 | 4 | 1 | 7 |
| best | 50% | G+tau | 1.5 | 57/80 | 4 | 0 | 6 |
| best | 70% | G only | - | 56/80 | 4 | 1 | 7 |
| best | 70% | G+tau | 1.5 | 57/80 | 4 | 0 | 6 |

### Old vs corrected (primary `best`)

| verifier | cell | old | corrected | changed |
|---|---|---|---|---|
| V1 | G only | 56/80 | 56/80 | no |
| V1 | G+tau tau | 1.25 | 1.25 | no |
| V1 | G+tau dev | 58/80 | 58/80 | no |
| V1 | CV | 57/80 | 57/80 | no |
| V1 | one-sided p | 0.3125 | 0.3125 | no |
| V2 | G only | 56/80 | 56/80 | no |
| V2 | G+tau tau | 1.5 | 1.5 | no |
| V2 | G+tau dev | 57/80 | 57/80 | no |
| V2 | CV | 57/80 | 57/80 | no |
| V2 | one-sided p | 0.5000 | 0.5000 | no |

Changed cells in the 30/50/70% G-only / G+tau grid: **0**.

### tau grid old vs corrected (G+tau correct/80 at 30%)

| tau | old V1 | corrected V1 | old V2 | corrected V2 |
|---:|---:|---:|---:|---:|
| 0.0 | 57/80 | 57/80 | 57/80 | 57/80 |
| 0.25 | 57/80 | 57/80 | 57/80 | 57/80 |
| 0.5 | 58/80 | 58/80 | 57/80 | 57/80 |
| 0.75 | 58/80 | 58/80 | 57/80 | 57/80 |
| 1.0 | 58/80 | 58/80 | 57/80 | 57/80 |
| 1.25 | 58/80 | 58/80 | 57/80 | 57/80 |
| 1.5 | 57/80 | 57/80 | 57/80 | 57/80 |
| 2.0 | 56/80 | 56/80 | 55/80 | 55/80 |
| 3.0 | 53/80 | 53/80 | 53/80 | 53/80 |
| 5.0 | 53/80 | 53/80 | 53/80 | 53/80 |
| 10.0 | 53/80 | 53/80 | 53/80 | 53/80 |
| 100.0 | 53/80 | 53/80 | 53/80 | 53/80 |
| inf | 53/80 | 53/80 | 53/80 | 53/80 |

### All-gate comparison (not part of the gate table)

| verifier | variant | correct | fixes | breaks | changed |
|---|---|---:|---:|---:|---:|
| V1 | group-level | 58/80 | 10 | 5 | 24 |
| V1 | candidate-level | 58/80 | 10 | 5 | 25 |
| V2 | group-level | 57/80 | 6 | 2 | 13 |
| V2 | candidate-level | 58/80 | 7 | 2 | 14 |

### Control: existing per-benchmark G-only table under the candidate-level rule

| verifier | fraction | cell | existing | candidate-level | result |
|---|---:|---|---|---|---|
| V1 | 5% | aime | 46/50 (2+/1-, ch 3) | 46/50 (2+/1-, ch 3) | PASS |
| V1 | 5% | olymmath | 8/30 (1+/1-, ch 2) | 8/30 (1+/1-, ch 2) | PASS |
| V1 | 5% | pooled | 54/80 (3+/2-, ch 5) | 54/80 (3+/2-, ch 5) | PASS |
| V1 | 10% | aime | 47/50 (3+/1-, ch 5) | 47/50 (3+/1-, ch 5) | PASS |
| V1 | 10% | olymmath | 9/30 (2+/1-, ch 3) | 9/30 (2+/1-, ch 3) | PASS |
| V1 | 10% | pooled | 56/80 (5+/2-, ch 8) | 56/80 (5+/2-, ch 8) | PASS |
| V1 | 30% | aime | 46/50 (3+/2-, ch 6) | 46/50 (3+/2-, ch 6) | PASS |
| V1 | 30% | olymmath | 10/30 (4+/2-, ch 8) | 10/30 (4+/2-, ch 8) | PASS |
| V1 | 30% | pooled | 56/80 (7+/4-, ch 14) | 56/80 (7+/4-, ch 14) | PASS |
| V1 | 50% | aime | 46/50 (3+/2-, ch 6) | 46/50 (3+/2-, ch 6) | PASS |
| V1 | 50% | olymmath | 10/30 (4+/2-, ch 8) | 10/30 (4+/2-, ch 8) | PASS |
| V1 | 50% | pooled | 56/80 (7+/4-, ch 14) | 56/80 (7+/4-, ch 14) | PASS |
| V2 | 5% | aime | 46/50 (1+/0-, ch 1) | 46/50 (1+/0-, ch 1) | PASS |
| V2 | 5% | olymmath | 9/30 (1+/0-, ch 1) | 9/30 (1+/0-, ch 1) | PASS |
| V2 | 5% | pooled | 55/80 (2+/0-, ch 2) | 55/80 (2+/0-, ch 2) | PASS |
| V2 | 10% | aime | 47/50 (2+/0-, ch 3) | 47/50 (2+/0-, ch 3) | PASS |
| V2 | 10% | olymmath | 10/30 (2+/0-, ch 2) | 10/30 (2+/0-, ch 2) | PASS |
| V2 | 10% | pooled | 57/80 (4+/0-, ch 5) | 57/80 (4+/0-, ch 5) | PASS |
| V2 | 30% | aime | 46/50 (2+/1-, ch 4) | 46/50 (2+/1-, ch 4) | PASS |
| V2 | 30% | olymmath | 10/30 (2+/0-, ch 3) | 10/30 (2+/0-, ch 3) | PASS |
| V2 | 30% | pooled | 56/80 (4+/1-, ch 7) | 56/80 (4+/1-, ch 7) | PASS |
| V2 | 50% | aime | 46/50 (2+/1-, ch 4) | 46/50 (2+/1-, ch 4) | PASS |
| V2 | 50% | olymmath | 10/30 (2+/0-, ch 3) | 10/30 (2+/0-, ch 3) | PASS |
| V2 | 50% | pooled | 56/80 (4+/1-, ch 7) | 56/80 (4+/1-, ch 7) | PASS |

### Pick differences (candidate-level vs group-level, `best`)

| judge | question_id | group pick | group pick_correct | candidate pick | candidate pick_correct | pick differs | correctness differs |
|---|---|---|---|---|---|---|---|
| V1 | olymmath-hard:OlymMATH-HARD-33-EN | '\\frac{2}{1013}' | False | '\\frac{1}{2023}' | False | True | False |
| V2 | olymmath-hard:OlymMATH-HARD-18-EN | '\\frac{4\\sqrt{3}}{3}' | False | '-\\frac{4}{\\sqrt{3}}' | True | True | True |

Counts: V1 pick differs 1, correctness differs 0; V2 pick differs 1, correctness differs 1.

