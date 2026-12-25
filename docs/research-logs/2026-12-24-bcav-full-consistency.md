# 2026-12-24 — BCAV vs full-verification accuracy decomposition (Dev; Main/Repeat blocked on labels)

## Objective

Verify on Dev, Main and Repeat whether the BCAV vs full-verification accuracy difference is fully
explained by the selection change on the non-triggered questions:

```text
C_BCAV - C_Full = N_breaks^non-triggered - N_fixes^non-triggered
```

Task: `docs/extension-bcav-full-consistency-task.md`. Diagnostic only; offline; zero API. Frozen
rules, configs, docs, scores, predictions and labels were not modified.

## Work and evidence

- New script: `scripts/bcav_full_consistency.py` (reads frozen dev artefacts and sanitized held-out
  packets/scores/predictions; writes only under `artifacts/bcav-full-consistency/`).
- Outputs: `artifacts/bcav-full-consistency/{details.jsonl,summary.json,report.md}`.
  `details.jsonl` has 2,240 rows (Dev 640 complete; Main 1,200 and Repeat 400 selection-only with
  null correctness and `label_status: blocked_missing_labels`).
- Definitions fixed before computing: frozen parsed-value groups (`v3_combos_symbolic.parsed_groups`
  / `run_heldout_blind` parse cache; not the alternative symbolic-equivalence grouping, not the
  team's core vote grouping); majority vote with frozen tie-break; triggered set T = frozen
  per-benchmark G-only verified set at f = 5/10/30/50%; V1/V2 frozen candidate-level selection with
  missing-score fallback (missing is not zero); Full = the same selection on every question with no
  gate and no cost cap (paper Table 2 "Full verification at matched N=10"; development all-gate).
  fix = vote wrong and verifier correct; break = vote correct and verifier wrong; net = fixes - breaks.
- Baseline reproduction:
  - `scripts/phase3_gate_per_benchmark.py` run to a temp directory: acceptance 54/54 PASS; JSON
    sha256 `04bf4dea…` and markdown sha256 `57328bd8…` byte-identical to the frozen files. Dev
    trigger sets 12/12, V1/V2 BCAV cells 24/24, V1/V2 all-gate cells 6/6 match the frozen tables.
  - `scripts/run_heldout_blind.py` run to a temp directory: main/repeat predictions and summaries
    byte-identical to `artifacts/held-out/predictions/run1` (`b8972fe6…` / `9ea333e1…` and
    `3309b519…` / `332be64d…`); trigger sets 12/12 each; V1/V2 selections vs frozen predictions
    1,200 main + 400 repeat rows, 0 mismatches.
- Determinism: two consecutive script runs produced byte-identical outputs
  (`details.jsonl` `15c7ac71…`, `summary.json` `970689de…`, `report.md` `dd96e55f…`).
- Main/Repeat labels are **not in the repository**. Searched documented grading locations under
  `artifacts/held-out/` (no `grading/` or `labels/` directories, no cohort grading files); held-out
  packets/scores are sanitized, predictions contain selection only, summaries state "No correctness
  labels or per-question grades", manifest has no label fields, and the team review PDF is
  aggregate-only. No labels were inferred from those files.

## Experimental setup

- **Data** — Dev: 80 questions (AIME 50, OlymMATH 30), N=10 prefix. Main: 150 (100 AIME + 50
  OlymMATH-Hard), N=10 prefix 1,500 candidates. Repeat: 50 (25 + 25), N=10 prefix 500 candidates.
- **Method** — saved-score replay; V1/V2 prompted judges; frozen per-benchmark G-only gate
  (buckets tie + near, cap `m_b = ceil(f * Q_b / 100)`, order `(p1, question_id)`); fractions
  5/10/30/50%; per-benchmark and pooled scopes.
- **Reproducibility** — `PYTHONPATH=src ./.venv/Scripts/python.exe scripts/bcav_full_consistency.py
  --out artifacts/bcav-full-consistency`; branch `extension/local-verifiers`, HEAD `873dd0e`,
  frozen commit `484ddba`.
- **Measurement conditions** — offline CPU analysis, zero verifier/API calls; frozen config SHA-256
  unchanged (`e849f1f6…`, `3124556d…`, `6ff9efe4…`).

## Results and findings

### Dev (labels available): 24/24 cells PASS, 0 identity violations

For every V1/V2 cell (per benchmark and pooled, f = 5/10/30/50%), `LHS == RHS`; 640 rows checked,
on every triggered row BCAV and Full selected the same answer, and on every non-triggered row BCAV
selected the vote answer. Full-verification baselines: V1/V2 pooled 58/80 (V1 10+/5-, V2 7+/2-);
AIME 45/50 each; OlymMATH 13/30 each.

V1 pooled: `C_BCAV` 54/56/56/56 at 5/10/30/50% vs `C_Full` 58; LHS -4/-2/-2/-2; non-triggered
fixes 7/5/3/3, breaks 3/3/1/1, net 4/2/2/2; triggered fixes/breaks 3/2, 5/2, 7/4, 7/4.
V2 pooled: `C_BCAV` 55/57/56/56 vs 58; LHS -3/-1/-2/-2; non-triggered fixes 5/3/3/3, breaks
2/2/1/1, net 3/1/2/2; triggered fixes/breaks 2/0, 4/0, 4/1, 4/1.

### Main and Repeat: BLOCKED on missing labels

Trigger sets, frozen predictions and selection identity reproduce (main 1,200 rows, repeat 400 rows,
0 selection-identity violations; V1/V2 availability 150/150 and 50/50; fallback verified questions
0 at all fractions). Accuracy counts and the accuracy identity are **not evaluated** because the
core author's per-question/per-candidate grading file for main and repeat is absent.

Exact missing input: one grading version for main (150 questions) and repeat (50 questions) covering
both BCAV and Full selections for V1 and V2, either per-candidate (`candidate_id`, `question_id`,
`candidate_index`, `correct` for all 1,500 + 500 N=10 candidates; group correctness =
`any(correct)` in the parsed-value group) or per-question (`question_id`, `vote_correct`,
`v1_correct`, `v2_correct`). Because fallback is 0 everywhere and selection identity holds, every
BCAV answer is one of these three answers, so either schema covers BCAV and Full at all fractions.
Labels must use the frozen parsed-value grouping.

## Limitations and open questions

- Main/Repeat accuracy decomposition cannot be completed until the core author returns the grading
  file; do not substitute aggregate tables, the PDF, or prediction files.
- Development is in-sample and small (80 questions); results are diagnostic, not a significance claim.
- The team review PDF's Table 2 defines "Full verification at matched N=10" as ungated verification
  of every question; that definition is stated and used consistently, but its aggregate numbers
  were not used as labels.

## Next steps

- Obtain the core author's grading file for main/repeat (per-candidate or per-question, frozen
  grouping), place it at a path accepted by `--main-labels` / `--repeat-labels` (or
  `artifacts/held-out/grading/<cohort>/candidate-evaluations.jsonl`), and rerun
  `scripts/bcav_full_consistency.py`. The script already supports both schemas and will fill the
  blocked cells.
