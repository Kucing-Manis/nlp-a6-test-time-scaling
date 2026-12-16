# 2026-12-16 — V4 frozen to `min` and V1/V2 candidate-level wiring (correction entry)

## Objective

Two owner decisions of 2026-12-16 are implemented and recorded here:

1. **V4 primary aggregation frozen to `min`** (step minimum over the whole solution). The
   configuration and every entrypoint that emits the V4 single-value score are aligned to
   the pre-declared V4 primary rule; the frozen table's V4 numbers are recomputed under
   `min` and written to a new result file. Old mean exports are kept untouched.
2. **V1/V2 per-benchmark G-only entrypoint switched to the candidate-level selection rule**
   (`scripts/phase3_gate_tau_v1v2_candidate.py` logic wired into
   `scripts/phase3_gate_per_benchmark.py`). The V1/V2 primary `best` table is recomputed;
   pick differences for `best` and `sum` are recorded.

Offline, development-only: no API call, no GPU, no generation, no re-scoring. The held-out
archive was not opened and `artifacts/held-out/` does not exist.

## Probe first (read-only findings, before any change)

Probe output: [probe-v4-min-v1v2.json](../../artifacts/extension-scores-n10/logs/probe-v4-min-v1v2.json).
The probe read the old config, the old PRM score rows/manifests, and recomputed the frozen
V4 cells under `min` and under `mean` with the existing convention-B pipeline.

- **How the old V4 single-value `score` was computed.** `configs/v4-prm-sharp-step.json` had
  `"primary": "mean"`; `src/tts/v4_prm.py` `PrmConfig.primary` defaulted to `"mean"`;
  `score_run` sets `score = float(raw.get(config.primary))` and `scripts/export_scores.py`
  writes `row["score"]` and manifest `primary_aggregation = config.primary`. Empirically, on
  both old PRM exports (`artifacts/extension-scores-n10/n10-{aime,olymmath}-prm/scores.jsonl`),
  `score == mean` on **800/800 scored rows** (500 AIME + 300 OlymMATH; max abs diff 0.0),
  `score == min` on **0/800**, `score == last` on **0/800**. So the old single-value V4 score
  was `mean`.
- **What the frozen table's V4 numbers actually used.** Recomputing the V4 primary `best`
  per-benchmark/combined cells under the existing pipeline:
  - under `min`: **12/12 cells match** the frozen table exactly (AIME/OlymMATH/pooled ×
    5/10/30/50%);
  - under `mean`: only **1/12 cell matches** (OlymMATH 5% coincides: 7/30, 0+/1-, changed 2);
    the other 11 cells differ (e.g. pooled 30%: `min` 48/80 vs `mean` 49/80; AIME 30%:
    `min` 43/50 changed 3 vs `mean` 43/50 changed 6; OlymMATH 30%: `min` 5/30 vs `mean` 6/30).
  - all-gate baseline: frozen block's V4 44/80 (AIME 39/50, OlymMATH 5/30) matches `min`;
    `mean` gives 47/80 (fixes 3, breaks 9).
  - Reason: `phase2_n10_b.local_score_info` reads the `min` field for PRM
    (`field = "score" if suffix.startswith("orm") else "min"`), so the frozen table was
    already computed from the exported `min` column, even though the single-value `score`
    column in the old PRM files was `mean`. The mismatch was between the config/single-value
    score (`mean`) and the pre-declared/frozen V4 primary rule (`min`).

## V4 change to `min`

**Why `min`.** `docs/extension-plan.md` §4 pre-declared the V4 primary rule as step minimum
(`min`) before the 80-question comparison; the owner froze V4 primary as `min` on
2026-12-16. Changing the config/implementation aligns them with the pre-declared rule instead
of keeping the old `mean` default, i.e. avoiding post-hoc selection of an aggregation.

**Known limitation retained.** The 2026-12-08 pilot finding 5
(`docs/research-logs/2026-12-08-local-verifier-pilots.md`) showed that on the pretrained PRM
`min` is an artefact of long solutions (PRM-min 2/10 on OlymMATH vs PRM-mean 5), because a
long solution almost always contains one low-probability step. This limitation is kept in the
config notes and the freeze block; it is not papered over.

