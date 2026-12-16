# 2026-12-09 — Phase 2: structural buckets and the consistency gate frontier

## Objective

Phase 1 finished with every development candidate scored and the acceptance table reproducing the
pilots exactly. Phase 2 answers one question and nothing else: **before spending a verifier call,
can the candidates alone tell us whether the majority vote is trustworthy?** No model is trained,
no answer is generated, and no score is recomputed here. Development data only; the held-out
archive stayed sealed.

The rule under test is the plan's agreement gate: order questions by `p1` (the share of candidates
holding the most frequent parsed answer) and verify the lowest-scoring ones first, because low
agreement is where the vote is most likely to be wrong. The threshold is a rank position, i.e.
chosen by cost, never by accuracy.

## Work and evidence

One new file, nothing else changed:

| File | Purpose |
|---|---|
| `scripts/phase2_buckets.py` | Signals, structural buckets, equal-frequency control, gate frontier, acceptance block |

It reuses the accepted machinery rather than re-deriving it: `parsed_groups`, `attach_scores`,
`group`, `is_correct`, `first_index` and `RULES` from `scripts/v3_combos_symbolic.py`;
`build_pool` and the `min` aggregation from `scripts/v4_combos.py`. Labels are joined by
`candidate_id` only after a decision is made, to score it.

Command, from the repository root:

```powershell
$env:PYTHONPATH = 'src'
.\.venv\Scripts\python.exe scripts\phase2_buckets.py --n 8
```

Output kept in `artifacts/extension-scores/phase2/`: `phase2-buckets.json` (per-question signals
and both decisions, plus every table) and `phase2-buckets.md` (the stdout capture). Two runs produce
byte-identical output; the JSON carries no timestamp and no absolute path.

## Experimental setup

- **Data** — the frozen development pools only. AIME 50 questions, OlymMATH-Hard 10 questions,
  both truncated to **N = 8**, which is what the pools were generated at (AIME has 16 saved slots,
  so 400 of 800 candidates enter). Oracle 49/50 and 8/10 at this N.
- **Verifiers** — `dev-aime-*` / `dev-olymmath-*` exports from phase 1: ORM 0.6B, ORM 1.7B
  (argmax over the `orm` rule), PRM `min` (step minimum). Score coverage is 100% in all six files,
  so no question falls back to the vote.
- **Signals** — `n1`, `n2` (sizes of the largest and second-largest parsed-answer group),
  `p1 = n1 / N`, `margin = (n1 − n2) / N`, `c = parsed / N`, `k` (distinct parsed groups). The
  denominator is every slot at N, so a candidate that fails to parse lowers `p1` and can never be
  voted for; it stays in the accuracy denominator as incorrect.
- **Buckets** — `unanimous` (`p1 == 1`), `tie` (`n1 == n2`), `near` (`n1 − n2 == 1`),
  `clear` (`n1 − n2 ≥ 2`). Equal-frequency control: five equal-count bins ordered by
  `(p1, question_id)`. Frontier: verify the first `m = round(f · Q)` of that same ordering, so the
  sets are nested and the counts exact.
- **Measurement conditions** — offline, CPU only, standard library only. No API call, no GPU, no
  generation, no re-scoring.

## Results and findings

`p1` at N = 8 takes only eight values, and it is heavily tied: on AIME, 21 of 50 questions sit at
`p1 = 1.0` and 8 more at 0.875. That is why the gate is rank-based — a strict `p1 < g` threshold
could not land on the nominal verify fraction.

### Table A — structural buckets

AIME, 50 questions, N = 8, oracle 49/50:

| bucket | questions | oracle | vote | verifier | correct | fixes | breaks |
|---|---:|---:|---:|---|---:|---:|---:|
| unanimous | 21 | 21 | 21 | ORM 0.6B | 21 | 0 | 0 |
| unanimous | 21 | 21 | 21 | ORM 1.7B | 21 | 0 | 0 |
| unanimous | 21 | 21 | 21 | PRM min | 21 | 0 | 0 |
| tie | 6 | 5 | 2 | ORM 0.6B | 2 | 1 | 1 |
| tie | 6 | 5 | 2 | ORM 1.7B | 3 | 1 | 0 |
| tie | 6 | 5 | 2 | PRM min | 1 | 1 | 2 |
| near | 3 | 3 | 2 | ORM 0.6B | 2 | 0 | 0 |
| near | 3 | 3 | 2 | ORM 1.7B | 2 | 0 | 0 |
| near | 3 | 3 | 2 | PRM min | 1 | 0 | 1 |
| clear | 20 | 20 | 20 | ORM 0.6B | 18 | 0 | 2 |
| clear | 20 | 20 | 20 | ORM 1.7B | 19 | 0 | 1 |
| clear | 20 | 20 | 20 | PRM min | 14 | 0 | 6 |
| **total** | **50** | **49** | **45** | ORM 0.6B | **43** | **1** | **3** |
| **total** | **50** | **49** | **45** | ORM 1.7B | **45** | **1** | **1** |
| **total** | **50** | **49** | **45** | PRM min | **37** | **1** | **9** |

