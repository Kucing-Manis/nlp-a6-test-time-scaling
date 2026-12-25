# Held-out full ungated local verifier scores (V3 ORM / V4 PRM)
Package root: `artifacts/teammate-handoff/held-out-local-scores-full/`
## Scope and protocol
- **Cohorts/benchmarks**: `main/aime` (100 questions, 1,000 candidates), `main/olymmath-hard` (50 q, 500 c), `repeat/aime` (25 q, 250 c), `repeat/olymmath-hard` (25 q, 250 c). Total 1,500 + 500 = 2,000 candidates per verifier, 6,000 rows across 3 verifiers.
- **N=10 matched prefix**: inputs are `artifacts/held-out/packets-n10/<cohort>/<benchmark>` containing `candidate_index` 1–10 only (10 per question). Slots 11–12 are excluded; `packets-verified` and the 12-slot `packets` were NOT used.
- **Ungated**: every candidate in the N=10 prefix was scored by every verifier. No adaptive gate, no gating decision, no candidate selection/abstention was applied; these are raw per-candidate verifier scores for downstream matched comparison.
- **Reference-free**: packets and scores carry no reference answers, correctness labels, oracle outcomes, or selection/accuracy outputs.
- **Frozen configs unchanged**: all three configs verified by SHA-256 before and after scoring; each manifest `config_sha256` matches its config file. No frozen docs, rules, predictions, or `artifacts/held-out/local-scores/` were modified.
- **Reuse**: `main/aime-orm-0.6b` (1,000 rows, 1,000 scored, scored 2026-12-17) copied byte-identically from `artifacts/held-out/local-scores/main/aime-orm-0.6b`. The other 11 cells were newly scored on 2026-12-22.

## Models
| Cell suffix | Verifier / method | model_id | model_revision | weights_sha256 | config_sha256 |
| --- | --- | --- | --- | --- | --- |
| orm-0.6b | V3 ORM (`v3-orm`) | Skywork/Skywork-Reward-V2-Qwen3-0.6B | 8c14a4e9e6321deaf572544339b16b8d6bbe8886 | null (HF snapshot) | e849f1f6abee05a74f54817505208e161f30b0ae05e23943c10c4b9162984b74 |
| orm-1.7b | V3 ORM (`v3-orm`) | E:/models/skywork-1.7b (upstream Skywork/Skywork-Reward-V2-Qwen3-1.7B) | null | 117da8e3a6c3e9c9b9b66e74d69373b8f186e7fe27be2d64e0bb18510c9a07d9 (sha256 of model.safetensors, verified) | 3124556dc75ddd70c42befc5f5124486e2cae1abc0ad20725ff1b7326b280f22 |
| prm | V4 PRM (`v4-prm`) | ZaandaTeika/Qwen2.5-Math-1.5B-SHARP-Step | 0a13e2756ae08bfe09288704e85aed583ff4746d | null (HF snapshot) | 6ff9efe475fde7c93de240bcd1fc775a8d32a27055219869fcc02e7ca4adbd60 |

## Cell inventory
| Cell | Questions | Candidates | Scored | Failed | Truncated | Load (s) | Score (s) | s/cand |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| main/aime-orm-0.6b | 100 | 1000 | 1000 | 0 | 15 | 15.6 | 506.3 | 0.506 |
| main/aime-orm-1.7b | 100 | 1000 | 1000 | 0 | 15 | 17.5 | 607.1 | 0.607 |
| main/aime-prm | 100 | 1000 | 1000 | 0 | 61 | 13.9 | 410.8 | 0.411 |
| main/olymmath-hard-orm-0.6b | 50 | 500 | 500 | 0 | 32 | 10.1 | 225.3 | 0.451 |
| main/olymmath-hard-orm-1.7b | 50 | 500 | 500 | 0 | 32 | 14.0 | 423.7 | 0.847 |
| main/olymmath-hard-prm | 50 | 500 | 500 | 0 | 34 | 15.0 | 242.5 | 0.485 |
| repeat/aime-orm-0.6b | 25 | 250 | 250 | 0 | 1 | 10.4 | 94.4 | 0.378 |
| repeat/aime-orm-1.7b | 25 | 250 | 250 | 0 | 1 | 12.6 | 150.3 | 0.601 |
| repeat/aime-prm | 25 | 250 | 250 | 0 | 17 | 13.6 | 108.5 | 0.434 |
| repeat/olymmath-hard-orm-0.6b | 25 | 250 | 250 | 0 | 8 | 9.3 | 107.5 | 0.43 |
| repeat/olymmath-hard-orm-1.7b | 25 | 250 | 250 | 0 | 8 | 13.8 | 201.6 | 0.806 |
| repeat/olymmath-hard-prm | 25 | 250 | 250 | 0 | 19 | 12.3 | 113.7 | 0.455 |

