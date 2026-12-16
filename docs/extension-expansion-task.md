# Extension — expand the development pool to 80 questions at N=10, then freeze (task handoff)

Audience: a coding agent with this repository and none of the prior conversation. This is a staged
plan with a hard money gate. Read it top to bottom before touching anything.

## 0. Read first

1. `AGENTS.md` — repository rules, especially: no paid requests without explicit approval, credentials
   only from environment variables, never commit.
2. `docs/EXTENSION_WORKFLOW.md` §5 — cost accounting and the freeze-before-held-out rule.
3. `docs/extension-plan.md` — the decisions this plan executes (pool size, N, primary rule, gate).
4. `docs/extension-phase1-scoring-task.md` and `docs/extension-phase2-buckets-task.md` — the scoring
   contract and the analysis contract, including the score-projection-hash rule.
5. `docs/research-logs/2026-12-09-*.md` — intake, phase 2, nightly timing.
6. `artifacts/teammate-dev/development/README.md` — what the teammate shipped.

## 1. Where things stand

- Phase 1 accepted; phase 2 revision 2 accepted. Current development pool: **AIME 50 questions with 16
  saved candidates each, OlymMATH-Hard 10 questions with 8 each**.
- The pool must become **AIME 50 + OlymMATH-Hard 30 = 80 questions at N = 10**. OlymMATH's source
  pool has exactly 20 further eligible questions, no more.
- The held-out archive (`artifacts/teammate-dev/a6-adaptive-verification-held-out.zip`) is downloaded
  and **sealed**. It is opened only after stage 5.
- Already fixed, do not re-open: local-verifier primary rules (ORM argmax, PRM `min`), the two-level
  gate, and the rule that no rule may be chosen after seeing held-out results.

## 2. Hard constraints

- **Money.** The paid work in stage 2 needs the owner's explicit go-ahead in the conversation, for the
  exact call budget below. Until then, stage 1 only. Put the key in the environment variable
  `DEEPSEEK_API_KEY`; never print it, echo it, log it, paste it into a chat or commit it. Always dry-run
  the planner (no `--live`) and report the planned call count before asking.
- **Budget cap.** 1,680 new logical calls, ≤ CNY 21 including retries. If the plan exceeds the cap,
  stop and report; do not trim by dropping questions.
- **Development data only.** Never open the held-out archive, never read `artifacts/held-out/`.
- **Do not modify core methodology.** `src/tts/{m1,m2,m3,m3_process,m3_evaluation,answer_evaluation,pilot_evaluation}.py`,
  the `run_*`/`evaluate_*` scripts and existing `configs/` stay as they are. Add new files; if a runner
  needs a new option, add the option rather than changing an existing default.
