# Extension work — per-benchmark G-only gate table at N=10 (task handoff)

Audience: a coding agent with this repository and none of the prior conversation. Read this file top to
bottom. One task: compute the G-only gate table on the 80 development questions under the owner's
2026-12-16 per-benchmark gate definition. Offline; no API call, no GPU, no generation, no re-scoring, no
download, zero cost. The held-out archive stays sealed.

## 0. Read first

1. `AGENTS.md` — repository rules (no commits/pushes, no paid calls, documentation rules).
2. `docs/extension-plan.md` — §4 "Primary rule and the replacement procedure" and §5 "Phase 2": primary
   aggregations, gate, buckets, `p1`.
3. `docs/research-logs/2026-12-16-n10-strict-b-gate-tau.md` — convention B, the old pooled G/G+τ numbers,
   and the counts this task must reproduce at 30%/50% (see §3.3).
4. `scripts/phase3_gate_tau.py` — the existing pooled gate implementation. Reuse its functions; do not
   modify it or any other existing script.
5. `scripts/phase2_n10_b.py` and `scripts/phase2_n10_extras.py` — loaders (`BENCHMARKS`, `PROMPTED`,
   `COLUMNS`, `build_pools`, `local_score_info`, `load_prompted`).
6. `docs/research-logs/README.md` and `docs/research-logs/TEMPLATE.md` — required format for the new
   research log.

## 1. What is fixed (do not re-decide)

- **Development pool.** 80 questions at N=10: AIME 50, OlymMATH 30; 800 candidates. Only development
  data. The held-out archive `artifacts/teammate-dev/a6-adaptive-verification-held-out.zip` must not be
  opened or extracted, and nothing under `artifacts/held-out/` may be read.
- **Convention B (2026-12-16).** V3/V4: a candidate is selectable only when its final answer parses AND
  the local score row is usable (`status == "scored"`, `truncated` false, score/min present).
  Unparseable or truncated candidates remain in the vote and in the question denominator. V1/V2 are
  unchanged (only candidates whose final answer parses are selectable; missing judge scores are missing,
  never zero). The raw score files are not rewritten.
- **Gate definition (owner, 2026-12-16).**
  - Rule family: **G only**. (`G+τ` is secondary and is NOT part of this task.)
  - Bucket filter: only `tie` and `near` questions are eligible.
  - **Per benchmark**, not pooled: for benchmark b let Q_b be the number of questions in that benchmark
    (AIME 50, OlymMATH 30). The cost cap is `m_b = ceil(f * Q_b)`. `f` is shared across benchmarks:
    **5%, 10%, 30%, 50%** (70% is removed). Per benchmark, sort that benchmark's eligible questions
    ascending by `(p1, question_id)` and verify **at most m_b** of them. This is the "(a)" decision:
    the proportion is shared, only the caps and the ordering are separated by benchmark.
  - `p1` = vote share of the most-voted answer group (as already computed by the existing signals).
  - After the gate fires, G only adopts the verifier's answer unconditionally. The verifier's answer is
    the parsed answer group with the highest group score under the primary aggregation `best` (maximum
    usable candidate score in the group; exact ties break to the answer group containing the earliest
    candidate index). `sum` is the secondary aggregation and is reported too.
  - If a verified question has no usable verifier pick, fall back to the vote; non-verified questions
    also use the vote. Accuracy denominators stay 50/30/80 respectively.
- **Old results are history.** The existing pooled 30/50/70% tables under
  `artifacts/extension-scores-n10/phase2-b/` and `docs/research-logs/2026-12-16-n10-strict-b-gate-tau.md`
  stay untouched. The new definition's table has not been computed yet.

## 2. Hard constraints

- **Development data only**, as above. Do not open the held-out zip.
- **Offline** — no API, GPU, generation, re-scoring, downloading, or package installation. Standard
  library plus the repository's existing `.venv` is enough.
- **Existing code and data are read-only.** Do not modify `scripts/*`, `configs/*`, `src/*`,
  `artifacts/extension-scores-n10/*` (except the new output files named below), or any research log.
  The working tree already contains uncommitted changes from earlier work: do not commit, push, revert,
  delete or move anything.
- **Allowed writes:** (i) one new script `scripts/phase3_gate_per_benchmark.py`; (ii) the two new output
  files in §3.2; (iii) one new research log; (iv) appending one section to `STATUS.md` at the end.
  Nothing else.
- **No tuning.** The definitions above are fixed. If a §3.3 acceptance row fails, stop and report the
  numbers; do not adjust grouping, buckets, ordering, tie-breaking, fractions or aggregation to force a
  match.
- **No randomness.** Two runs must produce byte-identical JSON and markdown output. Do not put
  timestamps, durations or paths that vary between runs into the output files.
- **Labels are a scorecard only.** Join `correct` by `candidate_id` after a selection is made; never
  use a label to build a signal, pick a threshold or order questions.
- **Interpreter:** `.\.venv\Scripts\python.exe` with `PYTHONPATH=src`, run from the repository root.
- **Stop sentinel:** before each batch check whether `STOP-EXTENSION` exists in the repository root; if
  it does, make no further changes, write `STOPPED: sentinel` in `STATUS.md` and stop.
- Do not print or write secrets (there should be no need to touch `.env`).

## 3. Task

### 3.1 New script — `scripts/phase3_gate_per_benchmark.py`

