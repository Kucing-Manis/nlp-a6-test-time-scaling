# A6 Test-Time Scaling — teammate handoff

**Planning checkpoint — 4 December 2026.** Development baselines are complete. The next milestone is to freeze and run the core held-out experiments. Coordinate before spending money or changing the protocol. [Extension workflow](EXTENSION_WORKFLOW.md)

## 1. Goal and division of work

The course project investigates how test-time scaling trades off mathematical reasoning accuracy, inference cost and latency. The current execution plan prioritizes the core methods below.

| Owner | Priority | Deliverable |
|---|---|---|
| Core experiment owner | Required | Freeze and evaluate B1, M1, M2 and M3 (V1/V2); accuracy, standardized cost, latency, reproducibility and report-ready results |
| Extension owner | Optional, independent | Investigate and implement pretrained ORM/PRM (V3/V4) if feasible; development pilots before held-out scoring |
| Extension owner | Optional, independent | Research and develop an adaptive comparative verifier or other justified extension; evaluate and document it if time permits |
| Both | Coordination | Agree on frozen evaluation protocol, resource budget, artifact transfer and final integration |

Core completion must not depend on extensions. An extension can be developed in parallel using development data and evaluated later on the same frozen test candidate pool. A complete core result remains useful even if no optional extension is finished.

## 2. Method inventory

| ID | Method | What happens at inference | Status |
|---|---|---|---|
| B1 | Single generation | One solution | Development implemented |
| M1 | Self-consistency | N independent solutions; vote over equivalent parsed answers | Development implemented |
| M2 | Iterative refinement | Review and revise one solution sequentially; depth D includes initial generation | Development implemented |
| M3-V1 | Prompted outcome scoring | Independent LLM judge scores each eligible solution; highest valid score wins | Development implemented |
| M3-V2 | Prompted process scoring | Independent LLM judge identifies reasoning steps, scores each, and records completeness; highest minimum step score wins | Development implemented |
| M3-V3 | Pretrained outcome reward model (ORM) | Score existing full solutions with a trained verifier | Optional; not implemented |
| M3-V4 | Pretrained process reward model (PRM) | Score reasoning steps with a trained verifier and aggregate according to a justified rule | Optional; not implemented |
| Proposed | Adaptive comparative verification/refinement | Use agreement to decide whether to verify; jointly diagnose competing reasoning paths and refine if needed | Research idea; not finalized |
| Oracle | Best-of-N reference | Check whether any generated candidate is correct using reference answers | Evaluation bound only, not a deployable method |

V1 and V2 are prompted proxies, **not** trained reward models. Their 0–100 scores are uncalibrated ranking signals. V2 uses local correctness (a valid operation may propagate an earlier error), model-defined step boundaries, and a separate completeness score. V2-Min is the predefined primary rule; arithmetic mean, geometric mean, product, last-step score, minimum including completeness, and group-score diagnostics are secondary. Do not choose the primary rule retrospectively from held-out accuracy.

## 3. Completed development evidence

These results are from development data, not held-out data. Full results and decisions are in the repository research logs and immutable local artifacts. Do not interpret the 10-question pilot as conclusive evidence of superiority.

| Development pool | Questions | Original candidates per question | B1 | M1 at largest N | Oracle at largest N |
|---|---:|---:|---:|---:|---:|
| Late-position AIME | 50 | 16 | 82% | 90% | 98% |
| OlymMATH-Hard | 10 | 8 | 30% | 40% | 80% |

The 880 saved original candidates are reusable for offline development. M2 and M3 use a matched subset of 10 AIME and 10 OlymMATH questions. M2 starts from candidate 1 and reports trajectory depth D. M3 uses the first eight original candidates, with 157 eligible out of 160 slots. At fixed N=8, M1, V1, V2-Min and oracle each achieve 10/10 on the matched AIME subset, so it has limited selection headroom.

| Matched OlymMATH pilot (10 questions) | N=1 | N=2 | N=4 | N=8 |
|---|---:|---:|---:|---:|
| M1 | 3/10 | 3/10 | 4/10 | 4/10 |
| V1 highest score, corrected | 3/10 | 3/10 | 2/10 | 6/10 |
| V2-Min, corrected | 3/10 | 5/10 | 5/10 | 6/10 |
| Oracle | 3/10 | 7/10 | 7/10 | 8/10 |

