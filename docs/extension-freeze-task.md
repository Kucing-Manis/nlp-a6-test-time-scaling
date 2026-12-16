# Extension work — stage 5 freeze block (task handoff)

Audience: a coding agent with this repository and none of the prior conversation. Read this file top to
bottom. One task: write the extension's freeze block in `docs/extension-freeze.md`, including a
copy-ready handback message for the core author. The block is a **draft for the owner**; the sign-off
authority/format and the held-out unseal decision are not settled. Offline; development-only; no API
call, no GPU, no generation, no re-scoring, zero cost. The held-out archive stays sealed.

## 0. Read first

1. `AGENTS.md` — repository rules.
2. `docs/EXTENSION_WORKFLOW.md` §7 — the completion and handback template.
3. `docs/extension-plan.md` — §4 (primary rule), §7 (gate, G only / G+τ, aggregations, CV),
   §8 (freeze and blind evaluation; division of labour; repeat cohort).
4. `docs/TEAM_HANDOFF.md` — core definitions (V1/V2, generator, held-out division of labour, freeze).
5. `docs/data-schema.md` — development and held-out input/run schema (especially the held-out
   sections) and `docs/extension-plan.md` §8 for the sanitized-packet procedure.
6. `artifacts/teammate-dev/development/README.md`, `artifacts/teammate-dev/development/manifest.json`,
   `artifacts/teammate-handoff/PACKAGE_README.md` — the development handoff/package format.
7. The frozen primary development result and its log:
   `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b.json`,
   `docs/research-logs/2026-12-16-per-benchmark-gate-gonly.md`;
   the convention-B and G/G+τ record: `docs/research-logs/2026-12-16-n10-strict-b-gate-tau.md`.
8. Exploratory (not frozen primary): `docs/research-logs/2026-12-16-confidence-gate-gonly.md` and
   `docs/research-logs/2026-12-16-confidence-gate-per-benchmark.md`, with their JSON/markdown outputs.
9. If it exists, the correction log from the V1/V2 tie-break recheck:
   `docs/research-logs/2026-12-16-v1v2-gtau-candidate-recheck.md` and its script/JSON; if it does not
   exist, treat that recheck as pending.
10. `configs/v3-orm-qwen3-0.6b.json`, `configs/v3-orm-qwen3-1.7b.json`,
    `configs/v4-prm-sharp-step.json`; `scripts/phase3_gate_per_benchmark.py` and the local modules it
    imports (`phase3_gate_tau.py`, `phase2_n10_b.py`, `phase2_n10_extras.py`, `phase2_buckets.py`,
    `v3_combos_symbolic.py`, `v4_combos.py`); identify the local-verifier scoring entrypoint/config
    used to produce the development V3/V4 scores from the repo/logs.
11. `docs/research-logs/README.md` and `TEMPLATE.md` if you cite or create any log.

## 1. Fixed decisions the block must reflect (do not re-decide)

- **Data and access.** 80 development questions at N=10: AIME 50, OlymMATH 30; 800 candidates; 772
  parseable slots. Held-out is sealed and not inspected; its main cohort is 150 questions (100 AIME +
  50 OlymMATH-Hard per the core plan — cite the source; the actual frozen packet is the core owner's
  to provide).
- **Gate (owner decision 2026-12-16).** Family **G only** (`G+τ` is secondary, not primary). Bucket
  filter `tie` + `near` only. Per benchmark b with `Q_b` questions, cost cap `m_b = ceil(f * Q_b)`
  for shared fractions `f = 5, 10, 30, 50%` (70% removed); within each benchmark, sort its eligible
  questions ascending by `(p1, question_id)` and verify at most `m_b`. The fraction is shared; only
  caps and ordering are per benchmark ("(a)"). After the gate fires, G only adopts the verifier's
  answer unconditionally; a verified question with no usable verifier pick falls back to the vote;
  non-verified questions output the vote. Accuracy denominators are per benchmark (`Q_b`); report
  AIME and OlymMATH separately (combined 80 only as an appendix).
