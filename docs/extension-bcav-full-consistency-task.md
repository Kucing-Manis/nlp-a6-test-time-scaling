# Task: Verify BCAV vs full-verification accuracy decomposition on Dev / Main / Repeat

Repo: `D:\my_world\学习\NLP\a6`, branch `extension/local-verifiers`, HEAD `873dd0e`.
Offline, zero API. Diagnostic only. **Do not modify** frozen rules, configs, docs, scores,
predictions, labels or existing results.

## Goal

On Dev, Main and Repeat, use the **final frozen** parsed-value answer grouping, candidate
selection and missing-score fallback rules. Split each set/benchmark into gate-triggered and
non-triggered questions. For V1 and V2, count fixes, breaks and net gain relative to pure
vote. Then verify whether the BCAV vs full-verification accuracy difference is fully explained
by the selection change on the non-triggered group:

```text
C_BCAV - C_Full = N_breaks^non-triggered - N_fixes^non-triggered
```

Here `C` is the number of correct questions, and fixes/breaks are relative to pure vote. If the
identity fails, report it as an implementation, baseline or accounting misalignment; do not
adjust the numbers to make it hold.

## Definitions (must be fixed before computing)

- **Frozen grouping:** use the BCAV frozen parsed-value groups exactly as the current frozen
  rule does (`scripts/v3_combos_symbolic.py::parsed_groups` / the frozen dev and held-out
  runners). Do **not** use the alternative symbolic-equivalence groups from
  `artifacts/extension-scores-n10/symbolic-grouping-sensitivity/` for this task, and do not
  substitute the team's "core vote" grouping. If the labels/selection use a different answer
  representation, report the mismatch; do not silently mix groupings.
- **Vote baseline:** majority vote using those frozen groups (vote tie-break as in the frozen
  rule).
- **Gate-triggered group T:** questions the frozen gate actually verifies at fraction
  `f` (frozen G-only, tie+near, per-benchmark cost cap, `(p1, question_id)` ordering).
  **Non-triggered group N:** every other question in the set. Check all frozen
  `f = 5/10/30/50%`, separately per benchmark and pooled.
- **Verifier selection:** for V1 and V2 use the frozen candidate-level rule, including the
  missing-score fallback (no usable pick -> vote; missing score is not zero). Full
  verification applies that same verifier selection rule to **all** questions, with no gate
  and no cost cap. If the existing "Full" definition in the paper is different, state its
  definition in the report and use it consistently; do not mix definitions.
- **Fixes / breaks / net:** for a verifier on a question, fix = vote wrong and verifier
  correct; break = vote correct and verifier wrong; net = fixes - breaks. "Correct" always
  comes from the same labels used for both BCAV and Full. For question q:
  `C_BCAV(q) = vote(q)` if q not in T, `= verifier(q)` if q in T. `C_Full(q) = verifier(q)`
  for every q.
- **Identity per question:** on every triggered question BCAV and Full must have the same
  selected answer; on every non-triggered question BCAV must have the same selected answer as
  the vote. Report any violation by question ID.

## Required inputs / blockers

- **Dev:** labels in
  `artifacts/extension-scores-n10/labels/{aime,olymmath}/candidate-evaluations.jsonl`; frozen
  dev scores and gate outputs under `artifacts/extension-scores-n10/`; frozen dev table in
  `docs/research-logs/2026-12-10-n10-buckets.md` /
  `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b-v4min-v1v2candidate.json`.
- **Main / Repeat:** packets, frozen V1/V2 scores, full local scores and frozen predictions
  under `artifacts/held-out/`. **Per-question correctness labels for Main and Repeat are not
  in the repository** — the core author has them. Use the core author's returned per-question
  (or per-candidate) grading file that covers both BCAV and Full selections. If that file is
  not available, **STOP and report exactly what is missing**; do not infer labels from
  aggregate tables, the team review PDF, or prediction files. The PDF
  `A6 — Final Experimental Results (Team Review).pdf` is an aggregate reference only.
- The same labels must be used for BCAV and Full on a question. Do not use two different
  grading versions.
- Read first: `docs/extension-freeze.md` and `docs/extension-freeze-signoff.md`;
  `scripts/run_heldout_blind.py`; `scripts/phase3_gate_per_benchmark.py`;
  `scripts/phase2_buckets.py`; `scripts/v3_combos_symbolic.py`;
  `docs/research-logs/2026-12-17-heldout-unseal-and-blind-predictions.md`.

## Method

1. **Reproduce existing baselines first.** Reproduce the existing frozen BCAV results for Dev,
   Main and Repeat (and the per-fraction trigger sets). If any reported accuracy or trigger set
   does not reproduce, STOP and report — a baseline mismatch makes the identity check
   meaningless.
2. Build per-question records for each set/benchmark/verifier/fraction with:
   `question_id`, bucket, `p1`, triggered flag, vote answer, BCAV answer, full answer,
   vote correctness, verifier correctness, fix/break flags.
3. Compute per set/benchmark/verifier/fraction: `C_BCAV`, `C_Full`, and on the non-triggered
   group `N_fixes`, `N_breaks`, `N_net`; evaluate
   `LHS = C_BCAV - C_Full` and `RHS = N_breaks - N_fixes`.
   Report `LHS`, `RHS`, difference, PASS/FAIL; also report the same counts for the triggered
   group. Report per benchmark and pooled, both V1 and V2.
4. Check the per-question identity above. If the equation fails, identify the smallest set of
   offending questions and the step (grouping/pick/fallback/labels/accounting) where BCAV and
   Full diverge.

## Outputs

New files only, under `artifacts/bcav-full-consistency/`:
- `details.jsonl` — per-question records described above;
- `summary.json` — all counts and identity results;
- `report.md` — definitions, commands, full result tables, mismatches if any.
A new script may be added under `scripts/`; do not edit frozen scripts. If following repo
convention, add a new research log under `docs/research-logs/`.

## Acceptance

- Existing frozen baseline results reproduce exactly (otherwise STOP).
- Required labels cover every selected answer used for both BCAV and Full.
- The equation and per-question identity are checked for all three sets, both benchmarks,
  both V1 and V2, and all frozen fractions; results include PASS/FAIL and any offending
  question IDs.
- Frozen files, scores, predictions, labels and existing outputs are unchanged; no API calls;
  no new predictions; no change of grouping or gate rules.
- Report exact missing inputs if Main/Repeat labels are unavailable; never fill them in by
  assumption.
