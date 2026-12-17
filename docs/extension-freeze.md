# Extension freeze block — local verifier extension (V3 ORM / V4 PRM) and the adaptive gate

**DRAFT — pending owner sign-off.** This block is a draft for the owner. The core author has
provisionally accepted the block (2026-12-16), but the owner's final sign-off and its format are still
pending. Nothing here claims the owner signed off or that the held-out archive was unsealed. The
held-out archive is unopened and no held-out result exists.

Revision note: commit `74b02e9` is the **pre-review version** of this block; commit `4da6f05` is the
first **modified version** (verification rate vs verifier call accounting, confirmed held-out
protocol, clean-checkout preflight, 53-row table); the commit on top of `4da6f05` on
`extension/local-verifiers` is the **second modified version** (hash-convention clarification and
recomputed 54-row table; line-ending/format only, no implementation change). The main method is
unchanged. Preflight log:
`docs/research-logs/2026-12-16-freeze-preflight-and-heldout-protocol.md`; integrity/EOL recheck log:
`docs/research-logs/2026-12-17-hash-convention-eol-recheck.md`.

Task handoff: `docs/extension-freeze-task.md`. Workflow template: `docs/EXTENSION_WORKFLOW.md` §7.
Plan: `docs/extension-plan.md` §4, §7, §8. Core handoff: `docs/TEAM_HANDOFF.md`. Schema:
`docs/data-schema.md`.

---

## 1. Extension / objective

Optional extension track of the A6 test-time scaling project: can a pretrained local verifier —
a reward model run on the team's own GPU — improve answer selection over the majority vote at zero
API cost, and can a cheap gate decide when to spend a verifier?

- **V3** — pretrained outcome reward model (ORM): score existing full solutions with a trained
  verifier; primary rule = argmax (`docs/extension-plan.md` §4; `docs/TEAM_HANDOFF.md` §2).
- **V4** — pretrained process reward model (PRM): score reasoning steps with a trained verifier;
  declared primary rule = step minimum (`min`) (`docs/extension-plan.md` §4); see the config
  discrepancy in §11.
- **V1/V2** — the core owner's prompted outcome/process judges, re-used unchanged as comparison
  columns on the same candidates (`docs/TEAM_HANDOFF.md` §2, §4).
- **Gate** — the two-level gate (bucket filter `tie` + `near`, then a per-benchmark cost cap) that
  decides whether a verifier is consulted at all; frozen by the owner on 2026-12-16.

State: **development-only**. All numbers in this block come from the 80-question development pool
(AIME 50, OlymMATH 30; 800 candidates; 772 parseable slots). The held-out archive is sealed and was
not inspected (§12).

## 2. Code state

