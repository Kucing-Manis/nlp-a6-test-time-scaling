# Parsed-value vs symbolic-equivalence answer grouping — dev N=10 sensitivity analysis

Diagnostic only. Baseline = frozen parsed-value groups (`repr(parsed.value)`); alternative = complete-link symbolic equivalence grouping for OlymMATH using `tts.answer_evaluation.compare_candidates(..., bidirectional=True)` with timeout 8.0 s. AIME is a control and must not change. No frozen rule, config, document, held-out file, prediction or existing dev result was modified.

## Method

- Inputs: dev N=10 candidate evaluations `artifacts/extension-scores-n10/labels/{aime,olymmath}/candidate-evaluations.jsonl`; frozen parsed caches `artifacts/v3-orm/parsed/{aime-n10,olym-n10}.json`; frozen gate `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b-v4min-v1v2candidate.json`.
- Baseline: frozen `parsed_groups` groups (tags `aime-n10` / `olym-n10`, timeout 8.0), 80 questions (50 AIME + 30 OlymMATH), N=10.
- Alternative (OlymMATH): parse-cache values reconstructed from the same frozen extraction/parsing; candidates processed in ascending `candidate_index`; a parsed candidate joins an existing group only if `compare_candidates(member, candidate)` returns `equivalent` for every member; multiple matching groups record an ambiguity and choose the earliest; unparsed candidates stay `bad:<candidate_id>`; `evaluator_error` / `timeout` comparisons are recorded as unresolved, never coerced to equivalent or different, and the question is flagged unresolved.
- AIME control: the same complete-link algorithm is run on AIME; its partition must equal the baseline exactly.
- Gate: frozen per-benchmark G-only gate, convention B; buckets tie + near only; `m_b = ceil(f * Q_b / 100)`; order `(p1, question_id)`; `f = 5/10/30/50%`; V4 `min`; V1/V2 candidate-level rule; denominators 50 / 30 / 80. Labels are a scorecard only.

## Baseline reproduction

Result: **PASS** — recomputed gate equals frozen JSON: `True`; accuracy cells match `120/120`; questions `{'aime': 50, 'olymmath': 30, 'total': 80}`; buckets pooled `{'unanimous': 20, 'tie': 6, 'near': 11, 'clear': 43}`; eligible `{'aime': 8, 'olymmath': 9, 'total': 17}`; verified `{'5': {'aime': 3, 'olymmath': 2, 'total': 5}, '10': {'aime': 5, 'olymmath': 3, 'total': 8}, '30': {'aime': 8, 'olymmath': 9, 'total': 17}, '50': {'aime': 8, 'olymmath': 9, 'total': 17}}`.

## AIME control

Result: **PASS** — alternative partition equals baseline on all 50 AIME questions; baseline vs alternative bucket/p1/signals identical: `True`.

## Unresolved comparisons

Timeout: 8.0 s per comparison. Comparisons: 712 (worker calls 344, cache hits 2644); status counts: `{'different': 587, 'equivalent': 125}`; unresolved comparisons: 0; unresolved questions: 0.
No `evaluator_error` or `timeout` comparison occurred; no question is unresolved.

## Bucket counts

| scope | bucket | baseline | alternative | delta |
|---|---|---:|---:|---:|
| aime | unanimous | 19 | 19 | +0 |
| aime | tie | 2 | 2 | +0 |
| aime | near | 6 | 6 | +0 |
| aime | clear | 23 | 23 | +0 |
| olymmath | unanimous | 1 | 1 | +0 |
| olymmath | tie | 4 | 4 | +0 |
| olymmath | near | 5 | 4 | -1 |
| olymmath | clear | 20 | 21 | +1 |
| pooled | unanimous | 20 | 20 | +0 |
| pooled | tie | 6 | 6 | +0 |
| pooled | near | 11 | 10 | -1 |
| pooled | clear | 43 | 44 | +1 |

Questions whose bucket changes (1):

| question_id | benchmark | baseline bucket (p1) | alternative bucket (p1) |
|---|---|---|---|
| `olymmath-hard:OlymMATH-HARD-60-EN` | olymmath | near (0.4) | clear (0.5) |

## Eligible sets