M2 OlymMATH fallback-adjusted counts at D=1–4 were 3, 5, 6, 6 out of 10 under the 8,192-token cap and 3, 4, 5, 5 under the 16,384-token cap. The larger cap reduced truncation in fresh revisions from 9/30 to 5/30. Keep 8,192 as the working M2 development baseline. Compare M2 and M3 using attributed resources because trajectory depth and candidate count represent different work. V1 score coverage rose from 107/157 to 135/157, and V2 rose from 140/157 to 156/157. The corrections preserve original valid scores and snapshots. At subsampled N=2 and 4 on OlymMATH-Hard, V2-Min scored 43.6% and 47.6%, M1 scored 39.8% and 48.6%, and V1 scored 41.1% and 49.0%. The shared draws reuse saved responses.

Recorded development expenditure through V2 was CNY 14.48 from reported balance changes, excluding earlier suitability pilots and teammate spending. Confirm the current remaining allocation with the core owner before using API credits.

## 4. Technical orientation

Repository: https://github.com/Kucing-Manis/nlp-a6-test-time-scaling

Start with `AGENTS.md`, `README.md`, `docs/decisions.md`, `docs/data-schema.md`, and `docs/research-logs/README.md`. The paths and results below were verified in the local milestone working tree on 4 December. Match the commit and artifact IDs before replaying a run. The checked-in commands are development entrypoints. Held-out execution still requires frozen inputs and compatible runner configuration.

| File or module | Purpose |
|---|---|
| `scripts/prepare_pilot_data.py`, `scripts/validate_pilot_references.py` | Prepare and validate development subsets |
| `scripts/run_pilot.py`, `scripts/evaluate_pilot.py` | Original generation, B1/M1 and oracle |
| `scripts/export_pilot_agreement.py` | Export agreement diagnostics |
| `scripts/run_m2.py`, `scripts/evaluate_m2.py`, `scripts/compare_m2.py` | Refinement run orchestration, offline evaluation and paired token-cap comparison |
| `scripts/run_m3.py`, `scripts/evaluate_m3.py` | Independent verifier run orchestration and offline evaluation |
| `src/tts/m3.py`, `src/tts/m3_process.py`, `src/tts/m3_evaluation.py` | V1/V2 scoring, process parser, selection and evaluation |
| `tests/test_m2.py`, `tests/test_m3.py` | Refinement and verifier regression tests |
| `docs/EXTENSION_WORKFLOW.md` | Extension tasks, validation, privacy and DeepSeek starter prompt |

Development generator: `deepseek-flash`, thinking disabled, temperature 0.7, cap 8192, concurrency 5, timeout 60 s, up to two transient retries. V1/V2 use temperature 0, cap 4096, otherwise same initial request settings. These are development settings; final held-out budgets/settings still require a freeze. Use immutable IDs, raw JSONL logs, reference-free inference, deterministic answer equivalence/grouping, earliest-index tie breaking and versioned parser/evaluation policies. V1 uses `conservative-v2`, V2 uses `process-json-v2`; preserve older policies for replay. Never substitute a verifier-produced answer into selection-only M3. Valid zero scores are not missing scores. Partial coverage selects among scored eligible candidates; all-unscored falls back to M1 on the same subset. Count invalid generation attempts in cost; keep missing data distinct from zero.

## 5. Development artifacts to request from the core owner

The raw artifacts are not expected to be available through GitHub. Request **development only** copies via a private team share, preserving their relative paths. Verify they contain no test data or credentials. Paths below refer to local repository artifact roots, not web URLs.

