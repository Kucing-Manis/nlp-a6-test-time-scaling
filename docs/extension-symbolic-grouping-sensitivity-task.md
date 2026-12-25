# Task: Parsed-value vs symbolic-equivalence answer grouping — dev sensitivity analysis

Repo: `D:\my_world\学习\NLP\a6`, branch `extension/local-verifiers`, HEAD `873dd0e`.
Offline, zero API, **dev only**. Do not touch held-out data, predictions, or the frozen result.

## Background

The BCAV gate builds answer groups with `scripts/v3_combos_symbolic.py::parsed_groups`; the
group key is `repr(parsed.value)`. For MATH/OlymMATH, `parse_answer` stores the raw LaTeX body
as `ParsedAnswer.value`; symbolic equivalence is only used later by `compare_candidates` /
`evaluate_answer`. So textually different but mathematically equivalent answers (for example
`0.5` and `\frac{1}{2}`, or `\frac{4\sqrt{3}}{3}` and `\frac{4}{\sqrt{3}}`) become separate
groups. AIME is different: it parses to `Fraction` and is numeric-canonical.

This task measures how much that affects dev N=10 group sizes, `p1`, tie/near buckets,
eligible questions, and the per-benchmark gate selection. It is a diagnostic only: do not
change the frozen rule, configs, the main dev table, or the held-out predictions.

## Inputs (dev only)

- Candidate evaluations:
  - `artifacts/extension-scores-n10/labels/aime/candidate-evaluations.jsonl`
  - `artifacts/extension-scores-n10/labels/olymmath/candidate-evaluations.jsonl`
- Frozen parsed caches (baseline): `artifacts/v3-orm/parsed/aime-n10.json`,
  `artifacts/v3-orm/parsed/olym-n10.json`.
- Frozen gate output used for baseline reproduction:
  `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b-v4min-v1v2candidate.json`.
- Read first: `scripts/v3_combos_symbolic.py` (`parsed_groups`, `group`, `RULES`),
  `scripts/phase2_buckets.py` (`signals`, `bucket_of`), `scripts/phase2_n10_extras.py`
  (`BENCHMARKS`, `build_pools`), `scripts/phase3_gate_per_benchmark.py` (frozen gate logic),
  `src/tts/answer_evaluation.py` (`parse_answer`, `compare_candidates`),
  `src/tts/pilot_evaluation.py` (`parse_pilot_answer`, `select_prefix`),
  `docs/extension-freeze.md`, `docs/data-schema.md` (answer grouping and transitivity warning).

## Method

1. **Reproduce baseline first.** Rebuild the 80 dev questions at N=10 with the frozen
   `parsed_groups` (tags `aime-n10` / `olym-n10`, timeout 8.0), or use the frozen caches, and
   verify the existing gate numbers match: Q_b = 50 AIME / 30 OlymMATH; buckets
   unanimous 20, tie 6, near 11, clear 43; eligible AIME 8, OlymMATH 9 (17 pooled); verified
   sets at f = 5/10/30/50% as in the frozen JSON. If any of this differs, STOP and report.
2. **Build the alternative groups for OlymMATH only.**
   - Parse each candidate's final answer with the same frozen extraction/parsing
     (`extract_final_answer` + `parse_pilot_answer`, same benchmark mapping as `parsed_groups`).
   - Form groups in ascending `candidate_index` using the project's reference-free symbolic
     comparison `tts.answer_evaluation.compare_candidates` with `bidirectional=True` (the same
     complete-link grouping idea as `pilot_evaluation.select_prefix`): a candidate joins a
     group only if it is equivalent to every member; if it matches several groups, record the
     ambiguity and choose the earliest group; unparsed candidates stay `bad:<candidate_id>`.
     Use timeout 8.0 s. Record `evaluator_error` / `timeout` comparisons as unresolved; do not
     force them into "equivalent" or "different", and report unresolved questions separately.
   - AIME is a control: its alternative grouping must equal the baseline. If not, STOP and
     report.
3. **Compare.** For every question compute baseline and alternative group sizes, `p1`, and the
   bucket (`unanimous` / `tie` / `near` / `clear`). Recompute the frozen G-only per-benchmark
   gate under the alternative groups: tie + near only; Q_b = 50/30; f = 5/10/30/50%;
   m_b = ceil(f * Q_b / 100); eligible sorted by `(p1, question_id)`; verify the first
   min(m_b, eligible) questions. Report:
   - bucket counts per benchmark and pooled, and the question IDs whose bucket changes;
   - eligible counts and ID sets, with added / removed question IDs;
   - verified sets at each f and benchmark, with added / removed IDs;
   - `p1` changes, order changes, and examples of merged answer keys.
4. **Outputs (new files only).** Put everything under
   `artifacts/extension-scores-n10/symbolic-grouping-sensitivity/`:
   - `questions.jsonl` — per-question baseline/alternative groups, sizes, p1, bucket,
     unresolved;
   - `summary.json` — all comparison tables plus unresolved counts and method/timeout notes;
   - `report.md` — method, commands, key deltas, examples;
   - a new script, e.g. `scripts/symbolic_grouping_sensitivity.py`, if needed. Do not modify
     frozen scripts.
   If following repo convention, add a new research log
   `docs/research-logs/<date>-symbolic-grouping-sensitivity.md`; do not edit freeze docs.
5. Run twice: results should be byte-identical except timing; record output hashes.

## Acceptance

- Baseline reproduction is exact (otherwise STOP).
- AIME alternative grouping equals baseline exactly (control).
- All 80 questions accounted for; N=10 preserved; invalid candidates remain in the denominator.
- No unresolved comparison is silently treated as equivalent or different; count is reported.
- No change to frozen docs/configs/scripts, held-out files, predictions, or existing dev
  results. `git status` should show only new analysis files plus the three pre-existing
  modified files (`.gitignore`, `AGENTS.md`, `scripts/make_packet.py`).
- Report: baseline vs alternative bucket counts, eligible/verified set differences, changed
  question IDs and examples, unresolved count, output paths, and total runtime.

## Constraints

- No held-out access, no new predictions, no API calls, no tuning, and no promotion of the
  alternative grouping as the frozen rule. This is sensitivity analysis only.
- If symbolic comparison is ambiguous or non-transitive, report it; do not invent a
  canonicalization rule.
