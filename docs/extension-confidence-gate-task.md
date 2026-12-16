# Extension work — low-confidence gate from local ORM scores at N=10 (task handoff)

Audience: a coding agent with this repository and none of the prior conversation. Read this file top to
bottom. One task: on the 80 development questions, build a cost–accuracy curve for a new gate. The gate
statistic is a confidence score computed from the existing local ORM 1.7B scores; when confidence is low,
spend V1 or V2 judge calls on that question (using the existing V1/V2 rules); when confidence is high,
output the vote. Offline; no API call, no GPU, no generation, no re-scoring, zero cost. The held-out
archive stays sealed.

## 0. Read first

1. `AGENTS.md` — repository rules (no commits/pushes, no paid calls, documentation rules).
2. `docs/extension-plan.md` — §4 "Primary rule and the replacement procedure" and §5 "Phase 2": primary
   rules, gate, buckets, `p1`, signal definitions.
3. `docs/research-logs/2026-12-16-n10-strict-b-gate-tau.md` — convention B, the 80-question pool, the
   existing no-gate V1/V2 totals (58/80 each), and the G-only gate table.
4. `docs/research-logs/2026-12-16-per-benchmark-gate-gonly.md` — the current per-benchmark G-only gate
   table (the comparison baseline).
5. `docs/extension-phase2-buckets-task.md` §3 — the documented V1/V2 selection rules (candidate-level,
   earliest `candidate_index` tie-break).
6. `scripts/phase2_n10_extras.py` (`prompted_records`, `build_pools`, `BENCHMARKS`, `PROMPTED`,
   `COLUMNS`), `scripts/phase2_buckets.py` (`load_prompted`, `prompted_pick`), `scripts/phase2_n10_b.py`
   (`local_score_info`), `scripts/phase3_gate_tau.py` (`build_questions`, `build_records`,
   `group_scores`), `scripts/phase3_gate_per_benchmark.py` (reference for style and paths).
7. `docs/research-logs/README.md` and `docs/research-logs/TEMPLATE.md` — required format for the new log.

## 1. Fixed definitions (do not re-decide)

- **Development pool.** 80 questions at N=10: AIME 50, OlymMATH 30; 800 candidates. Convention B applies
  (V3/V4 selectable only when the final answer parses AND the local score row is usable; V1/V2 unchanged:
  only candidates whose final answer parses are selectable; missing scores are missing, never zero).
  The held-out archive `artifacts/teammate-dev/a6-adaptive-verification-held-out.zip` must not be opened
  or extracted, and nothing under `artifacts/held-out/` may be read.
- **Base answer when the gate does not open:** the vote answer (the existing vote rule on parsed
  candidates). Candidate generation is already paid for in both arms and is not part of this comparison.
- **Confidence statistic**, per question q, from local ORM 1.7B (`orm_1.7b`) under the primary aggregation
  `best`:
  - `s(g)` = max usable candidate score among the parsed answer group `g` (convention B usability:
    `status == "scored"`, not truncated, score present, final answer parses);
  - `v` = vote answer group (`vote_key`); `σ_q` = population standard deviation of that question's
    usable candidate scores under ORM 1.7B (the same `sigma` the G+τ analysis used);
  - `c_q = (s(v) − max{s(g) : g ≠ v}) / σ_q`, the max taken over the other parsed answer groups that have
    a score.
  - If the question has no other parsed answer group with a score (on dev this is exactly the
    one-answer-group questions), `c_q = +∞`: they sort last and are gated only at the very end.
  - On dev all 80 questions have `s(v)` defined and `σ_q > 0`; verify this. If a row is missing, stop and
    report instead of inventing a value.
  - This replaces the earlier `lead = s(pick) − s(vote)` statistic, which is 0 on the 57 questions where
    the local verifier's own pick equals the vote and therefore cannot order the gate. Do **not** use
    `1 − c` or any probability calibration; only the ordering matters.
- **Gate direction:** low confidence → spend. No threshold is fixed in advance; the output is the whole
  curve.
- **Budget / curve.** For k = 0..80: sort the 80 questions by `(c_q, question_id)` ascending and gate the
  first k. For each gated question, call the judge; for all other questions, output the vote. Report
  (k, judge calls, accuracy) overall and per benchmark.
