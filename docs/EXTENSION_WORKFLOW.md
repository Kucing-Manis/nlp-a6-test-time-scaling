# A6 extension workflow and AI collaboration guide

**Planning checkpoint: 4 December 2026.** Read `docs/TEAM_HANDOFF.md` first. This guide is intended for the teammate working on optional extensions while the core owner finishes the required held-out experiments. It is a proposed workflow, not authorization for paid inference or a frozen research protocol.

## 1. Start safely

Clone the repository after accepting the collaborator invitation. Use a separate branch; coordinate before changing shared infrastructure. Example commands (PowerShell, Python 3.12; adapt to your own OS and actual checkout):

```powershell
git clone https://github.com/Kucing-Manis/nlp-a6-test-time-scaling.git
cd nlp-a6-test-time-scaling
git status
git switch -c extension/pretrained-verifier
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
New-Item -ItemType Directory -Path .\artifacts -Force | Out-Null
$testTemp = "artifacts/pytest-$(New-Guid)"
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=$testTemp
```

These are setup commands based on the development README; check the current README and dependencies before running. The full offline suite may take several minutes. Use a fresh pytest temp directory per run, and keep earlier directories. Do not make live API calls for setup/testing. Use your own authorized credentials only if needed; never copy a teammate's `.env` or paste keys into an AI conversation.

### Git and held-out isolation preflight (core owner and teammate)

Run from the repository root before adding or pushing files:

```powershell
git check-ignore -v artifacts/held-out/example.jsonl .env personal/example.txt .venv/pyvenv.cfg
git ls-files -- artifacts/ .env personal/ .venv/
git log --all --name-only --format= -- artifacts/ .env personal/ .venv/
git status --short
git diff --cached --stat
```

Check that Git reports an ignore rule for all four paths and that the tracked-file and history searches return no names. Keep `.env.example` credential-free. The filename checks leave content review to a separate scan. If sensitive results were committed, coordinate remediation with the core owner. Revoke any exposed secret, and agree on history handling before rewriting shared commits.

Prefer storing private held-out labels/results in a separate access-controlled local directory or private storage outside the repo entirely. Keep development artifacts separately shareable. Do not publish core held-out metrics in README, issues, research logs, pull requests, or AI uploads during extension design. Check staged changes by filename and content; avoid blanket `git add -A` before checking.

## 2. Suggested extension order

| Priority | Task | Decision/output |
|---|---|---|
| 1 | Inspect repo, receive development artifacts, run tests | Understand interfaces and reproduce development baseline offline |
| 2 | Research pretrained verifier options | Select one feasible model (or explain why infeasible), exact checkpoint/license, hardware requirements and scoring semantics |
| 3 | Implement V3 or V4 on a small development subset | Smoke test adapter and verify candidate IDs, scores, aggregation, memory and timing |
| 4 | Development pilot and analysis | Compare paired candidate selection with M1/V1/V2/oracle, score coverage, failures, cost and latency; freeze configuration |
| 5 | Repeat for other pretrained verifier if time permits | Separate V3/V4 configurations and report |
| 6 | Optional adaptive comparative method | Literature overlap review, mathematical/offline analysis, minimal pilot and ablations |
| 7 | Frozen extension held-out evaluation | Core owner runs blind evaluation or accepts sanitized predictions; no tuning on test |

V3/V4 are optional. A single well-tested pretrained verifier is preferable to multiple incomplete integrations. Coordinate GPU access, remaining time and budget first. You can propose another extension, but explain the research question, baseline, expected value and resource cost before expanding scope.

## 3. Pretrained ORM / PRM design

**V3 (ORM):** learned outcome scoring of a candidate solution; use the official model-specific inference template and documented score extraction. **V4 (PRM):** learned step/prefix scoring; verify precisely what each score represents and the expected step delimiter or segmentation. Do not assume all checkpoints use the same labels, output positions, tokenization, or aggregation. Use the original saved solution text and preserve mapping to candidate IDs. If a PRM requires segmentation, test it on development examples and document how formatting changes may affect validity. Avoid regenerating the shared candidate pool just to fit a verifier unless explicitly approved as a separate experiment.

Before selecting a model, record:

