# 2026-12-23 — Parsed-value vs symbolic-equivalence answer grouping (dev N=10 sensitivity)

## Objective

Measure how much the frozen parsed-value answer grouping (`repr(parsed.value)`) differs from a
reference-free symbolic-equivalence grouping on dev N=10, and how that affects group sizes,
`p1`, tie/near buckets, eligible questions, verified sets, and the frozen per-benchmark G-only
gate selection. Diagnostic only: no frozen rule, config, document, held-out file, prediction,
or existing dev result was changed.

## Work and evidence

New script: `scripts/symbolic_grouping_sensitivity.py` (only new code file).
New outputs: `artifacts/extension-scores-n10/symbolic-grouping-sensitivity/`
(`questions.jsonl`, `summary.json`, `report.md`).

- **Baseline reproduction (exact, PASS).** Frozen parsed caches `aime-n10` / `olym-n10` and
  the frozen gate were used. Recomputed gate equals
  `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b-v4min-v1v2candidate.json`;
  all 120/120 G-only accuracy cells (5 verifiers × best/sum × aime/olymmath/pooled ×
  5/10/30/50%) match the frozen JSON.
  - Q_b = 50 AIME / 30 OlymMATH (80 total), N=10.
  - Buckets pooled: unanimous 20, tie 6, near 11, clear 43
    (AIME 19/2/6/23; OlymMATH 1/4/5/20).
  - Eligible: AIME 8, OlymMATH 9 (17 pooled).
  - Verified: f=5% 3 AIME + 2 OlymMATH (5); f=10% 5 + 3 (8); f=30% 8 + 9 (17);
    f=50% 8 + 9 (17), matching the frozen JSON.
- **AIME control (PASS).** The same complete-link algorithm was run on AIME; its partition
  equals the baseline partition on all 50 questions; signals, `p1`, bucket and vote
  correctness are identical.
- **Alternative OlymMATH grouping.** Complete-link in ascending `candidate_index` with
  `tts.answer_evaluation.compare_candidates(bidirectional=True, timeout_seconds=8.0)`;
  joins only if equivalent to every member; multiple matches record an ambiguity and choose
  the earliest; unparsed stay `bad:<candidate_id>`; `evaluator_error`/`timeout` would be
  recorded as unresolved, never coerced into equivalent/different. **0 unresolved
  comparisons, 0 unresolved questions, 0 ambiguities, 0 split baseline groups.**
  - 712 comparisons (344 math-worker calls, 2644 cache hits); statuses: 587 `different`,
    125 `equivalent`; timeout 8.0 s.
  - 7 merged alternative groups across 6 OlymMATH questions:
    - `OlymMATH-HARD-18-EN`: `-\frac{4\sqrt{3}}{3}` + `-\frac{4}{\sqrt{3}}` (indices 2,5,10)
    - `OlymMATH-HARD-20-EN`: `3 \cdot 2^{4043}` + `3 \times 2^{4043}` (3,8);
      `3 \cdot 2^{2023}` + `6 \cdot 2^{2022}` (4,6,9)
    - `OlymMATH-HARD-52-EN`: `\frac{7\sqrt{2}}{4}` + `\frac{7}{2\sqrt{2}}`
      (2,3,4,5,8,9,10)
    - `OlymMATH-HARD-58-EN`: `21.5` + `\frac{43}{2}` (5,8)
    - `OlymMATH-HARD-60-EN`: `\frac{\sqrt{15}}{3}` + `\sqrt{\frac{5}{3}}` (3,5,6,9,10)
    - `OlymMATH-HARD-9-EN`: `3^{1/4}` + `\sqrt[4]{3}` (1,2,3,4,5,6,7,10)
- **Bucket changes.** Only one question changes bucket:
  `olymmath-hard:OlymMATH-HARD-60-EN` near (p1 0.4) → clear (p1 0.5). OlymMATH near 5→4,
  clear 20→21; pooled near 11→10, clear 43→44; unanimous and tie unchanged; AIME unchanged.
- **Eligible sets.** AIME 8 unchanged. OlymMATH 9→8, removed
  `olymmath-hard:OlymMATH-HARD-60-EN`, no additions. Eligible order changes:
  `OlymMATH-HARD-48-EN` moves before `OlymMATH-HARD-20-EN` because 20's p1 rises 0.2→0.3
  while 48 stays 0.2. The other 7 OlymMATH eligible IDs keep their relative order.
- **Verified sets.** AIME unchanged at all f. OlymMATH and pooled unchanged at f=5% (2 / 5)
  and f=10% (3 / 8); at f=30% and f=50% OlymMATH 9→8 and pooled 17→16, removing
  `OlymMATH-HARD-60-EN`; no additions.