- **Never put reference answers or correctness labels into any generator, refiner or verifier input.**
- **Do not commit, push, or delete artifacts.** Keep every prior run directory.
- **No tuning.** The only permitted rule change is the pre-declared replacement procedure in
  `docs/extension-plan.md` (margin must beat primary on development with a < 5% chance under "both
  equally good"), and it is recorded, not silently applied.

## 2b. Unattended (overnight) runs

The owner may start this overnight and sleep. That is allowed only under these extra conditions, and
they override any urge to "finish the whole thing":

1. **Write `STATUS.md` in the repository root** at the end of every stage: stage number, what ran,
   counts, cost observed, acceptance result, and either `NEXT: <stage>` or `STOPPED: <reason>`. Never
   leave the machine without that file matching reality.
2. **Stage 1 gates the spend.** If any check in §3.5 fails — sha256, ID overlap, 30-row pool, dry-plan
   call counts, slots 1–8 untouched — write `STOPPED`, make no paid call, and end the night.
3. **Print the slot ledger before spending.** For every one of the ten existing OlymMATH questions,
   print the candidate indices that will be requested (must be exactly `9` and `10`) and for the 20 new
   ones (`1`–`10`). If any existing index 1–8 appears in the plan, stop.
4. **Canary first, then widen.** The canary run must show: 10 generations for one new question, the
   observed cost of that call batch, and one candidate in the frozen format. Only then continue.
5. **Stop conditions, checked after every batch**: a failed-call rate above 2%, an observed cost more
   than 10% above the tariff estimate, any `--live` run that requests a slot outside the ledger, or any
   exception. On a stop: record it, do not retry more than the script's own transient retries, do not
   spend the remaining budget on a workaround.
6. **Never run stage 3 while stage 2 is incomplete**, and never open the held-out archive for any
   reason, including "just checking".
7. Before starting, confirm the machine will not sleep: check the Windows power plan, keep it plugged
   in, and confirm the DeepSeek balance covers CNY 25. If the balance is below that, stop and say so —
   a half-finished pool is worse than a late one.
8. **Stop sentinel.** Before every batch, check whether the file `STOP-EXTENSION` exists in the
   repository root. If it does, make no further request, write `STOPPED: sentinel` in `STATUS.md` and
   end. A human supervising the run uses that file to stop you without touching the machine.

## 3. Stage 1 — build the 80-question pool (offline, zero cost)

### 3.1 Fetch the twenty new questions

Pinned source, from `artifacts/teammate-dev/development/olymmath-exclusions.json` (`source` block):

```
https://huggingface.co/datasets/RUC-AIBOX/OlymMATH/resolve/b30d1a2812371c1675d3f1ea28b9026a3b0b4eea/data/OlymMATH-EN-HARD.jsonl
sha256 = f43b48f5569a5e6d3068e110f8ce6c5ec641ba4d6ba06d9a91a1c944526b7be4
```

Save it as `artifacts/external/OlymMATH-EN-HARD.jsonl` and verify the SHA-256. If the machine cannot
reach the network, stop and ask the owner to place that one file there; do not substitute another
snapshot.

### 3.2 Verify the IDs

- The file has 100 rows.
- The 20 `remaining_eligible_question_ids` are all present, and none of them is in
  `frozen_main_question_ids` or `existing_development_question_ids`.
- The 10 `existing_development_question_ids` match `artifacts/pilot-data/olymmath-hard-seed-42/questions.jsonl`
  by ID and normalized text.

### 3.3 Build the pool directory

Create `artifacts/pilot-data/olymmath-hard-30/` with `questions.jsonl` = the 10 existing questions
(copied unchanged, same `question_id`) + the 20 new ones, in ID order, 30 rows total; plus a
`manifest.json` recording the source URL, source sha256, both ID lists and the build command.

### 3.4 Plan the generation

Use the frozen generator settings (`deepseek-flash`, thinking disabled, temperature 0.7, cap 8192) and
the frozen answer-evaluation policy. The new candidates needed:

| Group | Slots already saved | Slots needed at N=10 | New slots |
|---|---|---:|---:|
| AIME 50 | 16 each (800) | 10 each (500) | **0** — truncate only |
| OlymMATH 10 existing | 8 each (80) | 10 each (100) | **20** (indices 9–10) |
| OlymMATH 20 new | 0 | 10 each (200) | **200** |
| **Total generation** | | | **220** |

`scripts/run_pilot.py` currently authorizes whole prefixes (`--stage 8|16|32`). Add an option that
authorizes **slot subsets** (e.g. `--slots 9-10` for an existing run) so the ten existing OlymMATH
questions can be extended without regenerating slots 1–8. Acceptance: after planning, slots 1–8 of
those ten questions are byte-identical to the saved run and no request targets them.

M2 refinements: 3 per question (D = 2, 3, 4) → 240 needed, 60 exist (20 questions × 3), **180 new**.

V1 and V2: one score per eligible candidate at N=10 → 800 each needed, 160 each exist, **640 new each**.

Budget: 220 + 180 + 640 + 640 = **1,680 logical calls**, ≈ CNY 0.0115 each plus ~2% retries ≈ **CNY 20**.

### 3.5 Stage-1 acceptance

- `olymmath-hard-30/questions.jsonl` has 30 rows, 10 of them byte-identical to the old file.
- The dry plan reports exactly 220 generation calls, 180 refinements, and separate plans for 640 V1
  and 640 V2 scoring calls; no question is dropped and no existing slot is re-requested.
- No secret appears in any log or file (`Select-String` the new files for the key if in doubt).

Stop here and report unless the owner has authorised the spend.

## 4. Stage 2 — the paid runs (only with explicit authorisation)

Run in this order, smallest first, and stop on the first sign of trouble:

1. **Canary**: one new OlymMATH question, 10 generations. Check cost per call against the tariff,
   inspect one candidate for the frozen format, then continue.
2. Generation: the remaining 210 slots.
3. M2 refinements: 180 calls.
4. V1 scoring: 640 calls, then V2 scoring: 640 calls, using the frozen prompts (`conservative-v2`,
   `process-json-v2`).

Record for each run: the run manifest, the exact prompt/config identifiers, request counts, retries,
failures, and the DeepSeek balance before and after (actual expense, not token arithmetic). A failed
or truncated call follows the existing failure policy; never silently regenerate an answer.

Acceptance: 800 candidates at N=10 for 80 questions (500 AIME reused + 300 OlymMATH), V1 and V2 each
with 800 scored-or-failed records, every failure recorded with its reason, and no question removed
from the denominator.

## 5. Stage 3 — score the new candidates with the local verifiers (GPU, no API cost)

Re-score the whole 80-question pool at N=10 into a new directory `artifacts/extension-scores-n10/`
(never overwrite `artifacts/extension-scores/`). Three runs per benchmark: ORM 0.6B, ORM 1.7B, PRM,
using the existing configs and `scripts/export_scores.py`.

Do it through the staging discipline of `docs/extension-phase2-buckets-task.md` §5, with one addition:
the overlap with the N=8 files is a free determinism check. For the candidates that already existed,
the **score-projection hash** (rows sorted by `candidate_id`, `candidate_id<TAB>score`) must match the
N=8 export exactly; the file SHA-256 will differ because `latency_s` is per run. Report both.

## 6. Stage 4 — analysis at N=10

1. Re-run with the N=10 exports:

   ```powershell
   $env:PYTHONPATH = 'src'
   .\.venv\Scripts\python.exe scripts\phase2_buckets.py --n 10 `
       --root artifacts/extension-scores-n10 `
       --out artifacts/extension-scores-n10/phase2
   ```

   Its built-in acceptance block self-skips at N ≠ 8 by design; verify by hand instead:
   - buckets sum to 80, AIME 50 and OlymMATH 30;
   - equal-frequency bins of 16 questions each;
   - frontier verify counts 0, 24, 40, 56, 80 (30/50/70/100% of 80);
   - frontier at 0% equals the vote, at 100% equals verifier-only.
2. Report the V1/V2 table at N=10 now that all 80 questions have prompted scores, next to V3/V4.
3. **Calibrate the gate at N=10**: recompute the `p1` distribution over 80 questions, record the
   two-level gate (allowed buckets × cost cap) and the implied `g` for 30/50/70%. `p1` is biased
   upward at small N, which is why the gate may not carry over from N=8 unchanged — state the numbers,
   do not port them.
4. Write `docs/research-logs/2026-12-10-n10-buckets.md` with the tables, the acceptance block, and one
   paragraph answering whether the consistency signal now separates fix from break.

## 7. Stage 5 — freeze, then held-out

Freeze means written down and committed by the owner, not merely decided:

- the scoring configuration (models, revisions, dtype, context limit, segmentation, aggregations);
- the primary rule per verifier and the list of secondaries;
- the gate definition: allowed buckets, cost cap, the `g` values at N=10;
- the analysis script and its configuration hash;
- the exact commands and the expected input schema for the held-out packet.

Produce the handback block from `docs/EXTENSION_WORKFLOW.md` §7 and give it to the owner. **Only after
the owner confirms the freeze** may the held-out archive be opened, and only to run the frozen rule;
labels stay with the core owner, who returns aggregate accuracy, coverage and call counts.

## 8. Report back

Per stage: what was created or changed, the exact commands, the counts and costs actually observed,
the acceptance results, and any deviation. If you cannot run a stage (no network, no key, no GPU),
stop and say which stage is blocked and why. Never invent numbers.

**Do not start stage 2 without an explicit "go" for the 1,680-call budget.**