- Paper/model-card link, exact model revision, license, tokenizer/chat template, step delimiter, score extraction (logits vs probabilities, label positions), training-data overlap concerns, input context limits and recommended aggregation.
- GPU type/VRAM, checkpoint size, precision/quantization, framework/dependencies, batch size, maximum context, OOM and truncation policies. Check remote code before enabling it; do not execute unreviewed model code solely because an AI recommends it.
- A small offline test that preserves original candidate ordering and answer text; explicit handling for missing/invalid scores and unsupported inputs.

Use original papers and model documentation to choose and justify the aggregation rule. Starting references:

- Cobbe et al., *Training Verifiers to Solve Math Word Problems*, https://arxiv.org/abs/2110.14168 — learned outcome verifier.
- Lightman et al., *Let's Verify Step by Step*, https://arxiv.org/abs/2305.20050 — process versus outcome supervision, product aggregation in main method.
- Wang et al., *Math-Shepherd*, https://arxiv.org/abs/2312.08935 — automatically supervised step/prefix scoring, minimum aggregation in verification.
- ProcessBench, https://arxiv.org/abs/2412.06559 — evaluation of process error detection (reading backlog).

These are leads, not a complete novelty survey. A score for eventual success from a prefix is not the same as a local inference correctness score. Do not interpret products as calibrated solution probabilities unless assumptions and calibration support it. Preserve all scores so alternative aggregation can be computed offline; select one primary rule prospectively based on literature and development only. Keep alternative methods clearly secondary. If comparing local trained verifiers with API judges, report GPU compute/time, batch settings and memory separately from API tariff cost; no fictitious zero-cost or dollar-equivalent assumptions.

### Evaluation integration

Implement a new adapter or method rather than silently changing V1/V2. A proposed minimal interface returns per original candidate ID: method/config/model identity, valid score or missing reason, optional per-step scores, any truncation/format flags, resource/latency fields and raw evidence/provenance. Reuse the existing evaluator for answer equivalence, deterministic ties and candidate-level grading after selection. Verify no reference answers or correctness labels enter scoring prompts or model input. Follow existing eligibility policy; if a pretrained model cannot score an otherwise eligible candidate, record a failure rather than silently dropping it. Count generation for all slots; rank available scores and use the agreed M1 fallback if none are available. Keep actual expense separate from standalone cost. Unit-test zero, missing score, ties, unsupported formats, order/provenance, failure handling and reference leakage. Keep raw and derived outputs immutable.

Use identical frozen development candidates for V1/V2/V3/V4. Report accuracy versus candidate budget and standardized cost, selection changes, oracle-gap recovery, valid-score coverage, AUROC and within-question ranking where appropriate, and common-support comparison when score coverage differs. No step-level accuracy without step annotations. Compare paired questions, not reused subsamples as independent observations. Keep pilot conclusions descriptive.

## 4. Proposed adaptive comparative method (optional)

Component A: **when to spend more computation**. From N candidate slots, group valid equivalent answers with counts n1 ≥ n2 ≥ …, M distinct groups, V valid slots. Candidate features include leading fraction n1/N, n1/V (if V>0), margin (n1−n2)/N, M/N, entropy and invalid/truncation counts. Handle V=0 and one-group cases explicitly. Model correlated errors and check calibration on development; agreement does not guarantee correctness. Use the 880 saved development responses for an offline empirical analysis before making paid calls. Thresholds are open; don't treat examples as frozen policy.

Component B: **how to verify**. Jointly inspect competing reasoning paths, identify divergent assumptions or calculations, and provide feedback for a refined solution. For example, eight agreeing valid answers might be accepted, a 4–4 split might warrant targeted diagnosis, and eight distinct answers might warrant broad review. The revised answer may differ from every original candidate. Decide representative selection, order bias, context limits, feedback format, separate vs combined diagnosis/revision calls, stopping, budget, failure behavior and whether to refine at all. Use reference-free prompts. Compare ordinary refinement, adaptive ordinary refinement, ungated comparative refinement, and gated comparative refinement while accounting for costs and consistent starting pools. This is a proposed ablation structure; exact designs must be agreed. Consider simpler adaptive sampling as a baseline. Literature overlap must be investigated before making novelty claims.

