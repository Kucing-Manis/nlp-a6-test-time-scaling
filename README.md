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
- [Experimental data schema](docs/data-schema.md) — request records, token usage, and JSONL logging.

Implementation and reproduction instructions will be added once the evaluation harness is available.

## Development setup

From the repository root in PowerShell with Python 3.12:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
```

The full test suite runs offline without API credentials.

### Windows workspace-write sandbox

Run directly in the existing sandbox PowerShell session. Disable the pytest cache and use a new ignored temporary directory for each run.

```powershell
New-Item -ItemType Directory -Path .\artifacts -Force | Out-Null
$testTemp = "artifacts/pytest-$(New-Guid)"
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=$testTemp
```

## DeepSeek request client

Use `tts.deepseek.DeepSeekClient` as an async context manager with a `tts.jsonl.JSONLWriter`. Pass a `CompletionRequest` and text `Message` objects from `tts.request_schema` to `await client.complete(request)`. The client logs each attempt and returns the ordered attempts and terminal result. For real requests, supply `DEEPSEEK_API_KEY` through the environment and use a new log path under `artifacts/`. Set `load_env_file=True` only to opt in to loading the repository's `.env`.

Real requests use `https://api.deepseek.com` or its `/v1` Chat Completions base path, with or without a trailing slash. The HTTP client has redirects disabled. [DeepSeek quickstart](https://api-docs.deepseek.com/) · [DeepSeek `/v1` integration example](https://api-docs.deepseek.com/quick_start/agent_integrations/workbuddy/)

This milestone implements non-streaming requests, retries, timing, usage capture, and local logging. Benchmark evaluation, method orchestration, and monetary cost accounting are future work.

### Manual DeepSeek smoke test

After review, run from the repository root with `DEEPSEEK_API_KEY` configured in the ignored `.env` file.

```powershell
.\.venv\Scripts\python.exe .\scripts\smoke_test_deepseek.py --live
```

`--live` makes one paid DeepSeek API request with no retries. Without the flag, the script prints instructions and exits. Each live invocation uses a fresh directory under `artifacts/smoke-tests/` and reports the path to `requests.jsonl`. The exit code reflects API success or failure. Inspect the generated answer in the summary.
