# Extension work — phase 2 revision 2, and the re-run discipline (task handoff)

Audience: a coding agent with this repository and none of the prior conversation. Read this file top
to bottom. There are two tasks: an offline analysis (Task A) and a documentation task (Task B). Task A
extends one existing script; Task B writes one research log from numbers that already exist. Neither
task needs an API call.

## 0. Read first

1. `AGENTS.md` — repository rules (money, held-out isolation, no commits).
2. `docs/extension-plan.md` — §4 "Primary rule and the replacement procedure" and §5 "Phase 2".
3. `docs/extension-phase1-scoring-task.md` §5 — the exported score record.
4. `docs/research-logs/2026-12-09-dev-package-intake.md` — what the teammate's package contains.
5. `docs/research-logs/2026-12-09-phase2-buckets.md` — the first phase-2 run: its tables are inputs
   for Task A, not something to rewrite.
6. `scripts/phase2_buckets.py` — the script Task A extends. Its V3/V4 output must stay byte-identical.
7. `artifacts/extension-scores/logs/nightly-timing.log` — the re-run log Task B documents. It lives
   under a git-ignored path, which is exactly why Task B exists.

## 1. Where things stand

- **Phase 1 is accepted.** Every development candidate is scored; `scripts/check_dev_scores.py`
  reproduces the pilot table exactly (AIME 45/43/45 vote/ORM0.6B/ORM1.7B, OlymMATH 4/4/4 and PRM
  `min` 2, all at N=8).
- **Phase 2 first run is done.** `scripts/phase2_buckets.py` produced the structural buckets, the
  equal-frequency control and the flat gate frontier, all 17 acceptance rows PASS. Headline: the vote
  is already perfect in the `unanimous` and `clear` buckets, and every verifier's errors land in
  `clear`, while the only headroom sits in `tie`+`near` (9 of 50 AIME questions).
- **A nightly re-run is done.** On an idle machine the six exports were re-run serially into
  `artifacts/extension-scores-staging/`; all six came out with scores equal to the accepted files, were
  copied over, and the acceptance table still passes. Clean timings: 0.539 / 0.914 / 0.671 s per
  candidate on AIME (ORM 0.6B / ORM 1.7B / PRM), 0.670 / 1.295 / 0.807 on OlymMATH. The daytime
  numbers were 1.0–2.3× slower because other work was running.

## 2. Hard constraints

- **Development data only.** Never open `artifacts/teammate-dev/a6-adaptive-verification-held-out.zip`
  and never read anything under `artifacts/held-out/` (the directory does not exist; it must not).
- **Task A is offline.** No API call, no GPU, no generation, no re-scoring, no downloads.
- **Do not modify existing code.** Task A extends `scripts/phase2_buckets.py`; do not touch
  `scripts/check_dev_scores.py`, `scripts/check_dev_package.py`, `scripts/v3_combos_symbolic.py`,
  `scripts/v4_combos.py`, `src/tts/*`, `configs/*`, `scripts/export_scores.py`.
- **Do not re-run the GPU exports.** Their scores are known and reproduced exactly; refresh the numbers
  only if §5 applies.
- **Labels are a scorecard.** Join `correct` by `candidate_id` after a selection is made; never use a
  label to build a signal, pick a threshold or order questions.
- **No tuning.** If a number disagrees with §6, stop and report it; do not adjust grouping, buckets,
  aggregation or the candidate-level tie-break to force agreement.
- **No randomness.** Two runs must produce identical output.
- **Do not commit, push, delete or move anything**, including `artifacts/extension-scores-staging/`,
  the `nightly-timing.log` and the accepted score files.
- Interpreter: `.\.venv\Scripts\python.exe` with `PYTHONPATH=src`, run from the repository root. The
  standard library is enough.

## 3. Task A — phase 2 revision 2

### A1. Put the prompted judges in the same table

The extension exists to compare pretrained with prompted, so V1 and V2 belong in the same table as
V3/V4, on the same questions at the same N.

| Item | Path |
|---|---|
| V1 outcome scores | `artifacts/teammate-dev/development/scores/development/v1.jsonl` |
| V2 process scores | `artifacts/teammate-dev/development/scores/development/v2.jsonl` |

Fields: `candidate_id`, `question_id`, `candidate_index`, `benchmark`, `score_status`,
`score_available`, `raw_score` (integer 0–100), `steps` and `completeness_score` (V2 only).

Rules, both **candidate-level** as the core defines them (`docs/TEAM_HANDOFF.md`, method table):

- **V1** — "highest valid score wins": largest `raw_score`, earliest `candidate_index` on ties.
- **V2** — "highest minimum step score wins": `raw_score` already is that minimum, so take the largest
  `raw_score`, earliest index on ties. Do not recompute it from `steps`, and do not fold in
  `completeness_score` (that variant is secondary and out of scope).

Join by `candidate_id`; keep only rows with `score_status == "scored"` and a non-null `raw_score`. A
candidate without a usable score is unselectable, never zero. Report usable rows out of 160 per
verifier.

**Question set.** V1/V2 exist on 20 questions only (10 AIME + 10 OlymMATH). Compute this table on
exactly those 20, for the vote and all five verifiers (V1, V2, ORM 0.6B, ORM 1.7B, PRM `min`). Print
the 20 IDs and the 40 AIME questions left out, so the table cannot be mistaken for the 50-question one.
Columns as in Table A plus a total row per verifier; also print the per-benchmark split.

### A2. Make the gate two-level

Apply two criteria in order:

