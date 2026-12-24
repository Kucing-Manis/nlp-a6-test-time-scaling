# Reproduction

## Reviewed aggregates

Use Python 3.12 from the repository root. The result verifier uses the standard library, the [checksums](../results/data/SHA256SUMS.json), and the [provenance record](../results/data/source-provenance.json). It checks the bundle inventory, file bytes, and aggregate row counts without accessing experiment inputs or running models.

```text
python results/verify.py
```

The existing figure workflow stays with the manuscript package. In the private checkout, its reviewed base renderer can consume the identical tracked-candidate aggregate JSON. Use a fresh output directory. For the manuscript layouts, consult `artifacts/paper-publication/manuscript-ready/FIGURE_NOTES.md`. Figure selection, approved exports, and renderer packaging are managed with the manuscript.

```text
python -m pip install -r artifacts/paper-publication/requirements.txt
python artifacts/paper-publication/scripts/render.py --data results/data/results.json --out artifacts/paper-figure-replay
```

## Private experiment replay

Exact reconstruction of candidate-level choices, paired resampling, and journal-derived resources requires the authorized private inputs and corresponding source revision. With the matching saved experiment and datasets available, run offline Stage E for each cohort. The core analysis replay consumes the saved Stage E snapshots. Historical manifests can contain absolute paths and distinguish Git blob bytes from working-tree bytes. Use the recorded paths or the existing private relocation procedure, and retain the original manifests.

```text
python scripts/run_heldout.py run <existing-run-dir> --cohort main --stage E --offline
python scripts/run_heldout.py run <existing-run-dir> --cohort repeat --stage E --offline
python artifacts/held-out/final-analysis/provenance-v2/analyze.py <new-ignored-output-dir>
python artifacts/extension-evaluation/evaluate.py <new-ignored-output-dir>
```

The blind runner reads a reference-free packet and saved scores. It writes new predictions, with reference grading performed separately. Use a fresh output directory. The full-local replay guide is under `artifacts/extension-evaluation/local-verifiers-full-484ddba/REPRODUCE.md`.

```text
python scripts/run_heldout_blind.py --held-out-root <sanitized-packet-root> --local-scores-root <saved-score-root> --out-root <new-ignored-output-dir> --cohort all
```

## Execution boundaries

The [project metadata](../pyproject.toml) declares the core and test dependencies. The offline suite uses mock or synthetic inputs and requires no credentials. Follow the [workspace test procedure](../README.md#windows-workspace-write-sandbox) on Windows.

A fresh provider run requires authorized data access and a separately approved API budget. Stages A–D in the core runner make requests only when invoked with `--live`. Scoring new local packets uses [export_scores.py](../scripts/export_scores.py) with the frozen configurations and an appropriate CUDA environment. Replaying the saved score archive requires neither fresh provider requests nor GPU scoring.