| benchmark | baseline eligible | alternative eligible | added | removed |
|---|---:|---:|---|---|
| aime | 8 | 8 | — | — |
| olymmath | 9 | 8 | — | `olymmath-hard:OlymMATH-HARD-60-EN` |

Alternative eligible order:

- aime: `aime:1994:aime:15`, `aime:2000:aime-ii:11`, `aime:2016:aime-ii:11`, `aime:2001:aime-ii:13`, `aime:2003:aime-ii:14`, `aime:2004:aime-i:14`, `aime:2004:aime-ii:15`, `aime:2012:aime-i:11`
- olymmath: `olymmath-hard:OlymMATH-HARD-48-EN`, `olymmath-hard:OlymMATH-HARD-20-EN`, `olymmath-hard:OlymMATH-HARD-80-EN`, `olymmath-hard:OlymMATH-HARD-99-EN`, `olymmath-hard:OlymMATH-HARD-44-EN`, `olymmath-hard:OlymMATH-HARD-55-EN`, `olymmath-hard:OlymMATH-HARD-78-EN`, `olymmath-hard:OlymMATH-HARD-95-EN`

## Verified sets

| fraction | scope | baseline | alternative | added | removed |
|---:|---|---:|---:|---|---|
| 5% | aime | 3 | 3 | — | — |
| 5% | olymmath | 2 | 2 | — | — |
| 5% | pooled | 5 | 5 | — | — |
| 10% | aime | 5 | 5 | — | — |
| 10% | olymmath | 3 | 3 | — | — |
| 10% | pooled | 8 | 8 | — | — |
| 30% | aime | 8 | 8 | — | — |
| 30% | olymmath | 9 | 8 | — | `olymmath-hard:OlymMATH-HARD-60-EN` |
| 30% | pooled | 17 | 16 | — | `olymmath-hard:OlymMATH-HARD-60-EN` |
| 50% | aime | 8 | 8 | — | — |
| 50% | olymmath | 9 | 8 | — | `olymmath-hard:OlymMATH-HARD-60-EN` |
| 50% | pooled | 17 | 16 | — | `olymmath-hard:OlymMATH-HARD-60-EN` |

## p1 and order changes

Questions with p1 / group-size changes: 6.

| question_id | benchmark | p1 baseline -> alternative | n1/n2/k baseline -> alternative | bucket |
|---|---|---|---|---|
| `olymmath-hard:OlymMATH-HARD-18-EN` | olymmath | 0.7 -> 0.7 | 7/2/3 -> 7/3/2 | clear -> clear |
| `olymmath-hard:OlymMATH-HARD-20-EN` | olymmath | 0.2 -> 0.3 | 2/1/9 -> 3/2/7 | near -> near |
| `olymmath-hard:OlymMATH-HARD-52-EN` | olymmath | 0.5 -> 0.7 | 5/2/5 -> 7/1/4 | clear -> clear |
| `olymmath-hard:OlymMATH-HARD-58-EN` | olymmath | 0.5 -> 0.5 | 5/3/4 -> 5/3/3 | clear -> clear |
| `olymmath-hard:OlymMATH-HARD-60-EN` | olymmath | 0.4 -> 0.5 | 4/3/4 -> 5/3/3 | near -> clear |
| `olymmath-hard:OlymMATH-HARD-9-EN` | olymmath | 0.5 -> 0.8 | 5/3/4 -> 8/1/3 | clear -> clear |

aime rank-order changes: 0

olymmath rank-order changes: 21