Do not copy and re-implement the candidate/answer/group/bucket logic. Import it from the existing
modules so that the new table is guaranteed to use the same convention-B pipeline:

- `phase2_n10_extras`: `BENCHMARKS`, `PROMPTED`, `COLUMNS`, `build_pools(root, timeout)`;
- `phase2_n10_b`: `local_score_info(root, meta, suffix)`;
- `phase2_buckets`: `load_prompted(path)`;
- `phase3_gate_tau`: `build_questions(pools)`, `question_scores(key, question, local_info, prompted)`,
  `build_records(key, questions, local_info, prompted, aggregation)`, `group_scores`, `pick_group`,
  `outcome(record, verified, family, tau)`, `summarize(records, verified, family, tau)`.

Default CLI like the existing script: `--root artifacts/extension-scores-n10`,
`--out artifacts/extension-scores-n10/phase2-b`, `--timeout 8.0`. Run from the repository root.

For every benchmark b and fraction f in (5, 10, 30, 50):

1. `Q_b` = number of questions in b (AIME 50, OlymMATH 30).
2. `m_b = (f * Q_b + 99) // 100` — integer ceiling; do not use float `round`/`ceil`.
3. `eligible_b` = questions in b whose `bucket` is `tie` or `near`, sorted ascending by
   `(p1, question_id)` (the same tuple the existing code uses).
4. `verified_b(f)` = the first `min(m_b, len(eligible_b))` questions of that sorted list.
   Verify each benchmark with its own `verified_b(f)`. Do not pool the eligible list across benchmarks.
5. For each verifier in `COLUMNS` (`orm_0.6b`, `orm_1.7b`, `prm`, `v1`, `v2`) and each aggregation in
   `("best", "sum")`: build records with `build_records(...)`, then summarize G only (`family="g_only"`,
   `tau=None`) (a) per benchmark on that benchmark's questions with that benchmark's verified set and
   (b) pooled over all 80 questions with the **union** of the per-benchmark verified sets.
   Each summary has `correct`, `questions`, `fixes`, `breaks`, `changed`, `verified`.

The JSON must record the gate definition and counts (allowed buckets, fractions, per-benchmark `Q_b`,
`m_b`, `eligible_b`, `verified_b`, and the verified question IDs per benchmark and fraction), plus the
per-verifier × per-aggregation × per-benchmark × per-fraction statistics and the pooled statistics.
Print markdown tables in the same style as the existing log (one block per verifier/aggregation, or one
combined table) and save the printed tables to the markdown file in §3.2.

### 3.2 Deliverables (paths fixed)

| Deliverable | Path |
|---|---|
| New script | `scripts/phase3_gate_per_benchmark.py` |
| Result JSON | `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b.json` |
| Printed markdown tables | `artifacts/extension-scores-n10/logs/gate-gonly-per-benchmark-b.md` |
| New research log (new file only) | `docs/research-logs/2026-12-16-per-benchmark-gate-gonly.md` |
| Status note | append a new section at the end of `STATUS.md` (do not edit existing lines) |

Run command (from the repository root):

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe scripts\phase3_gate_per_benchmark.py
```

The research log follows `docs/research-logs/README.md` and `TEMPLATE.md`: objective, work and evidence,
setup, results (the per-benchmark tables), limitations (dev-only, calibrated on the same 80 questions,
220 new labels await the core owner's re-grade), next steps. Link the JSON and script. Do not edit earlier
logs.

### 3.3 Acceptance — print PASS/FAIL for every row

Counts that must hold (check them against the JSON before trusting any accuracy):

| f | m AIME | m OlymMATH | verified AIME | verified OlymMATH | verified total |
|---:|---:|---:|---:|---:|---:|
| 5% | 3 | 2 | 3 | 2 | 5 |
| 10% | 5 | 3 | 5 | 3 | 8 |
| 30% | 15 | 9 | 8 | 9 | 17 |
| 50% | 25 | 15 | 8 | 9 | 17 |

Eligible counts: AIME 8, OlymMATH 9, total 17. Questions: AIME 50, OlymMATH 30, total 80.

At 30% and 50% all 17 eligible questions are verified, so the new per-benchmark gate must reproduce the
existing pooled G-only numbers exactly (primary aggregation `best`, pooled 80):

| verifier | pooled best G only at 30% and 50% |
|---|---|
| ORM 0.6B | 51/80 |
| ORM 1.7B | 53/80 |
| PRM min | 48/80 |
| V1 | 56/80 |
| V2 | 56/80 |

Secondary aggregation `sum`, pooled, at 30% and 50% must be: ORM 0.6B 55/80, ORM 1.7B 54/80, PRM 54/80,
V1 58/80, V2 58/80.

Also verify: (1) two consecutive runs give byte-identical JSON and markdown (same sha256); (2) the
existing `artifacts/extension-scores-n10/phase2-b/gate-tau-b.json` and other pre-existing files have not
been changed; (3) no file under `artifacts/held-out/` exists and the held-out zip was never opened;
(4) `git status --short` shows only the files listed in §3.2 (plus the pre-existing uncommitted work).

### 3.4 Handback

Report: the files created, the exact command, the two-run determinism result, every §3.3 acceptance row
with PASS/FAIL, the new per-benchmark table (AIME / OlymMATH / total, four fractions, five verifiers,
primary `best`; secondary `sum` as an appendix), and any mismatch. End `STATUS.md` with either
`NEXT: freeze block for the owner (stage 5)` or `STOPPED: <reason>`.