All 12 cells pass acceptance: questions/candidates match `packets-n10` (1000/500/250/250), `scored == candidates`, `failed == 0`, candidate_id sets identical to packets, `candidate_index` in 1–10, config hashes unchanged, no correctness/label fields. For all 4 PRM cells every row has `score == min` (verified). `truncated` counts rows whose input hit the token limit (ORM: 8192 tokens; PRM: position limit during segmentation).

## Runtime fields
Each `scores.jsonl` row has: `cohort`, `benchmark`, `method`, `verifier`, `model_id`, `model_revision`, `question_id`, `candidate_id`, `candidate_index`, `score`, `step_scores`, `min`, `mean`, `last`, `n_steps_scored`, `n_steps_total`, `steps_dropped`, `chars_capped`, `truncated`, `segmentation`, `input_tokens`, `latency_s`, `status`, `error`. ORM-only PRM fields are `null`/0 for ORM rows. ORM `score` is the raw Bradley-Terry logit; PRM `score` is the minimum step probability and equals `min`. Each cell also has `manifest.json` with config identity, counts, timings, hardware and `config_sha256`.

## Reproduction
Environment: `E:/a6-gpu/Scripts/python.exe`, `PYTHONPATH=src`, `HF_HOME=E:/hf`, `HF_HUB_CACHE=E:/hf/hub`, `HF_HUB_OFFLINE=1`. Canary first (1 question, 2 candidates; observed 0.4 / 0.6 / 0.5 s per candidate for orm-0.6b / orm-1.7b / prm, limit 1.2 s). From repo root:/n```bash
export PYTHONPATH=src HF_HOME=E:/hf HF_HUB_CACHE=E:/hf/hub HF_HUB_OFFLINE=1
PY=/e/a6-gpu/Scripts/python.exe
for cohort in main repeat; do for bench in aime olymmath-hard; do
  for spec in "orm:configs/v3-orm-qwen3-0.6b.json:orm-0.6b" "orm:configs/v3-orm-qwen3-1.7b.json:orm-1.7b" "prm:configs/v4-prm-sharp-step.json:prm"; do
    verifier="${spec%%:*}"; rest="${spec#*:}"; config="${rest%%:*}"; suffix="${rest##*:}"
    "$PY" scripts/export_scores.py --packet "artifacts/held-out/packets-n10/$cohort/$bench" \
      --verifier "$verifier" --config "$config" --benchmark "$bench" --cohort "$cohort" \
      --out "artifacts/held-out/local-scores-full/$cohort/$bench-$suffix"
  done
done; done
```
Check `STOP-EXTENSION` sentinel before batch runs. Note: the first attempt of `repeat/aime-orm-1.7b` OOM'd at 210/250 on the 6 GB RTX 3060 Laptop GPU; rerunning with `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` completed 250/250. No config or code change was made.

## Timing
- Batch wall clock: 2026-12-22 21:34:36–22:24:50 CST (50m14s), including one failed 3-minute OOM attempt of `repeat/aime-orm-1.7b`.
- Newly run 11 cells runtime (load + score): 2,827.9 s (~47.1 min).
- All 12 cells runtime including the reused 2026-12-17 `main/aime-orm-0.6b` (521.9 s): 3,349.8 s (~55.8 min).

## Integrity
`SHA256SUMS.txt` lists every `scores.jsonl`, every `manifest.json`, the three frozen configs, this README and `inventory.json` with paths relative to the package root.