| Artifact | Purpose |
|---|---|
| `artifacts/pilot-data/aime-late-dev50-seed-42-v2/` | Frozen AIME development questions and manifest |
| `artifacts/pilot-data/olymmath-hard-seed-42/` | Frozen OlymMATH development questions and manifest |
| `artifacts/pilot-runs/pilot-ac8fffa00b9f42cc9995e7dc398d02a4/` | Original 800 AIME responses; Stage 16 evaluation `evaluation-f2659d6ce0e94b9bb38ed55bfeba1cf6` |
| `artifacts/pilot-runs/pilot-8498fa5f49ee4ff4b10a20151254a292/` | Original 80 OlymMATH responses; evaluation `evaluation-df4c13ac303843baa99c98bf44757232` |
| `artifacts/refinement-runs/m2-ab2dffe7b8a049478d5bb918511a9c43/` | M2 8K pilot and integer-depth evaluation `evaluation-638a5740cda84437bbe911d4d94b4609` |
| `artifacts/refinement-runs/m2-13cb5fb997c94bb19b74313c10d70d61/` | M2 16K sensitivity; evaluation `evaluation-c1b5a62850784b12b0c3fd9bb35ee3b9` |
| `artifacts/verifier-runs/m3-v1-136ebcd32e2844af8a2054ad9e30318f/` | V1 pilot; corrected evaluation `evaluation-0d0e3b0f18944be0a2460faab7f96a91` |
| `artifacts/verifier-runs/m3-v2-8a729918178249a4ace95beab2e57ca2/` | V2 pilot; corrected evaluation `evaluation-57b28614551e4a5d942c86d438a1bca6` |

Relevant logs cover benchmark selection, the M2 output-limit investigation, and the M3-V1 and V2 extraction corrections. After two intermittent M2 saved-B1 failures in the first pre-publication run, the targeted rerun passed 28/28 and the instrumented full rerun passed 325/325. The original failure cause remains unconfirmed. [M2 regression investigation](research-logs/2026-12-02-m2-output-token-limit.md#2026-12-04--pre-publication-regression-investigation) · [Research-log index](research-logs/README.md)

From the repository root, these commands create new local evaluation snapshots using the saved development journals. Keep the original run manifests, plans, journals and subset files at their recorded paths. The refinement and verifier evaluators validate development provenance, and the V2 evaluator also reads the corrected V1 evaluation listed above.

```powershell
.\.venv\Scripts\python.exe .\scripts\evaluate_m2.py artifacts/refinement-runs/m2-ab2dffe7b8a049478d5bb918511a9c43
.\.venv\Scripts\python.exe .\scripts\evaluate_m2.py artifacts/refinement-runs/m2-13cb5fb997c94bb19b74313c10d70d61
.\.venv\Scripts\python.exe .\scripts\evaluate_m3.py artifacts/verifier-runs/m3-v1-136ebcd32e2844af8a2054ad9e30318f --score-policy conservative-v2
.\.venv\Scripts\python.exe .\scripts\evaluate_m3.py artifacts/verifier-runs/m3-v2-8a729918178249a4ace95beab2e57ca2 --score-policy process-json-v2
```

## 6. Held-out experiment boundary

**Do not request or inspect core held-out answer labels, per-question correctness, failure examples, scores, or summary results while designing an extension.** Keep those privately with the core owner, outside GitHub and outside shared AI chats. The benchmark is public, so this is procedural isolation, not a cryptographic guarantee or a claim of no pretraining contamination.

The provisional test allocation was 150 fresh AIME + 50 OlymMATH, not yet finalized. The core owner will audit scalar answer compatibility, exclusions, near-duplicates/template groups and overlap, then freeze question IDs, reference handling, candidate order, settings, repeats, budgets and cost/latency rules. Extension owners should not change that split after seeing results.

Preferred extension test procedure: develop on existing development candidates, freeze the extension code/config and submit it to the core owner for blind execution on the private held-out pool. Alternatively, after freeze, receive a sanitized test input packet (question ID, problem, ordered candidate IDs/text and reference-free eligibility); exclude references, correctness, oracle, other method scores/results and answer-key-bearing metadata. Return only predictions, scores and resource logs. The core owner performs reference-based grading. Reuse shared candidates when appropriate; count their generation cost in each method's standalone cost even if reused for research. If test results guide further tuning, disclose the exposure and use a new untouched confirmation set if possible.

Collaborators can read committed content and history. Apply the Git preflight and share only the development evidence needed for the task. [Extension workflow](EXTENSION_WORKFLOW.md)

## 7. What to deliver

For each optional extension: a method definition and cited literature/model documentation; a versioned config; code with mocked or offline regression tests; development-only pilot results; candidate/provenance compatibility; resource and failure accounting; limitations and implementation assumptions; exact reproduction commands; and a frozen test-evaluation submission. Report negative results too. No need to finish every idea. Start with one feasible extension and coordinate its scope.

See `docs/EXTENSION_WORKFLOW.md` for the suggested sequence and copyable DeepSeek prompt. Core held-out completion is the first milestone; extensions are not a prerequisite.
