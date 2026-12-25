# Adaptive verification development handoff

Use this archive before freezing the method. It contains the OlymMATH exclusion
inventory and the existing reference-free development V1 and V2 score exports.
The held-out packet texts and scores are shipped in the separate post-freeze archive.
The exclusion inventory includes the requested frozen main OlymMATH IDs solely to
prevent overlap. Keep material associated with those IDs out of development.

`olymmath-exclusions.json` records the exact pinned English hard test source and four
disjoint ID groups. Of its 100 rows, 10 were used in development and 20 other rows were
excluded by the frozen protocol. There were 70 eligible main candidates. The frozen
main draw used 50, leaving **20** additional eligible questions, 20 fewer than requested.
The repeat draws from the main set, so it uses no additional questions.
Exclusion categories are copied from the final frozen audit. They cover 10 original
audit exclusions, seven additional non-scalar intervals, one scalar answer that review
could not verify, and two non-representative members of confirmed problem families.
Development rows are listed in their own group and were excluded from main eligibility
by ID and normalized question text.

Development V1/V2 data is limited to **20 questions at N=8**, 10 late-position AIME
and 10 OlymMATH-Hard. Each verifier file has 160 slot records. The development scores
join to the previously saved generation pools by the original candidate IDs.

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