- Branch: `extension/local-verifiers`.
- **Pre-review commit:** `74b02e917c1fc4ed2ad4ebd1fbcb1360f4b1a000` ("Document extension freeze block,
  research logs, and status handoff", 2026-12-16), containing the extension code/configs/tests
  (`3054570`) and the freeze block draft reviewed by the core author (provisional accept). The base
  before the extension work is `f8673f7` ("Add reference-free V3 scoring interface and packet builder").
- **Modified versions:** commit `4da6f05` (child of `74b02e9`) added `scripts/report_gate_calls.py`,
  the preflight research log, the `STATUS.md` update and the verification-rate/held-out protocol
  revision. The commit immediately following `4da6f05` on `extension/local-verifiers` is this second
  modified version: it states the hash convention (Git-tracked files hashed on
  `git cat-file blob <commit>:<path>` raw bytes; local-only artifacts hashed on disk bytes; no CRLF
  conversion or LF normalization) and recomputes the 54-row hash table; it changes no implementation
  or result. `74b02e9` is the pre-review version; `4da6f05` and the new commit are the modified
  versions. No commit or push was made by the pre-review workstream.
- **Working tree:** `git status --short` shows only three modified files deliberately excluded from
  the commits: `.gitignore`, `AGENTS.md`, `scripts/make_packet.py`. Frozen execution does **not**
  depend on them: a clean `git worktree` checkout of `74b02e9`/`4da6f05` (only committed files, plus
  the gitignored `artifacts/` data inputs) reproduces every §9 offline entrypoint byte-identically to
  the current working tree, and removing `scripts/make_packet.py` from that clean checkout does not
  change the frozen gate run. `make_packet.py` is mentioned only in
  `scripts/build_extension_packet.py`'s docstring (manual packet preparation), never imported or
  invoked by a frozen entrypoint. `.gitignore` and `AGENTS.md` are ignore/discipline rules only:
  **无影响** (no runtime impact). Seven Git-tracked table files show CRLF/mixed working-tree bytes
  under `core.autocrlf=true` while their commit blobs are LF; LF-normalized bytes are identical and
  all offline results are byte-identical (integrity recheck log). Hashes below follow the §9
  convention (tracked = blob bytes; local-only artifacts = disk bytes).

## 3. Model checkpoints, revisions, licenses, scoring semantics

All three local verifier models are Apache-2.0 (per the config notes and
`docs/research-logs/2026-12-08-local-verifier-pilots.md`).

| Config | Model / revision | dtype / context | Scoring semantics |
|---|---|---|---|
| `configs/v3-orm-qwen3-0.6b.json` | `Skywork/Skywork-Reward-V2-Qwen3-0.6B`, revision `8c14a4e9e6321deaf572544339b16b8d6bbe8886` | `bfloat16`, `max_tokens` 8192 | Bradley-Terry reward model; score = `logits[0][0]` of `AutoModelForSequenceClassification(num_labels=1)`; no system prompt; chat template user turn = question, assistant turn = candidate. |
| `configs/v3-orm-qwen3-1.7b.json` | `model_id: E:/models/skywork-1.7b` (local directory copy of upstream `Skywork/Skywork-Reward-V2-Qwen3-1.7B`), `revision: null`, `weights_sha256: 117da8e3a6c3e9c9b9b66e74d69373b8f186e7fe27be2d64e0bb18510c9a07d9` | `bfloat16`, `max_tokens` 8192 | Identical to 0.6B: `logits[0][0]` of `AutoModelForSequenceClassification(num_labels=1)`, no system prompt, 8192-token truncation. No HF revision exists for the local copy; the weights SHA-256 is the fingerprint. |
| `configs/v4-prm-sharp-step.json` | `ZaandaTeika/Qwen2.5-Math-1.5B-SHARP-Step`, revision `0a13e2756ae08bfe09288704e85aed583ff4746d` | `bfloat16`, `max_positions` 4096 | Step-level PRM (`Qwen2ForProcessRewardModel` via `AutoModel(trust_remote_code=True)`); `<extra_0>` appended after each step; positive-class probability at each marker is that step's score; segmentation markdown headers -> blank-line paragraphs -> numbered markers -> single block, per-step char caps `[600, 400, 250, 150]`; trailing steps dropped only when no cap fits. Config `"primary": "min"` (frozen 2026-12-16; single-value `score` = step minimum; old mean exports retained as history, new V4-min exports in `artifacts/extension-scores-n10-v4min/`; pilot finding on the min artefact retained in §11). |

V1/V2 prompted judges and generator settings (`docs/TEAM_HANDOFF.md` §4; `docs/TEAM_HANDOFF.md` §2):

- **V1**: prompt version `independent-outcome-score-v1`, parser policy `conservative-v2`; integer
  outcome rating 0–100 ("highest valid score wins"). **V2**: prompt version
  `independent-local-process-score-v1`, parser policy `process-json-v2`; per-step integer rating
  0–100 and a separate completeness score; `raw_score` is the minimum step rating ("highest minimum
  step score wins"; V2-Min is the predefined primary). V1/V2 request settings: `deepseek-flash`,
  `thinking_enabled: false`, `temperature: 0.0`, `max_tokens: 4096`, concurrency 5, timeout 60 s.
  Source: `artifacts/verifier-runs/m3-v1-136ebcd32e2844af8a2054ad9e30318f/manifest.json` and
  `artifacts/verifier-runs/m3-v2-8a729918178249a4ace95beab2e57ca2/manifest.json` (core configs);
  extension V1/V2 runs use the same prompts/policies (`artifacts/extension-verifier-runs/` manifests).
- **Generator settings** (development): `deepseek-flash`, thinking disabled, temperature 0.7,
  `max_tokens` 8192, concurrency 5, timeout 60 s, up to two transient retries
  (`docs/TEAM_HANDOFF.md` §4; run manifests in `artifacts/pilot-runs/` and
  `artifacts/extension-runs/pilot-748aae3e4534487c92c42f94d968d2c9/manifest.json`).

## 4. Development manifest and run/evaluation IDs

- **Question pool (80 questions, N=10).**
  - AIME 50: `artifacts/pilot-runs/pilot-ac8fffa00b9f42cc9995e7dc398d02a4` (original 50 × 16 saved
    candidates; the first 10 slots are used for N=10). Original evaluation/labels:
    `artifacts/pilot-runs/pilot-ac8fffa00b9f42cc9995e7dc398d02a4/evaluation-d7e58a4f40cf4e8d8df660488dc54400/`.
  - OlymMATH-Hard 30: pool `artifacts/pilot-data/olymmath-hard-30/{questions.jsonl,manifest.json}`
    (`questions_sha256 = 04b399aeafdf2c90fea901279c4456b1aabced7ee544db27dff9acc0c2e99d4e`;
    10 existing rows byte-identical to `artifacts/pilot-data/olymmath-hard-seed-42`, 20 new rows).
    Existing 10 questions: slots 1–8 from `artifacts/pilot-runs/pilot-8498fa5f49ee4ff4b10a20151254a292`
    (original 10 × 8; labels `.../evaluation-df4c13ac303843baa99c98bf44757232/`), slots 9–10 from the
    extension generation run. New 20 questions: slots 1–10 from the extension generation run.
- **Extension generation run (220 slots):**
  `artifacts/extension-runs/pilot-748aae3e4534487c92c42f94d968d2c9` (`planned_requests: 220`,
  `config_id: pilot-2cfd9711124f70384edf69826b1eae8e1c91b35dc491d42a5d0572cb3164b56b`; slots 9–10 of
  the 10 existing OlymMATH questions and 1–10 of the 20 new ones).
- **M2 refinement runs (secondary):** existing `artifacts/refinement-runs/m2-ab2dffe7b8a049478d5bb918511a9c43`
  (20 covered questions reused) and extension `artifacts/refinement-runs/m2-865627ecd028416a8bb97d48b9a9c239`
  (180 refinements: 60 questions × D=2,3,4; `planned_refinements: 180`).
- **V1/V2 prompted scores at N=10 (800 rows each):**
  `artifacts/extension-scores-n10/prompted/v1.jsonl` and `v2.jsonl` (160 rows from the core dev
  package `artifacts/teammate-dev/development/scores/development/{v1,v2}.jsonl` + 640 rows from the
  extension verifier runs).
  - Extension verifier runs: `artifacts/extension-verifier-runs/m3-v1-d6c62a5e00764dcd9224ef480006a926`
    (rows 640, scored 516, failed 99, ineligible 25, policy `conservative-v2`) and
    `artifacts/extension-verifier-runs/m3-v2-349c0e3fde684879867ae122d1ae9432` (rows 640, scored 615,
    failed 0, ineligible 25, policy `process-json-v2`).
  - Core dev package scores: `artifacts/teammate-dev/development/` (20 questions at N=8; V1 run
    `m3-v1-136ebcd32e2844af8a2054ad9e30318f`, V2 run `m3-v2-8a729918178249a4ace95beab2e57ca2`; see
    `artifacts/teammate-dev/development/manifest.json`).
- **Local V3/V4 score exports (N=10, 800 candidates each):**
  `artifacts/extension-scores-n10/n10-{aime,olymmath}-{orm-0.6b,orm-1.7b,prm}/{scores.jsonl,manifest.json}`
  (500 AIME + 300 OlymMATH candidates per verifier; 0 failed, coverage 1.0 on attempted rows; truncated
  rows flagged; see §6 coverage).
  - **V4-min single-value exports (new, offline-derived; old mean files untouched):**
    `artifacts/extension-scores-n10-v4min/n10-{aime,olymmath}-prm/{scores.jsonl,manifest.json}`
    (`score == min` on 800/800 rows; manifest `config.primary = "min"`, `primary_aggregation = "min"`,
    new config SHA-256; old mean exports `artifacts/extension-scores-n10/n10-*-prm/` unchanged).
    Probe record: `artifacts/extension-scores-n10/logs/probe-v4-min-v1v2.json`; derivation script:
    `scripts/derive_v4_min_exports.py`.
  Packets used: `artifacts/packets/ext-n10-aime/` (50 questions, 500 candidates) and
  `artifacts/packets/ext-n10-olymmath-hard/` (30 questions, 300 candidates), built by
  `scripts/build_extension_packet.py` + `scripts/make_packet.py`.
- **Candidate labels (development only):**
  `artifacts/extension-scores-n10/labels/aime/candidate-evaluations.jsonl` (500 rows),
  `.../labels/olymmath/candidate-evaluations.jsonl` (300 rows), and the 220 new extension labels
  `.../labels/extension-candidate-evaluations.jsonl` (produced by
  `scripts/grade_extension_candidates.py`, merged by `scripts/build_n10_labels.py`; await core owner
  re-grade, §11).
- **Primary result and logs:**
  - `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b-v4min-v1v2candidate.json`
    (frozen per-benchmark G-only table, all five verifiers, `best` primary, 5/10/30/50%; V4 read
    from the V4-min exports `score == min`; V1/V2 built with the candidate-level rule). New markdown
    log: `artifacts/extension-scores-n10/logs/gate-gonly-per-benchmark-b-v4min-v1v2candidate.md`.
  - Old table retained as history (unchanged): `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b.json`
    and `docs/research-logs/2026-12-16-per-benchmark-gate-gonly.md`.
  - V4-min / V1-V2 wiring correction log:
    `docs/research-logs/2026-12-16-v4-min-and-v1v2-candidate-wiring.md`.
  - Convention B + pooled G/G+τ record: `artifacts/extension-scores-n10/phase2-b/phase2-n10-b.json`,
    `.../gate-tau-b.json`, `docs/research-logs/2026-12-16-n10-strict-b-gate-tau.md`.
  - V1/V2 tie-break recheck: `.../gate-tau-v1v2-candidate-b.json`,
    `docs/research-logs/2026-12-16-v1v2-gtau-candidate-recheck.md`.
  - Exploratory confidence gates (not frozen): `.../gate-confidence-b.json`,
    `.../gate-confidence-per-benchmark-b.json`,
    `docs/research-logs/2026-12-16-confidence-gate-gonly.md`,
    `docs/research-logs/2026-12-16-confidence-gate-per-benchmark.md`.
  - M2 evaluation at 80 questions (secondary): `artifacts/extension-scores-n10/m2-eval/m2-80.json`,
    `artifacts/extension-scores-n10/logs/m2-80-eval.log`.

## 5. Primary rule and alternatives (chosen before test)

**Gate (owner decision 2026-12-16; `docs/extension-gate-per-benchmark-task.md` §1;
`docs/research-logs/2026-12-16-per-benchmark-gate-gonly.md`):**

- Rule family: **G only**. `G+τ` is secondary, not primary.
- Bucket filter: only `tie` and `near` questions are eligible.
- **Per benchmark** b with `Q_b` questions (AIME 50, OlymMATH 30): cost cap
  `m_b = ceil(f * Q_b)` for shared fractions `f = 5, 10, 30, 50%` (70% removed). Within each
  benchmark, sort that benchmark's eligible questions ascending by `(p1, question_id)` and verify at
  most `m_b` of them. The fraction is shared; only caps and ordering are per benchmark ("(a)").
- After the gate fires, G only adopts the verifier's answer unconditionally. A verified question with
  no usable verifier pick falls back to the vote; non-verified questions output the vote.
- Accuracy denominators are per benchmark (`Q_b` = 50 / 30); AIME and OlymMATH are reported
  separately, with the combined 80 only as an appendix.
- Eligible counts and caps (development `Q_b` = 50 / 30): AIME eligible 8, OlymMATH eligible 9
  (17 total); `m_b` AIME 3/5/15/25 and OlymMATH 2/3/9/15 at 5/10/30/50%; verified AIME 3/5/8/8 and
  OlymMATH 2/3/9/9 (pooled 5/8/17/17). Verification rate = verified / `Q_b`: AIME 6.0% / 10.0% /
  16.0% / 16.0%; OlymMATH 6.7% / 10.0% / 30.0% / 30.0%; pooled appendix 6.2% / 10.0% / 21.2% / 21.2%.
  Held-out caps use held-out `Q_b` (100 / 50), not these development values (§10).
- `p1` = vote share of the most-voted answer group (`docs/extension-plan.md` §5).

**Verification rate and verifier call counts (development, saved-score replay).** Reproduce with
`PYTHONPATH=src .venv/Scripts/python.exe scripts/report_gate_calls.py`; data come from the frozen gate
JSON and saved N=10 records (no labels read by the report script). Local ORM/PRM call = one
candidate-slot scoring call per candidate slot on a verified question (10 candidate slots per verified
question at N=10; the development exports hold a scored row for every slot, including unparseable and
input-truncated rows). V1/V2 call = one judge call per parseable candidate slot on a verified question
(`len(parsed_ids)`), the documented cost rule; unparseable candidates incur no call. Fallback verified
question = a verified question where the verifier has no usable pick and the rule outputs the vote;
reported separately from calls.

| benchmark | f | Q_b | eligible | m_b | verified | rate | ORM 0.6B calls | ORM 1.7B calls | PRM min calls | V1 calls | V2 calls | fallback (all) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AIME | 5% | 50 | 8 | 3 | 3 | 6.0% | 30 | 30 | 30 | 26 | 26 | 0 |
| AIME | 10% | 50 | 8 | 5 | 5 | 10.0% | 50 | 50 | 50 | 46 | 46 | 0 |
| AIME | 30% | 50 | 8 | 15 | 8 | 16.0% | 80 | 80 | 80 | 75 | 75 | 0 |
| AIME | 50% | 50 | 8 | 25 | 8 | 16.0% | 80 | 80 | 80 | 75 | 75 | 0 |
| OlymMATH | 5% | 30 | 9 | 2 | 2 | 6.7% | 20 | 20 | 20 | 18 | 18 | 0 |
| OlymMATH | 10% | 30 | 9 | 3 | 3 | 10.0% | 30 | 30 | 30 | 27 | 27 | 0 |
| OlymMATH | 30% | 30 | 9 | 9 | 9 | 30.0% | 90 | 90 | 90 | 87 | 87 | 0 |
| OlymMATH | 50% | 30 | 9 | 15 | 9 | 30.0% | 90 | 90 | 90 | 87 | 87 | 0 |
| pooled (appendix) | 5% | 80 | 17 | n/a | 5 | 6.2% | 50 | 50 | 50 | 44 | 44 | 0 |
| pooled (appendix) | 10% | 80 | 17 | n/a | 8 | 10.0% | 80 | 80 | 80 | 73 | 73 | 0 |
| pooled (appendix) | 30% | 80 | 17 | n/a | 17 | 21.2% | 170 | 170 | 170 | 162 | 162 | 0 |
| pooled (appendix) | 50% | 80 | 17 | n/a | 17 | 21.2% | 170 | 170 | 170 | 162 | 162 | 0 |

Fallback verified questions are **0** in every benchmark/fraction cell for every verifier: no verified
question fell back to the vote for a missing verifier score on development. Call counts differ from
verified-question counts because each question has multiple candidate slots (10 local slots; parseable
slots for V1/V2), not because of fallback. Usable candidate slots on verified questions under
convention B (smaller than calls where candidates are unparseable, input-truncated or lack a usable
judge row): ORM 0.6B / ORM 1.7B AIME 25/45/73/73, OlymMATH 18/27/87/87; PRM min AIME 23/37/63/63,
OlymMATH 15/24/83/83; V1 AIME 21/39/66/66, OlymMATH 14/22/72/72; V2 AIME 26/46/75/75, OlymMATH
18/27/87/87.

**Replay accounting.** The development table is a **saved-score replay** over already-computed local
V3/V4 scores and V1/V2 judge scores. The call counts above are simulated gated inference consumption
(what a fresh gated run would invoke), **not actual new API spend**; new verifier calls in this round
= **0**.

**Primary rules (pre-declared; `docs/extension-plan.md` §4, `docs/TEAM_HANDOFF.md` §2):**

- V3 (ORM) = argmax (highest score; earliest candidate index on ties).
- V4 (PRM) = step minimum (`min`), frozen by owner decision 2026-12-16 and pre-declared in
  `docs/extension-plan.md` §4. The config, `src/tts/v4_prm.py` default and `scripts/export_scores.py`
  now emit `min` as the single-value score; old mean exports are retained as history and the new
  V4-min exports are read by the frozen table (§3, §4, §11).
- V1 = highest valid score; V2 = highest minimum step score. V1/V2 selection is **candidate-level**
  with earliest `candidate_index` tie-break (`docs/extension-phase2-buckets-task.md` §3;
  `docs/TEAM_HANDOFF.md` §4): among parsed candidates with a usable prompted score row, largest
  `raw_score`, earliest `candidate_index` on ties; V2 `raw_score` is already the minimum step score.
  The per-benchmark G-only entrypoint `scripts/phase3_gate_per_benchmark.py` now uses this
  candidate-level rule for V1/V2 (wired 2026-12-16; see §11 and the correction log).
- Primary aggregation: **`best`** (best candidate score per parsed answer group; exact ties break to
  the group containing the earliest candidate index). Secondary (computed/tabulated, not promoted):
  `sum`, vote→tie-break, PRM `mean`/`last`. In the new table the V1/V2 secondary `sum` cells use the
  candidate-level rule too (G-only candidate-level selection is aggregation-independent), so they
  differ from the old group-level sum cells; `sum` remains secondary and is not promoted.
- **Convention B (owner decision 2026-12-16):** V3/V4 candidates are selectable only when the final
  answer parses AND the local score row is usable (`status == "scored"`, `truncated` false,
  score/min present); input-truncated local scores are missing; unparseable/truncated candidates
  stay in the vote and in the question denominator. V1/V2 are unchanged: only candidates whose final
  answer parses are selectable; missing judge scores are missing, never zero. Coverage is reported
  by reason.

**Alternatives, listed not promoted:**

- **G+τ secondary** (`docs/extension-plan.md` §7; `docs/research-logs/2026-12-16-n10-strict-b-gate-tau.md`):
  pooled two-level gate, G only vs G+τ at τ grid, leave-one-question-out CV. No τ gain was
  significant; G only stays primary. The V1/V2 rows were rechecked under the documented
  candidate-level rule (`docs/research-logs/2026-12-16-v1v2-gtau-candidate-recheck.md`): the
  corrected V1/V2 primary table is identical to the existing table in every cell at 30/50/70%
  (V1 56/80 G only, τ=1.25, dev 58/80, CV 57/80, p=0.3125; V2 56/80 G only, τ=1.5, dev 57/80,
  CV 57/80, p=0.5); 0 changed grid cells; no rule promoted.
- **Low-confidence gate experiments (exploratory, not part of the frozen rule):** global order
  (`docs/research-logs/2026-12-16-confidence-gate-gonly.md`) and per-benchmark order
  (`docs/research-logs/2026-12-16-confidence-gate-per-benchmark.md`). They showed no gain over the
  bucket+p1 gate at the shared fractions (OlymMATH high-end only); cite, do not promote.
- Replacement procedure (`docs/extension-plan.md` §4): a secondary replaces a primary only if on
  development it beats it with one-sided sign-test p < 0.05. No replacement was triggered.

## 6. Development results and limitations

### Frozen per-benchmark G-only table (`best`)

Source: `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b-v4min-v1v2candidate.json`
(log `artifacts/extension-scores-n10/logs/gate-gonly-per-benchmark-b-v4min-v1v2candidate.md`). Cells
are accuracy `correct/Q` (fixes+ / breaks− against the vote). All numbers are development-only,
in-sample. The old table `gate-gonly-per-benchmark-b.json` is retained unchanged; the new table
recomputes V4 from the V4-min exports (`score == min`) and V1/V2 with the candidate-level rule:
V4 best cells old vs new **12/12 identical**; V1/V2 best cells **24/24 identical**. The V1/V2
secondary `sum` cells change (8/24 identical, 16 changed) because they now use the candidate-level
rule; `sum` is not promoted. Pick differences are recorded in §11 and the correction log
`docs/research-logs/2026-12-16-v4-min-and-v1v2-candidate-wiring.md`.

**This table is a saved-score replay.** The local V3/V4 scores and V1/V2 judge scores were computed
earlier; replaying the frozen gate over them makes **zero new verifier calls / zero new API spend**
this round. The call counts below are simulated gated inference consumption, not actual new spend.

**Verification rate and verifier call counts (development, saved-score replay; source:
`scripts/report_gate_calls.py` over the frozen gate JSON and saved N=10 records).** Local ORM/PRM call
= one candidate-slot scoring call per candidate slot on a verified question (10 slots per verified
question; the dev exports hold a scored row for every slot, including unparseable/truncated rows).
V1/V2 call = one judge call per parseable candidate slot on a verified question (`len(parsed_ids)`).
Fallback = verified questions with no usable verifier pick (output vote).

| benchmark | f | Q_b | eligible | m_b | verified | rate | ORM 0.6B calls | ORM 1.7B calls | PRM min calls | V1 calls | V2 calls | fallback (all) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AIME | 5% | 50 | 8 | 3 | 3 | 6.0% | 30 | 30 | 30 | 26 | 26 | 0 |
| AIME | 10% | 50 | 8 | 5 | 5 | 10.0% | 50 | 50 | 50 | 46 | 46 | 0 |
| AIME | 30% | 50 | 8 | 15 | 8 | 16.0% | 80 | 80 | 80 | 75 | 75 | 0 |
| AIME | 50% | 50 | 8 | 25 | 8 | 16.0% | 80 | 80 | 80 | 75 | 75 | 0 |
| OlymMATH | 5% | 30 | 9 | 2 | 2 | 6.7% | 20 | 20 | 20 | 18 | 18 | 0 |
| OlymMATH | 10% | 30 | 9 | 3 | 3 | 10.0% | 30 | 30 | 30 | 27 | 27 | 0 |
| OlymMATH | 30% | 30 | 9 | 9 | 9 | 30.0% | 90 | 90 | 90 | 87 | 87 | 0 |
| OlymMATH | 50% | 30 | 9 | 15 | 9 | 30.0% | 90 | 90 | 90 | 87 | 87 | 0 |
| pooled (appendix) | 5% | 80 | 17 | n/a | 5 | 6.2% | 50 | 50 | 50 | 44 | 44 | 0 |
| pooled (appendix) | 10% | 80 | 17 | n/a | 8 | 10.0% | 80 | 80 | 80 | 73 | 73 | 0 |
| pooled (appendix) | 30% | 80 | 17 | n/a | 17 | 21.2% | 170 | 170 | 170 | 162 | 162 | 0 |
| pooled (appendix) | 50% | 80 | 17 | n/a | 17 | 21.2% | 170 | 170 | 170 | 162 | 162 | 0 |

Fallback verified questions = **0** for every verifier in every benchmark/fraction cell (no
missing-score fallback on the development verified sets). Calls differ from verified-question counts
because each question carries multiple candidate slots, not because of fallback. Usable candidate
slots under convention B: ORM 0.6B / ORM 1.7B AIME 25/45/73/73, OlymMATH 18/27/87/87; PRM min AIME
23/37/63/63, OlymMATH 15/24/83/83; V1 AIME 21/39/66/66, OlymMATH 14/22/72/72; V2 AIME 26/46/75/75,
OlymMATH 18/27/87/87.

**AIME (`Q_b = 50`, eligible 8)**

| verifier | 5% (m=3, ver=3) | 10% (m=5, ver=5) | 30% (m=15, ver=8) | 50% (m=25, ver=8) |
|---|---:|---:|---:|---:|
| ORM 0.6B | 44/50 (0+/1-) | 45/50 (1+/1-) | 44/50 (1+/2-) | 44/50 (1+/2-) |
| ORM 1.7B | 45/50 (0+/0-) | 46/50 (1+/0-) | 46/50 (1+/0-) | 46/50 (1+/0-) |
| PRM min | 44/50 (0+/1-) | 44/50 (0+/1-) | 43/50 (0+/2-) | 43/50 (0+/2-) |
| V1 | 46/50 (2+/1-) | 47/50 (3+/1-) | 46/50 (3+/2-) | 46/50 (3+/2-) |
| V2 | 46/50 (1+/0-) | 47/50 (2+/0-) | 46/50 (2+/1-) | 46/50 (2+/1-) |

**OlymMATH (`Q_b = 30`, eligible 9)**

| verifier | 5% (m=2, ver=2) | 10% (m=3, ver=3) | 30% (m=9, ver=9) | 50% (m=15, ver=9) |
|---|---:|---:|---:|---:|
| ORM 0.6B | 7/30 (0+/1-) | 7/30 (0+/1-) | 7/30 (1+/2-) | 7/30 (1+/2-) |
| ORM 1.7B | 7/30 (0+/1-) | 7/30 (0+/1-) | 7/30 (1+/2-) | 7/30 (1+/2-) |
| PRM min | 7/30 (0+/1-) | 7/30 (0+/1-) | 5/30 (0+/3-) | 5/30 (0+/3-) |
| V1 | 8/30 (1+/1-) | 9/30 (2+/1-) | 10/30 (4+/2-) | 10/30 (4+/2-) |
| V2 | 9/30 (1+/0-) | 10/30 (2+/0-) | 10/30 (2+/0-) | 10/30 (2+/0-) |

**Appendix — combined 80 (sum of the two independent per-benchmark gates at the same fraction)**

| verifier | 5% (ver=5) | 10% (ver=8) | 30% (ver=17) | 50% (ver=17) |
|---|---:|---:|---:|---:|
| ORM 0.6B | 51/80 (0+/2-) | 52/80 (1+/2-) | 51/80 (2+/4-) | 51/80 (2+/4-) |
| ORM 1.7B | 52/80 (0+/1-) | 53/80 (1+/1-) | 53/80 (2+/2-) | 53/80 (2+/2-) |
| PRM min | 51/80 (0+/2-) | 51/80 (0+/2-) | 48/80 (0+/5-) | 48/80 (0+/5-) |
| V1 | 54/80 (3+/2-) | 56/80 (5+/2-) | 56/80 (7+/4-) | 56/80 (7+/4-) |
| V2 | 55/80 (2+/0-) | 57/80 (4+/0-) | 56/80 (4+/1-) | 56/80 (4+/1-) |

### Baselines and coverage (convention B)

- **Vote (0 verifier calls; saved-score replay, no new spend):** AIME 45/50, OlymMATH 8/30, pooled
  53/80. Oracle: AIME 49/50, OlymMATH 18/30, pooled 67/80. Buckets (pooled 80): unanimous 20, tie 6,
  near 11, clear 43.
- **All-gate (no gate; every question verified; saved-score replay, no new spend), `best`:** AIME ORM
  0.6B 42/50, ORM 1.7B 44/50, PRM 39/50, V1 45/50, V2 45/50; OlymMATH ORM 0.6B 9/30, ORM 1.7B 8/30,
  PRM 5/30, V1 13/30, V2 13/30; pooled ORM 0.6B 51/80 (5+/7-), ORM 1.7B 52/80 (4+/5-), PRM 44/80
  (1+/10-), V1 58/80 (10+/5-), V2 58/80 (7+/2-). Simulated calls on all 80 questions: ORM 0.6B /
  ORM 1.7B / PRM min 800 candidate slots each; V1 / V2 772 judge calls each. Source:
  `.../phase2-n10-b.json` (`per_benchmark`, `pooled`).
- **Coverage by reason under B** (`.../phase2-n10-b.json` `coverage`; convention-B log):

| verifier | usable slots / 800 | unparseable | truncated | other output failures |
|---|---:|---:|---:|---:|
| V1 | 651/800 | 28 | — | 121 |
| V2 | 771/800 | 28 | — | 1 |
| ORM 0.6B | 766/800 | 28 | 19 | 0 |
| ORM 1.7B | 766/800 | 28 | 19 | 0 |
| PRM min | 739/800 | 28 | 37 | 0 |

  Unparseable candidates overlap the truncated rows (ORM 13, PRM 4), so usable is not
  `800 − 28 − truncated`. Local verifiers have no output failures (all 800 rows `status == "scored"`,
  no error, no null score/min); the only local loss is input truncation. V1's 121 other failures are
  judge output failures (truncation at the 4096 cap and parser failures), reported not imputed.

### Limitations

- Development-only and in-sample: the same 80 questions were used for all calibration and
  comparison; held-out results are unseen.
- Small n: AIME 50 and OlymMATH 30; one- to three-question differences are noise; no significance
  claim beyond the pre-declared replacement procedure (none triggered).
- The 220 new candidate labels are this workstream's (`scripts/grade_extension_candidates.py`) and
  await the core owner's re-grade; a re-grade would move these numbers.
- V2/V4 step-boundary confound: V2's judge-defined step boundaries are not recorded
  (`artifacts/teammate-dev/development/manifest.json`: `v2_exact_source_text_step_boundaries_recorded:
  false`); V4 uses regex/markdown segmentation; a valid operation can propagate an earlier error.
- V4 is frozen to `min`; the 2026-12-08 pilot finding that `min` is an artefact of long solutions
  on the pretrained PRM (2/10) remains a known limitation. Old mean single-value exports are kept
  as history; new V4-min exports are offline-derived (`score == min`, 800/800 rows) and the frozen
  table reads them. V1/V2 per-benchmark entrypoint now uses the candidate-level rule; the best
  table is unchanged 24/24 cells, the secondary sum V1/V2 cells changed (not promoted), and pick
  differences are recorded (§11, correction log).
- `G+τ` is secondary; low-confidence gate experiments are exploratory and not part of the frozen rule.
- No CNY estimate is attached to the local analysis; API cost figures are tariff-implied estimates
  (§7).

## 7. Resources

**Local verifier hardware, batch, precision, time (measured, development):**

- Hardware: NVIDIA GeForce RTX 3060 Laptop GPU, 6 GB; CUDA; `bfloat16`; batch size 1; GPU
  interpreter `E:/a6-gpu/Scripts/python.exe` with `HF_HOME=E:/hf`, `HF_HUB_OFFLINE=1`
  (`artifacts/extension-scores-n10/*/manifest.json` `hardware`, `dtype`, `batch_size`).
- N=10 dev exports (stage 3, 2026-12-10, idle GPU: `nvidia-smi` 0 %, 0 MiB, 57.88 °C; 0 python
  processes) — `artifacts/extension-scores-n10/logs/n10-timing.log` and manifests:

| export | s/cand | load s | score s | scored | failed |
|---|---:|---:|---:|---:|---:|
| n10-aime-orm-0.6b | 0.352 | 8.4 | 176.0 | 500 | 0 |
| n10-aime-orm-1.7b | 0.692 | 12.4 | 345.9 | 500 | 0 |
| n10-aime-prm | 0.461 | 9.9 | 230.6 | 500 | 0 |
| n10-olymmath-orm-0.6b | 0.453 | 8.0 | 136.0 | 300 | 0 |
| n10-olymmath-orm-1.7b | 0.938 | 11.2 | 281.4 | 300 | 0 |
| n10-olymmath-prm | 0.537 | 10.1 | 161.2 | 300 | 0 |

  Sum of recorded load+score = 1,391.1 s (~23.2 min). Canary: `n10-olymmath-orm-0.6b` 0.453 s/cand
  against threshold 1.2 -> proceed. No API cost.
- Phase-1 N=8 exports (2026-12-09 nightly re-run, 2,640 candidate calls): s/cand 0.539 / 0.914 /
  0.671 (AIME 0.6B/1.7B/PRM) and 0.670 / 1.295 / 0.807 (OlymMATH); score-projection equality 6/6,
  0 mismatches, max|d| = 0.0 (`docs/research-logs/2026-12-09-nightly-timing.md`). All measured on one
  machine; not a throughput claim for other hardware.

**V1/V2 and generation API usage/cost (2026-12-10 expansion, `STATUS.md` stage 2 ledger;
`artifacts/extension-runs/logs/stage2-acceptance.log`):**

- 1,630 logical calls, 0 failures, 0 retries: generation 220 (canary 10 included), M2 refinements
  180, V1 scoring 615, V2 scoring 615; 1,680 authorised, 50 unused (25 ineligible slots × 2
  verifiers). Token totals (cached-input / uncached-input / output): 156,928 / 4,729,186 / 2,676,595.
- Tariff-implied estimate: USD 2.2978, **CNY 16.32** at the `reference-off-peak-v1` tariff
  (USD 0.003 / 0.15 / 0.60 per million cached/uncached/output tokens) and an assumed 7.1 CNY/USD
  conversion. This is an **estimate, not a provider invoice** (`scripts/report_extension_usage.py`
  docstring: "comparison aid, not a bill"). Cap was CNY 21; no actual balance/bill query exists in
  this repository.
- Per-batch breakdown (same source): canary 10 calls CNY 0.13; generation 220 CNY 3.54; M2 180
  CNY 3.29; V1 615 CNY 5.94; V2 615 CNY 3.55 (canary counted inside generation row).
- Core development expenditure through V2 was CNY 14.48 from reported balance changes
  (`docs/TEAM_HANDOFF.md` §3); not extension spend.
- Zero-cost local analysis: all stage 1/4/5 gate tables, labels merge, rechecks, the offline V4-min
  derivation (`scripts/derive_v4_min_exports.py`: reads existing rows, sets `score = min`; no GPU,
  no API, no rescoring) and this freeze block are offline with zero API cost (no GPU for the gate
  tables; stage 3 GPU time above has zero API cost). The 2026-12-16 freeze update and this revision
  spent nothing: the verification-rate/call table is a saved-score replay (simulated gated inference
  consumption), not actual new API spend, and new verifier calls in this round = **0**.

## 8. Test commands and actual test results

Development reproduction / checks (all offline; commands from the repository root with
`$env:PYTHONPATH = "src"`):

| Command | Recorded result | Source |
|---|---|---|
| `scripts/check_dev_scores.py` | `RESULT: PASS` (every row reproduces the phase-1 reference table) | `docs/research-logs/2026-12-09-nightly-timing.md`; `STATUS.md` stage 3 |
| `scripts/check_n10_determinism.py` | `RESULT: PASS (6/6, 0 mismatches, max|d| 0.000000)` | `artifacts/extension-scores-n10/logs/n10-timing.log` |
| `pytest -p no:cacheprovider` (stage 1, 2026-12-10) | **375 passed** (3 new, including offline end-to-end pipeline test) | `STATUS.md` stage 1 |
| `scripts/phase3_gate_per_benchmark.py` (updated 2026-12-16: V4 min from V4-min exports, V1/V2 candidate-level) | acceptance 54/54 PASS; two runs byte-identical (JSON `04bf4dea…`, md `57328bd8…`); old table 12/12 V4 cells and 24/24 V1/V2 best cells identical | `artifacts/extension-scores-n10/logs/gate-gonly-per-benchmark-b-v4min-v1v2candidate.md`; `docs/research-logs/2026-12-16-v4-min-and-v1v2-candidate-wiring.md` |
| `scripts/derive_v4_min_exports.py` | offline V4-min derivation; 800/800 rows `score == min`; two runs byte-identical | probe `artifacts/extension-scores-n10/logs/probe-v4-min-v1v2.json`; new V4-min exports |
| `tests/test_v4_prm.py` (updated for default primary `min`) | **19 passed** (2026-12-16) | run output |
| `scripts/phase3_gate_tau_v1v2_candidate.py` | acceptance 58/59 PASS, 1 FAIL (handoff's "8 V1" pick-difference count vs actual 1 under `best`; diagnosed to secondary `sum`), two runs byte-identical | `docs/research-logs/2026-12-16-v1v2-gtau-candidate-recheck.md` |
| `scripts/phase3_gate_confidence.py`, `scripts/phase3_gate_confidence_per_benchmark.py` | acceptance 52/52 PASS, 170/170 PASS; deterministic | their research logs (`2026-12-16-confidence-gate-gonly.md`, `2026-12-16-confidence-gate-per-benchmark.md`) |
| Clean `git worktree` checkout of `74b02e9` + gitignored `artifacts/` (no working-tree edits), all §9 offline entrypoints | gate 54/54 PASS; `gate-tau-v1v2` 58/59 PASS (1 known FAIL); `check_dev_scores` PASS; `check_n10_determinism` PASS; two pytest files **22 passed**; all outputs byte-identical to current (`04bf4dea…`/`57328bd8…`, `80cfdf9c…`, `32b7a32c…`/`90cb6c69…`); removing `make_packet.py` from the clean checkout left the gate run unchanged | `docs/research-logs/2026-12-16-freeze-preflight-and-heldout-protocol.md` |
| Integrity/EOL recheck: clean `git worktree` of `4da6f05` (LF blobs) vs current working tree (7 tracked files with CRLF/mixed bytes), each run twice | gate 54/54 PASS; `gate-tau-v1v2` 58/59 PASS (1 known FAIL); `check_dev_scores` PASS; `check_n10_determinism` PASS; two pytest files **22 passed** (clean 151.37 s / current 159.81 s); all outputs byte-identical across clean/current and both runs and match existing artifacts (`04bf4dea…`/`57328bd8…`, `80cfdf9c…`, `32b7a32c…`/`90cb6c69…`) | `docs/research-logs/2026-12-17-hash-convention-eol-recheck.md` |
| `scripts/report_gate_calls.py` | offline verification-rate/call/fallback report from frozen gate JSON + saved records; zero new verifier calls | `docs/research-logs/2026-12-16-freeze-preflight-and-heldout-protocol.md`; §5/§6 tables |

The full-suite pytest count (375) is the recorded 2026-12-10 result; the 2026-12-16 preflight and the
2026-12-17 integrity recheck re-ran the two named test files only (22 passed in clean and current).

**Held-out: not run.** The archive is sealed and no held-out test result exists.

## 9. Changed files and reproducibility commands

Extension files committed across `3054570` (extension code/configs/tests), `74b02e9` (freeze block
pre-review version, task handoffs, research logs, `STATUS.md`), `4da6f05` (first modified version:
`scripts/report_gate_calls.py`, preflight research log, verification accounting/held-out protocol,
`STATUS.md` update) and the second modified-version commit on top of `4da6f05` (hash convention +
integrity recheck log + `STATUS.md` update): configs
(`configs/v3-orm-qwen3-0.6b.json`, `configs/v3-orm-qwen3-1.7b.json`,
`configs/v4-prm-sharp-step.json` — updated to `primary: min`); scripts
(`scripts/build_extension_pool.py`, `scripts/run_extension_generation.py`,
`scripts/run_extension_m2.py`, `scripts/run_extension_scores.py`,
`scripts/build_extension_packet.py`, `scripts/make_packet.py`, `scripts/export_scores.py`,
`scripts/grade_extension_candidates.py`, `scripts/build_n10_labels.py`,
`scripts/report_extension_usage.py`, `scripts/check_dev_scores.py`,
`scripts/check_n10_determinism.py`, `scripts/derive_v4_min_exports.py`,
`scripts/phase2_n10_b.py`, `scripts/phase2_n10_extras.py`, `scripts/phase2_buckets.py`,
`scripts/phase3_gate_tau.py`, `scripts/phase3_gate_per_benchmark.py` — updated to read V4-min
single-value exports and use candidate-level V1/V2, `scripts/phase3_gate_confidence.py`,
`scripts/phase3_gate_confidence_per_benchmark.py`,
`scripts/phase3_gate_tau_v1v2_candidate.py`, `scripts/report_gate_calls.py`,
`scripts/v3_combos_symbolic.py`, `scripts/v4_combos.py`); source (`src/tts/v3_orm.py`, `src/tts/v4_prm.py` — default primary now
`min`, `src/tts/extension_pool.py`, `src/tts/extension_scores.py`, `src/tts/extension_m2.py`);
tests (`tests/test_extension_pool.py`, `tests/test_v4_prm.py` — updated for default `min`); docs
(this file, task handoffs, research logs); `STATUS.md`; local artifacts under `artifacts/` (not
committed). Old mean V4 exports, the old `gate-gonly-per-benchmark-b.json`/`.md`, and earlier logs
were **not modified**.

Working tree still has three modified files outside both commits: `.gitignore`, `AGENTS.md`,
`scripts/make_packet.py`. They are not required by frozen execution (clean-checkout verification and
the `make_packet.py` removal test in §2/§8); `.gitignore` and `AGENTS.md` are ignore/discipline rules
only — **无影响** (no runtime impact).

Key reproducibility commands (repository root):

```powershell
$env:PYTHONPATH = "src"
# question pool + plan
.\.venv\Scripts\python.exe scripts\build_extension_pool.py
.\.venv\Scripts\python.exe scripts\run_extension_generation.py --plan
.\.venv\Scripts\python.exe scripts\run_extension_m2.py --plan
.\.venv\Scripts\python.exe scripts\run_extension_scores.py --plan
# local V3/V4 scoring (GPU interpreter, frozen configs; label-free packet reader; V4 config primary=min)
E:\a6-gpu\Scripts\python.exe scripts\export_scores.py --packet artifacts\packets\ext-n10-aime --verifier orm --config configs\v3-orm-qwen3-0.6b.json --benchmark aime --out artifacts\extension-scores-n10\n10-aime-orm-0.6b
E:\a6-gpu\Scripts\python.exe scripts\export_scores.py --packet artifacts\packets\ext-n10-aime --verifier orm --config configs\v3-orm-qwen3-1.7b.json --benchmark aime --out artifacts\extension-scores-n10\n10-aime-orm-1.7b
E:\a6-gpu\Scripts\python.exe scripts\export_scores.py --packet artifacts\packets\ext-n10-aime --verifier prm --config configs\v4-prm-sharp-step.json --benchmark aime --out artifacts\extension-scores-n10\n10-aime-prm
# (same three commands for --packet artifacts\packets\ext-n10-olymmath-hard --benchmark olymmath)
# offline V4-min derivation (no GPU/API; reads existing min field; old mean files untouched)
.\.venv\Scripts\python.exe scripts\derive_v4_min_exports.py
# labels, convention-B coverage, frozen per-benchmark G-only table (new file)
.\.venv\Scripts\python.exe scripts\build_n10_labels.py
.\.venv\Scripts\python.exe scripts\phase2_n10_b.py
.\.venv\Scripts\python.exe scripts\phase3_gate_per_benchmark.py
# secondary / recheck
.\.venv\Scripts\python.exe scripts\phase3_gate_tau.py
.\.venv\Scripts\python.exe scripts\phase3_gate_tau_v1v2_candidate.py
# checks
.\.venv\Scripts\python.exe scripts\check_dev_scores.py
.\.venv\Scripts\python.exe scripts\check_n10_determinism.py
.\.venv\Scripts\python.exe scripts\report_gate_calls.py
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider tests\test_v4_prm.py tests\test_extension_pool.py -q
```

### Hash table (new convention 2026-12-17: Git blob bytes for tracked files, disk bytes for local-only artifacts)

**Hash convention (2026-12-17).** Git-tracked files are hashed on the raw bytes of
`git cat-file blob <commit>:<path>` for the commit containing this revision (the 36 tracked rows are
unchanged between `4da6f05` and this commit, so `HEAD` after committing gives the same blobs).
Local-only `artifacts/` files (gitignored, not in Git) are hashed on disk bytes. **No CRLF
conversion and no LF normalization.** `core.autocrlf=true` makes some tracked working-tree files
show CRLF/mixed line endings while the commit blob is LF: 7 tracked rows were affected (5 pure CRLF:
`scripts/v4_combos.py`, `scripts/export_scores.py`, `src/tts/answer_evaluation.py`,
`src/tts/pilot_evaluation.py`, `src/tts/extension_pool.py`; 2 mixed CRLF:
`scripts/v3_combos_symbolic.py` lines 175-177, `src/tts/v3_orm.py` lines 191-192). LF-normalized
working-tree bytes equal the blobs and all offline outputs/tests are identical (integrity log
`docs/research-logs/2026-12-17-hash-convention-eol-recheck.md`). The table has 54 rows: 51 pre-review
rows from `74b02e9`, 2 rows added in `4da6f05`, and this recheck log; 36 tracked rows use blob bytes
(7 recomputed from the old disk hashes) and 18 local-only rows use disk bytes.

Exact hash command (Git Bash; two consecutive runs gave identical output for all 54 files):

```bash
cd "D:/my_world/学习/NLP/a6"
COMMIT=HEAD   # the commit containing this revision (child of 4da6f05)
FILES="scripts/phase3_gate_per_benchmark.py scripts/phase3_gate_tau.py scripts/phase2_n10_b.py scripts/phase2_n10_extras.py scripts/phase2_buckets.py scripts/v3_combos_symbolic.py scripts/v4_combos.py scripts/phase3_gate_tau_v1v2_candidate.py scripts/phase3_gate_confidence.py scripts/phase3_gate_confidence_per_benchmark.py scripts/export_scores.py scripts/build_extension_packet.py scripts/build_extension_pool.py scripts/run_extension_generation.py scripts/run_extension_m2.py scripts/run_extension_scores.py scripts/derive_v4_min_exports.py scripts/report_gate_calls.py src/tts/v3_orm.py src/tts/v4_prm.py src/tts/answer_evaluation.py src/tts/pilot_evaluation.py src/tts/extension_pool.py src/tts/extension_scores.py src/tts/extension_m2.py configs/v3-orm-qwen3-0.6b.json configs/v3-orm-qwen3-1.7b.json configs/v4-prm-sharp-step.json tests/test_v4_prm.py artifacts/extension-scores-n10-v4min/n10-aime-prm/scores.jsonl artifacts/extension-scores-n10-v4min/n10-aime-prm/manifest.json artifacts/extension-scores-n10-v4min/n10-olymmath-prm/scores.jsonl artifacts/extension-scores-n10-v4min/n10-olymmath-prm/manifest.json artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b-v4min-v1v2candidate.json artifacts/extension-scores-n10/logs/gate-gonly-per-benchmark-b-v4min-v1v2candidate.md artifacts/extension-scores-n10/logs/probe-v4-min-v1v2.json artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b.json artifacts/extension-scores-n10/phase2-b/phase2-n10-b.json artifacts/extension-scores-n10/phase2-b/gate-tau-b.json artifacts/extension-scores-n10/phase2-b/gate-tau-v1v2-candidate-b.json artifacts/extension-scores-n10/phase2-b/gate-confidence-b.json artifacts/extension-scores-n10/phase2-b/gate-confidence-per-benchmark-b.json artifacts/extension-scores-n10/n10-aime-prm/scores.jsonl artifacts/extension-scores-n10/n10-aime-prm/manifest.json artifacts/extension-scores-n10/n10-olymmath-prm/scores.jsonl artifacts/extension-scores-n10/n10-olymmath-prm/manifest.json docs/research-logs/2026-12-16-per-benchmark-gate-gonly.md docs/research-logs/2026-12-16-n10-strict-b-gate-tau.md docs/research-logs/2026-12-16-v1v2-gtau-candidate-recheck.md docs/research-logs/2026-12-16-v4-min-and-v1v2-candidate-wiring.md docs/research-logs/2026-12-16-confidence-gate-gonly.md docs/research-logs/2026-12-16-confidence-gate-per-benchmark.md docs/research-logs/2026-12-16-freeze-preflight-and-heldout-protocol.md docs/research-logs/2026-12-17-hash-convention-eol-recheck.md"
for f in $FILES; do
  if git cat-file -e "$COMMIT:$f" 2>/dev/null; then
    h=$(git cat-file blob "$COMMIT:$f" | sha256sum | cut -d' ' -f1)
    s=$(git cat-file blob "$COMMIT:$f" | wc -c | tr -d ' ')
    printf '%s\t%s\tblob\t%s\n' "$h" "$s" "$f"
  else
    h=$(sha256sum "$f" | cut -d' ' -f1)
    s=$(stat -c '%s' "$f")
    printf '%s\t%s\tdisk\t%s\n' "$h" "$s" "$f"
  fi
done
```

| File | bytes | SHA-256 |
|---|---:|---|
| `scripts/phase3_gate_per_benchmark.py` | 24110 | `7f632bf993a6cbd677d8c824a768fadb55684b061761c7aff3a6600e87d81d1e` |
| `scripts/phase3_gate_tau.py` | 14391 | `7be93bdb1c182d8f4defb8b98ba8a02ed86cf835dad815c78989f8373c1bd92a` |
| `scripts/phase2_n10_b.py` | 14099 | `eda5a14d2e27dd9b97ef30f2f60d1d1ca13f06e676b549ce409d2ce7e9bfd4eb` |
| `scripts/phase2_n10_extras.py` | 13431 | `ace9aa72884cc7c150f4626e3f16eb2f92fc3ff5c5066aa22dc3bcd7976dbf95` |
| `scripts/phase2_buckets.py` | 46102 | `6bb485b09f5b286a0553970d185458da00cd1a2c9a446b48ddbc994c2e3a5891` |
| `scripts/v3_combos_symbolic.py` | 6406 | `42541813164ea0123f9b84f2c8652a7e84a7bf5fc66617e8f4c2353a0e6b6495` |
| `scripts/v4_combos.py` | 4546 | `ee9069cc3ffe2b4cf2717134856cf4b61e04c6555c317a5147887ee1d631b20a` |
| `scripts/phase3_gate_tau_v1v2_candidate.py` | 28581 | `3140741083a42891fc0ddd080266aeb06473195d34409dd0ddb12b1cb860bb85` |
| `scripts/phase3_gate_confidence.py` | 27304 | `0d87a97e67d95cc630bbcc6514da124c2ed478268005e8ff1d0057be3143b26d` |
| `scripts/phase3_gate_confidence_per_benchmark.py` | 26532 | `fd440511a48869f8a408b1d229d57e69b88ad398f45c2d93bb6649f7188add62` |
| `scripts/export_scores.py` | 11405 | `1071be9708660ad36454acde481604740babf9f8aafb8e218b16ef969f00b989` |
| `scripts/build_extension_packet.py` | 2181 | `7a8499d7b9fad455d3a6278459f3a53b3910789fa4945fae1b93f54ecdb3f2df` |
| `scripts/build_extension_pool.py` | 10566 | `bae2b1b41de509a3134614c799f1b3e5a870b6164a265399eea400d83c466e6c` |
| `scripts/run_extension_generation.py` | 5757 | `f12299538f8ed5a2716d1149f8f5a6b6660b55d206d2e5fc98522922e0d323c5` |
| `scripts/run_extension_m2.py` | 2840 | `2019b9e561391e526a930b41f2c126dc7b2b3d5a917561cfd4015a12a008fc04` |
| `scripts/run_extension_scores.py` | 5898 | `418cdb3c282cd3d4063423476422e8abc40c813f2aefee4f1100c136ec3861a5` |
| `scripts/derive_v4_min_exports.py` | 4629 | `82353735a03a58e66c068854bee6aa6ae57ec2a63cad5c68891012c509875284` |
| `scripts/report_gate_calls.py` | 10013 | `bf5be9d4e7dd012e4fcf53a7cedc096cf46b695cbc4d5377d92aac87f675f9b0` |
| `src/tts/v3_orm.py` | 7442 | `53b779a6c8ee2f69ae4b40d192ce8fe34f9ae97000258dc7ef128497836de211` |
| `src/tts/v4_prm.py` | 10466 | `bce565dc4e65e778eccfee64c4a0155b7f8e9eb3f459613a4e6a8eb8cdfbf04b` |
| `src/tts/answer_evaluation.py` | 17528 | `3b021619cc47dcc1fbe15f9e1f5f818ff4a760fcec528c0b38b82a6f08db1298` |
| `src/tts/pilot_evaluation.py` | 13025 | `1dee5dfab7adc8a95ac1db2b0d800d13f1dbe679f9de22dfc0cfe49e83a3e7bc` |
| `src/tts/extension_pool.py` | 20835 | `7e617a6a95a62957106ae83e0a607466cb14f0e9f7a6109dd1d9b112778ac204` |
| `src/tts/extension_scores.py` | 10456 | `2fce1068c0aa8c0752378667188405d4c82c4645ce04fb39e1ab63a8c778a724` |
| `src/tts/extension_m2.py` | 4523 | `38baf8e2725d42b5bcb7c3623696f2f84727a6d8dd1de3a75ecfd3103e6aced1` |
| `configs/v3-orm-qwen3-0.6b.json` | 306 | `e849f1f6abee05a74f54817505208e161f30b0ae05e23943c10c4b9162984b74` |
| `configs/v3-orm-qwen3-1.7b.json` | 733 | `3124556dc75ddd70c42befc5f5124486e2cae1abc0ad20725ff1b7326b280f22` |
| `configs/v4-prm-sharp-step.json` | 931 | `6ff9efe475fde7c93de240bcd1fc775a8d32a27055219869fcc02e7ca4adbd60` |
| `tests/test_v4_prm.py` | 7919 | `d8dbabd792a047e7967738c632073d43b1910da6e39aff737777fb016b60614b` |
| `artifacts/extension-scores-n10-v4min/n10-aime-prm/scores.jsonl` | 498381 | `bcce406531cdb2833271ed24808acb36544626e00adc6e8d8b1c306515824de1` |
| `artifacts/extension-scores-n10-v4min/n10-aime-prm/manifest.json` | 2197 | `e3f54039c9144d86cfa315c422b33ce222ee6dce95b81447f867a1bb2ed1a6db` |
| `artifacts/extension-scores-n10-v4min/n10-olymmath-prm/scores.jsonl` | 295784 | `72b8e89147e03fe9ddb06dccbf5796d7d48361120e9790659f30f17f12be8810` |
| `artifacts/extension-scores-n10-v4min/n10-olymmath-prm/manifest.json` | 2215 | `085c42a416edc6deecdc3fb7482cd7f482c90451222eecc6c1d3757daa833cff` |
| `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b-v4min-v1v2candidate.json` | 81711 | `04bf4dea694272d41d5c272c9bbfe1479dfd8c12e5d162f6c7b5e3320c0b53ba` |
| `artifacts/extension-scores-n10/logs/gate-gonly-per-benchmark-b-v4min-v1v2candidate.md` | 9446 | `57328bd89e02897d58f73233dbd2a1ba0b9eed97b56b48905e754d82f2ef5b3d` |
| `artifacts/extension-scores-n10/logs/probe-v4-min-v1v2.json` | 12578 | `99524a909bdede4c756b5510e33794625401d98e015e4bfed0e547f5ac0d4755` |
| `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b.json` | 32175 | `51d5aff40fc45b299f0411e5cc5d05c792d6508a095bf1d0ac7fff8127e1e0b4` |
| `artifacts/extension-scores-n10/phase2-b/phase2-n10-b.json` | 321672 | `7ec6cb391fc3afbd67dd032d9c0caf31eb219798789161ae197c34c30eca0f62` |
| `artifacts/extension-scores-n10/phase2-b/gate-tau-b.json` | 125737 | `80cfdf9c66502fb9863438f68d1984daca188c6fecdaa673ec6841aa78374319` |
| `artifacts/extension-scores-n10/phase2-b/gate-tau-v1v2-candidate-b.json` | 172048 | `32b7a32ceeaa88ad9675d060d273c406e58befc9cf44f19979cbf6ebbd3bc970` |
| `artifacts/extension-scores-n10/phase2-b/gate-confidence-b.json` | 150878 | `22d549bcaee5e269aa5e54d9bc2cf6c98559ae293d32cd9639bc2d6c1c49ec76` |
| `artifacts/extension-scores-n10/phase2-b/gate-confidence-per-benchmark-b.json` | 126271 | `b99b5e0de33a714a3c6fd29c4e6db9b30b5a7c44e148f8ca617acf9e82b3db0a` |
| `artifacts/extension-scores-n10/n10-aime-prm/scores.jsonl` | 498885 | `6f96994fb3cdbaa588ea1e726a0e25713913a9e58ce9fe66e3838fdae605dd09` |
| `artifacts/extension-scores-n10/n10-aime-prm/manifest.json` | 1721 | `17e110909131d4733a81e88e01f832aa69ef62838679c3a98a7e1cb7dfc4bb8d` |
| `artifacts/extension-scores-n10/n10-olymmath-prm/scores.jsonl` | 296074 | `a59240291b0aba9a9e44fd161903cca1523354c96dc7e372dcf55ab91f82c734` |
| `artifacts/extension-scores-n10/n10-olymmath-prm/manifest.json` | 1735 | `20426f91b7400a53010a4e18b83461af731853611b343f0372cbe240850435e2` |
| `docs/research-logs/2026-12-16-per-benchmark-gate-gonly.md` | 10234 | `0224c2fc0b31a2684ba10e56c33c81dc87b40701ea286ac1dc23abe2557752e5` |
| `docs/research-logs/2026-12-16-n10-strict-b-gate-tau.md` | 8247 | `f76c2446fe7f4f69e58098f77fb2a7656ce6d93bd4a3538de5e6508782607fac` |
| `docs/research-logs/2026-12-16-v1v2-gtau-candidate-recheck.md` | 8393 | `0e227c2cc101240a5694fa33e99f2af8857e0ed8a524754060b6f0f5e6702786` |
| `docs/research-logs/2026-12-16-v4-min-and-v1v2-candidate-wiring.md` | 10786 | `ad0b41e77bc6e9dd3a3f8b0bd07fe01ea3eaaea44fde7be05616a976a7ebdfba` |
| `docs/research-logs/2026-12-16-confidence-gate-gonly.md` | 9252 | `f35cc0fc4da3fb5dc61033416b3393b3f61b2eecdde28ccc90f3fab4fcf1113c` |
| `docs/research-logs/2026-12-16-confidence-gate-per-benchmark.md` | 10112 | `7654678c017a7bddd560b5bfaa6c0e8fd3da56239b56cddfd45681fc2a1fad9e` |
| `docs/research-logs/2026-12-16-freeze-preflight-and-heldout-protocol.md` | 7815 | `ac7339835765f24beb6dbfba2a09abee54fffefec398fc62e5853aa860e40a60` |
| `docs/research-logs/2026-12-17-hash-convention-eol-recheck.md` | 7461 | `17cb7051a88b2325b512a02fc710c4e3ee4160aa2ad8770dc3a546031036d9fd` |

All 54 hashes were computed under the 2026-12-17 convention and verified twice (`sha256sum` output
matched the table both times). History of the rows: 51 pre-review rows from `74b02e9`; 2 rows added in
`4da6f05` (`scripts/report_gate_calls.py` and
`docs/research-logs/2026-12-16-freeze-preflight-and-heldout-protocol.md`); 1 row added in this second
modified version (`docs/research-logs/2026-12-17-hash-convention-eol-recheck.md`). Of the 36
Git-tracked rows, 7 were recomputed from the old disk hashes to the commit-blob hashes (CRLF/mixed
line endings only: `scripts/v3_combos_symbolic.py`, `scripts/v4_combos.py`, `scripts/export_scores.py`,
`src/tts/v3_orm.py`, `src/tts/answer_evaluation.py`, `src/tts/pilot_evaluation.py`,
`src/tts/extension_pool.py`); the other 29 tracked rows are identical under both conventions. The 18
local-only artifact rows keep their disk-byte hashes: the old mean V4 exports
(`artifacts/extension-scores-n10/n10-{aime,olymmath}-prm/`), the new V4-min exports
(`artifacts/extension-scores-n10-v4min/`), the frozen table JSON/markdown, the probe JSON, the
gate-tau/confidence JSONs and the earlier logs. Commit `74b02e9` is the pre-review version; `4da6f05`
and the commit containing this revision are the modified versions. The three excluded working-tree
files are not in the table.

## 10. Frozen evaluation entrypoint/config and required input schema

**Entrypoints.**

- Development reproduction of the frozen primary table:
  `scripts/phase3_gate_per_benchmark.py` (reads `--root artifacts/extension-scores-n10`, V4 from
  `--v4-root artifacts/extension-scores-n10-v4min`, writes `--out artifacts/extension-scores-n10/phase2-b`;
  reproduces the table in §6 and its acceptance 54/54). V4 is read from the V4-min exports
  (`score == min`); V1/V2 use the candidate-level rule via
  `phase3_gate_confidence.build_judge_data` and
  `phase3_gate_tau_v1v2_candidate.corrected_records`. **It is a development-table script, not a
  sanitized held-out runner**: it reads development label files and the development score layout.
- Local V3/V4 scoring entrypoint (label-free packet reader; refuses reference/correctness fields):
  `scripts/export_scores.py` with `--verifier orm --config configs/v3-orm-qwen3-0.6b.json`,
  `--config configs/v3-orm-qwen3-1.7b.json`, or `--verifier prm --config configs/v4-prm-sharp-step.json`;
  adapters `src/tts/v3_orm.py`, `src/tts/v4_prm.py`. It reads `questions.jsonl` + `candidates.jsonl`
  and writes `scores.jsonl` + `manifest.json`. This is the identified entrypoint that produced the
  development N=10 V3/V4 scores (`artifacts/extension-scores-n10/logs/n10-*.log`, manifests
  `config_sha256` matching the three config files above).
- **No sanitized held-out runner/adapter exists yet.** It is pending. It must read the sanitized
  packet (§ below), the frozen V1/V2 score rows (core owner), and the local V3/V4 scores produced by
  `scripts/export_scores.py` under the frozen configs; apply convention B and the frozen
  per-benchmark G-only gate; and write per-question selected answers + whether the gate fired (no
  labels). Its V1/V2 path must use the candidate-level rule (now implemented in the development
  entrypoint `scripts/phase3_gate_per_benchmark.py`; the held-out runner is still to be written).

**Required sanitized held-out input schema (no references or labels).**

- `questions.jsonl`: `question_id`, `benchmark`, `question_text`.
- `candidates.jsonl`: `candidate_id`, `question_id`, `candidate_index` (1-based, ascending),
  `content`; 10 candidates per question.
- V1/V2 per-candidate score rows (mirroring the development exports; the frozen rule consumes
  `score_status == "scored"` and non-null `raw_score`): `candidate_id`, `question_id`,
  `candidate_index`, `benchmark`, `score_status`, `score_available`, `raw_score`. V1 `raw_score` is
  the 0–100 outcome rating; V2 `raw_score` is the minimum step rating. No `steps` needed for
  selection (the development exports carry steps/completeness, but the frozen rule does not use
  them for selection).
- Reference-free candidate eligibility/parse status if supplied by the core owner (e.g.
  `parse_status`, `extraction_status`, eligibility flags) — never correctness labels.
- **Exclude**: references/reference answers, correctness labels, oracle outcomes, other method
  scores/results, answer-key metadata (`docs/TEAM_HANDOFF.md` §6; `docs/data-schema.md`; the
  `FORBIDDEN` field set in `scripts/export_scores.py`).
- **Confirmed held-out protocol (core author, 2026-12-16):**
  - **Main blind test: 100 AIME + 50 OlymMATH-Hard = 150 questions.**
  - **Independent repeat: 25 AIME + 25 OlymMATH-Hard = 50 questions**, all drawn from the main cohort
    (25 of the 100 AIME and 25 of the 50 OlymMATH-Hard main questions).
  - `docs/TEAM_HANDOFF.md` §6's provisional 200-question wording (150 fresh AIME + 50 OlymMATH, not
    yet finalized) is **voided** by core author confirmation.
  - **Held-out `Q_b`:** AIME 100, OlymMATH-Hard 50 (separate from development `Q_b` 50 / 30). Held-out
    cost caps `m_b = ceil(f * Q_b / 100)` at shared f = 5/10/30/50%: **AIME 5/10/30/50**;
    **OlymMATH-Hard 3/5/15/25**. Development caps remain AIME 3/5/15/25, OlymMATH 2/3/9/15.
  - The actual frozen packet is the core owner's to freeze/provide; the held-out package is sent only
    after final freeze approval (§12).
- Output interface: return per-question selected answer and whether the gate fired (per-question
  gate decisions carry no label information and are acceptable per `docs/extension-plan.md` §8);
  the core owner grades against references and returns aggregate accuracy, coverage and call count;
  no per-question correctness. Aggregate results only.
- **Blind-test division of labour — accepted (core author, 2026-12-16).** Core owner supplies the
  sanitized packet and the V1/V2 per-candidate scores; the extension computes local V3/V4 scores under
  the frozen configs; the core owner grades against references and returns aggregate accuracy,
  coverage and call count (no per-question correctness). The held-out package is sent only after final
  freeze approval; before that it is unsealed and unread (§12).

## 11. Known failures and pending decisions

- **Sign-off authority/format — pending owner sign-off.** The core author has provisionally accepted
  the block (2026-12-16); the owner's final sign-off and its format are still pending, so this document
  remains **DRAFT — pending owner sign-off**.
- **Held-out package timing.** The held-out package is sent only after final freeze approval; before
  that it is unsealed and unread, and no held-out access has occurred (§12).
- **V1/V2 tie-break wiring — resolved in the development entrypoint.** Owner decision 2026-12-16:
  the per-benchmark G-only entrypoint uses the documented candidate-level rule for V1/V2.
  `scripts/phase3_gate_per_benchmark.py` now builds V1/V2 through
  `phase3_gate_confidence.build_judge_data` + `phase3_gate_tau_v1v2_candidate.corrected_records`.
  On dev the V1/V2 primary `best` table is unchanged: **24/24 cells identical** to the old table
  (acceptance PASS); no definition was changed. Pick differences vs the old group-level code:
  under `best`, 1 V1 question (`olymmath-hard:OlymMATH-HARD-33-EN`; pick differs, correctness same
  False) and 1 V2 question (`olymmath-hard:OlymMATH-HARD-18-EN`; pick differs, correctness
  False -> True); under `sum`, V1 8 questions (correctness differs 3) and V2 4 questions
  (correctness differs 4). G-only candidate-level selection is aggregation-independent, so the
  V1/V2 secondary `sum` cells now use the candidate-level rule too (8/24 identical, 16 changed vs
  the old group-level sum; `sum` remains secondary and is not promoted). The old table and old
  `sum` numbers remain available in `gate-gonly-per-benchmark-b.json` as history. A sanitized
  held-out runner is still pending (see §10). Details:
  `docs/research-logs/2026-12-16-v4-min-and-v1v2-candidate-wiring.md`.
- **V4 primary/config discrepancy — resolved by owner decision 2026-12-16.** V4 primary is frozen
  as `min` (pre-declared in `docs/extension-plan.md` §4). Probe
  (`artifacts/extension-scores-n10/logs/probe-v4-min-v1v2.json`) found the old PRM single-value
  `score` was `mean` (800/800 rows `score == mean`; config `primary: mean`; `v4_prm` default
  `mean`), while the old frozen table's V4 numbers were already computed from the exported `min`
  field (12/12 cells match `min`; only 1/12 matches `mean`). Changes: `configs/v4-prm-sharp-step.json`
  `"primary": "min"`; `src/tts/v4_prm.py` default `primary = "min"`; `scripts/export_scores.py`
  emits `min` via config; offline-derived V4-min exports written to
  `artifacts/extension-scores-n10-v4min/n10-{aime,olymmath}-prm/` (`score == min` 800/800 rows,
  config SHA-256 updated, old mean exports untouched); new frozen table
  `gate-gonly-per-benchmark-b-v4min-v1v2candidate.json` reads them; V4 best cells old vs new
  **12/12 identical**. The 2026-12-08 pilot finding that `min` is an artefact of long solutions on
  the pretrained PRM (2/10) remains a **known limitation** of the frozen V4 primary and is kept in
  the config notes and this block.
- **220 new candidate labels await re-grade.** `artifacts/extension-scores-n10/labels/extension-candidate-evaluations.jsonl`
  (220 rows) was graded by this workstream with the frozen policy
  (`scripts/grade_extension_candidates.py`); it is not the core owner's grade. A re-grade would
  move development numbers.
- **Step-boundary confound.** V2's judge-defined step boundaries are not recorded
  (`artifacts/teammate-dev/development/manifest.json`:
  `v2_exact_source_text_step_boundaries_recorded: false`; `artifacts/teammate-dev/development/README.md`),
  and V4 uses markdown/regex segmentation; this is a known confound (`docs/TEAM_HANDOFF.md` §2).
- **Held-out protocol — confirmed by core author (2026-12-16), supersedes the earlier wording
  disagreement.** Main blind test 100 AIME + 50 OlymMATH-Hard = 150; independent repeat 25 AIME + 25
  OlymMATH-Hard drawn from the main cohort; `docs/TEAM_HANDOFF.md` §6's provisional 200-question
  wording is voided. Held-out `Q_b` 100 / 50 and caps AIME 5/10/30/50, OlymMATH 3/5/15/25 are separate
  from development `Q_b` 50 / 30 and caps AIME 3/5/15/25, OlymMATH 2/3/9/15.
- **Freeze execution independence — verified (2026-12-16).** Clean `git worktree` of `74b02e9`
  reproduces all §9 offline entrypoints byte-identically; `scripts/make_packet.py` is not a runtime
  dependency (docstring mention only; removal test passed); `.gitignore` and `AGENTS.md` are
  ignore/discipline rules with no runtime impact (**无影响**). The three excluded working-tree files
  stay uncommitted.
- **Verification rate vs call counts — clarified (2026-12-16).** §5/§6 report per-benchmark/fraction
  `Q_b`, eligible, `m_b`, verified, verification rate and per-verifier call counts from the frozen gate
  JSON/records (`scripts/report_gate_calls.py`); fallback verified questions are 0 everywhere; the
  development table is a saved-score replay (simulated gated inference consumption, not new API spend,
  new verifier calls this round = 0).
- **Hash convention / line endings — resolved (2026-12-17).** Core-author integrity check found 7
  tracked table mismatches: 5 pure-CRLF files and 2 mixed-CRLF files (`scripts/v3_combos_symbolic.py`
  lines 175-177, `src/tts/v3_orm.py` lines 191-192) under `core.autocrlf=true`. Git status/diff are
  clean; LF-normalized working-tree bytes equal the commit blobs; all offline checks and tests from
  clean `4da6f05` blobs and from the mixed working tree are byte-identical (two runs each). This is a
  line-ending/format difference, not an implementation difference. The table now hashes Git-tracked
  files on `git cat-file blob <commit>:<path>` raw bytes and local-only artifacts on disk bytes
  (§9).
- **Exploratory results not frozen.** The low-confidence gate experiments (global and
  per-benchmark) are exploratory and not part of the frozen rule; `G+τ` is secondary. Neither is
  promoted.
- **Coverage/quality failures recorded.** V1 leaves 149 of 800 candidates without a score
  (28 ineligible + 121 judge output failures); V2 leaves 29 (28 ineligible + 1 invalid JSON);
  local V3/V4 lose input-truncated rows (19/19/37) and unparseable candidates (28, overlapping).
  Coverage is reported by reason, never imputed.
- **Local 1.7B checkpoint portability.** `configs/v3-orm-qwen3-1.7b.json` uses a local directory
  path `E:/models/skywork-1.7b` with `revision: null` and a `weights_sha256` fingerprint; a held-out
  scoring machine must have that checkpoint or a verified equivalent.

## 12. Held-out access status

**None.** `artifacts/teammate-dev/a6-adaptive-verification-held-out.zip` was never opened or
extracted; `artifacts/held-out/` does not exist; no held-out candidate, score, label or result was
inspected. The held-out package is sent only after final freeze approval; it has not been sent yet,
and until then it stays unsealed and unread. Held-out test results: none.

## 13. Copy-ready handback message to the core author

```text
Extension / objective:
Optional extension track: pretrained local verifiers V3 (ORM) and V4 (PRM) scoring the same
development candidates at zero API cost, plus the frozen per-benchmark G-only gate deciding when to
consult a verifier. Development-only; held-out sealed. Freeze block draft pending owner sign-off:
docs/extension-freeze.md.

Code branch and exact commit (if committed):
Branch extension/local-verifiers; pre-review commit 74b02e9 (2026-12-16) is the version reviewed and
provisionally accepted by the core author; 4da6f05 is the first modified version (verification
accounting + held-out protocol); the second modified version is the child commit of 4da6f05 on the
branch (hash-convention clarification + recomputed 54-row table; line-ending/format only). Working
tree has only three excluded files modified (.gitignore, AGENTS.md, scripts/make_packet.py); frozen
execution was verified from clean checkouts of 74b02e9/4da6f05 and does not depend on them
(make_packet.py is a docstring mention only; .gitignore/AGENTS.md have no runtime impact). Frozen
file SHA-256 hashes are in docs/extension-freeze.md §9 (54 rows; tracked = Git blob raw bytes,
local-only artifacts = disk bytes, no CRLF/LF normalization).

Model checkpoint, revision, license and scoring semantics:
- ORM 0.6B: Skywork/Skywork-Reward-V2-Qwen3-0.6B, revision 8c14a4e9e6321deaf572544339b16b8d6bbe8886;
  Apache-2.0; bf16, 8192 tokens; score = logits[0][0] of AutoModelForSequenceClassification(num_labels=1),
  no system prompt.
- ORM 1.7B: local copy E:/models/skywork-1.7b (upstream Skywork/Skywork-Reward-V2-Qwen3-1.7B),
  revision null, weights_sha256 117da8e3a6c3e9c9b9b66e74d69373b8f186e7fe27be2d64e0bb18510c9a07d9;
  Apache-2.0; identical scoring semantics.
- PRM: ZaandaTeika/Qwen2.5-Math-1.5B-SHARP-Step, revision 0a13e2756ae08bfe09288704e85aed583ff4746d;
  Apache-2.0; bf16, 4096 positions, step markers <extra_0>, positive-class probability per step;
  config primary=min (frozen 2026-12-16; single-value score = min; old mean exports retained as
  history, new offline-derived V4-min exports in artifacts/extension-scores-n10-v4min/; pilot
  finding that min is an artefact of long solutions retained as a known limitation).
- V1/V2: core prompts/policies conservative-v2 / process-json-v2; deepseek-flash, thinking disabled,
  temperature 0, cap 4096; V1 = 0-100 outcome rating, V2 = minimum step rating.
- Generator: deepseek-flash, thinking disabled, temperature 0.7, cap 8192, concurrency 5, timeout 60s.

Development manifest and run/evaluation IDs:
80 questions at N=10 (AIME 50, OlymMATH 30; 800 candidates; 772 parseable slots).
AIME generation pilot-ac8fffa00b9f42cc9995e7dc398d02a4; OlymMATH existing 10 pilot-8498fa5f49ee4ff4b10a20151254a292;
extension generation pilot-748aae3e4534487c92c42f94d968d2c9 (220 slots); M2 extension m2-865627ecd028416a8bb97d48b9a9c239
(180 refinements; existing m2-ab2dffe7b8a049478d5bb918511a9c43).
V1/V2 N=10 scores: artifacts/extension-scores-n10/prompted/{v1,v2}.jsonl (800 rows each; extension runs
m3-v1-d6c62a5e00764dcd9224ef480006a926, m3-v2-349c0e3fde684879867ae122d1ae9432; dev package 20q N=8 runs
m3-v1-136ebcd32e2844af8a2054ad9e30318f, m3-v2-8a729918178249a4ace95beab2e57ca2).
Local V3/V4 exports: artifacts/extension-scores-n10/n10-{aime,olymmath}-{orm-0.6b,orm-1.7b,prm}/;
V4-min single-value exports (offline-derived, score == min): artifacts/extension-scores-n10-v4min/n10-{aime,olymmath}-prm/.
Primary result: artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b-v4min-v1v2candidate.json;
log docs/research-logs/2026-12-16-v4-min-and-v1v2-candidate-wiring.md; probe
artifacts/extension-scores-n10/logs/probe-v4-min-v1v2.json; old table retained unchanged at
gate-gonly-per-benchmark-b.json.

Primary rule and alternatives (chosen before test):
G only; buckets tie + near; per benchmark b with Q_b questions, m_b = ceil(f * Q_b) for shared
f = 5/10/30/50% (70% removed), order (p1, question_id) within each benchmark, verify at most m_b;
G only adopts the verifier answer, no usable pick falls back to vote, non-verified uses vote;
per-benchmark denominators (50/30), combined 80 only as appendix. Primary rules V3 argmax, V4 min
(config/entrypoint aligned to min 2026-12-16), V1 highest valid score, V2 highest minimum step
score (V1/V2 candidate-level, earliest candidate_index tie-break; wired into the per-benchmark
G-only entrypoint 2026-12-16), primary aggregation best; sum/vote-tie-break/PRM mean/last
secondary (V1/V2 secondary sum cells now use the candidate-level rule too; not promoted).
Convention B: V3/V4 selectable only if final answer parses AND local row usable (scored, not
truncated, score/min present); unparseable/truncated stay in vote and denominator; V1/V2 unchanged.
Alternatives not promoted: G+tau secondary (V1/V2 recheck under candidate-level rule identical on
dev; 0 changed grid cells), exploratory low-confidence gates.

Development results and limitations:
Per-benchmark G-only table (correct/Q; full cells in docs/extension-freeze.md §6):
AIME 30%/50%: ORM 0.6B 44/50, ORM 1.7B 46/50, PRM min 43/50, V1 46/50, V2 46/50; OlymMATH 30%/50%:
ORM 0.6B 7/30, ORM 1.7B 7/30, PRM min 5/30, V1 10/30, V2 10/30; combined 51/53/48/56/56. 5%/10%
cells and baselines (vote AIME 45/50, OlymMATH 8/30, pooled 53/80; all-gate and coverage) are in §6.
Verification rate vs call counts (saved-score replay; §5/§6): AIME Q_b=50 eligible=8, verified
3/5/8/8 at 5/10/30/50% (rates 6.0/10.0/16.0/16.0%), simulated calls ORM/PRM 30/50/80/80, V1/V2
26/46/75/75; OlymMATH Q_b=30 eligible=9, verified 2/3/9/9 (6.7/10.0/30.0/30.0%), calls ORM/PRM
20/30/90/90, V1/V2 18/27/87/87; pooled verified 5/8/17/17. Fallback verified questions = 0 everywhere;
calls differ from verified-question counts because of multiple candidate slots, not fallback. Dev table
is a saved-score replay (simulated gated inference consumption, not actual new API spend; new verifier
calls this round = 0).
Limitations: development-only, in-sample, small n, 220 new labels await your re-grade, V2/V4
step-boundary confound, no significance claim beyond pre-declared procedure, V4 frozen to min with
the pilot min-artefact limitation retained; V1/V2 best table unchanged 24/24 cells, secondary sum
V1/V2 cells changed under candidate-level rule (not promoted), pick differences best 1 V1 + 1 V2,
sum 8 V1 + 4 V2 recorded.

Resources (GPU, batch size, precision, tokens, time, expense):
Local scoring: RTX 3060 Laptop 6 GB, bf16, batch size 1, GPU interpreter E:/a6-gpu; N=10 dev
exports 0.352-0.938 s/cand, sum load+score 1,391.1 s (~23.2 min), zero API cost; phase-1 N=8
nightly 2,640 calls score-equality 6/6 PASS. API (2026-12-10 expansion): 1,630 logical calls,
0 failures, 0 retries; 156,928 / 4,729,186 / 2,676,595 cached/uncached/output tokens;
tariff-implied estimate USD 2.2978 / CNY 16.32 at reference-off-peak-v1 tariff and assumed 7.1
CNY/USD (estimate, not a bill); all analysis offline zero API cost. This revision's saved-score replay
makes 0 new verifier/API calls and incurs 0 new spend; the §5/§6 call counts are simulated gated
inference consumption.

Test commands and actual test results:
check_dev_scores.py -> RESULT: PASS; check_n10_determinism.py -> RESULT: PASS (6/6, 0 mismatches,
max|d| 0.000000); pytest -p no:cacheprovider (recorded 2026-12-10) 375 passed; pytest
tests/test_extension_pool.py tests/test_v4_prm.py 22 passed (2026-12-16, current and clean 74b02e9
checkout); phase3_gate_per_benchmark.py (updated) acceptance 54/54 PASS, two runs byte-identical;
V4 best 12/12 cells and V1/V2 best 24/24 cells identical to old table; derive_v4_min_exports.py
800/800 rows score == min, two runs byte-identical; pytest tests/test_v4_prm.py 19 passed;
phase3_gate_tau_v1v2_candidate.py acceptance 58/59 PASS, 1 FAIL on handoff's 8 V1 count (actual 1
V1/1 V2 under best; 8 only under secondary sum), diagnosed and reported; clean 74b02e9 worktree
reproduced every §9 entrypoint byte-identically (gate 04bf4dea…, md 57328bd8…, gate-tau 80cfdf9c…,
v1v2 32b7a32c…/md 90cb6c69…) and removing make_packet.py did not change the gate run; clean 4da6f05
worktree (LF blobs) vs current working tree (7 tracked files with CRLF/mixed bytes), each run twice,
produced byte-identical outputs matching existing artifacts and pytest 22 passed both (151.37 s clean
/ 159.81 s current).
Held-out: not run (sealed; no results).

Changed files and reproducibility commands:
Extension configs/scripts/src/tests/docs listed in docs/extension-freeze.md §9 with the exact
hash command and 54-row hash table (51 pre-review rows + scripts/report_gate_calls.py +
docs/research-logs/2026-12-16-freeze-preflight-and-heldout-protocol.md +
docs/research-logs/2026-12-17-hash-convention-eol-recheck.md; 7 tracked rows recomputed to Git blob
bytes for CRLF/mixed line endings; 18 local-only artifact rows disk bytes; updated
scripts/phase3_gate_per_benchmark.py, scripts/derive_v4_min_exports.py, configs/v4-prm-sharp-step.json
primary=min, src/tts/v4_prm.py default min, tests/test_v4_prm.py, new V4-min exports, new frozen table
JSON/markdown, probe JSON, correction log; old mean exports and old table included unchanged). Key
commands: PYTHONPATH=src, .\.venv\Scripts\python.exe scripts\derive_v4_min_exports.py (offline V4-min);
scripts/phase3_gate_per_benchmark.py (new primary table); scripts/export_scores.py --verifier
orm|prm --config configs/... for local V3/V4 scoring; scripts/phase2_n10_b.py for convention-B
coverage; scripts/phase3_gate_tau_v1v2_candidate.py for the V1/V2 recheck;
scripts/report_gate_calls.py for the verification-rate/call table.

Frozen evaluation entrypoint/config and required input schema:
Development reproduction: scripts/phase3_gate_per_benchmark.py (dev-table script, not a sanitized
held-out runner). Local V3/V4 scoring: scripts/export_scores.py with configs/v3-orm-qwen3-0.6b.json,
configs/v3-orm-qwen3-1.7b.json, configs/v4-prm-sharp-step.json. No sanitized held-out runner/adapter
exists yet (pending; must read the sanitized packet + frozen V1/V2 scores + local V3/V4 scores and
write per-question selected answer + gate-fired flag). Required sanitized input: questions
(question_id, benchmark, question_text); candidates (candidate_id, question_id, candidate_index
1-based ascending, content, 10 per question); V1/V2 rows (candidate_id, question_id,
candidate_index, benchmark, score_status, score_available, raw_score; V1 0-100 outcome rating, V2
minimum step rating; no steps needed for selection); reference-free eligibility/parse status if
supplied. Exclude references, correctness, oracle, other method scores/results, answer-key
metadata. Confirmed held-out protocol (core author 2026-12-16): main blind test 150 = 100 AIME + 50
OlymMATH-Hard; independent repeat 25 AIME + 25 OlymMATH-Hard drawn from the main cohort;
TEAM_HANDOFF §6 200-question provisional wording voided; held-out Q_b 100/50 with caps AIME
5/10/30/50 and OlymMATH 3/5/15/25 (separate from dev Q_b 50/30 and caps 3/5/15/25, 2/3/9/15); packet
is the core owner's to freeze/provide and is sent only after final freeze approval. Output:
per-question selected answer + whether gate fired; core owner grades and returns aggregate accuracy,
coverage, call count; no per-question correctness. Core owner supplies sanitized packet and V1/V2
scores; extension computes local V3/V4 scores.

Known failures and pending decisions:
DRAFT pending owner sign-off; core author provisionally accepted (2026-12-16); owner final
sign-off/format still pending. Held-out package is sent only after final freeze approval; unsealed and
unread before that. V4 frozen to min: config primary=min, v4_prm default min, new offline-derived
V4-min exports score==min, frozen table V4 cells unchanged 12/12; pilot finding that min is an
artefact of long solutions retained as known limitation; old mean exports retained unchanged. V1/V2
candidate-level rule wired into per-benchmark G-only entrypoint: best 24/24 cells identical, pick
differences best 1 V1 + 1 V2, sum 8 V1 + 4 V2; secondary sum V1/V2 cells changed (not promoted);
sanitized held-out runner still pending. 220 new candidate labels await core owner re-grade. V2/V4
step-boundary confound. Held-out protocol confirmed: main 100 AIME + 50 OlymMATH-Hard = 150;
independent repeat 25 + 25 from main cohort; TEAM_HANDOFF §6 200-question wording voided; held-out
Q_b 100/50 and caps AIME 5/10/30/50, OlymMATH 3/5/15/25 separate from dev 50/30. Freeze execution
verified from clean 74b02e9/4da6f05 checkouts; make_packet.py not a runtime dependency;
.gitignore/AGENTS.md no runtime impact. Hash convention clarified 2026-12-17: 7 tracked mismatches
were CRLF/mixed line endings only (5 pure + 2 mixed), LF-normalized bytes equal commit blobs, clean vs
working-tree outputs and tests byte-identical; table now hashes tracked files on Git blob raw bytes
and local-only artifacts on disk bytes (54 rows). Dev table is a saved-score replay; new verifier
calls this round = 0. Exploratory low-confidence gates and G+tau are not frozen.

Held-out access status (none / sanitized after freeze / exposed; explain):
None. The held-out archive artifacts/teammate-dev/a6-adaptive-verification-held-out.zip is unopened;
artifacts/held-out/ does not exist; no held-out candidate, score, label or result was inspected. The
held-out package is sent only after final freeze approval; it has not been sent yet and stays
unsealed/unread until then.
```
