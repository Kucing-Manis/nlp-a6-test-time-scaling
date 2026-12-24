# Reproduction

Run from the repository root with [Python 3.12 setup](../README.md#environment-setup). The aggregate path works from a clean checkout. It uses CPU rendering and saved measurements only. No inference credentials, datasets, reference keys, question-level labels or journals are needed.

## 1. Aggregate integrity

```text
python results/verify.py
```

The standard-library verifier checks the inventory, SHA-256 digests and row counts in [results/data](../results/data/). This checks agreement with the bundled manifest. The [provenance record](../results/data/source-provenance.json) also identifies the authoritative source exports and frozen configuration. Independent verification of the original per-question grading requires the corresponding private evidence.

## 2. Tables and figures from saved aggregates

```text
python scripts/reproduce/main_table.py
python -m pip install -r scripts/reproduce/requirements.txt
python scripts/reproduce/render_manuscript.py
python scripts/reproduce/render.py
python scripts/reproduce/render_compact.py
```

[main_table.py](../scripts/reproduce/main_table.py) writes `artifacts/reproduction/matched-n10.md` using [matched-n10-results.csv](../results/data/matched-n10-results.csv). The table preserves the frozen answer-group tie rule and all four benchmark/cohort panels. It displays correct counts, denominators and percentages. BCAV vote and M1 remain distinct rows. The original-pool oracle uses offline reference grades.

The reviewed renderers share the [base style and export functions](../scripts/reproduce/render.py) and read [results.json](../results/data/results.json). The submission versions change input and output paths, remove owner-side private inventory and PDF inspection dependencies, and preserve the plotting functions. They emit vector PDFs and 350-dpi PNGs. The table and figure commands replace only their named files in the default ignored replay directories. For a separate figure run, pass `--out` with a fresh directory to each renderer.

| Entry point | Directory under `artifacts/reproduction/` | Layouts and source tables |
| --- | --- | --- |
| [render_manuscript.py](../scripts/reproduce/render_manuscript.py) | `manuscript/` | `00-methodology-pipeline` illustrates the [frozen flow](methodology.md). `02-cost-frontiers-compact` uses `core-frontiers`. `06-07-compact-bcav-v2-min` uses `bcav-complete-grid` and `matched-n10-results`. The renderer also exports `plotted-values.json`. |
| [render.py](../scripts/reproduce/render.py) | `figures/` | Ten reviewed base layouts plus a contact sheet. These cover scaling, cost and latency, matched verification, gate budgets and resources, independent repeat and diagnostics. |
| [render_compact.py](../scripts/reproduce/render_compact.py) | `compact/` | `01-compact-accuracy-scaling` uses `fixed-prefix-results`. `06-07-compact-bcav-tradeoff` uses the full BCAV grid and the matched references. |

For comparisons across platforms, compare the saved counts and plotted coordinates first. Font and rendering-library differences can affect exported file bytes. The [plotting requirements](../scripts/reproduce/requirements.txt) pin the direct plotting packages. The quantitative figures use existing data at all frozen settings. Reconstructed latency and simulated gated consumption retain their [original measurement definitions](../results/README.md).

## 3. Exact historical evaluation with restricted inputs

The following is a description of the private workflow. The aggregate bundle supports figure and table reconstruction. Candidate-level replay additionally requires the private experiment store, authorized data access, the matching source versions, and historical paths and software.

- **Core evaluation.** [run_heldout.py](../scripts/run_heldout.py) Stage E grades saved generation, refinement and verifier journals offline. It needs the original run directory, ordered plans, attempts, frozen manifests, question rows, separate references and the evaluated parser environment. Stage E writes evaluation snapshots. For the reported results, use the saved authoritative snapshots. Core aggregate analysis used the private `artifacts/held-out/final-analysis/provenance-v2/analyze.py`.
- **Blind selection and grading.** [run_heldout_blind.py](../scripts/run_heldout_blind.py) uses a sanitized packet and saved scores, with reference grading performed separately. Exact replay needs the historical packet, score files, parser/cache policy, original slot ordering and config digests. The core owner used the private `artifacts/extension-evaluation/evaluate.py` and the subsequent full-local replay to grade and check selections.
- **Historical blockers.** The private BCAV evaluator checks for main and requires the remote-tracking extension branch to resolve to the [approved freeze](extension-freeze.md) at `484ddba`. The later [blind runner](../scripts/run_heldout_blind.py) is at `873dd0e`. The branch-tip check fails in the integrated checkout. The core analyzer also opens historical absolute paths directly, including 464 entries unavailable at the original locations after relocation. The legacy dataset verifier expects the original reference-validation evaluator hashes. An exact audit requires an authorized historical environment with the recorded refs, versions, paths and input digests. These constraints apply to historical replay only.
- **Fresh scoring.** New generations, refinements and prompted judgments require separate approval for paid execution. New local V3/V4 calls require pinned weights, tokenizers, custom model code and GPU dependencies. A new provider run can vary even with the saved settings. Historical latency and cost reconstruction additionally needs the saved timing and usage journals.

The [offline test procedure](../README.md#offline-regression-tests) exercises synthetic and mocked cases independently of the aggregate checks.
