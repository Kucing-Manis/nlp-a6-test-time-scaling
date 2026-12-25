# Reproducibility notes

The frozen core and extension results are at commits `484ddba` (freeze) and
`873dd0e` (held-out package and sign-off). Later commits add post-hoc audit
material and raw data for reproducibility; they do not change the frozen code,
configs, predictions, or report tables.

## Included in the repository

- `src/`, `scripts/`, `configs/`, `tests/` — implementation and entrypoints.
- `docs/` — decisions, data schema, protocol documents, task handoffs, and the
  chronological research logs.
- `supplementary/` — post-hoc audit reports plus the complete audit archives
  (scripts, per-question outputs, summaries, and checksums).
- `main.csv`, `repeat.csv` — held-out per-candidate grading labels used by the
  final audit (1500 and 500 rows).
- `artifacts/` — raw runs, local-verifier scores, packets, predictions, and
  intermediate results. Selected files were added explicitly for reproduction.
  The directory remains listed in `.gitignore`, so newly generated outputs under
  `artifacts/` are ignored by default.

## Deliberately not included

- `artifacts/pytest-*` — temporary pytest output directories.
- The two PDFs at the repository root — intermediate files.
- `.env`, `.venv/`, `.workbuddy-ai/` — local secrets, environment, and agent
  scratch (already ignored).

## Entry points for the two post-hoc analyses

1. **BCAV gate and bucket contributions / consistency decomposition**
   - Report: `supplementary/2026-12-24-final-audit/report.md`
   - Log: `docs/research-logs/2026-12-24-bcav-full-consistency.md`
   - Script: `scripts/bcav_full_consistency.py`
   - Complete audit archive (includes `audit_analysis.py`, `extra_checks.py`,
     `compute_m1.py`, `make_deliverables.py`, and the per-question/gate outputs):
     `supplementary/2026-12-24-final-audit/a6-bcav-final-audit-20261224.zip`
2. **Parsed-value vs. symbolic-equivalence grouping sensitivity**
   - Report: `supplementary/2026-12-24-grouping-ablation/report.md`
   - Log: `docs/research-logs/2026-12-23-symbolic-grouping-sensitivity.md`
   - Script: `scripts/symbolic_grouping_sensitivity.py`
   - Complete audit archive (includes `run_ablation.py`, `ablation_core.py`,
     `make_reports.py`, `per-question.csv`, and `reproduce.md`):
     `supplementary/2026-12-24-grouping-ablation/a6-grouping-rule-ablation-20261224.zip`

The reports and logs record the exact commands and expected outputs. The held-out
labels were released only after the frozen evaluation and final report. Future
method changes should use a fresh held-out set rather than tuning on these labels.

To inspect the frozen state exactly, check out commit `873dd0e`; the current
branch also contains the later documentation, audit archives, and reproducibility
data described here.
