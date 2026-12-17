# STATUS

Written: 2026-12-10 (local, GMT+8). This file is the machine-readable handoff for the unattended run.

## Stage

**Stage 4 complete — N=10 buckets, prompted judges in the same table, gate recalibrated. Offline.**

`NEXT: stage 5 (freeze the configuration, rule, gate and analysis hash; hand the block to the owner).
The held-out archive is still sealed and must stay sealed until the owner confirms the freeze.`

### Stage 4 — N=10 analysis (§6, plus the three requested extras)

Log: `docs/research-logs/2026-12-10-n10-buckets.md`. Data:
`artifacts/extension-scores-n10/phase2/{phase2-buckets.json, phase2-n10-extras.json}`.

Pool: 80 questions / 800 candidates at N=10; labels 373/500 correct on AIME and 70/300 on OlymMATH
(the 220 new candidates graded with the frozen policy: 38 correct).

| Pooled, 80 questions | vote | ORM 0.6B | ORM 1.7B | PRM min | V1 | V2 |
|---|---:|---|---|---|---|---|
| accuracy (fixes / breaks) | 53/80 | 51/80 (5/7) | 52/80 (4/5) | 42/80 (1/12) | **58/80 (10/5)** | **58/80 (7/2)** |

1. **V1/V2 common support** — every decision restricted to the question × candidate pairs both judges
   scored: **80 of 80 questions, 650 slots**, vote 51/80, V1 58/80, V2 58/80. At equal coverage the two
   prompted judges are indistinguishable (4 discordant questions each way); V2's larger raw total
   (771/800 vs 651/800) is coverage, not skill. Per benchmark: AIME vote 44 / V1 45 / V2 46 of 50;
   OlymMATH vote 7 / V1 13 / V2 12 of 30.
2. **V1/V2 in the bucket table** — `tie` 6 questions (vote 2/6; V1 3/6 with 3 fixes 2 breaks; V2 2/6),
   `near` 11 (vote 5/11; V1 7/11 with 4/2; V2 8/11 with 4/1), `unanimous` 20 (every verifier equals the
   vote, zero fixes, zero breaks), `clear` 43 (vote 27/43; V1 and V2 29/43 with 3/1). Local verifiers
   do not gain there: ORM 0.6B 2/4 and PRM 0/5 in `tie`+`near`, ORM 1.7B neutral 2/2.
3. **Gate recomputed at N=10** — `p1` over 80 questions takes 9 distinct values (min 0.20, median 0.70,
   max 1.00, 20 at 1.00). Implied `g`: **0.50 at 30% (m = 24), 0.60 at 50% (m = 40), 0.90 at 70%
   (m = 56)**. On the same 50 AIME questions the N=8 thresholds were 0.625 / 0.875 / 1.00, so the
   numbers moved and were not ported. Two-level gate (`tie`+`near`, 17 eligible) saturates at 30%:
   V1 56/80 (+3), V2 56/80 (+3), ORM 1.7B 53 (0), ORM 0.6B 51 (−2), PRM 48 (−5).

Acceptance (hand-checked): buckets 20+6+11+43 = 80 with AIME 50 / OlymMATH 30; bins 5 × 16; frontier
verify 0 / 24 / 40 / 56 / 80; 0% equals the vote and 100% equals verifier-only for all five.
`scripts/phase2_buckets.py` gained `--eval-dir`, `--tag`, `--pool-prefix`, `--skip-revision2`; its N=8
output is still byte-identical (sha256 `1f2a6209…`, re-run and compared).

## Stage 3 (complete, GPU only)

### Stage 3 — local verifier scoring at N=10 (§5)

Packets: `artifacts/packets/ext-n10-aime` (50 questions, 500 candidates) and
`artifacts/packets/ext-n10-olymmath-hard` (30, 300), built from the assembled 80×10 pool and sanitised by
`scripts/make_packet.py` (0 skipped, no reference or label field survives).

| Export | s/cand | load s | score s | scored | failed | coverage | truncated |
|---|---:|---:|---:|---:|---:|---:|---:|
| `n10-aime-orm-0.6b` | 0.352 | 8.4 | 176.0 | 500 | 0 | 1.00 | 11 |
| `n10-aime-orm-1.7b` | 0.692 | 12.4 | 345.9 | 500 | 0 | 1.00 | 11 |
| `n10-aime-prm` | 0.461 | 9.9 | 230.6 | 500 | 0 | 1.00 | 25 |
| `n10-olymmath-orm-0.6b` | 0.453 | 8.0 | 136.0 | 300 | 0 | 1.00 | 8 |
| `n10-olymmath-orm-1.7b` | 0.938 | 11.2 | 281.4 | 300 | 0 | 1.00 | 8 |
| `n10-olymmath-prm` | 0.537 | 10.1 | 161.2 | 300 | 0 | 1.00 | 12 |

- **Canary first:** `n10-olymmath-orm-0.6b` at 0.453 s/candidate against the 1.2 threshold; GPU was
  idle before the batch (0 %, 0 MiB, 57.9 °C, no python processes).
- **Determinism gate — PASS 6/6.** For every candidate that existed at N=8 the score is bit-identical
  at N=10: 0 mismatches, `max|d| = 0.000000`, over the 500 AIME and 80 OlymMATH shared candidates.
  The three OlymMATH score-projection hashes (`31a97dfed8`, `57ba6897b9`, `f086b1260d`) equal the
  nightly log's values exactly, because there the overlap is that whole file. The AIME projections
  cover slots 1-10 rather than the 800-row N=8 file, so they differ by construction.
  File SHA-256s differ as predicted (`latency_s` per row, timings per manifest).
- **Nothing overwritten.** `artifacts/extension-scores/` is untouched; `scripts/check_dev_scores.py`
  still reports `RESULT: PASS` on the accepted N=8 files.
- Log: `artifacts/extension-scores-n10/logs/n10-timing.log`.

## Stage 2 (complete, CNY 16.32 of 21)

### Authorised batch ledger