OlymMATH, 10 questions, N = 8, oracle 8/10:

| bucket | questions | oracle | vote | verifier | correct | fixes | breaks |
|---|---:|---:|---:|---|---:|---:|---:|
| unanimous | 0 | 0 | 0 | ORM 0.6B | 0 | 0 | 0 |
| unanimous | 0 | 0 | 0 | ORM 1.7B | 0 | 0 | 0 |
| unanimous | 0 | 0 | 0 | PRM min | 0 | 0 | 0 |
| tie | 2 | 2 | 0 | ORM 0.6B | 1 | 1 | 0 |
| tie | 2 | 2 | 0 | ORM 1.7B | 1 | 1 | 0 |
| tie | 2 | 2 | 0 | PRM min | 0 | 0 | 0 |
| near | 1 | 0 | 0 | ORM 0.6B | 0 | 0 | 0 |
| near | 1 | 0 | 0 | ORM 1.7B | 0 | 0 | 0 |
| near | 1 | 0 | 0 | PRM min | 0 | 0 | 0 |
| clear | 7 | 6 | 4 | ORM 0.6B | 3 | 1 | 2 |
| clear | 7 | 6 | 4 | ORM 1.7B | 3 | 0 | 1 |
| clear | 7 | 6 | 4 | PRM min | 2 | 0 | 2 |
| **total** | **10** | **8** | **4** | ORM 0.6B | **4** | **2** | **2** |
| **total** | **10** | **8** | **4** | ORM 1.7B | **4** | **1** | **1** |
| **total** | **10** | **8** | **4** | PRM min | **2** | **0** | **2** |

### Table B — equal-frequency control

AIME, five bins of 10 questions ordered by `(p1, question_id)`:

| bin | p1 range | questions | vote | verifier | correct | fixes | breaks |
|---|---|---:|---:|---|---:|---:|---:|
| bin1 | 0.125–0.500 | 10 | 5 | ORM 0.6B | 5 | 1 | 1 |
| bin1 | 0.125–0.500 | 10 | 5 | ORM 1.7B | 6 | 1 | 0 |
| bin1 | 0.125–0.500 | 10 | 5 | PRM min | 1 | 1 | 5 |
| bin2 | 0.500–0.750 | 10 | 10 | ORM 0.6B | 9 | 0 | 1 |
| bin2 | 0.500–0.750 | 10 | 10 | ORM 1.7B | 10 | 0 | 0 |
| bin2 | 0.500–0.750 | 10 | 10 | PRM min | 7 | 0 | 3 |
| bin3 | 0.750–1.000 | 10 | 10 | ORM 0.6B | 9 | 0 | 1 |
| bin3 | 0.750–1.000 | 10 | 10 | ORM 1.7B | 9 | 0 | 1 |
| bin3 | 0.750–1.000 | 10 | 10 | PRM min | 9 | 0 | 1 |
| bin4 | 1.000–1.000 | 10 | 10 | ORM 0.6B | 10 | 0 | 0 |
| bin4 | 1.000–1.000 | 10 | 10 | ORM 1.7B | 10 | 0 | 0 |
| bin4 | 1.000–1.000 | 10 | 10 | PRM min | 10 | 0 | 0 |
| bin5 | 1.000–1.000 | 10 | 10 | ORM 0.6B | 10 | 0 | 0 |
| bin5 | 1.000–1.000 | 10 | 10 | ORM 1.7B | 10 | 0 | 0 |
| bin5 | 1.000–1.000 | 10 | 10 | PRM min | 10 | 0 | 0 |

OlymMATH, five bins of 2 questions:

