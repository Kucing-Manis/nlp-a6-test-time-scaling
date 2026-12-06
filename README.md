# NLP A6 — Test-Time Scaling

NLP final project investigating how test-time scaling strategies trade off mathematical reasoning accuracy, inference latency, and monetary cost.

## Research scope

We compare single chain-of-thought generation, self-consistency, iterative refinement, and verifier-guided selection on a common mathematical reasoning benchmark. Oracle Best-of-N provides an evaluation reference for candidate-based methods. Hybrid strategies and pretrained verifiers are conditional extensions.

## Status

Development pilots are complete for B1, M1, M2, M3-V1 and M3-V2 using DeepSeek Flash in non-thinking mode with late-position AIME and OlymMATH-Hard. The core held-out datasets and protocol are frozen locally. Paid execution requires a separate authorization for each stage and cohort. Optional pretrained verifiers and adaptive comparative verification can proceed independently on development data. [Benchmark-selection milestone](docs/research-logs/2026-12-01-experimental-foundation-and-benchmark-selection.md)

## Documentation

- [Research decisions](docs/decisions.md) — working experimental design and pending decisions.
- [Literature](docs/literature.md) — related work and technical references.
- [Research logs](docs/research-logs/README.md) — milestones, experiments, and findings.
- [Experimental data schema](docs/data-schema.md) — request records, token usage, and JSONL logging.

- [Team handoff](docs/TEAM_HANDOFF.md) — core experiment priorities, development evidence and artifact requirements.
- [Extension workflow](docs/EXTENSION_WORKFLOW.md) — independent development and held-out isolation.

Development replay requires the matching local development artifacts. The held-out runner requires the private freeze under `artifacts/held-out/data/` and the local resource forecast under `artifacts/held-out-planning/`.

## Core held-out pipeline

These PowerShell commands verify the frozen dataset and prepare separate main and repeat candidate plans offline. `prepare` prints the new experiment path. Reuse that path for every stage and resume.

```powershell
.\.venv\Scripts\python.exe .\scripts\run_heldout.py plan
.\.venv\Scripts\python.exe .\scripts\run_heldout.py prepare
$experiment = 'artifacts/held-out/runs/<prepared-core-id>'
$cohort = 'main' # Change to 'repeat' for the independently generated 50-question subset.
.\.venv\Scripts\python.exe .\scripts\run_heldout.py run $experiment --cohort $cohort --stage A
```

After separately authorizing costs and verifying provider access, use `--live` for exactly one stage. Stage A generates the original pool. Stage B refines candidate 1. Stage C scores original candidates with V1. Stage D scores the same eligible original candidates with V2. Those downstream stages require Stage A to have terminal results. Stage E evaluates saved journals locally and can report partial downstream coverage.

```powershell
.\.venv\Scripts\python.exe .\scripts\run_heldout.py run $experiment --cohort $cohort --stage A --live
.\.venv\Scripts\python.exe .\scripts\run_heldout.py run $experiment --cohort $cohort --stage B --live
.\.venv\Scripts\python.exe .\scripts\run_heldout.py run $experiment --cohort $cohort --stage C --live
.\.venv\Scripts\python.exe .\scripts\run_heldout.py run $experiment --cohort $cohort --stage D --live
.\.venv\Scripts\python.exe .\scripts\run_heldout.py run $experiment --cohort $cohort --stage E --offline
```