1. **Bucket filter** — only questions in `--allowed-buckets` (default `tie,near`) are eligible.
2. **Cost cap** — among eligible questions, order by `(p1, question_id)` ascending and verify at most
   `m = round(f * Q)` of them (`f` from `--fractions`, default `0,30,50,70,100`, `Q` = all questions
   in the pool). If fewer than `m` are eligible, verify only those.

Print the flat rank gate and the two-level gate side by side per verifier and benchmark: verify count,
accuracy, delta versus the vote. The comparison is about the call budget — the filter should hold
accuracy while spending fewer calls.

## 4. Task B — write the timing and reproducibility record

`artifacts/` is git-ignored, so tonight's numbers currently exist only on disk. Create
`docs/research-logs/2026-12-09-nightly-timing.md` with, at minimum:

- the six-row table: directory, `seconds_per_candidate`, `scored`/`failed`/`skipped`,
  `coverage`/`pool_coverage`, the daytime value it replaces, and the speed-up;
- the idle evidence that authorised the run (GPU utilisation, memory, temperature, no python
  processes) and the canary verdict (0.670 s/candidate against the 1.2 threshold);
- the consistency result, stated precisely: every one of the 2,640 score rows has the same
  `candidate_id` set, exact float equality and zero mismatches, i.e. **the re-run changed no score**.
  Do **not** claim byte-identical files: each row carries `latency_s` and each manifest carries
  `load_seconds` / `score_seconds` / `seconds_per_candidate`, which are measurements of that run, so
  the bytes must differ. Record the per-file SHA-256 (they differ, and that is expected) **and** a
  score-projection hash — rows sorted by `candidate_id`, each rendered as `candidate_id<TAB>score`,
  SHA-256 over that text. The projection hash is the cross-run identity; the file hash is only a
  receipt;
- the acceptance result (all rows PASS, `RESULT: PASS`);
- the two wording corrections: (a) the AIME exports' `skipped = 800` are the planned-but-unauthorised
  generation slots, not failures — write "0 failed, 800 unused slots, pool_coverage 0.5", never
  "no skips"; (b) the pilot's 0.42 s/candidate is not comparable to tonight's numbers (different pool
  and settings, plus cold start), so the report uses tonight's table only;
- one sentence on why the timings matter: the extension's claim is "zero API cost", which is only
  meaningful with a measured local cost per candidate.

Do not re-run anything for Task B: take the numbers from `nightly-timing.log` and the six
`manifest.json` files, and say in the log that you did.

## 5. When a re-run is allowed

Only if `scripts/export_scores.py` or a config changes after this handoff. Then, and only then, follow
the discipline the nightly run used:

1. Canary on `dev-olymmath-orm-0.6b`; proceed only if `seconds_per_candidate <= 1.2`; record the idle
   evidence (GPU utilisation ~0, no python processes).
2. Write every export into a fresh staging directory, never over the accepted files.
3. Gate: identical `candidate_id` set, exact float equality, and an equal score-projection hash
   (§4). Per-file SHA-256 will differ by construction — record it, do not require it to match. Copy
   only on a full pass; on any mismatch, stop and report.
4. Append to `artifacts/extension-scores/logs/nightly-timing.log` (append-only) and re-run
   `scripts/check_dev_scores.py`.

## 6. Acceptance — print PASS/FAIL per row, exit non-zero on any FAIL

Phase-1 rows (already accepted; a mismatch means something got re-derived wrongly):

| Check | Expected |
|---|---|
| AIME N=8 vote / ORM 0.6B / ORM 1.7B | 45, 43, 45 of 50 |
| OlymMATH N=8 vote / ORM (both) / PRM `min` | 4, 4, 2 of 10 |
| bucket counts / equal-frequency bins / frontier counts | 50 & 10; 10×5 & 2×5; 0,15,25,35,50 & 0,3,5,7,10 |

Revision-2 rows:

| Check | Expected |
|---|---|
| 20-question set size | 20 (10 AIME + 10 OlymMATH) |
| vote on those 20 | 14 / 20 |
| V1 / V2 | 16 / 20 each (V1 fixes 3, breaks 1; V2 fixes 2, breaks 0) |
| ORM 0.6B / 1.7B / PRM on those 20 | 14 / 14 / 12 (0.6B 2 fixes 2 breaks; 1.7B 1/1; PRM 0/2) |
| AIME half of those 20 | vote 10/10 and every one of the five verifiers 10/10, zero fixes, zero breaks |
| two-level gate, AIME eligible set | exactly 9 questions (`tie` 6 + `near` 3) at every fraction ≥ 30% |
| two-level gate, AIME accuracy | 45 (0.6B), 46 (1.7B), 43 (PRM) at 30/50/70/100%; 45 at 0% |
| two-level gate, OlymMATH eligible set | exactly 3 questions (`tie` 2 + `near` 1) |
| two-level gate, OlymMATH accuracy | 5 (0.6B), 5 (1.7B), 4 (PRM); 4 at 0% |

The AIME PRM figures remain exploratory: phase 1 has no accepted reference row for them.

## 7. Report back

Task A: what changed in `scripts/phase2_buckets.py`, the commands run, the new acceptance rows, and
proof that the V3/V4 tables are unchanged (the flat `phase2-buckets.json` hash, plus the byte-identical
stdout prefix before the revision-2 section; timings do not appear in those files, so byte identity is
meaningful there). Task B: the path of the new log and the projection hash it records.

`.workbuddy-ai/` is now git-ignored and is agent scratch: do not put project content there.

**If you cannot run commands in this repository, do the writing, stop, and say so explicitly. Do not
invent numbers or report results you did not compute.**
