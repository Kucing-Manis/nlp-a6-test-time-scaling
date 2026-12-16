# Extension work — per-benchmark low-confidence gate from local ORM scores at N=10 (task handoff)

Audience: a coding agent with this repository and none of the prior conversation. Read this file top to
bottom. One task: recompute the low-confidence gate **per benchmark**. The owner decided on 2026-12-16
that per-benchmark results are the primary reporting unit and that the gate definition itself is also
per benchmark. The confidence statistic, the judge rules and the data are unchanged from the previous
confidence-gate task; only the gate's grouping and budget are now per benchmark. Offline; no API call,
no GPU, no generation, no re-scoring, zero cost. The held-out archive stays sealed.

## 0. Read first

1. `AGENTS.md` — repository rules (no commits/pushes, no paid calls, documentation rules).
2. `docs/extension-plan.md` — §4 and §5: primary rules, gate, buckets, signal definitions,
   "AIME and OlymMATH reported separately".
3. `docs/research-logs/2026-12-16-n10-strict-b-gate-tau.md` — convention B and the 80-question pool.
4. `docs/research-logs/2026-12-16-per-benchmark-gate-gonly.md` — the existing per-benchmark bucket+p1
   G-only gate table (the comparison baseline).
5. `docs/research-logs/2026-12-16-confidence-gate-gonly.md` — the previous (global-order) confidence
   gate, its confidence formula and its results.
6. `docs/extension-confidence-gate-task.md` — the previous handoff (confidence formula, V1/V2
   candidate-level rule warning, deliverable style).
7. `scripts/phase3_gate_confidence.py` — the previous confidence-gate script; **import its helpers**
   (`build_confidence`, `build_judge_data`, `stats_for`, constants) rather than rewriting them.
   `scripts/phase3_gate_per_benchmark.py` — style/path reference for the per-benchmark gate analysis.
   Also `scripts/phase2_n10_extras.py`, `scripts/phase2_buckets.py`, `scripts/phase2_n10_b.py`,
   `scripts/phase3_gate_tau.py`.
8. `docs/research-logs/README.md` and `docs/research-logs/TEMPLATE.md`.

## 1. Fixed definitions (do not re-decide)

- **Data.** 80 development questions at N=10: AIME 50, OlymMATH 30; 800 candidates; 772 parseable
  candidate slots (AIME 485, OlymMATH 287). Convention B applies. Held-out stays sealed.
- **Confidence statistic** (unchanged): per question q, from local ORM 1.7B (`orm_1.7b`), aggregation
  `best`:
  - `s(g)` = max usable candidate score in parsed answer group `g`; `v` = vote answer group;
    `sigma_q` = population standard deviation of the question's usable candidate scores;
  - `c_q = (s(v) - max{s(g): g != v}) / sigma_q`; if no other parsed group has a score,
    `c_q = +inf` (sorts last).
  - Reuse `build_confidence` from `phase3_gate_confidence.py`; it returns the per-question components
    (`question_id`, `benchmark`, `bucket`, `s_v`, `max_other`, `sigma`, `c`, `c_infinite`,
    `parseable_slots`, ...). On dev, finite counts: AIME 29 + OlymMATH 29; `+inf`: AIME 21 +
    OlymMATH 1.
- **Judge rules** (unchanged): primary judge V1, secondary V2. Candidate-level rule:
  `phase2_n10_extras.prompted_records` / `phase2_buckets.prompted_pick` — among parsed candidates with
  a usable prompted score row, largest `raw_score`, earliest `candidate_index` on ties; V2
  `raw_score` is already the minimum step score. A missing usable pick falls back to the vote.
  **Do not** use `phase3_gate_tau.build_records`/`pick_group` for V1/V2 (group-level tie-break is not
  the documented rule). `phase3_gate_confidence.build_judge_data` already implements all of this.