| # | Batch | Calls | Status |
|---|---|---:|---|
| 1 | Canary: one new question, 10 generations | 10 | done |
| 2 | Generation, full run (canary included) | 220 | done |
| 3 | M2 refinements | 180 | done |
| 4 | V1 scoring | 615 of 640 slots | done |
| 5 | V2 scoring | 615 of 640 slots | done |
| | **Total** | **1,630** | 50 calls below the authorisation: 25 ineligible slots × 2 verifiers |

### V1/V2 scorable counts (actual request counts)

These are a function of the generated text: a candidate whose own final answer does not parse gets no
verifier request, so the number cannot exist before generation. It is computed immediately after batch 2
and written here **before the first V1 call**, as requested.

| Verifier | Slots planned | Eligible (actual requests) | Ineligible |
|---|---:|---:|---:|
| V1 `conservative-v2` | 640 | **615** | 25 |
| V2 `process-json-v2` | 640 | **615** | 25 |

Computed 2026-12-10 03:20 (GMT+8), offline, after generation and before any verifier call. Frozen in
`artifacts/extension-verifier-runs/m3-v1-d6c62a5e…` and `m3-v2-349c0e3f…`. The 25 ineligible are 12
truncated (`finish_reason: length` at the 8,192-token cap), 8 answer-extraction failures and 5 invalid
answers; they keep their slot in the denominator as unscored, per the frozen policy. V2 reuses V1's
frozen eligibility so the two verifiers are compared on identical slots. Development precedent on the
160 existing slots: V1 135/160, V2 156/160.

### Batch log

| # | Batch | Calls | Result | Tokens (hit/miss/out) | USD | CNY | Failures | Slot check |
|---|---|---:|---|---|---:|---:|---|---|
| 1 | Canary (10 of the generation run) | 10 | 10 completed | 0 / 2,100 / 29,399 | 0.0180 | 0.13 | 0 | only slots 1-10 of a new question |
| 2 | Generation, full run | 220 | 220/220 completed | 0 / 33,164 / 822,237 | 0.4983 | 3.54 | 0 | 0 missing, 0 outside the ledger |
| 3 | M2 refinements | 180 | 180/180 completed, 60 seeds reused | 640 / 645,520 / 610,809 | 0.4633 | 3.29 | 0 | D = 2, 3, 4 on 60 questions only |
| 4 | V1 scoring | 615 | 615/615 completed | 30,720 / 2,031,572 / 886,270 | 0.8366 | 5.94 | 0 | 615 eligible; 25 ineligible untouched |
| 5 | V2 scoring | 615 | 615/615 completed | 125,568 / 2,016,830 / 327,880 | 0.4996 | 3.55 | 0 | same 615 slots as V1 |
| | **Total** (canary counted once, inside row 2) | **1,630** | 1,630 success, 0 retries | 156,928 / 4,729,186 / 2,676,595 | **2.2978** | **16.32** | 0 | |

Canary verdict:

- **Format.** All ten candidates end with a single `FINAL_ANSWER: $\boxed{…}$` line; one has an extra bold
  `**FINAL_ANSWER:**` header above the real line, which the frozen parser already handles (last-line rule).
  `finish_reason` is `stop` on all ten, so nothing was truncated at the 8,192-token cap.
- **Cost, and one interpretation that must be recorded.** Observed CNY 0.0127 per generation call
  (USD 0.0018), i.e. **+10.4% against the plan's CNY 0.0115**. That 0.0115 is a *blended* rate across all
  four call types; it is not a generation-only rate. Measured rates from this repository's own runs:
  V1 CNY 0.0087/call (157 calls), V2 CNY 0.0049/call (157 calls). Projecting with the measured rates:
  220×0.0127 + 180×0.0127 + 640×0.0087 + 640×0.0049 ≈ **CNY 13.7**, inside the CNY 21 cap.
  Token volume also matches history: 3,150 tokens/call here against 2,758 tokens/call in the 2026-12-01
  generation log. So this is the expected price of the most expensive call type, not an anomaly — but it
  is above the letter of the 10% rule, and it is recorded as such rather than smoothed away.
  **Extra guard adopted for the rest of the night: after every batch, re-project the total from measured
  rates; if the projection exceeds CNY 21, stop.**
- **Retries.** Zero, so no cost from retries yet.

Batch 2 verdict:

- **Completeness.** 220/220 completed, 0 failures, 0 retries, 0 ambiguous reservations. 30 questions ×
  the planned slots exactly; no row missing, none outside the ledger (`existing → 9,10`,
  `new → 1-10`).
- **Truncation.** 6 of 220 hit the 8,192-token cap (`finish_reason: length`). They are kept, not
  regenerated: the frozen failure policy forbids silent regeneration, and a truncated candidate is
  simply ineligible for a verifier call (12 of the 25 ineligible slots below are this case).
- **Cost.** CNY 3.54 for 220 calls, 3,737 output tokens/call average (the canary question was shorter
  than average). Projection with measured rates is now
  3.54 (generation, actual) + 180×~0.0145 (M2) + 640×0.0087 (V1) + 640×0.0049 (V2) ≈ **CNY 15.2**,
  still inside the CNY 21 cap.

Batches 3-5 verdict:

- **M2.** 180/180 completed in 7 min, 60 seeds reused unchanged, D = 2, 3, 4 only. CNY 3.29.
- **V1 / V2.** 615/615 each, zero failures, zero retries, on the same 615 frozen slots. CNY 5.94 and
  CNY 3.55. Total spend CNY 16.32 = 78% of the cap, for 1,630 of the 1,680 authorised calls.
- **Slot discipline held throughout.** No request outside the ledger, no re-request of an existing
  slot, and the two source runs (`pilot-8498fa5f…`, `pilot-ac8fffa0…`) and `m2-ab2dffe7…` were never
  written to.
- **One finding worth carrying to stage 4.** V1 leaves **124 of 640** new slots without a score:
  83 truncated at the 4,096-token output cap (the verifier explains before emitting `FINAL_SCORE`),
  13 `unexpected_trailing_output`, 2 malformed, 1 missing, plus the 25 ineligible. V2 scores all 615
  eligible. The development package shows the same phenomenon at a smaller scale (V1 21 truncated of
  160; V2 1 invalid JSON), so this is the frozen configuration's behaviour, not a regression. Coverage
  must be reported, not imputed: V1 651/800, V2 771/800.

