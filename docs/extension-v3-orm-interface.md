# Extension interface — V3 ORM scorer (blind-run ready)

Reference-free scoring of saved candidate solutions with a pretrained outcome reward model.
This document is the contract for blind execution: the scorer consumes a packet that contains
questions and candidate text only, and returns one score per candidate.

Status: pilot-verified on the development pools; not yet run on held-out data. Nothing here has
been tuned on held-out accuracy.

## What is frozen

| Item | Value |
|---|---|
| Code | branch `extension/local-verifiers`, entrypoint `scripts/export_scores.py` |
| Adapter | `src/tts/v3_orm.py` (`OrmConfig`, `score_run`, `load_scorer`) |
| Model | `Skywork/Skywork-Reward-V2-Qwen3-0.6B`, revision `8c14a4e9e6321deaf572544339b16b8d6bbe8886` |
| Config | `configs/v3-orm-qwen3-0.6b.json`, sha256 `e849f1f6abee05a74f54817505208e161f30b0ae05e23943c10c4b9162984b74` |
| Scoring semantics | Bradley-Terry reward: `logits[0][0]` of `AutoModelForSequenceClassification(num_labels=1)`; higher is better; no system prompt; input truncated at 8192 tokens |
| Licence | Apache-2.0 |

Selection is deliberately **not** part of this interface. The scorer emits scores; any rule that
maps scores to a chosen answer is evaluated separately, so the same score file supports every
comparison.

## Input packet

Two JSONL files in one directory. Both may carry extra metadata; the reader rejects any record
containing a reference or correctness field (`correct`, `correctness_status`, `reference_answer`,
`reference`, `score`, `label`).

`questions.jsonl`

```json
{"question_id": "aime:2024:aime-ii:13", "question_text": "..."}
```

`candidates.jsonl`

```json
{"candidate_id": "<run>/<question_id>/<index>", "question_id": "aime:2024:aime-ii:13",
 "candidate_index": 1, "content": "..."}
```

`candidate_id` and `candidate_index` are preserved verbatim in the output; `candidate_index` is
what defines the earliest-index tie-break.

## Output

`scores.jsonl`, one record per attempted candidate, in `(question_id, candidate_index)` order:

```json
{"method": "v3-orm",
 "candidate_id": "<run>/<question_id>/<index>",
 "question_id": "...", "candidate_index": 1,
 "config": {"model_id": "...", "revision": "...", "max_tokens": 8192, "dtype": "bfloat16"},
 "input_tokens": 4632, "truncated": false,
 "status": "scored", "score": 5.125, "error": null}
```

`status` is `scored` or `failed`. A failed row has `score: null` and an `error` string; **a failure
is not a zero** and must be excluded from ranking. `truncated: true` marks an input cut at the
8192-token limit; those scores are still valid but should be reported separately.

`manifest.json` records the config, its sha256, coverage counts, model revision, device, timings
and the Python/platform strings. A run is identified by that file plus the commit.

## Commands

Install the package into the environment that has a GPU build of torch, then run from the
repository root:

```powershell
python -m pip install -e ".[dev]"
python scripts/export_scores.py --packet <packet-dir> --out <out-dir> `
    --config configs/v3-orm-qwen3-0.6b.json --device cuda
```

Set `HF_HOME` to a directory with enough space (about 1.2 GB for this checkpoint). The entrypoint
needs no API key and makes no network calls once the checkpoint is cached.

## Verification performed

Sanitized packet `artifacts/packets/dev-olymmath` (10 OlymMATH-Hard development questions,
80 candidates) reproduces the pilot scores exactly: 80/80 scored, 0 failed, **0 score differences**
against `artifacts/v3-orm/pilot-0.6b-gpu/scores.jsonl`. 0.43 s/candidate on an RTX 3060 Laptop.

Offline tests: `tests/test_v3_orm.py` (13 tests, no model download, no network).

## Known limits

- The model is a general preference reward model, not a mathematics verifier. It ranks response
  quality; correctness is only indirectly related.
- 4096-token inputs and longer solutions: only the 0.6B ORM is packaged here; the step-level PRM
  pilot (`scripts/v4_pilot.py`) is not yet part of this interface.
- Latency figures are for one 6 GB laptop GPU at batch size 1.
