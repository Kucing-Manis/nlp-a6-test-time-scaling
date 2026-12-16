# Extension Phase 1 — local verifier scoring (task handoff)

Audience: a coding agent that has this repository but none of the prior conversation.
Read this file top to bottom before touching anything.

## 0. Read first

1. `AGENTS.md` — repository rules (money, held-out isolation, tests).
2. `docs/EXTENSION_WORKFLOW.md` — what an extension is allowed to do.
3. `docs/extension-v3-orm-interface.md` — the blind-run contract already agreed with the core owner.
4. `docs/research-logs/2026-12-08-local-verifier-pilots.md` — what the pilot scripts proved.

## 1. Context

This is a course project on test-time scaling for math reasoning. The core owner runs the required
baselines (single CoT, self-consistency, iterative refinement, prompted verifiers) on a private
held-out pool. This branch, `extension/local-verifiers`, is optional work: run **pretrained reward
models locally on our own GPU** and compare them with the prompted verifiers, at zero API cost.

- **V3 = ORM.** `Skywork/Skywork-Reward-V2-Qwen3-{0.6B,1.7B}`. Bradley–Terry reward model; the
  score is `logits[0][0]` from `AutoModelForSequenceClassification(num_labels=1)`.
- **V4 = PRM.** `ZaandaTeika/Qwen2.5-Math-1.5B-SHARP-Step`. `QwenForProcessRewardModel` loaded with
  `trust_remote_code=True`; `<extra_0>` is appended after each step and the positive-class
  probability at each marker is that step's score. 4096 positions.

Pilot scripts exist (`scripts/v3_pilot.py`, `scripts/v4_pilot.py`) and have already produced the
numbers in §6. They are one-off: hard-coded paths, no manifest, and `v4_pilot.py` copies the
`correct` label into its output. Phase 1 turns them into an auditable, **reference-free** export
path and runs it on the frozen development pools.

## 2. Hard constraints

- **No API calls.** No network generation, no paid requests, no `run_pilot.py`, no held-out runner.
- **Reference-free inference.** Never read or carry `correct`, `correctness_status`,
  `reference_answer`, `reference`, `answer`, `final_answer`, `gold`, `is_correct`, or `label` into a
  scoring input or output. Labels may be read only by the offline check script in §4.3.
- **Do not modify core code**: `src/tts/{m1,m2,m3,m3_process,m3_evaluation,answer_evaluation,pilot_evaluation}.py`,
  the `run_*` and `evaluate_*` scripts, or anything under `configs/` that already exists. Add new
  files instead.
- **Do not commit, push, or touch `artifacts/held-out/`.** Leave changes in the working tree.
- **A failed or NaN score is `status: "failed"`, `score: null`.** Never substitute zero.
- Windows path limit: pytest needs a short basetemp (`C:\pt-...`), see §9.

## 3. Inputs (development only, already on disk)

| Item | Path | Rows |
|---|---|---|
| AIME questions | `artifacts/pilot-data/aime-late-dev50-seed-42-v2/questions.jsonl` | 50 |
| OlymMATH questions | `artifacts/pilot-data/olymmath-hard-seed-42/questions.jsonl` | 10 |
| AIME candidates | `artifacts/pilot-runs/pilot-ac8fffa00b9f42cc9995e7dc398d02a4/candidates.jsonl` | 1600 rows, **800 scorable** |
| OlymMATH candidates | `artifacts/pilot-runs/pilot-8498fa5f49ee4ff4b10a20151254a292/candidates.jsonl` | 80, all scorable |
| AIME dev labels (evaluation only) | `artifacts/pilot-runs/pilot-ac8fffa00b9f42cc9995e7dc398d02a4/evaluation-d7e58a4f40cf4e8d8df660488dc54400/candidate-evaluations.jsonl` | 800 |
| OlymMATH dev labels (evaluation only) | `artifacts/pilot-runs/pilot-8498fa5f49ee4ff4b10a20151254a292/evaluation-df4c13ac303843baa99c98bf44757232/candidate-evaluations.jsonl` | 80 |

The AIME file has 1600 rows because the run planned 32 candidates per question and was authorized
for 16. Rows with `execution_status == "completed"` are the 800 real candidates (slots 1–16);
the other 800 are `"future_stage"` and must be counted as skipped, never scored.

## 4. Task

### 4.1 `src/tts/v4_prm.py`

A PRM adapter mirroring `src/tts/v3_orm.py`: `PrmConfig`, `load_scorer()`, `score_run()`,
`coverage()`. Copy the segmentation and truncation policy from `scripts/v4_pilot.py` **exactly**:

- Split on markdown headers matching `^#{1,6}\s*Step\b`; if fewer than two headers, split on blank
  lines; then on numbered markers `\n(?=\s*\d+[.)]\s)`; otherwise the whole solution is one step.
  Record which rule fired as `segmentation`.
- Cap each step at 600 characters, then 400, 250, 150, taking the first cap whose encoded prompt
  fits 4096 positions. If none fits, keep dropping trailing steps and record `steps_dropped`.
- Emit `step_scores`, `n_steps_scored`, `n_steps_total`, `steps_dropped`, `chars_capped`,
  `truncated`, `segmentation`, `input_tokens`, and the aggregations `min`, `mean`, `last`.
- One candidate's failure must not abort the run.

Add `configs/v4-prm-sharp-step.json` pinning model id, revision, dtype `bfloat16`, and the 4096
position limit.