### Stage 2 acceptance (§4)

| Check | Result |
|---|---|
| 800 candidates at N = 10 for 80 questions | PASS — 80 questions, 800 candidates, every question has slots 1-10 |
| AIME 500 reused + OlymMATH 300 | PASS — 500 / 300; the ten existing questions keep slots 1-8 from the accepted run and take 9-10 from the extension run |
| V1 800 scored-or-failed records | PASS — 640 new + 160 existing = 800; 651 scored |
| V2 800 scored-or-failed records | PASS — 640 new + 160 existing = 800; 771 scored |
| Every failure recorded with its reason | PASS — `score_status` + `verifier_finish_reason` per row; nothing dropped |
| No question removed from the denominator | PASS — all 80 question IDs present in both exports |

Exports: `artifacts/extension-verifier-runs/m3-v1-d6c62a5e…/scores.jsonl` and
`…/m3-v2-349c0e3f…/scores.jsonl`, each with a `manifest.json`. Verification output:
`artifacts/extension-runs/logs/stage2-acceptance.log`.

## Stage 1 (complete, zero cost)

## What ran

| Step | Command | Result |
|---|---|---|
| Source file | `artifacts/external/OlymMATH-EN-HARD.jsonl` | 100 rows, sha256 `f43b48f5…b7be4` — matches the pinned value |
| Pool build | `python scripts/build_extension_pool.py` | `artifacts/pilot-data/olymmath-hard-30/` — 30 rows, 10 byte-identical to `olymmath-hard-seed-42` |
| Pool checks | id disjointness, normalized-text match | 20 new IDs present in the source, disjoint from the 50 frozen-main and from the 10 existing; the 10 existing match by ID and normalized text |
| Generation plan | `python scripts/run_extension_generation.py --plan` | **220** logical requests |
| M2 plan | `python scripts/run_extension_m2.py --plan` | **180** refinements |
| V1 plan | `python scripts/run_extension_scores.py --plan` | **640** slots, policy `conservative-v2` |
| V2 plan | same command | **640** slots, policy `process-json-v2` |
| Tests | `pytest -p no:cacheprovider` | **375 passed** (3 new, including an offline end-to-end run of the whole pipeline) |

Full dry-plan output: `artifacts/extension-runs/logs/stage1-plan.log`.

## Counts

| Item | Planned | Composition |
|---|---:|---|
| Generation (M1) | 220 | OlymMATH existing 10 questions × slots **9-10** = 20; new 20 questions × slots 1-10 = 200. AIME: 0 (16 saved slots truncated to 10) |
| M2 refinements | 180 | 60 questions (40 AIME + 20 new OlymMATH) × D = 2, 3, 4. The 20 already-covered questions keep their existing 60 refinements |
| V1 scores | 640 | 40 AIME × 10 + 10 AIME × 2 + 10 existing OlymMATH × 2 + 20 new OlymMATH × 10 |
| V2 scores | 640 | same 640 slots |
| **Total** | **1,680** | matches the plan's budget exactly |

## Cost observed

**CNY 0.00.** No API call was made; `.env` was read only to confirm `DEEPSEEK_API_KEY` exists (its value
never printed, logged or written). A scan of all 2,353 text files in the tree found the key in none.

## Acceptance (stage 1, §3.5)

- [x] `olymmath-hard-30/questions.jsonl` has 30 rows, 10 byte-identical to the old file
      (`questions_sha256 = 04b399ae…99d4e`).
- [x] Dry plan reports exactly 220 generation calls, 180 refinements, and separate 640/640 V1/V2 plans.
- [x] No question dropped: 30 OlymMATH + 50 AIME = 80; AIME slots 11-16 are simply not used.
- [x] No existing slot re-requested: the plan contains slots 9-10 only for the ten existing questions,
      and the runner refuses to start if any other index appears for them.
- [x] Source runs untouched: `pilot-8498fa5f…` and `pilot-ac8fffa0…` hashes and mtimes (2026-12-04)
      unchanged; `m2-ab2dffe7…` untouched.
- [x] No secret in any log or file.

## Deviations from the task document (all deliberate, none tuned)

1. **New files instead of editing the core runners.** `src/tts/{m1,m2,m3,pilot_run}.py` and the
   `run_*` scripts are unchanged. The slot-subset authorisation asked for in §3.4 lives in the new
   `scripts/run_extension_generation.py` + `src/tts/extension_pool.py`; the M2 and V1/V2 runners call
   the frozen `m2.create_m2/load_m2/refine_run` and `m3.create_m3/load_m3/verify_run` with an explicit
   configuration and explicit source inputs, so no existing default moved.
2. **The 220 new slots form their own run** (`artifacts/extension-runs/pilot-<id>/`) rather than being
   appended to `pilot-8498fa5f…`. Appending would have rewritten that run's plan and changed the
   `candidate_id`s of slots 1-8, which the existing V1/V2 exports and the M2 provenance join on. The
   pool is assembled from the three runs at read time and validated to 80 questions × 10 slots.
3. **V1/V2 "640" is a slot count, not a request count.** As in the accepted M3 protocol, a candidate
   whose own final answer does not parse gets no verifier request and stays in the denominator. The
   eligible count can only be computed after generation; the development pool's precedent is 135/160
   (V1) and 156/160 (V2). The live runner prints both numbers before spending.
4. **`metadata.evaluation_representation` is derived locally** for the 20 new questions. The dataset
   audit copy referenced by `olymmath-exclusions.json` is not present in this checkout. The field is
   provenance only and is never read by generation, refinement or scoring. Recorded in the pool
   manifest as `representation_note`.
5. **Eligibility is frozen at run creation** and read back from `eligibility.jsonl` afterwards. A first
   version recomputed it on every load; a bounded symbolic parse that timed out on one pass and
   succeeded on the next would have changed the frozen plan and aborted the run. Caught by the
   end-to-end test, fixed before any spend.

## Files added