| bin | p1 range | questions | vote | verifier | correct | fixes | breaks |
|---|---|---:|---:|---|---:|---:|---:|
| bin1 | 0.250–0.375 | 2 | 0 | ORM 0.6B | 1 | 1 | 0 |
| bin1 | 0.250–0.375 | 2 | 0 | ORM 1.7B | 1 | 1 | 0 |
| bin1 | 0.250–0.375 | 2 | 0 | PRM min | 0 | 0 | 0 |
| bin2 | 0.500–0.500 | 2 | 1 | ORM 0.6B | 0 | 0 | 1 |
| bin2 | 0.500–0.500 | 2 | 1 | ORM 1.7B | 0 | 0 | 1 |
| bin2 | 0.500–0.500 | 2 | 1 | PRM min | 0 | 0 | 1 |
| bin3 | 0.500–0.625 | 2 | 0 | ORM 0.6B | 0 | 0 | 0 |
| bin3 | 0.500–0.625 | 2 | 0 | ORM 1.7B | 0 | 0 | 0 |
| bin3 | 0.500–0.625 | 2 | 0 | PRM min | 0 | 0 | 0 |
| bin4 | 0.750–0.750 | 2 | 1 | ORM 0.6B | 2 | 1 | 0 |
| bin4 | 0.750–0.750 | 2 | 1 | ORM 1.7B | 1 | 0 | 0 |
| bin4 | 0.750–0.750 | 2 | 1 | PRM min | 1 | 0 | 0 |
| bin5 | 0.875–0.875 | 2 | 2 | ORM 0.6B | 1 | 0 | 1 |
| bin5 | 0.875–0.875 | 2 | 2 | ORM 1.7B | 2 | 0 | 0 |
| bin5 | 0.875–0.875 | 2 | 2 | PRM min | 1 | 0 | 1 |

### Table C — gate frontier

Rule: take the vote, but for a verified question replace the answer with the verifier's. `g` is the
largest `p1` in the verified set; coverage is the share of verified slots carrying a usable score
(100% everywhere here, so it is omitted from the AIME table for width and reported per row in the
JSON).

AIME, 50 questions:

| verify | m | g | ORM 0.6B | ORM 1.7B | PRM min |
|---|---:|---:|---:|---:|---:|
| 0% | 0 | — | 45/50 | 45/50 | 45/50 |
| 30% | 15 | 0.625 | 44/50 (−1) | 46/50 (+1) | 40/50 (−5) |
| 50% | 25 | 0.875 | 44/50 (−1) | 46/50 (+1) | 38/50 (−7) |
| 70% | 35 | 1.000 | 43/50 (−2) | 45/50 (0) | 37/50 (−8) |
| 100% | 50 | 1.000 | 43/50 (−2) | 45/50 (0) | 37/50 (−8) |

OlymMATH, 10 questions:

| verify | m | g | ORM 0.6B | ORM 1.7B | PRM min |
|---|---:|---:|---:|---:|---:|
| 0% | 0 | — | 4/10 | 4/10 | 4/10 |
| 30% | 3 | 0.500 | 5/10 (+1) | 5/10 (+1) | 4/10 (0) |
| 50% | 5 | 0.500 | 4/10 (0) | 4/10 (0) | 3/10 (−1) |
| 70% | 7 | 0.750 | 5/10 (+1) | 4/10 (0) | 3/10 (−1) |
| 100% | 10 | 0.875 | 4/10 (0) | 4/10 (0) | 2/10 (−2) |

### Acceptance

Verbatim from the run, all seventeen rows PASS:

## Acceptance — agreement with the accepted phase-1 pipeline

| check | got | expected | result |
|---|---|---|---|
| AIME N=8, vote accuracy | 45 | 45 | PASS |
| AIME N=8, ORM 0.6B verifier-only | 43 | 43 | PASS |
| AIME N=8, ORM 1.7B verifier-only | 45 | 45 | PASS |
| OlymMATH N=8, vote accuracy | 4 | 4 | PASS |
| OlymMATH N=8, ORM 0.6B verifier-only | 4 | 4 | PASS |
| OlymMATH N=8, ORM 1.7B verifier-only | 4 | 4 | PASS |
| OlymMATH N=8, PRM min verifier-only | 2 | 2 | PASS |
| bucket question counts sum (AIME) | 50 | 50 | PASS |
| bucket question counts sum (OlymMATH) | 10 | 10 | PASS |
| equal-frequency bin counts (AIME) | 10, 10, 10, 10, 10 | 10, 10, 10, 10, 10 | PASS |
| equal-frequency bin counts (OlymMATH) | 2, 2, 2, 2, 2 | 2, 2, 2, 2, 2 | PASS |
| frontier verify counts (AIME) | 0, 15, 25, 35, 50 | 0, 15, 25, 35, 50 | PASS |
| frontier verify counts (OlymMATH) | 0, 3, 5, 7, 10 | 0, 3, 5, 7, 10 | PASS |
| frontier at 0% equals the vote (AIME) | 45, 45, 45 | 45, 45, 45 | PASS |
| frontier at 100% equals verifier-only (AIME) | 43, 45, 37 | 43, 45, 37 | PASS |
| frontier at 0% equals the vote (OlymMATH) | 4, 4, 4 | 4, 4, 4 | PASS |
| frontier at 100% equals verifier-only (OlymMATH) | 4, 4, 2 | 4, 4, 2 | PASS |