Further leads: Self-Consistency (https://arxiv.org/abs/2203.11171), Self-Refine (https://arxiv.org/abs/2303.17651), and difficulty-aware test-time compute (https://arxiv.org/abs/2408.03314). Search for adaptive stopping, consensus-guided revision, comparative judges, multi-agent debate and error localization. Document what closest prior work already does and what your extension differs in. Optional fusion of vote/ORM/PRM scores and adaptive token cap are separate hypotheses, not requirements.

## 5. Cost, latency and final test protocol

- API costs depend on cache-hit, cache-miss and output token rates, model version and tariff window. Preserve UTC timestamps, provider and model version, retry and usage logs, and a dated price snapshot. Apply the agreed frozen tariff for standardized comparisons. When rates are per million tokens, compute C = (T_hit × r_hit + T_miss × r_miss + T_out × r_out) / 1,000,000. Report observed balance changes separately and mark missing usage as unknown. [Official API pricing](https://api-docs.deepseek.com/quick_start/pricing/)
- Compare actual API expense, standardized standalone cost, raw tokens and end-to-end latency separately. Local verifiers need hardware/batch/precision/time evidence. Count retries and all original generation costs for standalone methods. Shared artifacts save actual research spend but not hypothetical standalone cost. A single joint call may have a much larger input; call count alone is not computational complexity.
- Keep core and extension held-out data boundaries as described in the handoff. Commit or otherwise freeze extension code, model revision, configuration, scoring, aggregation and budget before accessing held-out inputs. Submit a frozen evaluation manifest and commands to the core owner. Do not tune on held-out failures or the core held-out accuracy; use an independent confirmation set if results have been used to revise the method. Public benchmark contamination is a separate limitation.
- Independent repeated generation runs require new samples, not simply resampling the same pool. Follow the final core protocol for seeds/repeats and latency methodology. If requirements cannot be met, report that limitation rather than claim reproducibility from unsupported API seeds.

## 6. Working with DeepSeek or another AI assistant

Give an AI assistant the two handoff documents, current repository instructions, relevant code and only team-approved development excerpts needed for the task. Keep credentials, raw private logs and held-out material out of AI uploads. Run commands locally or use an authorized coding agent. Verify the assistant's claims against the actual repository and papers.

Copy this starter prompt into DeepSeek after attaching the documents:

```text
You are my research and coding assistant for NLP A6 Test-Time Scaling.
Read the attached TEAM_HANDOFF.md and EXTENSION_WORKFLOW.md, then the current repository instructions and relevant source files. The core owner is completing the required held-out experiments separately. I am responsible for optional extensions. Do not assume core test results are available or use them to design my method.

First explain the project, what is already implemented, and what I need to do next, using the supplied files as evidence. Distinguish confirmed development results, proposals, and unresolved decisions. If a required source is missing, identify the exact path and ask me to provide it. Do not claim to have read or executed files you cannot access.

Prioritize one feasible pretrained outcome/process verifier (V3/V4). Help me research original papers and official model cards, choose a checkpoint based on my GPU and license, explain its scoring/segmentation/aggregation semantics, and propose a small development-only pilot. I may later work on adaptive comparative verification if time permits. Do not implement every extension at once.

For each task, give concrete steps, exact files to inspect, proposed changes, offline tests and a stopping point. Reuse the existing candidate pool, preserve reference-free scoring, stable IDs, immutable artifacts and comparable resource accounting. Do not silently change core methodology or V1/V2. Never use held-out labels or results for tuning. Never expose credentials, launch paid calls or push changes without my explicit approval. Use development evidence and state assumptions/limitations. If you cannot inspect a source or run a command, say so.

Begin by summarizing the project and identifying the first small task, including which current repository files or GPU information you need from me. Do not jump straight to a live experiment.
```

## 7. Completion and handback template

For every completed milestone send the core owner:

```text
Extension / objective:
Code branch and exact commit (if committed):
Model checkpoint, revision, license and scoring semantics:
Development manifest and run/evaluation IDs:
Primary rule and alternatives (chosen before test):
Development results and limitations:
Resources (GPU, batch size, precision, tokens, time, expense):
Test commands and actual test results:
Changed files and reproducibility commands:
Frozen evaluation entrypoint/config and required input schema:
Known failures and pending decisions:
Held-out access status (none / sanitized after freeze / exposed; explain):
```

The goal is to make it possible to evaluate a new method without rerunning completed core experiments. If an extension does not improve performance, report it honestly or leave it out of the optional scope with a documented reason.