- **Primary rules (pre-declared).** V3 (ORM) = argmax; V4 (PRM) = step minimum (`min`); V1 = highest
  valid score; V2 = highest minimum step score. V1/V2 selection is **candidate-level** with earliest
  `candidate_index` tie-break, per `docs/extension-phase2-buckets-task.md` §3 and
  `docs/TEAM_HANDOFF.md`. Primary aggregation = `best`; `sum`, vote→tie-break, PRM `mean`/`last` are
  secondary, computed/tabulated but not promoted. (V4's exported single score/config note and any
  disagreement with the declared `min` primary must be stated honestly, not papered over.)
- **Convention B (owner decision 2026-12-16).** V3/V4 candidates are selectable only when the final
  answer parses AND the local score row is usable (`status == "scored"`, `truncated` false, score/min
  present); input-truncated local scores are missing; unparseable/truncated candidates stay in the
  vote and the question denominator. V1/V2 are unchanged: only candidates whose final answer parses
  are selectable; missing judge scores are missing, never zero. Coverage is reported by reason.
- **Scoring configuration.** Frozen local verifier configs: `configs/v3-orm-qwen3-0.6b.json`,
  `configs/v3-orm-qwen3-1.7b.json`, `configs/v4-prm-sharp-step.json` (model id, revision, dtype,
  context, aggregation — read and quote them). V1/V2 use the core prompts/policies (`conservative-v2`,
  `process-json-v2`; temperature 0, cap 4096 per `docs/TEAM_HANDOFF.md`); the generator settings are
  `deepseek-flash`, thinking disabled, temperature 0.7, cap 8192 (development). The development V1/V2
  score rows are in the dev package/`artifacts/extension-scores-n10/prompted/`; held-out V1/V2 scores
  are the core owner's to supply. Held-out local V3/V4 scoring uses the frozen configs and the
  identified local scoring entrypoint.
- **Primary development result.** The frozen per-benchmark G-only table in
  `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b.json`; reproduce its numbers in
  the freeze block (all five verifiers, 5/10/30/50%, AIME and OlymMATH; combined as an appendix).
  Development baselines/coverage come from the same JSON/logs. No new recomputation here.
- **Alternatives / caveats to list, not promote.** G+τ secondary (2026-12-16 log; V1/V2 tie-break
  recheck pending or use the correction log if present); the low-confidence gate experiments (global
  and per-benchmark) are exploratory and not part of the frozen rule; the per-benchmark recheck
  showed no gain over the bucket+p1 gate at the shared fractions (OlymMATH high-end only) — cite the
  logs, do not promote it.
- **Known issues to verify and list if real.** (a) The documented V1/V2 rule is candidate-level, but
  `scripts/phase3_gate_per_benchmark.py` builds V1/V2 through `phase3_gate_tau.build_records`
  (group-level tie-break); on dev the primary per-benchmark aggregate cells coincide under both, but
  per-question picks can differ (8 V1 + 1 V2 questions). For the frozen held-out evaluation this
  must be resolved or explicitly recorded as a pending decision — do not claim the current entrypoint
  implements the candidate-level rule if it does not. (b) 220 new candidate labels are this
  workstream's and await the core owner's re-grade. (c) V2/V4 step-boundary confound (V2 boundaries
  not recorded; V4 regex-split) is a known confound. (d) Retain any other disagreement you find.

## 2. Hard constraints

- **Development data only.** Never open `artifacts/teammate-dev/a6-adaptive-verification-held-out.zip`;
  never read anything under `artifacts/held-out/`; do not inspect held-out candidates or scores.
- **Offline** — no API, GPU, generation, re-scoring, download or install. No paid calls.
- **Existing files read-only** except the new deliverable and the `STATUS.md` append. Do not modify
  scripts, configs, sources, artifacts, existing JSONs/logs or the held-out zip. Do not commit, push,
  revert, delete or move anything (the working tree has uncommitted changes).
- **Hashes are computed, not invented.** For every hash you list, compute SHA-256 on the current file
  bytes with an explicit command and verify it; record the command and the file list in the doc.
- **No tuning, no new analysis.** This task writes documentation from existing files/commands; it
  does not change any result or recompute any table.
- **No secrets.** Do not print or write `.env` contents or keys.
- **Stop sentinel:** before each batch check `STOP-EXTENSION` in the repository root; if present,
  make no further changes, write `STOPPED: sentinel` in `STATUS.md` and stop.

