# Extension work — V1/V2 G+τ recheck under the documented candidate-level rule (task handoff)

Audience: a coding agent with this repository and none of the prior conversation. Read this file top to
bottom. One task: recheck the V1/V2 rows of the 2026-12-16 G/G+τ table using the documented
candidate-level V1/V2 selection rule, compare with the existing table, and report exactly what changes.
Offline; development-only; no API call, no GPU, no generation, no re-scoring, zero cost. The held-out
archive stays sealed.

## 0. Read first

1. `AGENTS.md` — repository rules (no commits/pushes, no paid calls, documentation rules).
2. `docs/research-logs/README.md` and `docs/research-logs/TEMPLATE.md` — correction and log format.
3. `docs/extension-plan.md` — §4 "Primary rule and the replacement procedure" and §7 "Phase 3 — rule
   and calibration" (G only / G+τ, τ grid, two aggregations, leave-one-question-out CV).
4. `docs/research-logs/2026-12-16-n10-strict-b-gate-tau.md` — the table being rechecked.
5. `docs/extension-phase2-buckets-task.md` §3 — the documented candidate-level V1/V2 rules.
6. `docs/extension-confidence-gate-task.md` §1 and `docs/research-logs/2026-12-16-confidence-gate-gonly.md`
   — the tie-break warning and the candidate-level implementations.
7. `scripts/phase3_gate_tau.py` — the existing implementation (group-level `pick_group` tie-break); do
   not modify it.
8. `scripts/phase3_gate_confidence.py` (`build_judge_data` provides candidate-level V1/V2 outcomes),
   `scripts/phase2_n10_extras.py`, `scripts/phase2_buckets.py`, `scripts/phase2_n10_b.py`.

## 1. Fixed definitions (do not re-decide)

- **Data.** 80 development questions at N=10: AIME 50, OlymMATH 30; 800 candidates; 772 parseable
  candidate slots. Convention B applies. Held-out stays sealed.
- **Documented V1/V2 rule.** Candidate-level: among candidates whose final answer parses and whose
  prompted score row is usable (`score_status == "scored"`, non-null `raw_score`), take the largest
  `raw_score`, earliest `candidate_index` on ties (`phase2_buckets.prompted_pick`). For V2,
  `raw_score` is already the minimum step score; do not recompute from `steps` and do not use
  `completeness_score`. The chosen candidate's parsed answer group is the verifier's answer;
  correctness is the candidate-level outcome from `phase2_n10_extras.prompted_records` /
  `phase3_gate_confidence.build_judge_data`.
- **The discrepancy.** `phase3_gate_tau.build_records`/`pick_group` groups candidates first and breaks
  ties by the earliest candidate index *in the group*; this differs from the documented rule on 8 V1
  questions and 1 V2 question on dev. `phase3_gate_tau` also gives all-gate V2 57/80, while the
  documented candidate-level rule gives V2 58/80. All V1/V2 candidate-level picks are parseable
  (verified on dev). Local verifiers V3/V4 have 0 pick-correctness differences between the two
  implementations on dev; they are not the subject of this task.
- **Recheck scope: the 2026-12-16 G/G+τ table, primary aggregation `best`, V1 and V2 only.**
  Use the gate from that table: pooled two-level gate, allowed buckets `tie` + `near` (17 eligible),
  fractions 30/50/70% with `m = round(f * 80)` = 24/40/56, which all verify the same 17 questions. Use
  `phase3_gate_tau.verified_sets(questions)` (or reproduce it). Do not recompute the new per-benchmark
  frozen G-only table here; only add the control check in §3.3.