- `scripts/build_extension_pool.py` — pool builder (offline, refuses to overwrite).
- `src/tts/extension_pool.py` — pool validation, slot ledger, generation plan/run, 80×10 assembly.
- `scripts/run_extension_generation.py` — plan / `--live` / `--max-requests` canary / resume.
- `src/tts/extension_m2.py`, `scripts/run_extension_m2.py` — 180 refinements on 60 questions.
- `src/tts/extension_scores.py`, `scripts/run_extension_scores.py` — 640-slot V1/V2 plan, run, export.
- `tests/test_extension_pool.py` — offline end-to-end test (220 + 180 + 640 + 640 mocked calls).
- `scripts/build_extension_packet.py` — N=10 packet inputs for the blind scorer (stage 3).
- `scripts/check_n10_determinism.py` — score-projection gate between the N=8 and N=10 exports.
- `scripts/report_extension_usage.py` — token and tariff-implied cost per run (stage 2 accounting).
- `scripts/grade_extension_candidates.py` — grades the 220 new candidates with the frozen policy (stage 4).
- `scripts/build_n10_labels.py` — assembles the 800-row label set and merges the prompted score files.
- `scripts/phase2_n10_extras.py` — pooled buckets/bins/frontier, V1/V2 columns, common support, gate.
- `scripts/phase2_buckets.py` — three additive overrides plus `--skip-revision2`; N=8 output unchanged.
- `artifacts/pilot-data/olymmath-hard-30/{questions.jsonl,manifest.json}`.

## Stage-2 preconditions (all met at 02:56 on 2026-12-10)

- Explicit "go" for 1,680 calls / ≤ CNY 21 — given.
- Balance ≥ CNY 25 — confirmed by the owner.
- Machine plugged in, sleep disabled — confirmed by the owner.
- Canary before the batch — done, 10/10 success, recorded above.

## Not done, on purpose

Stage 5: the freeze and the held-out run. The held-out archive was not opened and
`artifacts/held-out/` was not read.

## 2026-12-16 — Per-benchmark G-only gate table at N=10 (offline)

Task: `docs/extension-gate-per-benchmark-task.md`. Offline, zero API cost, no GPU, no re-scoring,
development data only; the held-out zip was not opened and `artifacts/held-out/` does not exist.

Gate definition (owner, 2026-12-16): G only; buckets `tie` + `near`; per benchmark b with Q_b
questions, m_b = ceil(f * Q_b / 100), f in 5, 10, 30, 50 percent; eligible sorted by
(p1, question_id); verified_b = first min(m_b, eligible_b); pooled verified set is the union of the
two per-benchmark sets. Primary aggregation `best`, secondary `sum`. Old pooled tables untouched.

Command (repository root): `PYTHONPATH=src .venv/Scripts/python.exe scripts/phase3_gate_per_benchmark.py`
(Windows shell: set `PYTHONPATH` to `src` and run `.\.venv\Scripts\python.exe` on the same script).

Outputs:
- `scripts/phase3_gate_per_benchmark.py` (new; imports the convention-B pipeline from the existing
  modules, no existing script modified)
- `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b.json`
  (sha256 51d5aff40fc45b299f0411e5cc5d05c792d6508a095bf1d0ac7fff8127e1e0b4)
- `artifacts/extension-scores-n10/logs/gate-gonly-per-benchmark-b.md`
  (sha256 798d6edf548a541964f776c172ff325a0c658316fa9c10f3091c31b04dfbf2bd)
- `docs/research-logs/2026-12-16-per-benchmark-gate-gonly.md`

Gate counts: AIME Q=50 eligible=8 m_b 3/5/15/25 verified 3/5/8/8; OlymMATH Q=30 eligible=9
m_b 2/3/9/15 verified 2/3/9/9; pooled verified 5/8/17/17 at 5/10/30/50%.

Primary `best`, pooled: f=5% ORM 0.6B 51/80, ORM 1.7B 52/80, PRM 51/80, V1 54/80, V2 55/80;
f=10% 52/53/51/56/57; f=30% and 50% 51/53/48/56/56 (identical to the pooled gate).
Secondary `sum`, pooled: f=5% 53/53/52/55/55; f=10% 53/53/53/57/57; f=30% and 50%
55/54/54/58/58. Vote baseline 53/80 (AIME 45/50, OlymMATH 8/30).

Acceptance (section 3.3): 46/46 PASS (counts, eligible, questions, pooled best at 30/50, pooled
sum at 30/50). Two consecutive runs gave byte-identical JSON and markdown (same sha256). Existing
`gate-tau-b.json`, `phase2-n10-b.json`, `n10-b-gate-tau.md`, `n10-b-tables.md` hashes unchanged.

NEXT: freeze block for the owner (stage 5)

## 2026-12-16 — Low-confidence gate from local ORM 1.7B scores at N=10 (offline)

Task: `docs/extension-confidence-gate-task.md`. Offline, zero API cost, no GPU, no re-scoring,
development data only; the held-out zip was not opened and `artifacts/held-out/` does not exist.

Gate: c_q = (s(v) - max{s(g): g != v}) / sigma_q from ORM 1.7B under `best` (convention B);
c_q = +inf when no other parsed group has a score; order ascending by (c_q, question_id); gate
the first k = 0..80 (low confidence -> spend). Judge rules are the existing candidate-level
V1/V2 rules (V1 primary, V2 secondary); non-gated questions output the vote. Cost: one judge
call per parseable candidate slot on a gated question (772 parseable slots in total).

Command (repository root): `PYTHONPATH=src .venv/Scripts/python.exe scripts/phase3_gate_confidence.py`
(Windows shell: set `PYTHONPATH` to `src` and run `.\.venv\Scripts\python.exe` on the same script).

Outputs:
- `scripts/phase3_gate_confidence.py` (new; reuses the existing loaders/pipeline)
- `artifacts/extension-scores-n10/phase2-b/gate-confidence-b.json`
  (sha256 22d549bcaee5e269aa5e54d9bc2cf6c98559ae293d32cd9639bc2d6c1c49ec76)
- `artifacts/extension-scores-n10/logs/gate-confidence-b.md`
  (sha256 793c0fec4ea36f1669456ab17f28129a5ea87e9fc10fecfc4ed3863a4b805259)
- `docs/research-logs/2026-12-16-confidence-gate-gonly.md`