- **Judge rules when a question is gated.**
  - Primary judge: **V1**; secondary: **V2**. Report both curves; V1 is the primary.
  - Use exactly the existing candidate-level V1/V2 rules: among candidates whose final answer parses and
    whose prompted score row is usable (`score_status == "scored"`, non-null `raw_score`), take the
    largest `raw_score`, earliest `candidate_index` on ties. For V2, `raw_score` already is the minimum
    step score: do not recompute it from `steps` and do not use `completeness_score`. The chosen
    candidate's parsed answer is the verifier's answer.
  - **Implementation warning.** The documented rule is candidate-level. Do **not** use
    `phase3_gate_tau.build_records`/`pick_group` for V1/V2: that code groups first and breaks ties by the
    earliest candidate index *in the group*, which differs from the documented rule on 8 V1 questions and
    1 V2 question on dev (it would make the all-gated V2 total 57 instead of 58). Use
    `phase2_n10_extras.prompted_records` (it calls `phase2_buckets.prompted_pick`) and join by
    `question_id`.
  - If a gated question has no usable judge pick, fall back to the vote (same fallback as the existing
    gate analysis).
- **Cost accounting.** One judge call per selectable candidate slot on a gated question. The call count
  for a gated question = number of candidates whose final answer parses (`len(question["parsed_ids"])`);
  on dev the 80 questions total **772** parseable candidates (800 − 28 unparseable), per judge (the 28
  unparseable candidates have no call). Non-gated questions = 0 judge calls. The local ORM 1.7B score is
  the free sensor (already computed, zero API cost). Primary x-axis is judge calls; also report k
  (questions gated). Do not invent a CNY estimate; only if the existing per-request usage records give a
  clean frozen-tariff estimate, add it clearly labelled as an estimate.
- **Comparison baseline (read-only).** The existing per-benchmark bucket+p1 gate is not part of the new
  gate. Report its operating points from `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b.json`
  (5/10/30/50% by benchmark, G only) and compute the judge-call cost of those verified sets with the same
  call rule. Also report the zero-call vote (53/80) and all-call V1/V2 (58/80 each) baselines.

## 2. Hard constraints

- **Development data only.** Never open the held-out zip; nothing under `artifacts/held-out/`.
- **Offline** — no API, GPU, generation, re-scoring, downloading, or package installation. The repository
  `.venv` plus stdlib is enough.
- **Existing files are read-only.** Do not modify existing scripts, configs, source files, score
  artifacts, existing JSONs or earlier logs. Allowed writes only: (i) new script
  `scripts/phase3_gate_confidence.py`; (ii) the new JSON and markdown files in §3.2; (iii) one new
  research log; (iv) appending one section at the end of `STATUS.md`. Nothing else. The working tree
  already has uncommitted changes: do not commit, push, revert, delete or move anything.
- **No tuning.** The definitions in §1 are fixed. If an acceptance row fails, stop and report the
  numbers; do not adjust the confidence formula, ordering, judge rule or cost rule to force a match.
- **No randomness.** Two runs must produce byte-identical JSON and markdown. Do not put timestamps,
  durations or variable paths into the output files.
- **Labels are a scorecard only.** Join `correct` after a selection is made; never use a label to build a
  signal, pick a threshold or order questions.
- **Interpreter:** `.\.venv\Scripts\python.exe` with `PYTHONPATH=src`, run from the repository root.
- **Stop sentinel:** before each batch check whether `STOP-EXTENSION` exists in the repository root; if it
  does, make no further changes, write `STOPPED: sentinel` in `STATUS.md` and stop.
- Do not print or write secrets (there should be no need to touch `.env`).

## 3. Task

### 3.1 New script — `scripts/phase3_gate_confidence.py`

Reuse the existing loaders and pipeline; do not copy candidate/answer/group/bucket logic.

- `phase2_n10_extras`: `build_pools(root, timeout)`, `BENCHMARKS`, `PROMPTED`, `COLUMNS`.
- `phase2_buckets`: `load_prompted(path)`, `VERIFIERS`.
- `phase3_gate_tau`: `build_questions(pools)`, `build_records(key, questions, local_info, prompted,
  aggregation)` — use this only for the local ORM 1.7B records (group_scores, vote_key, sigma). Do NOT
  use its V1/V2 records or its `pick_group` tie-break.
- `phase2_n10_extras.prompted_records(pools[bench, "orm_0.6b"], prompted[name], 10)` for each benchmark
  and for `name` in `("v1", "v2")` — these implement the documented candidate-level V1/V2 rules. Join
  by `question_id`; verify all 80 questions line up and that `vote_correct` matches `questions`' vote.