- **Corrected record construction for V1/V2.**
  - `score_map = phase3_gate_tau.question_scores(name, question, local_info, prompted)` for V1/V2
    (usable prompted raw scores restricted to parsed candidates);
  - `scores = phase3_gate_tau.group_scores(question, score_map, "best")`; `sigma` =
    population standard deviation of `score_map` values (same `sigma` as the existing analysis);
  - candidate-level `pick_group` = judge data's `pick_group`; `pick_correct` = its
    `verifier_correct`; `available` = its `available`;
  - `lead = scores[pick_group] - scores[vote_key]` when the pick is available and both groups have a
    score, else None; `changed = pick_group != vote_key`;
  - build a record with the same fields `phase3_gate_tau.outcome` expects (`available`, `pick`,
    `pick_correct`, `lead`, `sigma`, `question_id`, `vote_correct`, `vote_key`, ...). `pick` is the
    answer-group key.
  - G only: if verified and available → `pick_correct`; else the vote.
  - G+τ: if verified, available, `sigma > 0`, `lead > tau * sigma` and `pick != vote_key` → use
    `pick_correct`; else the vote. `tau = "inf"` is the vote endpoint.
  - τ grid, leave-one-question-out CV (ties → larger τ), dev-best τ, plateau, and the one-sided sign
    test vs G only: identical to `phase3_gate_tau.py` (`TAU_GRID`, `ALL_TAUS`, `cv_for`,
    `sign_test_p`, etc.). You may reuse `phase3_gate_tau.outcome/summarize/cv_for/sign_test_p` with
    the corrected records; do not modify that module.
  - Do not change the secondary `sum` results; they are a different aggregation and not the documented
    V1/V2 rule. Note in the log that `sum` stays the existing secondary result.
- **Old values to compare against (from the 2026-12-16 log, primary `best`):**
  V1: G only 56/80, G+τ τ = 1.25, G+τ dev 58/80, CV 57/80, one-sided p vs G only 0.3125.
  V2: G only 56/80, G+τ τ = 1.5, G+τ dev 57/80, CV 57/80, one-sided p vs G only 0.5.
  Also compare the full τ grid / plateau where useful. Report every changed cell and state whether
  the G-only-vs-G+τ conclusion changes (e.g., a G+τ row becoming significant at p < 0.05 or a ranking
  flip). If it does, flag it for the owner; do not promote anything.

## 2. Hard constraints

- **Development data only.** Never open the held-out zip; nothing under `artifacts/held-out/`.
- **Offline** — no API, GPU, generation, re-scoring, download or install; repository `.venv` plus
  stdlib is enough.
- **Existing files are read-only.** Do not modify existing scripts, configs, source, score artifacts,
  existing JSONs or earlier logs. Allowed writes only: (i) new script
  `scripts/phase3_gate_tau_v1v2_candidate.py`; (ii) the new JSON and markdown in §3.2; (iii) one new
  research log (a correction entry); (iv) append one section to `STATUS.md`. Do not commit, push,
  revert, delete or move anything (the working tree already has uncommitted changes).
- **No tuning.** The definitions in §1 are fixed. If an acceptance row fails, stop and report; do not
  change the pick rule, gate, τ grid or CV to force a match.
- **No randomness.** Two runs must produce byte-identical JSON and markdown; no timestamps, durations
  or variable paths in output files.
- **Labels are a scorecard only.** Join `correct` after selection; never use a label to build a
  signal, pick a threshold or order questions.
- **Interpreter:** `.\.venv\Scripts\python.exe` with `PYTHONPATH=src`, from the repository root.
- **Stop sentinel:** check `STOP-EXTENSION` in the repository root before each batch; if present, make
  no further changes, write `STOPPED: sentinel` in `STATUS.md` and stop.
- No secrets (no need to touch `.env`).

## 3. Task

### 3.1 New script — `scripts/phase3_gate_tau_v1v2_candidate.py`

Reuse the existing loaders and the pipeline; do not copy candidate/answer/group/bucket logic.

- Build pools, prompted data, local-info, questions as `phase3_gate_confidence.py` does:
  `phase2_n10_extras.build_pools`, `phase2_buckets.load_prompted`, `phase2_n10_b.local_score_info`,
  `phase3_gate_tau.build_questions`.
- Build candidate-level V1/V2 judge data with `phase3_gate_confidence.build_judge_data` (or
  equivalent using `prompted_records`/`prompted_pick`); verify all 160 picks are parseable and the
  vote matches `questions`.