Confidence distribution: c < 0 23; c == 0 0; c > 0 35; c = +inf 22 (21 AIME + 1 OlymMATH;
20 unanimous + 2 clear). Finite 58 questions carry 555 parseable slots, the +inf block 217.
s(v) defined and sigma_q > 0 on all 80 questions; 800 candidates; 772 parseable slots.

Headline points (calls, V1 / V2): k=0 0 calls 53/80 / 53/80; k=5 47 calls 52/80 / 53/80;
k=8 75 calls 54/80 / 54/80; k=17 164 calls 55/80 / 56/80; k=31 297 calls 58/80 / 58/80;
k=58 555 calls 58/80 / 58/80; k=80 772 calls 58/80 / 58/80 (AIME 45/50, OlymMATH 13/30).
Both V1 and V2 first reach the all-gated 58/80 ceiling at k = 31, 297 calls (V1 47+11,
V2 46+12); accuracy dips at k = 36-42 and returns at k = 43 (V1) / k = 41 (V2). The last
22 c=+inf questions add 217 calls and 0 accuracy.

Reference (existing per-benchmark bucket+p1 G-only gate, best): 5% k=5 44 calls V1 54 V2 55;
10% k=8 73 calls V1 56 V2 57; 30%/50% k=17 162 calls V1 56 V2 56. At equal call budgets the
existing gate is ahead on dev by 1-3 questions; the confidence gate reaches 58/80 at 297
calls. Baselines: vote 53/80 (AIME 45/50, OlymMATH 8/30) at 0 calls; all-call V1/V2 58/80
each at 772 calls.

Acceptance (section 3.3): 52/52 PASS. Two consecutive runs gave byte-identical JSON and
markdown (same sha256). Existing `gate-gonly-per-benchmark-b.json`, `gate-tau-b.json`,
`phase2-n10-b.json`, `gate-gonly-per-benchmark-b.md` hashes unchanged.

NEXT: freeze block for the owner (stage 5)

## 2026-12-16 — Per-benchmark low-confidence gate from local ORM 1.7B scores at N=10 (offline)

Task: `docs/extension-confidence-gate-per-benchmark-task.md`. Offline, zero API cost, no GPU,
no re-scoring, development data only; the held-out zip was not opened and `artifacts/held-out/`
does not exist.

Gate: same confidence statistic (ORM 1.7B, `best`, convention B) and candidate-level V1/V2 judge
rules as `gate-confidence-b.json`; per benchmark independently, questions sorted ascending by
(c_q, question_id), first m_b = (f * Q_b + 99) // 100 gated at shared fractions f = 0/5/10/30/50/100
and full sweep k_b = 0..Q_b; no bucket filter, no cross-benchmark ranking. Cost: one judge call
per parseable candidate slot of a gated question (AIME 485, OlymMATH 287, total 772).

Command (repository root): `PYTHONPATH=src .venv/Scripts/python.exe scripts/phase3_gate_confidence_per_benchmark.py`
(Windows shell: set `PYTHONPATH` to `src` and run `.\.venv\Scripts\python.exe` on the same script).

Outputs:
- `scripts/phase3_gate_confidence_per_benchmark.py` (new; imports helpers from phase3_gate_confidence)
- `artifacts/extension-scores-n10/phase2-b/gate-confidence-per-benchmark-b.json`
  (sha256 b99b5e0de33a714a3c6fd29c4e6db9b30b5a7c44e148f8ca617acf9e82b3db0a)
- `artifacts/extension-scores-n10/logs/gate-confidence-per-benchmark-b.md`
  (sha256 e09b3b394824c8c74248ff7d22c909689d28d34b35943b60b2ae9e748199e3f0)
- `docs/research-logs/2026-12-16-confidence-gate-per-benchmark.md`

Counts: AIME 50 questions / 500 candidates / 485 parseable slots; OlymMATH 30 / 300 / 287; total
80 / 800 / 772. Confidence: AIME finite 29 + inf 21; OlymMATH finite 29 + inf 1.

Shared fractions (V1 / V2, calls): AIME 5% k=3 30 calls 46/46; 10% k=5 49 calls 47/46; 30% k=15
145 calls 46/45; 50% k=25 240 calls 45/45; 100% k=50 485 calls 45/45. OlymMATH 5% k=2 18 calls
8/8; 10% k=3 27 calls 8/8; 30% k=9 85 calls 8/9; 50% k=15 144 calls 9/10; 100% k=30 287 calls
13/13. Combined: 0% 53/53 at 0 calls; 5% 54/54 at 48; 10% 55/54 at 76; 30% 54/54 at 230; 50%
54/55 at 384; 100% 58/58 at 772.

Milestones (first reach): AIME V1 max 47/50 at k_b=5, 49 calls; V2 max 46/50 at k_b=2, 20 calls.
OlymMATH V1 max 13/30 at k_b=25, 238 calls; V2 max 13/30 at k_b=23, 219 calls.

Reference (existing per-benchmark bucket+p1 G-only gate, best): AIME 5% k=3 26 calls 46/46; 10%
k=5 46 calls 47/47; 30%/50% k=8 75 calls 46/46. OlymMATH 5% k=2 18 calls 8/9; 10% k=3 27 calls
9/10; 30%/50% k=9 87 calls 10/10. The existing gate is ahead on OlymMATH at every shared
fraction and roughly equal on AIME at 5%/10%.

Acceptance (section 3.3): 170/170 PASS. Two consecutive runs gave byte-identical JSON and
markdown (same sha256). Existing `gate-gonly-per-benchmark-b.json`, `gate-confidence-b.json`,
`gate-tau-b.json`, `phase2-n10-b.json` and earlier logs hashes unchanged.

NEXT: freeze block for the owner (stage 5)

## 2026-12-16 — V1/V2 G+tau recheck under the documented candidate-level rule (offline)

Task: `docs/extension-gtau-v1v2-candidate-recheck-task.md`. Offline, zero API cost, no GPU,
development data only; the held-out zip was not opened and `artifacts/held-out/` does not exist.
Correction entry: `docs/research-logs/2026-12-16-v1v2-gtau-candidate-recheck.md`.

Command (repository root): `PYTHONPATH=src .venv/Scripts/python.exe scripts/phase3_gate_tau_v1v2_candidate.py`
(Windows shell: set `PYTHONPATH` to `src` and run `.\.venv\Scripts\python.exe` on the same script).

