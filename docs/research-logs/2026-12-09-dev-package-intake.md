# 2026-12-09 — Development package intake

## Objective

The core owner shipped two archives: the development handoff (OlymMATH exclusion inventory plus
reference-free V1/V2 development score exports) and the post-freeze held-out packet. Intake had to
answer three questions before anything else used the data: are the 20 additional OlymMATH IDs
disjoint from the frozen held-out 50, do the V1/V2 exports join to our saved candidate pools, and do
the exports carry any reference answer or correctness label?

The held-out archive was **not** opened. Its checksum was verified and it stays sealed until the
rule is frozen.

## What arrived

`artifacts/teammate-dev/` after download:

| File | Size | SHA-256 matches sidecar |
|---|---:|---|
| `a6-adaptive-verification-development.zip` | 84,080 B | yes |
| `a6-adaptive-verification-held-out.zip` | 6,525,618 B | yes |

The development archive extracts to `artifacts/teammate-dev/development/`: `README.md`,
`manifest.json`, `olymmath-exclusions.json`, `SHA256SUMS.txt`,
`scores/development/{v1,v2}.jsonl` (160 rows each, 20 questions at N=8).

## Checks

Single command, three checks, from the repository root:

```powershell
.\.venv\Scripts\python.exe scripts\check_dev_package.py
```

Result: `RESULT: PASS (ids=True, schema=True, labels=True)`.

1. **Question IDs.** The four groups in `olymmath-exclusions.json` are pairwise disjoint and sum to
   the pinned 100 rows: 50 frozen main (held-out), 10 existing development, 20 previously excluded,
   20 new eligible. The 20 new IDs are disjoint from the held-out 50, and the package's ten
   existing-development IDs equal our local `artifacts/pilot-data/olymmath-hard-seed-42` IDs.
2. **Schema and join.** Both V1 and V2 exports carry `candidate_id`, `question_id`,
   `candidate_index` (1..8), `benchmark`, `execution_status`, `score_status`, `score_available`,
   `raw_score`; every one of the 160 `candidate_id`s per file exists in our saved candidate pools
   (160/160), so labels can be joined by ID.
3. **Label leakage.** Zero hits for reference-answer, correctness, oracle, selection or accuracy
   keys in `manifest.json`, `olymmath-exclusions.json` and both exports, matched case-insensitively
   against a fixed forbidden set that includes `answer`, `answer_text`, `reference`,
   `reference_answer`, `correct`, `correctness_status`, `gold`, `label`, `oracle`.

## What this changes

- The development pool can be extended by exactly 20 OlymMATH-Hard questions, giving AIME 50 +
  OlymMATH 30. Generation and V1/V2 scoring for the new rows still need to be run; that is the
  CNY 20 item in the plan, and it needs the owner's key.
- V1/V2 exist on development at **N=8** for 20 questions only. The N=10 alignment is not obtained
  by this package, so any comparison with V3/V4 on the 50-question AIME pool stays a cross-question
  comparison until the new generation lands.
- The held-out archive is present and sealed. Recording that it exists is not the same as inspecting
  it; nothing in the plan may be changed on the basis of it.