**Changes.**
- `configs/v4-prm-sharp-step.json`: `"primary": "min"`, notes updated to record the owner
  freeze and the retained pilot limitation; `config_sha256` is now
  `6ff9efe475fde7c93de240bcd1fc775a8d32a27055219869fcc02e7ca4adbd60` (old was `84f56d89…`).
- `src/tts/v4_prm.py`: `PrmConfig.primary` default changed from `"mean"` to `"min"` (all
  entrypoints that construct a config without an explicit primary now emit `min`);
  `scripts/export_scores.py` already reads `config.primary`, so with the new config its
  `score` and manifest `primary_aggregation` are `min`. `tests/test_v4_prm.py` updated to
  assert the new default (and an explicit `mean` config for the secondary value); 19 tests
  pass.
- **Offline V4-min single-value exports.** New script `scripts/derive_v4_min_exports.py`
  reads the old PRM rows (no GPU/API) and writes new files under
  `artifacts/extension-scores-n10-v4min/n10-{aime,olymmath}-prm/{scores.jsonl,manifest.json}`:
  `score` is set to the existing `min` field (verified **800/800 rows score == min**),
  manifest `config.primary = "min"`, `config_sha256` = the new config hash,
  `primary_aggregation = "min"`, plus a `derived_offline_from` provenance block noting
  offline derivation and no rescoring. Old mean files under
  `artifacts/extension-scores-n10/n10-{aime,olymmath}-prm/` are **unchanged** (hashes in the
  freeze block). Two consecutive derive runs gave byte-identical new files.
- **Recomputed frozen table.** `scripts/phase3_gate_per_benchmark.py` now reads V4 from the
  new V4-min exports (`--v4-root artifacts/extension-scores-n10-v4min`) and writes a new
  result file
  `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b-v4min-v1v2candidate.json`
  (+ markdown log
  `artifacts/extension-scores-n10/logs/gate-gonly-per-benchmark-b-v4min-v1v2candidate.md`).
  The old `gate-gonly-per-benchmark-b.json` and its markdown are untouched.

**Old vs new V4 cells (cell-by-cell, `best`).** New (min) vs old frozen table: **12/12
identical** (the old table was already min, probe above). For reference, the `mean`
alternative for the same cells (probe JSON) differs in 11/12 cells:

| cell | frozen/new `min` | `mean` alternative | mean matches frozen? |
|---|---|---|---|
| AIME 5% | 44/50 (0+/1-, ch 2) | 44/50 (0+/1-, ch 3) | no (changed 3 vs 2) |
| AIME 10% | 44/50 (0+/1-, ch 2) | 44/50 (0+/1-, ch 5) | no (changed 5 vs 2) |
| AIME 30% | 43/50 (0+/2-, ch 3) | 43/50 (0+/2-, ch 6) | no (changed 6 vs 3) |
| AIME 50% | 43/50 (0+/2-, ch 3) | 43/50 (0+/2-, ch 6) | no (changed 6 vs 3) |
| OlymMATH 5% | 7/30 (0+/1-, ch 2) | 7/30 (0+/1-, ch 2) | yes (coincides) |
| OlymMATH 10% | 7/30 (0+/1-, ch 3) | 7/30 (0+/1-, ch 2) | no (changed 2 vs 3) |
| OlymMATH 30% | 5/30 (0+/3-, ch 7) | 6/30 (1+/3-, ch 5) | no (correct 6 vs 5) |
| OlymMATH 50% | 5/30 (0+/3-, ch 7) | 6/30 (1+/3-, ch 5) | no (correct 6 vs 5) |
| pooled 5% | 51/80 (0+/2-, ch 4) | 51/80 (0+/2-, ch 5) | no (changed 5 vs 4) |
| pooled 10% | 51/80 (0+/2-, ch 5) | 51/80 (0+/2-, ch 7) | no (changed 7 vs 5) |
| pooled 30% | 48/80 (0+/5-, ch 10) | 49/80 (1+/5-, ch 11) | no (correct 49 vs 48) |
| pooled 50% | 48/80 (0+/5-, ch 10) | 49/80 (1+/5-, ch 11) | no (correct 49 vs 48) |

All-gate V4: `min` 44/80 (fixes 1, breaks 10, changed 25) matches the freeze block; `mean`
47/80 (fixes 3, breaks 9, changed 25). Coverage/truncation counts (739/800 usable, 37
truncated) are unchanged because usability flags do not depend on the aggregation.