## 3. Task — `docs/extension-freeze.md`

Write one new file `docs/extension-freeze.md` with a clear "DRAFT — pending owner sign-off" header and
the following content. Every item must point to a repository file or an exact command; never present
an assumption as fact.

1. **Extension / objective** — the extension lines and the development-only state; held-out sealed.
2. **Code state.** Branch `extension/local-verifiers`, current HEAD/hash, and the fact that the
   working tree has uncommitted changes; list the frozen file hashes (below). Do not claim a clean
   commit unless it exists.
3. **Model checkpoints, revisions, licenses, scoring semantics** — the three local verifier configs/
   models (ids, revisions, dtype, context, scoring semantics) and the V1/V2 prompts/policies as above.
4. **Development manifest and run/evaluation IDs** — the 80-question pool (manifests, generation runs,
   scoring runs, the extension JSON/log paths), traced to existing files.
5. **Primary rule and alternatives (chosen before test)** — the gate, the primary verifier rules, the
   B convention, the primary aggregation, and the secondary/exploratory alternatives with pointers.
6. **Development results and limitations** — the per-benchmark G-only table (AIME/OlymMATH; all five
   verifiers; 5/10/30/50%), baselines (vote / all-gate per benchmark), coverage, and limitations
   (development-only, in-sample, small n, 220 labels re-grade, V2/V4 step-boundary confound, no
   significance claim beyond what was pre-declared, `G+τ`/low-confidence exploratory status).
7. **Resources** — local verifier hardware/batch/precision/time as recorded (cite the logs; do not
   invent), the V1/V2 API usage/cost records (e.g. the 2026-12-10 expansion: 1,630 logical calls,
   16.32 CNY, as traceable), and the zero-cost local analysis. Distinguish measured from estimated.
8. **Test commands and actual test results** — dev reproduction command(s) and the existing results;
   held-out: **not run** (sealed; no test results).
9. **Changed files and reproducibility commands** — the extension files and the exact commands
   (`$env:PYTHONPATH = "src"; .\.venv\Scripts\python.exe scripts\...`). Include the hash table:
   - `scripts/phase3_gate_per_benchmark.py`
   - its local modules: `scripts/phase3_gate_tau.py`, `scripts/phase2_n10_b.py`,
     `scripts/phase2_n10_extras.py`, `scripts/phase2_buckets.py`, `scripts/v3_combos_symbolic.py`,
     `scripts/v4_combos.py`
   - `configs/v3-orm-qwen3-0.6b.json`, `configs/v3-orm-qwen3-1.7b.json`,
     `configs/v4-prm-sharp-step.json`
   - the local-verifier scoring entrypoint/config that produced the dev V3/V4 scores (identify from
     the repo/logs; do not guess) and any additional local module that changes results;
   - optionally the development artifact JSONs the primary numbers come from, if you cite them as
     frozen evidence.
   Record SHA-256 + byte size + the exact hash command; verify each hash after computing it.
10. **Frozen evaluation entrypoint/config and required input schema** — state the exact runnable
    entrypoint(s) for the frozen rule and the development reproduction command; if a sanitized
    held-out runner/adapter does not exist yet, say so and list it as pending (what it must read/write),
    not as an invented path. Then specify the sanitized held-out input schema:
    - questions: `question_id`, `benchmark`, `question_text`;
    - candidates: `candidate_id`, `question_id`, `candidate_index` (1-based, ascending), `content`,
      10 per question;
    - V1/V2 per-candidate score rows with the fields the frozen rule consumes (candidate id/question
      id/index/benchmark, `score_status`, `raw_score`; V1 = 0–100 outcome rating, V2 = minimum step
      rating; mirror the development exports; no `steps` needed for selection);
    - reference-free candidate eligibility/parse status if supplied by the core owner (never
      correctness labels);
    - **exclude** references, correctness, oracle, other method scores/results, answer-key metadata;
    - expected held-out main size/split (150 = 100 AIME + 50 OlymMATH-Hard per the core plan) with the
      source citation and the note that the packet is the core owner's to freeze/provide;
    - output interface: return per-question selected answer and whether the gate fired; core owner
      grades and returns aggregate accuracy, coverage and call count; no per-question correctness.
    Also state which side supplies what: core owner supplies the sanitized packet and V1/V2 scores
    (if needed); extension computes local V3/V4 scores under the frozen configs.