Outputs:
- `scripts/phase3_gate_tau_v1v2_candidate.py` (new; reuses existing loaders/helpers)
- `artifacts/extension-scores-n10/phase2-b/gate-tau-v1v2-candidate-b.json`
  (sha256 32b7a32ceeaa88ad9675d060d273c406e58befc9cf44f19979cbf6ebbd3bc970)
- `artifacts/extension-scores-n10/logs/gate-tau-v1v2-candidate-b.md`
  (sha256 90cb6c69e32dd7f3af9885ce19bc301704b109ca937800549a0b656a0d0120a7)
- `docs/research-logs/2026-12-16-v1v2-gtau-candidate-recheck.md`

Result: the corrected V1/V2 primary (`best`) table is IDENTICAL to the existing 2026-12-16 table
in every cell at 30/50/70%: V1 G only 56/80, tau 1.25, dev 58/80, CV 57/80, p 0.3125; V2 G only
56/80, tau 1.5, dev 57/80, CV 57/80, p 0.5; full tau grid/plateau unchanged (0 changed cells).
All-gate: V1 58/80 both rules (changed 24 -> 25); V2 group-level 57/80 -> candidate-level 58/80
(fixes 6 -> 7, changed 13 -> 14). Control: 24/24 existing per-benchmark V1/V2 cells unchanged
under the candidate-level rule. G-only-vs-G+tau conclusion does NOT change (no p < 0.05, no
ranking flip); nothing promoted.

Pick differences under `best`: V1 1 question (OlymMATH-HARD-33; pick differs, correctness same
False); V2 1 question (OlymMATH-HARD-18; pick differs, correctness False -> True).

Acceptance: 58/59 PASS, 1 FAIL. The failing row is the handoff's "8 V1 questions" pick-difference
count: actual under primary `best` is 1 V1 (correctness differs on 0). Diagnosis: 8 V1 matches
the secondary `sum` aggregation's pick-group difference count (V1 8, correctness 3; V2 4,
correctness 4), which is out of scope and unchanged; the handoff figure appears to mix the
secondary aggregation. Reported as FAIL, not adjusted. Two consecutive runs gave byte-identical
JSON and markdown; existing `gate-tau-b.json`, `gate-gonly-per-benchmark-b.json`,
`gate-confidence-b.json`, `phase2-n10-b.json` and earlier logs hashes unchanged.

NEXT: freeze block for the owner (stage 5)

## 2026-12-16 — Stage 5 freeze block draft (`docs/extension-freeze.md`, offline)

Task: `docs/extension-freeze-task.md`. Wrote one new file `docs/extension-freeze.md` (DRAFT — pending
owner sign-off) and appended this section; no other file changed. Offline, zero API cost, no GPU, no
re-scoring; the held-out zip was not opened and `artifacts/held-out/` does not exist.

Content: extension/objective; code state (branch `extension/local-verifiers`, HEAD
`f8673f736afd8405123bc5206607c43fdedadfae`, uncommitted working tree); model checkpoints/revisions/
licenses/scoring semantics for the two ORMs and the PRM plus V1/V2 prompts/policies and generator
settings; development manifest and run/evaluation IDs (80-question pool, 220-slot extension
generation run, M2 runs, V1/V2 extension runs, local N=10 exports, labels, primary JSON/logs);
primary rule and alternatives (G only, tie+near, per-benchmark caps `m_b = ceil(f * Q_b)`,
f=5/10/30/50%, order (p1, question_id), fallback vote, per-benchmark denominators, combined appendix;
convention B; V3 argmax / V4 min / V1-V2 candidate-level / primary aggregation best; G+tau and
low-confidence gates secondary/exploratory); development results (frozen per-benchmark G-only table
all five verifiers at 5/10/30/50% for AIME and OlymMATH, combined appendix, baselines, coverage);
resources (RTX 3060 Laptop 6 GB bf16 batch 1, N=10 exports 0.352-0.938 s/cand, load+score 1,391.1 s;
2026-12-10 API 1,630 logical calls, 16.32 CNY tariff-implied estimate not a bill); test commands and
recorded results; changed files and reproducibility commands; frozen entrypoint/config and sanitized
held-out input schema (no held-out runner exists yet); known failures/pending decisions; held-out
access status none; copy-ready handback message using EXTENSION_WORKFLOW §7 fields.

Hash table: 37 files (frozen scripts, local modules, configs, scoring entrypoint `scripts/export_scores.py`
+ adapters, artifact JSONs, logs), SHA-256 + byte size + exact `sha256sum`/`stat -c` command; all 37
verified against current bytes, two consecutive hash commands gave identical output. All 60
per-benchmark/combined table cells in the doc verified against
`artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b.json` (PASS).