- For V1 and V2 build corrected records as in §1. For each judge, compute for each verified set in
  `verified_sets(questions)` (30/50/70%): G-only summary, full τ grid, dev-best τ, dev-best summary,
  plateau, CV, one-sided vs-G-only stats. Also compute all-gate (no gate) and vote-only totals.
- For the control, compute the existing frozen per-benchmark G-only table for V1/V2 **under the
  candidate-level rule**: use the verified sets from
  `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b.json` (fractions 5/10/30/50,
  per benchmark), apply G only, and compare each per-benchmark and pooled V1/V2 `best` cell with the
  existing JSON. Report PASS/FAIL per cell; do not rewrite the existing JSON.
- List every question where candidate-level and group-level picks differ: judge, question_id,
  group-level pick / pick_correct, candidate-level pick / pick_correct.
- Read `artifacts/extension-scores-n10/phase2-b/gate-tau-b.json` and compare the V1/V2 `best`
  G-only/G+τ cells and grids with the corrected values.
- Output JSON with: definitions, corrected records/outcomes, G-only/G+τ grids, dev-best/plateau/CV/p,
  old-vs-corrected comparison, control comparison, pick-difference list, acceptance results.
  Output markdown tables: corrected V1/V2 primary table, old-vs-corrected diff, control table,
  pick-difference list.
- CLI defaults like `phase3_gate_tau.py`: `--root artifacts/extension-scores-n10`,
  `--out artifacts/extension-scores-n10/phase2-b`, `--timeout 8.0`.

### 3.2 Deliverables (paths fixed)

| Deliverable | Path |
|---|---|
| New script | `scripts/phase3_gate_tau_v1v2_candidate.py` |
| Result JSON | `artifacts/extension-scores-n10/phase2-b/gate-tau-v1v2-candidate-b.json` |
| Printed markdown tables | `artifacts/extension-scores-n10/logs/gate-tau-v1v2-candidate-b.md` |
| New research log (correction entry; new file only) | `docs/research-logs/2026-12-16-v1v2-gtau-candidate-recheck.md` |
| Status note | append one section at the end of `STATUS.md` |

Run command (from the repository root):

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe scripts\phase3_gate_tau_v1v2_candidate.py
```

The research log follows `docs/research-logs/README.md` and `TEMPLATE.md`. It is a correction entry:
state what was corrected (the V1/V2 tie-break), link the 2026-12-16 log and this handoff, report the
corrected numbers and the old-vs-new differences, and note limitations (same 80 dev questions, in-sample,
220 labels await the core owner's re-grade; no rule promoted). Do not edit the old log (typo/link fixes
only if needed—prefer a new entry).

### 3.3 Acceptance — print PASS/FAIL for every row

- Questions 80 (AIME 50, OlymMATH 30); vote 53/80.
- Candidate-level no-gate: V1 58/80, V2 58/80.
- Candidate-level G only at 30/50/70% (same 17 questions): V1 56/80, V2 56/80.
- Candidate-level vs group-level pick-correctness differences: **8 V1 questions and 1 V2 question**
  (list them; if the count differs, stop and diagnose).
- Old table reference values (for comparison, not expected corrected values): V1 G only 56,
  τ 1.25, dev 58, CV 57, p 0.3125; V2 G only 56, τ 1.5, dev 57, CV 57, p 0.5.
- Control: the existing per-benchmark G-only table's V1/V2 cells at 5/10/30/50 (AIME, OlymMATH,
  pooled) must be unchanged under the candidate-level rule; report PASS/FAIL per cell. If any cell
  changes, report it prominently.
- Two consecutive runs give byte-identical JSON and markdown; pre-existing files unchanged;
  `artifacts/held-out/` absent and the held-out zip never opened; `git status --short` shows only the
  expected new files plus the pre-existing uncommitted work.

### 3.4 Handback

Report: files created, exact command, determinism, every §3.3 row with PASS/FAIL, the old-vs-corrected
V1/V2 primary table (G only, τ, dev, CV, p, plateau; grid differences), whether the G-only-vs-G+τ
conclusion changes, the control result, and the pick-difference list summary. End `STATUS.md` with
`NEXT: freeze block for the owner (stage 5)` or `STOPPED: <reason>`.