11. **Known failures and pending decisions** — at minimum: the sign-off authority/format is
    undecided (owner Kauchy and core author to settle); the held-out unseal timing is undecided;
    the 220-label re-grade; the G+τ candidate-level recheck status; the V1/V2 tie-break
    implementation caveat from §1 if unresolved; V4 primary/config note if a discrepancy exists;
    any other discovered issue. State clearly that the block is a draft pending owner sign-off.
12. **Held-out access status** — none; the archive is unopened; `artifacts/held-out/` does not exist.
13. **Copy-ready handback message to the core author** — filled using
    `docs/EXTENSION_WORKFLOW.md` §7's template (all fields: objective; code branch/commit; model
    checkpoint/revision/license/scoring semantics; development manifest/run IDs; primary rule and
    alternatives chosen before test; development results/limitations; resources; test commands and
    actual test results; changed files and reproducibility commands; frozen evaluation entrypoint/
    config and required input schema; known failures and pending decisions; held-out access status).

Only `docs/extension-freeze.md` and the `STATUS.md` append are written. Do not touch any other file.

## 4. Deliverables

| Deliverable | Path |
|---|---|
| Freeze block + copy-ready handback message | `docs/extension-freeze.md` (new file) |
| Status note | append a section at the end of `STATUS.md` (do not edit existing lines) |

## 5. Acceptance — print PASS/FAIL for every row

- `docs/extension-freeze.md` exists, is self-contained, begins with the draft/pending-sign-off
  notice, and contains all §3 sections (including every §7 template field and the hashes).
- The gate text matches the owner's decisions exactly: G only; `tie`+`near`; per benchmark; 5/10/30/50
  (70 removed); `m_b = ceil(f * Q_b)`; order `(p1, question_id)` per benchmark; fallback vote;
  per-benchmark reporting, combined only as appendix.
- The B convention text matches; the primary rules (V3 argmax, V4 min, V1/V2 candidate-level, primary
  aggregation best) and secondary alternatives are stated; the V1/V2 rule is candidate-level.
- The per-benchmark G-only table in the doc matches
  `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b.json` (all five verifiers, 5/10/
  30/50, AIME/OlymMATH); spot-check several cells against the JSON and mark them (e.g. 30%/50% V1
  AIME 46/50, OlymMATH 10/30; V2 46/50, 10/30; ORM 1.7B 46/50, 7/30). Do not change the numbers.
- Every listed SHA-256 was computed on the current file and verified; each listed hash matches its
  file; the exact hash command and file list are in the doc. The hash table includes at least the
  scripts/configs named in §3.9 (and the identified scoring entrypoint/config).
- The held-out input schema lists the required fields and explicitly excludes references/correctness/
  oracle/other method scores; the 150-question core main split is cited, not asserted without a
  source; held-out test results are "none" and access status is "none".
- The doc states the sign-off authority/format and unseal timing are pending; does not claim the core
  author accepted or that held-out was unsealed.
- The V1/V2 candidate-level rule is stated; if `scripts/phase3_gate_per_benchmark.py` still uses the
  group-level tie-break for V1/V2 and no corrected entrypoint is cited, this is recorded as a known
  issue/pending decision (not silently hashed as implementing the documented rule).
- Two consecutive hash commands give the same values; no existing files changed; `artifacts/held-out/`
  does not exist and the held-out zip was never opened; no API/GPU spend; no commits;
  `git status --short` shows only `docs/extension-freeze.md` (and the STATUS append) plus the
  pre-existing uncommitted work.

## 6. Handback

Report: files created, the hash command and whether all hashes verified, every acceptance PASS/FAIL,
the frozen gate definition as written, the primary per-benchmark table source, held-out schema and
status, and any open decision you found (especially the V1/V2 tie-break implementation and the
sign-off/unseal items). End `STATUS.md` with `NEXT: send freeze block to the core author` or
`STOPPED: <reason>`.