Compute per question: confidence `c_q` as in §1 and the confidence order. For k = 0..80, evaluate overall
80 and per benchmark (AIME 50 / OlymMATH 30) accuracy for vote-only, V1 and V2; fixes, breaks, changed;
cumulative judge calls for V1/V2 (same per-question parseable-slot count for both on dev). The JSON must
contain: the fixed definitions (gate formula, ordering, fractions n/a, cost rule), per-question confidence
components (`question_id`, benchmark, `bucket`, `s(v)`, max other, `sigma`, `c`, number of parsed groups,
parseable slot count, `+∞` flag), every k point for V1 and V2 (overall + per benchmark, fixes/breaks/
changed, cumulative calls, the confidence of the last gated question), the reference block for the
existing per-benchmark gate and the baselines, and the acceptance results.

CLI defaults like `phase3_gate_tau.py`: `--root artifacts/extension-scores-n10`,
`--out artifacts/extension-scores-n10/phase2-b`, `--timeout 8.0`. Print markdown tables (full sweep for
V1 and V2, overall plus per-benchmark, and the reference block) and save them to the markdown output.

### 3.2 Deliverables (paths fixed)

| Deliverable | Path |
|---|---|
| New script | `scripts/phase3_gate_confidence.py` |
| Result JSON | `artifacts/extension-scores-n10/phase2-b/gate-confidence-b.json` |
| Printed markdown tables | `artifacts/extension-scores-n10/logs/gate-confidence-b.md` |
| New research log (new file only) | `docs/research-logs/2026-12-16-confidence-gate-gonly.md` |
| Status note | append a new section at the end of `STATUS.md` (do not edit existing lines) |

Run command (from the repository root):

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe scripts\phase3_gate_confidence.py
```

The research log follows `docs/research-logs/README.md` and `TEMPLATE.md`: objective, work and evidence,
setup, results (the sweep; the first k / call count where each judge reaches its all-gated 58/80 ceiling
and the accuracy at the existing bucket-gate budgets; per-benchmark notes), limitations (development-only,
same 80 questions used for all earlier calibration, 220 new labels await the core owner's re-grade;
non-monotone accuracy as k grows is possible because low-confidence questions can break fixes; exploratory
result, no rule promoted, held-out unseen), next steps.

### 3.3 Acceptance — print PASS/FAIL for every row

- Questions: 80 (AIME 50, OlymMATH 30); candidates 800; parseable candidate slots **772**.
- Confidence: `s(v)` defined and `σ_q > 0` on all 80; one-parsed-group (`c = +∞`) questions **22**;
  `c < 0` **23**; `c > 0` **35**; `c == 0` **0**.
- k = 0: vote 53/80 (AIME 45/50, OlymMATH 8/30); V1 and V2 identical to vote; 0 calls.
- k = 80 (all gated): V1 **58/80** (AIME 45, OlymMATH 13); V2 **58/80** (AIME 45, OlymMATH 13);
  772 calls each. (V2 must be 58, not 57 — this catches reuse of the group-level tie-break.)
- All 80 × 2 candidate-level V1/V2 picks are parseable (in `parsed_ids`).
- Two consecutive runs give byte-identical JSON and markdown (same sha256).
- Pre-existing artifacts unchanged (`gate-gonly-per-benchmark-b.json`, `gate-tau-b.json`,
  `phase2-n10-b.json`, earlier logs); `artifacts/held-out/` does not exist and the held-out zip was never
  opened; `git status --short` shows only the expected new files (plus pre-existing uncommitted work).
- Reference block matches `gate-gonly-per-benchmark-b.json`: existing gate V1/V2 per-benchmark accuracy at
  5/10/30/50% (e.g. 30%/50% pooled V1 56/80, V2 56/80); its call counts use the same parseable-slot rule.
- The 22 one-group questions sit at the end of the order (c = +∞); confirm that gating them does not
  change accuracy but does add calls.

### 3.4 Handback

Report: the files created, the exact command, the two-run determinism result, every §3.3 acceptance row
with PASS/FAIL, the sweep (judge calls / accuracy for V1 and V2, overall and per benchmark), the first
k and call count where each judge reaches its all-gated 58/80 ceiling, comparison to the existing
bucket+p1 gate and the baselines, and any mismatch. End `STATUS.md` with either
`NEXT: freeze block for the owner (stage 5)` or `STOPPED: <reason>`.