AIME PRM has no accepted phase-1 reference row: those numbers are exploratory.

RESULT: PASS - every acceptance row reproduces the phase-1 table exactly.

### Does the consistency signal help?

As a **cost** signal it works, and as an **accuracy** signal it does not. The `unanimous` bucket is
the clean part: 21 of 50 AIME questions where every parsed answer agrees, vote 21/21, oracle 21/21,
and all three verifiers also 21/21 with **0 fixes and 0 breaks** — verification there cannot pay
for itself, and the gate excludes all 21 at any fraction below 70%. The `clear` bucket is the
opposite and is the real finding: 20 AIME questions with vote 20/20 and oracle 20/20, i.e. **zero
headroom**, yet that is where every break is made — 0.6B 0 fixes / 2 breaks, 1.7B 0/1, PRM 0/6.
All four questions of AIME's headroom (oracle 49 vs vote 45) live in `tie` (6 questions, vote 2,
oracle 5) and `near` (3, vote 2, oracle 3), so a perfect structural gate would verify 9 of 50
questions — 18% — and the 30% rank cut already covers all 9; the extra 6 calls it spends are on
`clear` questions, which is exactly why 0.6B *loses* a question at 30% (44/50) despite one fix
there. Fixes never exceed breaks for any verifier on either pool (AIME 1/3, 1/1, 1/9; OlymMATH
2/2, 1/1, 0/2), and the only bucket where any verifier is net positive is `tie`: AIME 1.7B
1 fix / 0 breaks, both ORMs on OlymMATH 1/0 — a one-question edge on 6 and 2 questions, which under
"both rules equally good" occurs by chance 50% of the time. So the honest reading is: `p1` tells us
where *not* to spend (the unanimous half of AIME, and the `clear` bucket where the vote is already
perfect), it does not identify a subset where verification earns its call, and the 46/50 peak of
the 1.7B at 30–50% verify is one question, not a result.

## Limitations and open questions

- 60 development questions, 50 of them AIME. Every fix/break statement here rests on 1–9 questions.
  No confidence interval is claimed; the frontier's non-monotonicity is a two-question denominator
  artefact as much as a property of the gate.
- AIME is evaluated at N = 8 of its 16 saved slots, so the held-out N = 10 is not the N these
  thresholds were calibrated at. `p1` is biased upward more strongly at small N, which is the
  documented reason to align development and held-out at N = 10 before freezing `g`.
- The `clear` bucket conflates "large lead, few groups" with "large lead, many groups"; `k` is in
  the JSON but was not used as a cut here, and `c < 1` on 7 AIME questions was likewise left
  descriptive.
- OlymMATH has no `unanimous` question at all and its equal-frequency bins hold 2 questions each,
  so Table B for that pool is not informative — it is reported for completeness, not for inference.
- AIME PRM (`min`) is exploratory: no accepted phase-1 row exists for it, and it loses 8 questions
  at full verification, consistent with the length/step-count confound already recorded in
  `2026-12-08-local-verifier-pilots.md`.
- Nothing was tuned. If a number had disagreed with §5 of the task document the run would have
  stopped; it did not.

## Next steps

- Freeze the gate as a **cost** device, not an accuracy device: `unanimous` never verified, and
  verification restricted to `tie`/`near` rather than a flat rank fraction, since that is the only
  region holding headroom on AIME. Decide with the core owner whether a 9/50 (18%) call budget is
  worth the one-question edge it buys.
- Re-run at N = 10 once the extended pool exists (`--n 10` needs no code change; the acceptance
  block self-skips because it is stated at N = 8) and recalibrate `g` there before the freeze.
- Phase 3 owns the remaining question this entry cannot answer: whether `τ` adds anything over the
  gate, and whether score-sum beats best-candidate as the aggregation.