Open decisions flagged in the doc: sign-off authority/format pending (Kauchy + core author); held-out
unseal timing pending; V1/V2 tie-break caveat (`scripts/phase3_gate_per_benchmark.py` still uses the
group-level tie-break via `phase3_gate_tau.build_records`; dev aggregate cells coincide 24/24, per-
question picks differ 1 V1 + 1 V2 under `best`; the handoff's 8 V1 count is secondary-`sum` only);
V4 primary/config discrepancy (plan declares `min`, `configs/v4-prm-sharp-step.json` has
`primary: mean`, table column is `PRM min`); 220 new labels await core owner re-grade; V2/V4
step-boundary confound; held-out split wording disagreement (data-schema 100 AIME + 50 OlymMATH-Hard
vs TEAM_HANDOFF provisional 150 AIME + 50 OlymMATH); exploratory confidence gates not frozen.

NEXT: send freeze block to the core author

## 2026-12-16 — V4 frozen to min + V1/V2 candidate-level wiring (offline)

Owner decisions implemented: V4 primary frozen to `min`; V1/V2 per-benchmark G-only entrypoint uses
the candidate-level rule. Offline, zero API/GPU spend, no rescoring; held-out zip unopened;
`artifacts/held-out/` does not exist.

Probe first (`artifacts/extension-scores-n10/logs/probe-v4-min-v1v2.json`): old PRM single-value
`score` was `mean` (config primary=mean; 800/800 rows score == mean, 0 == min); old frozen table V4
numbers were already `min` (12/12 cells match min, only 1/12 matches mean; all-gate min 44/80 vs
mean 47/80). Pipeline read `min` field while single-value score was mean.

Changes:
- `configs/v4-prm-sharp-step.json`: `primary: min`, notes updated (owner freeze + retained pilot
  limitation that min is an artefact of long solutions). New config SHA-256 `6ff9efe4…`.
- `src/tts/v4_prm.py`: `PrmConfig.primary` default `min`; `tests/test_v4_prm.py` updated (19 passed).
  `scripts/export_scores.py` reads config primary, so emits min.
- New `scripts/derive_v4_min_exports.py`: offline derives new V4-min single-value exports under
  `artifacts/extension-scores-n10-v4min/n10-{aime,olymmath}-prm/` (score == min 800/800 rows;
  manifest config/primary_aggregation min + provenance note). Old mean exports untouched (hashes OK).
- `scripts/phase3_gate_per_benchmark.py`: reads V4 from V4-min exports; V1/V2 use candidate-level
  rule via `build_judge_data` + `corrected_records`; new output
  `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b-v4min-v1v2candidate.json`
  (+ md log). Old `gate-gonly-per-benchmark-b.json`/`.md` untouched.
- Results: acceptance 54/54 PASS; V4 best cells old vs new 12/12 identical; V1/V2 best cells
  24/24 identical; pick differences best V1 1 / V2 1, sum V1 8 / V2 4; V1/V2 secondary sum cells
  old group-level vs new candidate-level 8/24 identical, 16 changed (sum not promoted).
- Determinism: derive two runs identical; new gate two runs byte-identical JSON `04bf4dea…`, md
  `57328bd8…`.
- Docs: `docs/extension-freeze.md` updated (DRAFT — pending owner sign-off; V4 min + V1/V2 wiring;
  new 51-row hash table); new correction log
  `docs/research-logs/2026-12-16-v4-min-and-v1v2-candidate-wiring.md`. Sign-off authority/format and
  held-out unseal timing remain pending; held-out status none.

NEXT: send updated freeze block to the core author

## 2026-12-16 — Freeze preflight: clean checkout, verification rate vs call counts, held-out protocol (offline)

Post-provisional-accept revision; `docs/extension-freeze.md` remains DRAFT — pending owner sign-off
and the main method is unchanged. Offline, zero API/GPU spend, no generation/re-scoring; held-out
archive unopened and `artifacts/held-out/` does not exist. Core author provisionally accepted the
block (2026-12-16).

Clean-checkout verification (`git worktree add --detach D:/tmp/a6_clean_74b02e9 74b02e9`; only
committed files plus a junction to the gitignored `artifacts/` data; `PYTHONPATH=src`, repo `.venv`):
- `phase3_gate_per_benchmark.py` acceptance 54/54 PASS, JSON `04bf4dea…` and md `57328bd8…`
  byte-identical to current; `phase3_gate_tau.py` `gate-tau-b.json` `80cfdf9c…` identical;
  `phase3_gate_tau_v1v2_candidate.py` 58/59 PASS (1 known FAIL), JSON `32b7a32c…` / md `90cb6c69…`
  identical; `check_dev_scores.py` PASS; `check_n10_determinism.py` PASS; two pytest files 22 passed
  (142.61 s).
- `scripts/make_packet.py` is **not** a runtime dependency: referenced only in
  `build_extension_packet.py` docstring; removing it from the clean checkout still gave gate 54/54
  PASS and identical hashes. `.gitignore` / `AGENTS.md` are ignore/discipline rules: 无影响 (no
  runtime impact). The three excluded working-tree files remain uncommitted.

Verification rate vs calls (`scripts/report_gate_calls.py`, from frozen gate JSON + saved records):
AIME Q_b=50 eligible=8 verified 3/5/8/8 (rate 6.0/10.0/16.0/16.0%), calls ORM/PRM 30/50/80/80,
V1/V2 26/46/75/75; OlymMATH Q_b=30 eligible=9 verified 2/3/9/9 (6.7/10.0/30.0/30.0%), calls
ORM/PRM 20/30/90/90, V1/V2 18/27/87/87; pooled verified 5/8/17/17. Fallback verified questions 0
everywhere; calls differ from verified-question counts by candidate slots, not fallback. Dev table
is a saved-score replay (simulated gated inference consumption, not new API spend); new verifier
calls this round = 0.

Held-out protocol confirmed (core author): main blind test 100 AIME + 50 OlymMATH-Hard = 150;
independent repeat 25 AIME + 25 OlymMATH-Hard drawn from main cohort; TEAM_HANDOFF §6 200-question
provisional wording voided. Held-out Q_b 100/50, caps AIME 5/10/30/50 and OlymMATH 3/5/15/25
(separate from dev 50/30 and caps 3/5/15/25, 2/3/9/15). Blind-test division accepted; held-out
package sent only after final freeze approval, unsealed/unread before that.

Docs: `docs/extension-freeze.md` revised (53-row hash table: 51 pre-review rows + new
`scripts/report_gate_calls.py` + new preflight log
`docs/research-logs/2026-12-16-freeze-preflight-and-heldout-protocol.md`); `74b02e9` is the
pre-review version, the new commit on top is the modified version.

NEXT: send revised freeze block to the core author / owner sign-off

## 2026-12-17 — Integrity check: CRLF/mixed line endings vs hash convention (offline)

Read-only probe first (`artifacts/integrity-probe-2026-12-17/{probe,probe_7_files,probe_table_consistency,summary}.json`
and `runs/` logs; gitignored). Offline, no API/GPU, held-out untouched; `.gitignore`, `AGENTS.md`,
`scripts/make_packet.py` untouched.

Findings:
- `scripts/v3_combos_symbolic.py`: working tree 6409 B / `f4332b9a…` (3 CRLF lines, 175-177);
  `git cat-file blob` at 4da6f05 / 74b02e9 / f8673f7 all 6406 B / `42541813…`; old table matched
  disk bytes. `src/tts/v3_orm.py`: working tree 7444 B / `843d4671…` (2 CRLF lines, 191-192); blob
  all three commits 7442 B / `53b779a6…`; old table matched disk bytes.
- Both git status/diff clean; `core.autocrlf=true`; `git ls-files --eol` = `i/lf w/mixed`;
  no attributes; UTF-8, no BOM, final newline; every working-tree line == blob line or blob line+CR;
  LF-normalized bytes == commit blobs. All 7 table mismatches vs HEAD blobs: these 2 mixed-CRLF +
  5 pure-CRLF (`scripts/v4_combos.py`, `scripts/export_scores.py`, `src/tts/answer_evaluation.py`,
  `src/tts/pilot_evaluation.py`, `src/tts/extension_pool.py`); other 29 tracked rows match both; all
  17 local-only artifact rows match disk.
- Classification: line-ending/format difference (not implementation difference; not stale content).
- Clean `git worktree` at 4da6f05 (LF blobs) vs current working tree (mixed CRLF), each run twice:
  gate 54/54 PASS, v1v2 58/59 PASS (1 known FAIL), check_dev_scores PASS, check_n10_determinism
  PASS, two pytest files 22 passed (clean 151.37 s / current 159.81 s); all outputs byte-identical
  across clean/current and both runs and equal existing artifacts (`04bf4dea…`/`57328bd8…`,
  `80cfdf9c…`, `32b7a32c…`/`90cb6c69…`).

Resolution (new commit child of 4da6f05, not amend, no push):
- `docs/extension-freeze.md` §9 states the hash convention: Git-tracked files use raw bytes of
  `git cat-file blob <commit>:<path>`; local-only artifacts use disk bytes; no CRLF/LF normalization.
  54-row table recomputed: 36 tracked rows blob bytes (7 changed from disk hashes), 18 local-only
  rows disk bytes, new recheck log row added; §8/§11/§13 and history updated; DRAFT unchanged.
- New log `docs/research-logs/2026-12-17-hash-convention-eol-recheck.md`; README index updated.
- No source/config/test/artifact content changed; frozen method and results unchanged.

NEXT: send hash-convention update to the core author

## 2026-12-17 — Held-out unseal, local V3/V4 scoring, and blind predictions

Core author formally approved `484ddba96156b10f133e3f67c96aece5ccdf4bf6` as the frozen version
and approved unsealing the sanitized held-out package (`docs/extension-freeze-signoff.md` records
the approval and the 54-row frozen hash table; frozen block unchanged). G only with tie/near bucket
filter; G+tau not run; no paid API; no push.

Held-out archive `artifacts/teammate-dev/a6-adaptive-verification-held-out.zip` sha256
`cf22a9ac0416a2e98f4db6cbadadcb27dcaa5a0b9ad9a74914defc8e79cff720` matched its sidecar and was
extracted to the new `artifacts/held-out/` (original zip untouched); all 12 members passed
`SHA256SUMS.txt`. Counts: main 150 (100 AIME + 50 OlymMATH-Hard), 1,800 candidates (12/q, N=10
prefix 1,500); repeat 50 (25+25), 600 candidates (12/q, N=10 prefix 500); core V1/V2 rows
1,500/500 each. Sanitization scan found no forbidden/reference/correctness/oracle/other-method
fields. Repeat IDs subset main; repeat candidate contents fresh (0 identical); question text same.
File hashes/line counts in `artifacts/held-out/intake.json` and the research log.

Reference-free parse cache (same rule as `v3_combos_symbolic.parsed_groups`): main 1,431 parsed /
69 invalid, repeat 481 / 19, 0 mismatches vs core `slot-status` parse flag. Gate depends only on
candidate answer groups; verified union over f=5/10/30/50%: main AIME 11/100, OlymMATH-Hard 18/50;
repeat AIME 1/25, OlymMATH-Hard 6/25 (36 questions, 360 candidate slots per local verifier).

Local V3/V4 scoring on `E:/a6-gpu` (RTX 3060 6 GB; GPU probe + 2-candidate canaries per config;
`HF_HOME=E:/hf`): frozen `scripts/export_scores.py` with the three frozen configs
(`config_sha256` e849f1f6… / 3124556d… / 6ff9efe4…, PRM primary=min), no API. Scoring restricted to
the verified-union packets (`artifacts/held-out/packets-verified/`) because non-verified questions
never read local scores; completed full-packet main AIME ORM 0.6B run (1,000 candidates) reused.
Manifests in `artifacts/held-out/local-scores/<cohort>/<benchmark>-<verifier>/manifest.json`;
all scored, 0 failed, PRM score==min.

New runner `scripts/run_heldout_blind.py` (reuses frozen candidate-level V1/V2 path and gate logic)
and `tests/test_heldout_blind.py` (5 passed synthetic tests incl. reduced-score equivalence). Two
consecutive real runs byte-identical (predictions/summaries/manifests):
- main: `artifacts/held-out/predictions/run1/main-predictions.jsonl`, 3,000 rows, sha256
  `b8972fe65a5defb27b5cf99c2ffedf5bc626e84b1c31def3c0293929153bb9d1`
- repeat: `artifacts/held-out/predictions/run1/repeat-predictions.jsonl`, 1,000 rows, sha256
  `3309b519cb302842f74427b6ad86762c02fbf61fc535c2fb955e24343735a957`
Predictions contain selected candidate/answer and gate-fired only; no correctness labels/grades.
Summary (Q_b/eligible/m_b/verified/rate and per-verifier simulated calls, saved-score replay, zero
new API calls): main AIME 5/10/30/50% verified 5/10/11/11 (5/10/11/11%); main OlymMATH-Hard
3/5/15/18 (6/10/30/36%); repeat AIME 1/1/1/1 (4%); repeat OlymMATH-Hard 2/3/6/6 (8/12/24/24%);
fallback 0 everywhere. Full table in the research log.

New commit on top of `484ddba` (not amend, not push) adds the runner, tests, signoff doc, research
log, README index entry and this STATUS append. Frozen files unchanged; `.gitignore`, `AGENTS.md`,
`scripts/make_packet.py` remain the only unstaged working-tree modifications.

NEXT: deliver main and repeat predictions to the core author for private grading