- **NEW: gate definition is per benchmark (owner decision 2026-12-16).**
  - For each benchmark b independently: `Q_b` = questions in b (AIME 50, OlymMATH 30). Sort that
    benchmark's questions ascending by `(c_q, question_id)`; gate only questions of that benchmark.
    Do **not** put the 80 questions into one confidence sequence and do not re-rank across benchmarks.
  - **Main table, shared fractions:** `f` in **5, 10, 30, 50%** (plus 0% and 100% references).
    `m_b = (f * Q_b + 99) // 100`; gate the first `min(m_b, Q_b)` questions of that benchmark's
    confidence order. The fraction is shared; the cap and the ordering are per benchmark (same "(a)"
    structure as the frozen bucket gate). The 70% fraction stays removed.
  - **Full granular curve:** additionally sweep `k_b = 0..Q_b` for each benchmark (gate the first `k_b`
    questions of that benchmark's confidence order).
  - Non-gated questions use the vote; gated questions use the V1/V2 rule; if a gated question has no
    usable judge pick, fall back to the vote.
  - **No bucket filter** (tie+near) is applied in this confidence gate; all questions of the benchmark
    are in its confidence order. The existing bucket+p1 gate is only the reference comparison.
- **Cost accounting** (unchanged): one judge call per parseable candidate slot of a gated question
  (`len(parsed_ids)`); non-gated = 0 calls. Per benchmark cumulative calls; all-gated = 485 (AIME) /
  287 (OlymMATH) per judge; total 772. The ORM sensor is free; no candidate-generation cost; no CNY
  estimate (unless a clean frozen-tariff estimate exists — do not invent one).
- **Combined appendix only.** For each shared fraction f, combine the two per-benchmark independent
  gates: total correct = AIME correct + OlymMATH correct; total calls = sum; denominator 80. This is
  derived from the per-benchmark gates at the same fraction; do not pool or re-rank confidence orders.
  Per-benchmark numbers remain the primary result.
- **Reference block (read-only):** the existing per-benchmark bucket+p1 G-only gate at 5/10/30/50%
  from `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b.json`, with its verified
  sets and judge-call cost computed by the same parseable-slot rule. Use it only for comparison.

## 2. Hard constraints

- **Development data only.** Never open the held-out zip; nothing under `artifacts/held-out/`.
- **Offline** — no API, GPU, generation, re-scoring, download, or install; repository `.venv` plus
  stdlib is enough.
- **Existing files are read-only.** Do not modify existing scripts, configs, source files, score
  artifacts, existing JSONs or earlier logs. Allowed writes only: (i) new script
  `scripts/phase3_gate_confidence_per_benchmark.py`; (ii) the new JSON and markdown files in §4;
  (iii) one new research log; (iv) append one section at the end of `STATUS.md`. Nothing else. The
  working tree already has uncommitted changes: no commit, push, revert, delete or move.
- **No tuning.** The definitions in §1 are fixed. If an acceptance row fails, stop and report; do not
  change the confidence formula, ordering, fractions or judge rule to force a match.
- **No randomness.** Two runs must produce byte-identical JSON and markdown; no timestamps, durations
  or variable paths in output files.
- **Labels are a scorecard only.** Join `correct` after a selection is made; never use a label to
  build a signal, pick a threshold or order questions.
- **Interpreter:** `.\.venv\Scripts\python.exe` with `PYTHONPATH=src`, from the repository root.
- **Stop sentinel:** before each batch check `STOP-EXTENSION` in the repository root; if present, make
  no further changes, write `STOPPED: sentinel` in `STATUS.md` and stop.
- Do not print or write secrets (no need to touch `.env`).

## 3. Task

### 3.1 New script — `scripts/phase3_gate_confidence_per_benchmark.py`

Reuse the existing pipeline; do not copy or re-implement candidate/group/confidence/judge logic.

- Import from `phase3_gate_confidence.py`: `build_confidence`, `build_judge_data`, `stats_for`,
  `BENCHMARKS`, `PROMPTED`, `JUDGES`, `SENSOR`, `AGGREGATION` (or the equivalent helpers it uses).
  Build the questions / ORM records / prompted data exactly as that script does.
  Note `build_confidence` returns a single globally sorted list; for per-benchmark analysis filter it
  by `benchmark` and sort each benchmark's items by `(c, question_id)` (or rely on the filtered order).
- For each benchmark b:
  - full sweep `k_b = 0..Q_b`: points with `k_b`, cumulative calls (within b), last gated question id
    and its confidence, V1 and V2 stats within b (`correct`, `questions` = Q_b, `fixes`, `breaks`,
    `changed`);
  - shared-fraction points f = 5, 10, 30, 50 (and 0, 100): `m_b`, verified count, same stats and
    cumulative calls;
  - confidence summary for the benchmark (finite/`+inf`, etc.);
  - the existing-gate reference rows for that benchmark (f = 5/10/30/50: verified count, accuracy
    V1/V2, calls);
  - milestones: the maximum accuracy reached within the benchmark and the first `k_b`/calls reaching it
    (descriptive, no promotion).
- Combined appendix: for each shared fraction f, sum the two per-benchmark rows (correct and calls).
- JSON must contain: definitions (per-benchmark gate, fraction caps, confidence formula, judge rule,
  cost rule), per-benchmark confidence order/components, full sweeps and fraction points for V1/V2,
  reference rows, combined appendix, acceptance results.
- CLI defaults like `phase3_gate_confidence.py`: `--root artifacts/extension-scores-n10`,
  `--out artifacts/extension-scores-n10/phase2-b`, `--timeout 8.0`. Print markdown tables per
  benchmark (fraction table, sweep, reference comparison, confidence summary) and save them.

### 3.2 Deliverables (paths fixed)

| Deliverable | Path |
|---|---|
| New script | `scripts/phase3_gate_confidence_per_benchmark.py` |
| Result JSON | `artifacts/extension-scores-n10/phase2-b/gate-confidence-per-benchmark-b.json` |
| Printed markdown tables | `artifacts/extension-scores-n10/logs/gate-confidence-per-benchmark-b.md` |
| New research log (new file only) | `docs/research-logs/2026-12-16-confidence-gate-per-benchmark.md` |
| Status note | append a new section at the end of `STATUS.md` (do not edit existing lines) |

Run command (from the repository root):

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe scripts\phase3_gate_confidence_per_benchmark.py
```

The research log follows `docs/research-logs/README.md` and `TEMPLATE.md`: objective, work/evidence,
setup, per-benchmark results (fraction table and key sweep points), comparison with the existing
per-benchmark bucket+p1 gate, limitations (development-only; in-sample; non-monotone; no rule promoted;
held-out unseen; 220 labels await the core owner's re-grade), next steps. Do not edit earlier logs.

### 3.3 Acceptance — print PASS/FAIL for every row

Counts: AIME 50 questions / 485 parseable slots; OlymMATH 30 / 287; total 80 / 772.
Confidence per benchmark: finite AIME 29 + `+inf` 21; finite OlymMATH 29 + `+inf` 1.

Baselines (within each benchmark):
- `k_b = 0`: AIME 45/50, OlymMATH 8/30 (V1 = V2 = vote), 0 calls.
- `k_b = Q_b` (all gated): AIME V1 45/50 and V2 45/50 (485 calls each); OlymMATH V1 13/30 and
  V2 13/30 (287 calls each).

Per-benchmark maxima (first reach, expected):
- AIME: V1 max 47/50 at `k_b = 5` (49 calls); V2 max 46/50 at `k_b = 2` (20 calls).
- OlymMATH: V1 max 13/30 at `k_b = 25` (238 calls); V2 max 13/30 at `k_b = 23` (219 calls).

Shared-fraction per-benchmark points (expected; V1 / V2):
- AIME: 5% k=3, 30 calls -> 46/46; 10% k=5, 49 calls -> 47/46; 30% k=15, 145 calls -> 46/45;
  50% k=25, 240 calls -> 45/45; 100% k=50, 485 calls -> 45/45.
- OlymMATH: 5% k=2, 18 calls -> 8/8; 10% k=3, 27 calls -> 8/8; 30% k=9, 85 calls -> 8/9;
  50% k=15, 144 calls -> 9/10; 100% k=30, 287 calls -> 13/13.

Existing gate reference rows (must match `gate-gonly-per-benchmark-b.json`; calls by the same rule):
- AIME: 5% k=3, 26 calls -> 46/46; 10% k=5, 46 calls -> 47/47; 30% and 50% k=8, 75 calls -> 46/46.
- OlymMATH: 5% k=2, 18 calls -> 8/9; 10% k=3, 27 calls -> 9/10; 30% and 50% k=9, 87 calls ->
  10/10.

Also verify: the per-benchmark confidence order is the global order restricted to the benchmark
(no cross-benchmark ranking); two consecutive runs produce byte-identical JSON/markdown; existing
files unchanged; `artifacts/held-out/` absent and the held-out zip never opened; `git status --short`
shows only the expected new files plus the pre-existing uncommitted work.

### 3.4 Handback

Report: files created, exact command, two-run determinism, every §3.3 acceptance row PASS/FAIL, the two
per-benchmark fraction tables (and the combined appendix), the per-benchmark milestones, any mismatch
with the expected values, and the comparison with the existing per-benchmark gate. End `STATUS.md` with
`NEXT: freeze block for the owner (stage 5)` or `STOPPED: <reason>`.
