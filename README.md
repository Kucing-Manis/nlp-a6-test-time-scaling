# NLP A6 — Test-Time Scaling

NLP final project investigating how test-time scaling strategies trade off mathematical reasoning accuracy, inference latency, and monetary cost.

## Research scope

We compare single chain-of-thought generation, self-consistency, iterative refinement, and verifier-guided selection on a common mathematical reasoning benchmark. Oracle Best-of-N provides an evaluation reference for candidate-based methods. Hybrid strategies and pretrained verifiers are conditional extensions.

## Status

Development and pilot phase. Benchmark, model settings, scaling configurations, and final evaluation protocols are subject to pilot results and team review. No experimental results are reported yet.

## Documentation

- [Research decisions](docs/decisions.md) — working experimental design and pending decisions.
- [Literature](docs/literature.md) — related work and technical references.
- [Research logs](docs/research-logs/README.md) — milestones, experiments, and findings.

Implementation and reproduction instructions will be added once the evaluation harness is available.

## Development setup

From the repository root in PowerShell with Python 3.12:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
```

The smoke test runs without API credentials.