## V1/V2 candidate-level wiring

`scripts/phase3_gate_per_benchmark.py` now builds V1/V2 records with
`phase3_gate_confidence.build_judge_data` and
`phase3_gate_tau_v1v2_candidate.corrected_records` (candidate-level: largest usable
`raw_score` among parsed candidates, earliest `candidate_index` on ties), for both `best` and
`sum`. G-only candidate-level selection is aggregation-independent, so the V1/V2 secondary
`sum` cells now use the candidate-level rule too (old `sum` cells were group-level).

- **Primary `best`: 24/24 V1/V2 cells identical to the old table** (AIME/OlymMATH/pooled ×
  5/10/30/50% × V1/V2). No definition was changed to align numbers; the numbers coincide
  because the differing picks are outside the verified sets / preserve correctness.
- **Secondary `sum`: 8/24 V1/V2 cells identical, 16 changed** from the old group-level sum
  (e.g. pooled V1 30%/50% 58/80 → 56/80, pooled V2 30%/50% 58/80 → 56/80; AIME V1 30%/50%
  47/50 → 46/50). Full changed-cell table is in the new markdown log and JSON
  (`reference_comparisons.v1v2_sum.changed`). `sum` remains secondary and is not promoted.
- **Pick differences (candidate-level vs old group-level):**
  - `best`: **V1 1 question** (`olymmath-hard:OlymMATH-HARD-33-EN`: group pick
    `\frac{2}{1013}` / False vs candidate pick `\frac{1}{2023}` / False, correctness same);
    **V2 1 question** (`olymmath-hard:OlymMATH-HARD-18-EN`: group pick `\frac{4\sqrt{3}}{3}`
    / False vs candidate pick `-\frac{4}{\sqrt{3}}` / True, correctness False -> True).
  - `sum`: **V1 8 questions** (correctness differs on 3), **V2 4 questions** (correctness
    differs on 4). Question IDs: V1 `aime:2004:aime-ii:15`, `aime:2011:aime-ii:12`,
    `olymmath-hard:OlymMATH-HARD-23-EN`, `...-HARD-33-EN`, `...-HARD-48-EN`,
    `...-HARD-52-EN`, `...-HARD-9-EN`, `...-HARD-99-EN`; V2 `aime:2004:aime-ii:15`,
    `aime:2021:aime-i:12`, `...-HARD-18-EN`, `...-HARD-78-EN`. Full pick/correctness rows are
    in the new JSON/markdown.

## Reproducibility and determinism

Commands (repository root, `PYTHONPATH=src`, `.venv/Scripts/python.exe`):

1. `scripts/derive_v4_min_exports.py` — offline V4-min derivation; two runs byte-identical
   (AIME scores `bcce4065…`, manifest `e3f54039…`; OlymMATH scores `72b8e891…`, manifest
   `085c42a4…`).
2. `scripts/phase3_gate_per_benchmark.py` — new frozen table; acceptance 54/54 PASS; two
   runs byte-identical JSON `04bf4dea694272d41d5c272c9bbfe1479dfd8c12e5d162f6c7b5e3320c0b53ba`
   and markdown `57328bd89e02897d58f73233dbd2a1ba0b9eed97b56b48905e754d82f2ef5b3d`.
3. `tests/test_v4_prm.py` — 19 passed.

Old mean files (`n10-{aime,olymmath}-prm/scores.jsonl` and manifests), old
`gate-gonly-per-benchmark-b.json` / `.md` and the earlier correction log hashes are unchanged
(verified with `sha256sum -c`). Full hashes of the updated freeze bundle are in
`docs/extension-freeze.md` §9.

## Limitations and next steps

- Development-only, in-sample (same 80 questions); held-out unseen; no rule promoted.
- The PRM-min long-solution artefact from the 2026-12-08 pilot remains a known limitation of
  the frozen V4 primary.
- 220 new candidate labels await the core owner's re-grade; V2/V4 step-boundary confound
  remains.
- The new frozen table file is
  `gate-gonly-per-benchmark-b-v4min-v1v2candidate.json`; the freeze block points to it.
  A sanitized held-out runner is still pending; sign-off authority/format and unseal timing
  remain pending.