- **`p1` / order changes.** Six OlymMATH questions change group sizes (only one changes p1
  bucket): 18-EN 7/2/3→7/3/2 (p1 0.7 unchanged), 20-EN 2/1/9→3/2/7 (p1 0.2→0.3),
  52-EN 5/2/5→7/1/4 (0.5→0.7), 58-EN 5/3/4→5/3/3 (0.5 unchanged), 60-EN 4/3/4→5/3/3
  (0.4→0.5), 9-EN 5/3/4→8/1/3 (0.5→0.8). OlymMATH rank order changes for 21/30 questions;
  AIME rank order unchanged.
- **Gate accuracy diagnostic.** 24/120 G-only cells differ in at least one of
  `correct/questions/fixes/breaks/changed`. Many differ only in the `changed` switch count
  (e.g. ORM 1.7B OlymMATH 5% switches 2→1 with accuracy 7/30 unchanged; V1 30% switches
  8→7 with accuracy 10/30 unchanged). Accuracy itself changes only for PRM best on
  OlymMATH 30/50% (5/30→6/30, pooled 48/80→49/80, breaks 3→2 / 5→4). ORM 0.6B cells are
  unchanged. Full rows are in `summary.json` under `gate_accuracy`.

## Experimental setup

- **Data** — dev N=10 only: `artifacts/extension-scores-n10/labels/{aime,olymmath}/candidate-evaluations.jsonl`
  (80 questions, 800 candidates); frozen parsed caches `artifacts/v3-orm/parsed/{aime-n10,olym-n10}.json`.
- **Model and configuration** — no model calls; offline analysis. Frozen verifier score
  sources as used by the frozen gate (ORM exports under `artifacts/extension-scores-n10/`,
  V4-min exports under `artifacts/extension-scores-n10-v4min/`, prompted V1/V2 under
  `artifacts/extension-scores-n10/prompted/`). No API, no GPU, no held-out access.
- **Method and budget** — baseline `parsed_groups`; alternative complete-link
  `compare_candidates(bidirectional=True)` at timeout 8.0 s; frozen per-benchmark G-only
  gate (tie+near, `m_b=ceil(f*Q_b/100)`, order `(p1, question_id)`, f=5/10/30/50%,
  V4 min, V1/V2 candidate-level, denominators 50/30/80). Labels are a scorecard only.
- **Reproducibility** — branch `extension/local-verifiers`, HEAD `873dd0e`; command:
  `PYTHONPATH=src ./.venv/Scripts/python.exe scripts/symbolic_grouping_sensitivity.py --out artifacts/extension-scores-n10/symbolic-grouping-sensitivity`.
  Run twice (second output to a temporary workspace directory).
- **Measurement conditions** — Windows, Python 3.12.14 `.venv`, symbolic worker timeout
  8.0 s per comparison, no retries; cache is the in-run pair cache only.

## Results and findings

- Run 1: 337.97 s (comparison 337.683 s); Run 2: 354.666 s (comparison 354.384 s).
- Determinism (two runs): `questions.jsonl` byte-identical
  (`5dff33b30e4853f0162f4de37d30ae19227139c5157e43fadeb9e08b197a2198`);
  `summary.json` identical after removing `timing` (canonical SHA-256
  `34847139261ec7189d9b9811c62c2fa5bc50a33c04299a770278606ccf657611`; raw run1
  `0ca7b817b3c3f6e0419425a3661aa92149623e3b8824e727d13cdb1fb1d724de`, run2
  `1ed32352438d9da56a34250f879ff6baddefcea52a60252cbf4ffc3f262f9134`);
  `report.md` body identical before the runtime section (SHA-256
  `c090e535aa49f0bb2ede07b4510415b2ad605ed8f811c765e49fbe6e0b0c3497`; raw run1
  `b7e848963d751c1b42d60478af0d24170310a4e498f74d60e3faa3764fb2b1ba`).
- Conclusion: on dev OlymMATH N=10, symbolic equivalence merges 7 answer groups across 6
  questions, flips one question out of `near` (`OlymMATH-HARD-60-EN`), removes it from the
  eligible set and from the 30%/50% verified sets, and leaves AIME completely unchanged.
  The frozen gate selection at 5%/10% and the eligible sets/verified sets for AIME are
  robust; the main sensitivity is that one near-bucket question and the PRM diagnostic
  accuracy at 30%/50%.

## Limitations and open questions

- Pairwise symbolic comparison with Math-Verify can miss equivalences and is not guaranteed
  transitive; complete-link + earliest-group tie-break is a documented heuristic, not a
  canonicalization rule. No ambiguities or unresolved comparisons occurred in this run, but
  that does not guarantee equivalence-class consistency in general.
- The alternative grouping is a diagnostic only; it is not promoted as the frozen rule and
  must not be used to retune configs or the main dev table.
- Held-out data was not opened; no held-out claim is made.

## Next steps

- Keep the frozen parsed-value rule and the frozen dev table unchanged. If the symbolic
  grouping is ever considered for promotion, it would require a separate owner decision and
  held-out protocol; here it is only a sensitivity report for the owner.