| question_id | baseline rank | alternative rank | p1 baseline -> alternative |
|---|---:|---:|---|
| `olymmath-hard:OlymMATH-HARD-20-EN` | 1 | 2 | 0.2 -> 0.3 |
| `olymmath-hard:OlymMATH-HARD-48-EN` | 2 | 1 | 0.2 -> 0.2 |
| `olymmath-hard:OlymMATH-HARD-60-EN` | 10 | 17 | 0.4 -> 0.5 |
| `olymmath-hard:OlymMATH-HARD-78-EN` | 11 | 10 | 0.4 -> 0.4 |
| `olymmath-hard:OlymMATH-HARD-90-EN` | 12 | 11 | 0.4 -> 0.4 |
| `olymmath-hard:OlymMATH-HARD-93-EN` | 13 | 12 | 0.4 -> 0.4 |
| `olymmath-hard:OlymMATH-HARD-95-EN` | 14 | 13 | 0.4 -> 0.4 |
| `olymmath-hard:OlymMATH-HARD-23-EN` | 15 | 14 | 0.5 -> 0.5 |
| `olymmath-hard:OlymMATH-HARD-42-EN` | 16 | 15 | 0.5 -> 0.5 |
| `olymmath-hard:OlymMATH-HARD-52-EN` | 17 | 25 | 0.5 -> 0.7 |
| `olymmath-hard:OlymMATH-HARD-58-EN` | 18 | 16 | 0.5 -> 0.5 |
| `olymmath-hard:OlymMATH-HARD-9-EN` | 19 | 28 | 0.5 -> 0.8 |
| `olymmath-hard:OlymMATH-HARD-94-EN` | 20 | 18 | 0.5 -> 0.5 |
| `olymmath-hard:OlymMATH-HARD-97-EN` | 21 | 19 | 0.5 -> 0.5 |
| `olymmath-hard:OlymMATH-HARD-33-EN` | 22 | 20 | 0.6 -> 0.6 |
| `olymmath-hard:OlymMATH-HARD-81-EN` | 23 | 21 | 0.6 -> 0.6 |
| `olymmath-hard:OlymMATH-HARD-98-EN` | 24 | 22 | 0.6 -> 0.6 |
| `olymmath-hard:OlymMATH-HARD-18-EN` | 25 | 23 | 0.7 -> 0.7 |
| `olymmath-hard:OlymMATH-HARD-34-EN` | 26 | 24 | 0.7 -> 0.7 |
| `olymmath-hard:OlymMATH-HARD-91-EN` | 27 | 26 | 0.7 -> 0.7 |
| `olymmath-hard:OlymMATH-HARD-17-EN` | 28 | 27 | 0.8 -> 0.8 |

## Merged answer-key examples

Merged alternative groups (OlymMATH): 7 across 6 questions; split baseline groups: 0.

| question_id | alternative key | size | baseline keys merged | member candidate indices |
|---|---|---:|---|---|
| `olymmath-hard:OlymMATH-HARD-18-EN` | `sym:pilot-8498fa5f49ee4ff4b10a20151254a292/olymmath-hard:OlymMATH-HARD-18-EN/2` | 3 | `'-\\frac{4\\sqrt{3}}{3}'` ; `'-\\frac{4}{\\sqrt{3}}'` | 2, 5, 10 |
| `olymmath-hard:OlymMATH-HARD-20-EN` | `sym:pilot-748aae3e4534487c92c42f94d968d2c9/olymmath-hard:OlymMATH-HARD-20-EN/3` | 2 | `'3 \\cdot 2^{4043}'` ; `'3 \\times 2^{4043}'` | 3, 8 |
| `olymmath-hard:OlymMATH-HARD-20-EN` | `sym:pilot-748aae3e4534487c92c42f94d968d2c9/olymmath-hard:OlymMATH-HARD-20-EN/4` | 3 | `'3 \\cdot 2^{2023}'` ; `'6 \\cdot 2^{2022}'` | 4, 6, 9 |
| `olymmath-hard:OlymMATH-HARD-52-EN` | `sym:pilot-748aae3e4534487c92c42f94d968d2c9/olymmath-hard:OlymMATH-HARD-52-EN/2` | 7 | `'\\frac{7\\sqrt{2}}{4}'` ; `'\\frac{7}{2\\sqrt{2}}'` | 2, 3, 4, 5, 8, 9, 10 |
| `olymmath-hard:OlymMATH-HARD-58-EN` | `sym:pilot-748aae3e4534487c92c42f94d968d2c9/olymmath-hard:OlymMATH-HARD-58-EN/5` | 2 | `'21.5'` ; `'\\frac{43}{2}'` | 5, 8 |
| `olymmath-hard:OlymMATH-HARD-60-EN` | `sym:pilot-748aae3e4534487c92c42f94d968d2c9/olymmath-hard:OlymMATH-HARD-60-EN/3` | 5 | `'\\frac{\\sqrt{15}}{3}'` ; `'\\sqrt{\\frac{5}{3}}'` | 3, 5, 6, 9, 10 |
| `olymmath-hard:OlymMATH-HARD-9-EN` | `sym:pilot-748aae3e4534487c92c42f94d968d2c9/olymmath-hard:OlymMATH-HARD-9-EN/1` | 8 | `'3^{1/4}'` ; `'\\sqrt[4]{3}'` | 1, 2, 3, 4, 5, 6, 7, 10 |