### 4.2 Extend `scripts/export_scores.py`

Add `--verifier {orm,prm}` (default `orm`, so existing behaviour is unchanged) and emit the schema
in §5. Keep the label-rejection guard on every input record and extend its `FORBIDDEN` set with
`answer`, `final_answer`, `gold`, `is_correct`.

Build the packets with `scripts/make_packet.py --questions <q.jsonl> --candidates <c.jsonl> --out <dir>`
rather than reading a run directory directly; the packet is what the core owner can inspect.

### 4.3 `scripts/check_dev_scores.py`

Recompute the reference table in §6 from the exported scores plus the dev labels, and print
`PASS`/`FAIL` per row. This is the acceptance gate; it is the only script allowed to read labels.

## 5. Output schema — one record per candidate per verifier

```json
{
  "cohort": "dev",
  "benchmark": "aime",
  "method": "v3-orm",
  "verifier": "orm",
  "model_id": "Skywork/Skywork-Reward-V2-Qwen3-0.6B",
  "model_revision": "<pinned sha>",
  "question_id": "...",
  "candidate_id": "...",
  "candidate_index": 3,
  "score": -2.71,
  "step_scores": null,
  "min": null, "mean": null, "last": null,
  "n_steps_scored": null, "n_steps_total": null,
  "steps_dropped": 0, "chars_capped": 0, "truncated": false,
  "segmentation": null,
  "input_tokens": 920,
  "latency_s": 0.51,
  "status": "scored",
  "error": null
}
```

`manifest.json` next to it must record: model id and revision, config sha256, dtype, device,
batch size (1 unless you implement batching), max positions, segmentation policy, counts
(scored / failed / skipped / coverage), load and scoring seconds, seconds per candidate,
`python`, `platform`. Add `"hardware": {"gpu": ..., "memory_gb": ...}`.

## 6. Acceptance — these numbers must come back

Scores are deterministic given the same model, dtype, and candidates. Rules are defined in
`scripts/v3_combos_symbolic.py` and `scripts/v4_combos.py`; reuse them, do not re-derive them.

AIME, 50 questions, correct out of 50:

| Rule | N=8 | N=16 |
|---|---:|---:|
| majority vote | 45 | 45 |
| ORM 0.6B argmax | 43 | 42 |
| ORM 1.7B argmax | 45 | 44 |
| vote → 0.6B tie-break | 46 | 46 |
| vote → 1.7B tie-break | 47 | 45 |
| score sum, 0.6B | 45 | 47 |
| score sum, 1.7B | 47 | 47 |

OlymMATH, 10 questions, N=8: vote 4; ORM argmax 4 (both sizes); vote → tie-break 5; score sum 5;
PRM `mean` 5, `last` 4, `min` 2.

If a number is off by even one question, **stop and diagnose**. Do not tune the scorer, the
segmentation, or the aggregation to reproduce the table; a mismatch means the pipeline changed
something it should not have.

## 7. Environment

- GPU: RTX 3060 Laptop, 6 GB. Use bfloat16. The ORM on CPU takes 24 s/candidate — unusable.
- GPU interpreter: `E:\a6-gpu\Scripts\python.exe` (torch 2.14.1+cu126, transformers 5.26).
  The repository `.venv` has no torch; use it only for `pytest`.
- Model caches: `E:\hf\hub\models--Skywork--Skywork-Reward-V2-Qwen3-0.6B`,
  `E:\hf\hub\models--ZaandaTeika--Qwen2.5-Math-1.5B-SHARP-Step`,
  `E:\models\skywork-1.7b` (local directory, 1.7B ORM).
- Set `HF_HOME=E:\hf`, `HF_HUB_OFFLINE=1`, `PYTHONPATH=src`, and run from the repository root.
- Expected runtime: ORM ~0.5 s/candidate, PRM ~0.5 s/candidate; the whole development pool is
  880 candidates, so minutes, not hours.

## 8. Suggested commands

```powershell
cd D:\my_world\学习\NLP\a6
$py = 'E:\a6-gpu\Scripts\python.exe'
$env:PYTHONPATH = 'src'; $env:HF_HOME = 'E:\hf'; $env:HF_HUB_OFFLINE = '1'

& $py scripts/make_packet.py --questions artifacts/pilot-data/aime-late-dev50-seed-42-v2/questions.jsonl `
    --candidates artifacts/pilot-runs/pilot-ac8fffa00b9f42cc9995e7dc398d02a4/candidates.jsonl `
    --out artifacts/packets/dev-aime

& $py scripts/export_scores.py --packet artifacts/packets/dev-aime --verifier orm `
    --config configs/v3-orm-qwen3-0.6b.json --out artifacts/extension-scores/dev-aime-orm-0.6b
```

Repeat for OlymMATH and for the PRM. Then run `scripts/check_dev_scores.py`.

## 9. Tests

- Add offline tests with mocked scorers, mirroring `tests/test_v3_orm.py` (ordering, failure policy,
  NaN, tie-break by earliest index, aggregation on hand-made step scores).
- `pytest` from the repository root; on Windows use a short basetemp to avoid `WinError 206`.
- All existing tests must still pass.

## 10. Report back

Return: the files added or changed, the exact commands run, the four `manifest.json` contents, the
`check_dev_scores.py` table, and any deviation from this document.

**If you cannot run commands or reach the GPU, stop after §4.1–4.3 and say so explicitly. Do not
invent measurements or report numbers you did not compute.**
