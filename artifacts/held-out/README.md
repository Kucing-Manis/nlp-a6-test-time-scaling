# Adaptive verification held-out handoff

Release this archive only after the extension method, configuration and scoring budget
are frozen. It contains the main and repeat input packets and their corresponding
reference-free V1 and V2 scores. The two cohorts have distinct paths. The repeat uses
fresh, independently generated candidates for a frozen subset of the main questions.

| Cohort | AIME | OlymMATH-Hard | Original candidate slots | Slots per verifier |
| --- | ---: | ---: | ---: | ---: |
| Main | 100 | 50 | 1,800 | 1,500 |
| Repeat | 25 | 25 | 600 | 500 |

Each `packets/<cohort>/` directory contains the exact extension `make_packet.py` inputs
for `export_scores.py --packet` after packet construction: `questions.jsonl` and
`candidates.jsonl`. The original candidate text includes the model's proposed answer
when it produced one. All 12 original candidate slots per question were retained, in
their saved order. Every source generation had execution status `completed`, including
truncated outputs. `slot-status.jsonl` preserves generation and format/parse statuses
for all 12 slots. For the matched verifier comparison, use **N=10**, indices 1 through
10. The sidecar marks that prefix. Slots 11 and 12 have no V1/V2 score records under
the frozen verifier protocol. The full packet reader will read all 12 slots, so filter
by `candidate_index <= 10` before invoking a scorer when running the matched comparison.

### Reading the score exports

Join by `candidate_id` and cross-check `question_id` and the one-based `candidate_index`.
Each file carries one row for every slot in its recorded verifier prefix. `score_status` describes
the outcome of the applied score parser. A missing score is JSON null and has
`score_available: false`. `ineligible` means the original candidate did not meet the
reference-free source-answer parsing policy and no verifier request was sent.
`execution_status` and `finish_reason` are from generation. The `verifier_*` fields describe
the judge request. `parse_status` and `extraction_status` describe the candidate's own
output format and answer parsing.

V1 `raw_score` is the original integer rating on 0–100 accepted by `conservative-v2`.
The file also preserves the `strict-v1` score and parser status. V2 uses `process-json-v2`
and includes the `process-json-v1` status. V2 `raw_score` is the minimum step rating on
the original 0–100 scale. Each step carries the judge's description, 1-based index and
integer rating. The separate completeness rating is also on 0–100. The saved aggregate
scores are decimal strings on 0–1. A zero is a valid observed rating.

V2's judge identified and described reasoning steps in order. Its response schema did
not capture character or token offsets, exact source spans, or step-aligned copies of
the candidate text. The corrected parser assigns sequential indices only when all
indices were omitted, flagged as `inferred_step_indices`. Descriptions can summarize
the candidate or record the judge's independent mathematical reasoning.

### Integrity

`manifest.json` records cohort coverage, source artifact identities, extension commit,
and the validation checks. `SHA256SUMS.txt` lists all other members. The ZIP has an
adjacent SHA-256 sidecar. The exports contain candidate/independent judge text and
reference-free statuses and ratings. They carry no reference answer fields, candidate
correctness labels, oracle outcomes, or selection/accuracy outputs.