Repeat a stage command to resume and omit `--live` to preview it. Use `--concurrency 5` to lower dispatch concurrency from ten on any invocation. The experiment-wide `--max-logical` and `--max-attempt-reservations` limits count durable slots across both cohorts, with three reserved attempts per logical slot under the frozen retry policy. `--stop-known-usd` pauses new dispatch at the recorded standardized subtotal. In-flight calls, retries, and unknown provider usage can take realized costs above that subtotal. Check the current tariffs, balance and quota before paying. An ambiguous reservation is preserved for reconciliation. After a forced process exit, check whether an `active.lock` is stale before removing it. HTTP 402 pauses dispatch and keeps completed journals intact. [Held-out artifacts and evaluation rules](docs/data-schema.md#core-held-out-runs)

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

The request client implements non-streaming requests, retries, timing, usage capture, and local logging. The pilot uses those records for offline evaluation and resource reporting.

### Manual DeepSeek smoke test

After review, run from the repository root with `DEEPSEEK_API_KEY` configured in the ignored `.env` file.

```powershell
.\.venv\Scripts\python.exe .\scripts\smoke_test_deepseek.py --live
```

`--live` makes one paid DeepSeek API request with no retries. Without the flag, the script prints instructions and exits. Each live invocation uses a fresh directory under `artifacts/smoke-tests/` and reports the path to `requests.jsonl`. The exit code reflects API success or failure. Inspect the generated answer in the summary.

## Prepare the comparative development subset

From the repository root, install the project dependencies and prepare the pilot data. The first preparation downloads public datasets from Hugging Face.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe .\scripts\prepare_pilot_data.py
```

The script saves 20 questions per benchmark to `artifacts/pilot-data/seed-42/questions.jsonl` and records the pinned revisions, software versions, seed, and selected source IDs in `manifest.json` in the same directory. Use `--name <new-directory-name>` to prepare another copy. Keep the artifacts local and use only `question_text` when constructing future model input. Exclude every instance of the recorded GSM-Symbolic template IDs from later held-out evaluation.

The pilot uses GSM8K `main/train`, GSM-Symbolic `main/test` as the source for the development subset, and the filtered MATH `default/train` release. The MATH publisher removed MATH-500 by exact problem-text matching. The source cards declare MIT, CC BY-NC-ND 4.0, and Apache-2.0, respectively. [GSM8K](https://huggingface.co/datasets/openai/gsm8k) · [GSM-Symbolic](https://huggingface.co/datasets/apple/GSM-Symbolic) · [MATH minus MATH-500](https://huggingface.co/datasets/rasbt/math_full_minus_math500)

### Prepare the MATH Level 5 development subset

With the original `seed-42` subset present, run the preparation and reference audit from the repository root.

```powershell
.\.venv\Scripts\python.exe .\scripts\prepare_pilot_data.py --math-level5
.\.venv\Scripts\python.exe .\scripts\validate_pilot_references.py artifacts/pilot-data/math-level5-seed-42/questions.jsonl
```

The script samples 20 Level 5 questions without replacement from the existing pinned MATH source using seed 42. It excludes original development questions by ID and by text with whitespace collapsed across all three benchmarks. The new `questions.jsonl` and `manifest.json` go under `artifacts/pilot-data/math-level5-seed-42/`. The manifest records exclusions, the eligible count, and the selected subject distribution. The reference audit reports unsupported answers and leaves the selection intact.

## Evaluate pilot final answers

Use natural reasoning followed by exactly one marker on the last nonblank line. For GSM8K and GSM-Symbolic use `FINAL_ANSWER: 42`. For MATH use `FINAL_ANSWER: $\boxed{\frac{1}{2}}$`. For AIME use an integer from 0 to 999, as in `FINAL_ANSWER: 007`. The evaluator reads only the marked answer and parses the reference separately.

An ordinary `Final answer:` phrase in the reasoning is allowed. When a MATH question explicitly asks for answers separated by commas, put the numerical list in a single box and honor any increasing-order instruction.

Saved answers may enclose a MATH box in `\(...\)`. Across benchmarks, the evaluator accepts Markdown bold around the official label (`**FINAL_ANSWER:** 42`) or around the entire final-answer line (`**FINAL_ANSWER: 42**`).

Use `extract_final_answer`, `parse_candidate`, `parse_answer`, `compare_candidates`, and `evaluate_answer` from `tts.answer_evaluation`. See the supported syntax, comparison policy, and failure statuses in the [evaluation schema](docs/data-schema.md#pilot-answer-evaluation).

To audit the prepared references without model inference, run this from the repository root. The command reports unsupported answers and exits nonzero if any reference fails parsing or self-comparison.

```powershell
.\.venv\Scripts\python.exe .\scripts\validate_pilot_references.py
```

## Run the comparative development pilot

Run from the repository root. The miniature uses the first question from each benchmark in manifest order and two candidates per question. The full run uses all 60 questions and four candidates each. Both use DeepSeek Flash with thinking disabled, temperature `0.7`, a 2,048-token output limit, concurrency 5, and up to two client retries per logical request.

```powershell
# Dry-run the miniature and then, after review, authorize six paid logical requests.
.\.venv\Scripts\python.exe .\scripts\run_pilot.py --mini
.\.venv\Scripts\python.exe .\scripts\run_pilot.py --mini --live

# Use the run directory printed by the live command.
$pilotRun = 'artifacts\pilot-runs\pilot-REPLACE-WITH-RUN-ID'
.\.venv\Scripts\python.exe .\scripts\evaluate_pilot.py $pilotRun

# Dry-run the full pilot and then, after review, authorize 240 paid logical requests.
.\.venv\Scripts\python.exe .\scripts\run_pilot.py
.\.venv\Scripts\python.exe .\scripts\run_pilot.py --live

# Set $pilotRun to the interrupted run's printed directory before resuming.
.\.venv\Scripts\python.exe .\scripts\run_pilot.py --resume $pilotRun --live
```

`--live` authorizes paid requests and their configured retries. The client loads the ignored `.env` through its existing opt-in mechanism. Dry runs read the subset and print the plan. Offline evaluation reads saved run files and writes a new `evaluation-*` directory. The [pilot run schema](docs/data-schema.md#comparative-pilot-runs) describes the artifacts, denominators, and manual review inputs.

On HTTP 402 the runner stops assigning candidates and drains active logical requests. After resolving the balance issue, resume processes slots with no dispatch reservation. A reserved slot without a terminal record is ambiguous and needs manual investigation. A forced stop can leave `active.lock`. Remove it only after confirming that no generation or evaluation process is using that run. Damaged logs require manual recovery. Local resume cannot guarantee exactly-once provider billing.

### Run the MATH Level 5 development pilot

This mode uses 20 MATH questions with four candidates each and evaluates prefixes 1, 2, and 4. It uses the comparative MATH prompt and client settings with a 4,096-token output limit. Dry-run first. Use `--live` after review to authorize 80 planned paid logical requests and their configured retries.

```powershell
.\.venv\Scripts\python.exe .\scripts\run_pilot.py --math-level5
.\.venv\Scripts\python.exe .\scripts\run_pilot.py --math-level5 --live

$pilotRun = 'artifacts\pilot-runs\pilot-REPLACE-WITH-RUN-ID'
.\.venv\Scripts\python.exe .\scripts\evaluate_pilot.py $pilotRun
.\.venv\Scripts\python.exe .\scripts\run_pilot.py --resume $pilotRun --live
```

Use the run directory printed by generation. Evaluation and resume read the recorded mode and subset identity from that directory.

### Run the AIME suitability pilot

Preparation uses the pinned local snapshot and conservative audit decisions in `artifacts/dataset-audits/aime/`. It checks both earlier development subsets, reproduces 932 eligible rows, and samples 5, 5, and 10 questions from positions 1–5, 6–10, and 11–15. The seed-42 sample and manifest go in `artifacts/pilot-data/aime-seed-42/`. Keep the audit and prepared questions local.

```powershell
.\.venv\Scripts\python.exe .\scripts\prepare_pilot_data.py --aime
.\.venv\Scripts\python.exe .\scripts\validate_pilot_references.py artifacts/pilot-data/aime-seed-42/questions.jsonl
.\.venv\Scripts\python.exe .\scripts\run_pilot.py --aime
```

The dry run plans 80 logical requests across 20 questions with four candidates each. It uses the Level 5 client settings and evaluates prefixes 1, 2, and 4. After reviewing the selected questions, use `--live` to authorize paid requests and their configured retries.

```powershell
.\.venv\Scripts\python.exe .\scripts\run_pilot.py --aime --live
$pilotRun = 'artifacts\pilot-runs\pilot-REPLACE-WITH-RUN-ID'
.\.venv\Scripts\python.exe .\scripts\evaluate_pilot.py $pilotRun
.\.venv\Scripts\python.exe .\scripts\run_pilot.py --resume $pilotRun --live
```

### Run the expanded late-position AIME development experiment

Prepare the corrected local subset once. The original 50-question proposal remains at `artifacts/pilot-data/aime-late-dev50-seed-42/`. The v2 amendment records the incomplete statement for 1997 AIME #13, retains the other 49 questions, and verifies the seeded replacement, 2000 AIME II #11. Preparation reads the frozen audit and `artifacts/dataset-audits/aime/eligibility-amendment-v2.json` and writes a separate `aime-late-dev50-seed-42-v2` directory. All responses in this experiment come from a fresh 8,192-token DeepSeek Flash run.

```powershell
.\.venv\Scripts\python.exe .\scripts\prepare_pilot_data.py --aime-late
.\.venv\Scripts\python.exe .\scripts\validate_pilot_references.py artifacts/pilot-data/aime-late-dev50-seed-42-v2/questions.jsonl
.\.venv\Scripts\python.exe .\scripts\run_pilot.py --aime-late --stage 8
```

Review the subset manifest and its statement flags before authorizing live generation. Stage 8 starts the run with a 1,600-slot immutable plan and authorizes up to 400 slots. Use the printed run directory for evaluation and later authorizations. Preview a resume or extension by omitting `--live`. Each preview reports both the cumulative stage size and the additional untouched slots.

```powershell
.\.venv\Scripts\python.exe .\scripts\run_pilot.py --aime-late --stage 8 --live
$pilotRun = 'artifacts\pilot-runs\pilot-REPLACE-WITH-RUN-ID'
.\.venv\Scripts\python.exe .\scripts\evaluate_pilot.py $pilotRun

.\.venv\Scripts\python.exe .\scripts\run_pilot.py --resume $pilotRun --stage 16 --live
.\.venv\Scripts\python.exe .\scripts\evaluate_pilot.py $pilotRun

.\.venv\Scripts\python.exe .\scripts\run_pilot.py --resume $pilotRun --stage 32 --live
.\.venv\Scripts\python.exe .\scripts\evaluate_pilot.py $pilotRun
```

To resume an interrupted stage, use its existing limit with `--resume` and `--live`. Later stages preserve all earlier reservations and outcomes. Each offline evaluation writes a new directory with fixed-prefix metrics and separate subsampled estimates. See the [staged run schema](docs/data-schema.md#staged-late-position-aime-runs) for pool sizes, coverage, and sampling details.

### Run the OlymMATH-Hard development pilot

Preparation reproduces the approved 10-question stratified draw from the local pinned English hard audit. The subset lives at `artifacts/pilot-data/olymmath-hard-seed-42/`. All selected references are scalars. The pilot uses the MATH boxed-answer protocol and keeps OlymMATH-Hard as a separate reporting benchmark.

```powershell
.\.venv\Scripts\python.exe .\scripts\prepare_pilot_data.py --olymmath-hard
.\.venv\Scripts\python.exe .\scripts\validate_pilot_references.py artifacts/pilot-data/olymmath-hard-seed-42/questions.jsonl
.\.venv\Scripts\python.exe .\scripts\run_pilot.py --olymmath-hard
```

The dry run previews 80 logical requests. Live generation uses DeepSeek Flash with thinking disabled, temperature 0.7, 8,192 output tokens, concurrency 5, a 60-second HTTP timeout, and up to two retries. Run with `--live` only after authorizing the requests.

```powershell
.\.venv\Scripts\python.exe .\scripts\run_pilot.py --olymmath-hard --live
$pilotRun = 'artifacts\pilot-runs\pilot-REPLACE-WITH-RUN-ID'
.\.venv\Scripts\python.exe .\scripts\evaluate_pilot.py $pilotRun

# Use the evaluation directory printed by the evaluator.
$pilotEval = Join-Path $pilotRun 'evaluation-REPLACE-WITH-EVALUATION-ID'
.\.venv\Scripts\python.exe .\scripts\export_pilot_agreement.py $pilotEval (Join-Path $pilotEval 'agreement.csv')
```

To continue untouched slots after an interruption, use `run_pilot.py --resume $pilotRun --live`. Evaluation writes JSON and CSV summaries for N=1, 2, 4, and 8, with 100 seed-42 draws at each budget below the common completed pool size. The agreement export separates unanimity among valid answers from unanimity across the full budget. Rows 38 and 54 form one known template group in the subset manifest. No held-out rows are allocated.

## Run the M2 unrestricted refinement pilot

M2 starts from saved candidate 1. Sort all late-position AIME question IDs lexicographically, sample 10 using `Random(42)`, and emit the selected IDs in sorted order. Include all 10 OlymMATH-Hard questions in lexicographic ID order. The source configuration, logged initial prompt, model, and candidate provenance are checked against the existing pools.

Each revision uses the problem, the immediate parent's solution text, and a versioned unrestricted review-and-revision prompt. A usable invalid or truncated response can still serve as the next parent. An exhausted or permanent API failure or an empty response ends that branch. Inference uses no answer grading. Offline evaluation scores the target response and the latest valid answer available by that depth. It reports unresolved evaluator outcomes and pending work separately.

```powershell
# Preview the exact 20 initial candidates and up to 60 extra calls.
.\.venv\Scripts\python.exe .\scripts\run_m2.py

# Freeze a new run offline, then copy the printed directory.
.\.venv\Scripts\python.exe .\scripts\run_m2.py --prepare
$m2Run = 'artifacts\refinement-runs\m2-REPLACE-WITH-RUN-ID'
.\.venv\Scripts\python.exe .\scripts\evaluate_m2.py $m2Run

# Later, authorize refinement for the prepared run.
.\.venv\Scripts\python.exe .\scripts\run_m2.py --resume $m2Run --live
.\.venv\Scripts\python.exe .\scripts\evaluate_m2.py $m2Run
```

The same `--resume ... --live` command continues an interrupted run. Omit `--live` to preview remaining eligible calls. `run_m2.py --live` can also create and dispatch a fresh run. Use `--max-depth 8` when creating a later D=8 plan. Existing runs retain their saved depth. The default D=4 plan uses DeepSeek Flash with thinking disabled, temperature 0.7, an 8,192-token output cap, concurrency 5, a 60-second HTTP timeout, and at most two retries per logical request. [M2 artifact schema](docs/data-schema.md#m2-unrestricted-refinement-runs)

New offline evaluations emit every integer depth within the saved plan. For the matched OlymMATH-Hard follow-up, preview with `run_m2.py --olymmath-16384` and prepare with `run_m2.py --olymmath-16384 --prepare`. The variant uses the original ten 8,192-token initial responses and applies the 16,384-token cap only to fresh refinements. Use `evaluate_m2.py` on both runs, then pass the two printed evaluation directories and a new JSON output path to `compare_m2.py <original-evaluation> <variant-evaluation> <output.json>`.

## Run the M3-V1 independent outcome-scoring pilot

M3-V1 uses the first eight original independent generations for each of the 20 questions in the original M2 pilot. Only candidates with a valid final answer under the existing reference-free evaluator receive a verifier request. The versioned prompt gives DeepSeek Flash the problem and one complete candidate solution and asks for a brief assessment ending with a single `FINAL_SCORE:` line, followed by an integer from 0 to 100. The request uses thinking disabled, temperature 0, a 4,096-token output cap, concurrency 5, a 60-second HTTP timeout and up to two transient retries. The score is an uncalibrated ranking signal, and temperature 0 does not guarantee reproducibility.

```powershell
# Preview without writing a run or dispatching any requests.
.\.venv\Scripts\python.exe .\scripts\run_m3.py

# Freeze the pilot offline, then use the printed directory.
.\.venv\Scripts\python.exe .\scripts\run_m3.py --prepare
$m3Run = 'artifacts\verifier-runs\m3-v1-REPLACE-WITH-RUN-ID'
.\.venv\Scripts\python.exe .\scripts\run_m3.py --resume $m3Run
.\.venv\Scripts\python.exe .\scripts\evaluate_m3.py $m3Run

# Later, explicitly authorize paid scoring or resume untouched requests.
.\.venv\Scripts\python.exe .\scripts\run_m3.py --resume $m3Run --live
.\.venv\Scripts\python.exe .\scripts\evaluate_m3.py $m3Run
```

V1 selects the candidate with the highest valid score, using earliest original candidate order for ties. With partial scoring it ranks available scores. If all scores are unavailable, it falls back to ordinary M1 on the same subset. Offline evaluation also reports group-score sum and mean, fixed prefixes from 1 through 8, and 100 shared seed-42 draws at N=1, 2 and 4. Analysis can run before scoring to check B1, M1 and oracle. Prefixes with untouched verifier requests are provisional. The resume command skips reservations with ambiguous execution and all completed or failed requests. [M3-V1 artifact schema](docs/data-schema.md#m3-v1-independent-outcome-scoring-runs)

## Run the M3-V2 independent process-scoring pilot

V1 prompts for an overall outcome score. V2 asks the verifier to identify the original candidate's meaningful steps and assess each step against its preceding premises. A locally valid operation can propagate an earlier error. V2 also records a separate completeness score. Primary V2-Min uses the lowest step score. Mean, geometric mean, product, last step and minimum including completeness are offline alternatives. Both verifiers obtain scores by prompting DeepSeek Flash. A trained reward model learns a scoring function from supervision. The V1 and V2 scores are uncalibrated.

V2 freezes the exact V1 candidate pool and source-answer eligibility. It sends one independent prompt per eligible candidate, with JSON requested in the prompt using the same API response mode as V1. Evaluation compares with the corrected V1 snapshot on the same candidate indices. Before scoring, the offline snapshot reports the saved baselines and marks affected V2 outcomes provisional.

```powershell
# Preview or freeze a new plan offline.
.\.venv\Scripts\python.exe .\scripts\run_m3.py --v2
.\.venv\Scripts\python.exe .\scripts\run_m3.py --v2 --prepare
$v2Run = 'artifacts\verifier-runs\m3-v2-REPLACE-WITH-RUN-ID'
.\.venv\Scripts\python.exe .\scripts\run_m3.py --resume $v2Run
.\.venv\Scripts\python.exe .\scripts\evaluate_m3.py $v2Run

# Later, explicitly authorize paid verification or resume untouched requests.
.\.venv\Scripts\python.exe .\scripts\run_m3.py --resume $v2Run --live
.\.venv\Scripts\python.exe .\scripts\evaluate_m3.py $v2Run
```

V2 reuses M3 dispatch reservations, retries and resume protection. The development plan contains 157 logical verifier requests. [M3-V2 artifact schema](docs/data-schema.md#m3-v2-independent-process-scoring-runs)