## Gate accuracy (diagnostic)

Recomputed G-only cells changed under the alternative grouping: 24/120 (all 5 verifiers x best/sum x aime/olymmath/pooled x 5/10/30/50%).

| verifier | agg | scope | f | baseline correct (fixes+/breaks-) | alternative correct (fixes+/breaks-) |
|---|---|---|---:|---|---|
| orm_1.7b | best | olymmath | 5% | 7/30 (0+/1-) | 7/30 (0+/1-) |
| orm_1.7b | best | olymmath | 10% | 7/30 (0+/1-) | 7/30 (0+/1-) |
| orm_1.7b | best | olymmath | 30% | 7/30 (1+/2-) | 7/30 (1+/2-) |
| orm_1.7b | best | olymmath | 50% | 7/30 (1+/2-) | 7/30 (1+/2-) |
| orm_1.7b | best | pooled | 5% | 52/80 (0+/1-) | 52/80 (0+/1-) |
| orm_1.7b | best | pooled | 10% | 53/80 (1+/1-) | 53/80 (1+/1-) |
| orm_1.7b | best | pooled | 30% | 53/80 (2+/2-) | 53/80 (2+/2-) |
| orm_1.7b | best | pooled | 50% | 53/80 (2+/2-) | 53/80 (2+/2-) |
| prm | best | olymmath | 5% | 7/30 (0+/1-) | 7/30 (0+/1-) |
| prm | best | olymmath | 10% | 7/30 (0+/1-) | 7/30 (0+/1-) |
| prm | best | olymmath | 30% | 5/30 (0+/3-) | 6/30 (0+/2-) |
| prm | best | olymmath | 50% | 5/30 (0+/3-) | 6/30 (0+/2-) |
| prm | best | pooled | 5% | 51/80 (0+/2-) | 51/80 (0+/2-) |
| prm | best | pooled | 10% | 51/80 (0+/2-) | 51/80 (0+/2-) |
| prm | best | pooled | 30% | 48/80 (0+/5-) | 49/80 (0+/4-) |
| prm | best | pooled | 50% | 48/80 (0+/5-) | 49/80 (0+/4-) |
| v1 | best | olymmath | 30% | 10/30 (4+/2-) | 10/30 (4+/2-) |
| v1 | best | olymmath | 50% | 10/30 (4+/2-) | 10/30 (4+/2-) |
| v1 | best | pooled | 30% | 56/80 (7+/4-) | 56/80 (7+/4-) |
| v1 | best | pooled | 50% | 56/80 (7+/4-) | 56/80 (7+/4-) |
| v1 | sum | olymmath | 30% | 10/30 (4+/2-) | 10/30 (4+/2-) |
| v1 | sum | olymmath | 50% | 10/30 (4+/2-) | 10/30 (4+/2-) |
| v1 | sum | pooled | 30% | 56/80 (7+/4-) | 56/80 (7+/4-) |
| v1 | sum | pooled | 50% | 56/80 (7+/4-) | 56/80 (7+/4-) |

## Commands

```bash
cd D:/my_world/学习/NLP/a6
PYTHONPATH=src ./.venv/Scripts/python.exe scripts/symbolic_grouping_sensitivity.py \
  --out artifacts/extension-scores-n10/symbolic-grouping-sensitivity
```

## Outputs

- `questions.jsonl` — one row per question: baseline/alternative groups, sizes, p1, bucket, unresolved.
- `summary.json` — comparison tables, unresolved counts, method/timeout notes, timing.
- `report.md` — this report.


## Runtime

- total elapsed: 337.97 s
- symbolic comparison time: 337.683 s
- compare_candidates calls: 712 (worker calls 344, cache hits 2644)
- status counts: `{'different': 587, 'equivalent': 125}`
- timeout per comparison: 8.0 s
