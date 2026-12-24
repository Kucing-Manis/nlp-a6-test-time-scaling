# Cost-Efficient Test-Time Scaling for LLM Mathematical Reasoning

This study evaluates how to allocate inference computation for mathematical reasoning. It compares independent sampling, sequential refinement, and verifier-guided selection at fixed budgets, then evaluates **BCAV**, an agreement gate that allocates a verification budget across questions. The study pairs accuracy with standardized API cost, reconstructed latency, and local scorer time.

## Experimental design

All core generation, refinement, and prompted verification used `deepseek-flash` with thinking disabled. The screened benchmarks are late-position AIME and English OlymMATH-Hard. The main held-out evaluation contains 100 AIME and 50 OlymMATH-Hard questions. The independent repeat uses fresh inference on 25 of the same question identities per benchmark. Development used 50 AIME and 10 OlymMATH-Hard questions, with 20 additional eligible OlymMATH-Hard questions added for extension development. [Data and model provenance](docs/data-and-models.md)

| Method | Evaluated allocation |
| --- | --- |
| B1 | First original response |
| M1 | Mathematical-equivalence vote over the first N original candidates, N=1–12 |
| M2 | Sequential refinement from the first original response, total depth D=1–4 |
| M3-V1 and M3-V2 | Prompted outcome and minimum-step verification, N=1–10 |
| V3 and V4 | Two pretrained outcome reward models and one pretrained minimum-step process reward model, N=10 |
| BCAV | Verify a budgeted subset at N=10 using any of the five verifiers. Other questions use the BCAV vote. All four frozen caps are reported. |

Original-pool and M2 trajectory oracles measure headroom using reference grades. Reference answers enter evaluation only. See the [evaluated methodology](docs/methodology.md) for grouping, eligibility, scoring and fallback rules.

## Principal findings

- On main, M2 at D=4 and M1 at N=12 both solved **90/100 AIME** and **29/50 OlymMATH-Hard**. M2 used less standardized known API cost on both. Its reconstructed mean latency was longer on the matched OlymMATH-Hard subset. [Fixed-prefix results](results/data/core-fixed.csv) · [Matched latency](results/data/core-matched-configurations.csv)
- At N=10, prompted V2-Min achieved **29/50** on main OlymMATH-Hard and **15/25** on repeat, versus **27/50** and **11/25** for V1. Across both benchmarks and runs, V2-Min provided 1,902 usable scores on 1,912 eligible slots versus 1,625 for V1. The equal-N main comparisons did not reach the Holm-adjusted significance threshold. [Matched results](results/data/matched-n10-results.csv) · [Prompted coverage](results/data/core-verifier-coverage.csv) · [Paired tests](results/data/core-paired.csv)
- Both pretrained outcome models solved **92/100** on main AIME. On main OlymMATH-Hard, the 0.6B and 1.7B outcome models selected **29/50** and **25/50** correct answers. The pretrained process verifier selected **24/50**. These are system-level comparisons of the evaluated checkpoints and scoring rules. [Local held-out results](results/data/local-ungated-results.csv)
- BCAV reduced simulated verification consumption across the frozen grid. Prompted replay reduced known total API cost by **16.8%–40.2%**, including shared generation. Local replay reduced simulated scorer calls by **64%–96%**. Accuracy changes varied by verifier and cohort. The original BCAV analysis found no significant adjusted contrasts and did not establish equivalence or noninferiority. [Complete grid](results/data/bcav-complete-grid.csv) · [Paired tests](results/data/bcav-paired.csv)

## Repository structure and reproduction

| Location | Contents |
| --- | --- |
| [src/tts/](src/tts/) and [scripts/](scripts/) | Experiment, grading, and saved-score replay entry points |
| [configs/](configs/) | Frozen local verifier settings |
| [docs/](docs/) | Methodology clarification, provenance, schemas, and historical freeze records |
| [results/](results/) | Reviewed aggregate CSV and JSON, provenance, metric definitions, and verification instructions |
| [tests/](tests/) | Offline regression tests with synthetic or mocked inputs |

## Reproduce the paper from aggregates

Use Python 3.12 from the repository root. The checks and table use the standard library. Figure rendering uses the [reviewed plotting requirements](scripts/reproduce/requirements.txt). These steps use only the [committed results](results/README.md) and plotting code. They require no model weights, API credentials, GPU, or private experiment data. Installing dependencies requires package access or a local wheel cache.

### Environment setup

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Linux or macOS:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
```

### Aggregate verification and manuscript outputs

```text
python results/verify.py
python scripts/reproduce/main_table.py
python -m pip install -r scripts/reproduce/requirements.txt
python scripts/reproduce/render_manuscript.py
python scripts/reproduce/render.py
python scripts/reproduce/render_compact.py
```

The verifier checks 40 payloads and 5,025 rows across 38 tables. The table command writes the matched N=10 accuracy comparison to `artifacts/reproduction/matched-n10.md`. The three figure commands write the main layouts, original publication layouts and compact appendix layouts under `artifacts/reproduction/{manuscript,figures,compact}/`. See the [reproduction guide](docs/reproduction.md) for figure provenance and [data acquisition](docs/data-and-models.md) for the limits of exact historical replay.

### Offline regression tests

For development and the offline suite, install the project and test dependencies into the activated environment. The tests use synthetic inputs and mocks. Use the dedicated Windows procedure below when running in the sandbox.

```text
python -m pip install -e ".[dev]"
python -m pytest -p no:cacheprovider
```

### Windows workspace-write sandbox

Run pytest directly in the workspace PowerShell session with the cache disabled and a fresh temporary path:

```powershell
$testTemp = "artifacts/pytest-$(New-Guid)"
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=$testTemp
```
