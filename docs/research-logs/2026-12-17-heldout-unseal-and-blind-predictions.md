# 2026-12-17 — Held-out unseal, local V3/V4 scoring, and blind predictions

**Approval.** The core author formally approved commit `484ddba96156b10f133e3f67c96aece5ccdf4bf6`
on branch `extension/local-verifiers` as the frozen version on 2026-12-17, and approved unsealing
the sanitized held-out package. The approval record and the 54-row frozen hash table (Git-tracked
blob bytes; local-only disk bytes) are in `docs/extension-freeze-signoff.md`. The frozen block
`docs/extension-freeze.md`, thresholds, configs and main method were not modified. This task used
G only with the frozen tie/near bucket filter; G+tau was not run.

**Constraints observed.** Offline except local GPU V3/V4 scoring; no paid API calls; no push; no
amend; `.gitignore`, `AGENTS.md`, `scripts/make_packet.py` untouched; `STOP-EXTENSION` checked
before each stage (never present); no held-out labels, references, correctness, oracle or
other-method scores were present or used.

## 1. Unseal and intake

- Archive: `artifacts/teammate-dev/a6-adaptive-verification-held-out.zip`, sha256
  `cf22a9ac0416a2e98f4db6cbadadcb27dcaa5a0b9ad9a74914defc8e79cff720` (matches sidecar; zip left
  untouched). Extracted to the new directory `artifacts/held-out/`; `sha256sum -c SHA256SUMS.txt`
  passed for all 12 members. Intake record: `artifacts/held-out/intake.json`.
- Counts: main 150 questions (100 AIME + 50 OlymMATH-Hard), 1,800 candidates (12 per question),
  N=10 matched prefix 1,500; repeat 50 questions (25 + 25), 600 candidates (12 per question),
  N=10 prefix 500. Repeat question IDs are a proper subset of main; repeat candidate contents are
  all fresh (0 of 600 identical to main) and question text is identical. Core V1/V2 score files
  have 1,500 / 500 rows each covering indices 1–10 and join cleanly by `candidate_id`,
  `question_id`, `candidate_index`, `benchmark`.
- Sanitization: no `FORBIDDEN` field (`correct`, `correctness_status`, `reference_answer`,
  `reference`, `score`, `label`, `answer`, `final_answer`, `gold`, `is_correct`), no reference
  answers, correctness labels, oracle, or other-method scores in any received file; the only score
  files are core V1 and V2.

| File | bytes | lines | SHA-256 |
|---|---:|---:|---|
| `README.md` | 3461 | 54 | `ae90385a3a2101874602901cf2d1d4bba791ba64edaec20453771e8b4fc7d1a5` |
| `SHA256SUMS.txt` | 1090 | 12 | `ea49884869253c3517129b086cef4445755d50b4b1e98f39bd8127b8b02658dd` |
| `manifest.json` | 10498 | 278 | `38c656fbef638b3e40d6c53b62ce979fe47e6f1e479e53cc71bd51fb10952c9c` |
| `packets/main/questions.jsonl` | 60577 | 150 | `a5c858614b4a470fea324e9bea80d059fadcc602265474ff5c07b353b1834f5c` |
| `packets/main/candidates.jsonl` | 15033671 | 1800 | `54b1c989bc0e8c67b1779d185b9659168cfdce431fc60495ce6a8951681482d5` |
| `packets/main/slot-status.jsonl` | 619781 | 1800 | `076a3526bcf5a899c7d700b97e3093366e1ce0373538567fd6ea9b9de1b488ff` |
| `packets/repeat/questions.jsonl` | 19613 | 50 | `71a88ce1fbd5b9b4dbde2965eb08d4e7903f3e4858a515f9ab466ffb6e6f145b` |
| `packets/repeat/candidates.jsonl` | 5240482 | 600 | `a6f0556239e42628e1fdb6ca890be385d5daeebc2b190f2d65a04fd8382655ab` |
| `packets/repeat/slot-status.jsonl` | 211425 | 600 | `da65bfef1f05d011e4cc00a0049a92b6531a6740c6f11f89cf40330498663b21` |
| `scores/main/v1.jsonl` | 1566354 | 1500 | `8e3a3eb1a055d47cfc19150e5b07c6d976ac3b6370a9183606b6fb1da3d09c1f` |
| `scores/main/v2.jsonl` | 3612811 | 1500 | `f596a04dcb76ddc5cfbb080039ae4dbecc6402018a87c8f3259f69308f21a538` |
| `scores/repeat/v1.jsonl` | 527565 | 500 | `c3a71cdfb2a86cf05c66018040ca63df1d595456eb54fe6606b4baa4df1cdd25` |
| `scores/repeat/v2.jsonl` | 1232827 | 500 | `100bb7b41894247e12ee11b58bde1abd74282e0cc876c8c8f2b707b3dd539303` |

## 2. Reference-free answer groups and gate

Candidate answer groups were rebuilt with the same reference-free parser as
`v3_combos_symbolic.parsed_groups` (`extract_final_answer` + `parse_pilot_answer`, answer_format
`expression`), cached under `artifacts/held-out/parse-cache/`. N=10 prefix: main 1,431 parsed /
69 invalid of 1,500; repeat 481 parsed / 19 invalid of 500; **0 mismatches** against the core
`slot-status.jsonl` `parse_status == "parsed"` flag. Buckets and gate depend only on these groups
(no local scores, no labels). Verified union over f = 5/10/30/50% (nested prefixes, equals f=50):
main AIME 11 of 100 (eligible 11), main OlymMATH-Hard 18 of 50 (eligible 18); repeat AIME 1 of 25
(eligible 1), repeat OlymMATH-Hard 6 of 25 (eligible 6). Total 36 questions (360 candidate slots
per local verifier).

## 3. Local V3/V4 scoring (GPU only, zero paid API)

- Probe: `E:/a6-gpu/Scripts/python.exe` Python 3.13.13, torch 2.14.1+cu126, CUDA available,
  NVIDIA GeForce RTX 3060 Laptop GPU (6.0 GB), transformers 5.26.0; models loaded with
  `HF_HOME=E:/hf`, `HF_HUB_CACHE=E:/hf/hub`; 1.7B from `E:/models/skywork-1.7b`.
- Canary (1 question, 2 candidates each): ORM 0.6B load 16.0 s / 0.45 s per candidate; ORM 1.7B
  load 20.1 s / 0.60 s; PRM load 20.3 s / 0.50 s; all 2/2 scored, no failures; PRM
  `primary_aggregation: min`.
- Frozen entrypoint `scripts/export_scores.py` with the three frozen configs (config SHA-256
  `e849f1f6…` 0.6B, `3124556d…` 1.7B, `6ff9efe4…` PRM; all match the freeze table). Because the
  frozen G-only gate consults local scores only on verified questions, scoring was restricted to
  the verified-union packets `artifacts/held-out/packets-verified/` (36 questions, 360 slots per
  model); the already-completed full-packet run for main AIME ORM 0.6B (100 questions, 1,000
  candidates) was retained and covers the 11 required AIME questions. Equivalence is structural
  (non-verified questions output the vote and never read local scores) and covered by the synthetic
  test `test_reduced_local_scores_equal_full_predictions`.
- Outputs: `artifacts/held-out/local-scores/<cohort>/<benchmark>-<verifier>/{scores.jsonl,manifest.json}`;
  logs `artifacts/held-out/logs/`. All runs: scored = candidates, failed = 0; PRM `score == min` on
  every scored row; manifests carry `config_sha256` and `primary_aggregation` (`min` for PRM).

| Directory | questions | candidates | truncated | usable | config_sha256 |
|---|---:|---:|---:|---:|---|
| `main/aime-orm-0.6b` | 100 | 1000 | 15 | 985 | `e849f1f6abee05a74f54817505208e161f30b0ae05e23943c10c4b9162984b74` |
| `main/aime-orm-1.7b` | 11 | 110 | 4 | 106 | `3124556dc75ddd70c42befc5f5124486e2cae1abc0ad20725ff1b7326b280f22` |
| `main/aime-prm` | 11 | 110 | 14 | 96 | `6ff9efe475fde7c93de240bcd1fc775a8d32a27055219869fcc02e7ca4adbd60` |
| `main/olymmath-hard-orm-0.6b` | 18 | 180 | 16 | 164 | `e849f1f6abee05a74f54817505208e161f30b0ae05e23943c10c4b9162984b74` |
| `main/olymmath-hard-orm-1.7b` | 18 | 180 | 16 | 164 | `3124556dc75ddd70c42befc5f5124486e2cae1abc0ad20725ff1b7326b280f22` |
| `main/olymmath-hard-prm` | 18 | 180 | 21 | 159 | `6ff9efe475fde7c93de240bcd1fc775a8d32a27055219869fcc02e7ca4adbd60` |
| `repeat/aime-orm-0.6b` | 1 | 10 | 1 | 9 | `e849f1f6abee05a74f54817505208e161f30b0ae05e23943c10c4b9162984b74` |
| `repeat/aime-orm-1.7b` | 1 | 10 | 1 | 9 | `3124556dc75ddd70c42befc5f5124486e2cae1abc0ad20725ff1b7326b280f22` |
| `repeat/aime-prm` | 1 | 10 | 4 | 6 | `6ff9efe475fde7c93de240bcd1fc775a8d32a27055219869fcc02e7ca4adbd60` |
| `repeat/olymmath-hard-orm-0.6b` | 6 | 60 | 4 | 56 | `e849f1f6abee05a74f54817505208e161f30b0ae05e23943c10c4b9162984b74` |
| `repeat/olymmath-hard-orm-1.7b` | 6 | 60 | 4 | 56 | `3124556dc75ddd70c42befc5f5124486e2cae1abc0ad20725ff1b7326b280f22` |
| `repeat/olymmath-hard-prm` | 6 | 60 | 10 | 50 | `6ff9efe475fde7c93de240bcd1fc775a8d32a27055219869fcc02e7ca4adbd60` |

## 4. Blind runner, synthetic tests, and predictions

- New runner `scripts/run_heldout_blind.py` reads only the sanitized packet, core V1/V2 scores and
  local V3/V4 scores; applies convention B, V4 `min`, candidate-level V1/V2 via
  `phase3_gate_confidence.build_judge_data` + `phase3_gate_tau_v1v2_candidate.corrected_records`,
  G-only tie/near gate, per-benchmark `Q_b` 100/50 (repeat 25/25) and caps
  `m_b = ceil(f * Q_b / 100)`, ordering `(p1, question_id)`, and vote fallback. Outputs only
  selected candidate/answer and gate-fired flag; no correctness labels or per-question grades.
- Synthetic tests `tests/test_heldout_blind.py`: 5 passed (fields, convention B, caps/ordering,
  fallback, candidate-level V1/V2, main/repeat separation, forbidden-field refusal, reduced-score
  equivalence).
- Two consecutive real runs (`artifacts/held-out/predictions/run1` and `run2`) produced
  byte-identical files (predictions, summaries, manifests) with parse mismatches 0.

| Cohort | predictions | rows | SHA-256 |
|---|---|---:|---|
| main | `artifacts/held-out/predictions/run1/main-predictions.jsonl` | 3000 | `b8972fe65a5defb27b5cf99c2ffedf5bc626e84b1c31def3c0293929153bb9d1` |
| repeat | `artifacts/held-out/predictions/run1/repeat-predictions.jsonl` | 1000 | `3309b519cb302842f74427b6ad86762c02fbf61fc535c2fb955e24343735a957` |

Summaries: `main-summary.json` sha256 `9ea333e112fbea244a0aa74a6f47934400b7f6a1cfefc8e972ff989d27656856`,
`repeat-summary.json` sha256 `332be64d4eea094d6da104ae783ad7d51c5a6ade17dc7b888a2a790b59bb68d5`;
manifests `main-manifest.json` `4d3d839f…`, `repeat-manifest.json` `29beb084…`. Verification rates
(verified / Q_b) and simulated calls (saved-score replay, not new API spend; zero new API calls):

| cohort | benchmark | f | Q_b | eligible | m_b | verified | rate | ORM 0.6B | ORM 1.7B | PRM min | V1 | V2 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| main | AIME | 5% | 100 | 11 | 5 | 5 | 5.0% | 50 | 50 | 50 | 38 | 38 |
| main | AIME | 10% | 100 | 11 | 10 | 10 | 10.0% | 100 | 100 | 100 | 87 | 87 |
| main | AIME | 30% | 100 | 11 | 30 | 11 | 11.0% | 110 | 110 | 110 | 97 | 97 |
| main | AIME | 50% | 100 | 11 | 50 | 11 | 11.0% | 110 | 110 | 110 | 97 | 97 |
| main | OlymMATH-Hard | 5% | 50 | 18 | 3 | 3 | 6.0% | 30 | 30 | 30 | 23 | 23 |
| main | OlymMATH-Hard | 10% | 50 | 18 | 5 | 5 | 10.0% | 50 | 50 | 50 | 40 | 40 |
| main | OlymMATH-Hard | 30% | 50 | 18 | 15 | 15 | 30.0% | 150 | 150 | 150 | 138 | 138 |
| main | OlymMATH-Hard | 50% | 50 | 18 | 25 | 18 | 36.0% | 180 | 180 | 180 | 167 | 167 |
| repeat | AIME | 5% | 25 | 1 | 2 | 1 | 4.0% | 10 | 10 | 10 | 9 | 9 |
| repeat | AIME | 10% | 25 | 1 | 3 | 1 | 4.0% | 10 | 10 | 10 | 9 | 9 |
| repeat | AIME | 30% | 25 | 1 | 8 | 1 | 4.0% | 10 | 10 | 10 | 9 | 9 |
| repeat | AIME | 50% | 25 | 1 | 13 | 1 | 4.0% | 10 | 10 | 10 | 9 | 9 |
| repeat | OlymMATH-Hard | 5% | 25 | 6 | 2 | 2 | 8.0% | 20 | 20 | 20 | 17 | 17 |
| repeat | OlymMATH-Hard | 10% | 25 | 6 | 3 | 3 | 12.0% | 30 | 30 | 30 | 27 | 27 |
| repeat | OlymMATH-Hard | 30% | 25 | 6 | 8 | 6 | 24.0% | 60 | 60 | 60 | 57 | 57 |
| repeat | OlymMATH-Hard | 50% | 25 | 6 | 13 | 6 | 24.0% | 60 | 60 | 60 | 57 | 57 |

Fallback verified questions = 0 in every cell. Local calls are 10 candidate slots per verified
question; V1/V2 calls are parseable candidate slots on verified questions. These are simulated
gated inference consumption from saved scores, not new API spend.

## 5. Commit / status

New commit on top of `484ddba` (not amend, not pushed) adds `scripts/run_heldout_blind.py`,
`tests/test_heldout_blind.py`, `docs/extension-freeze-signoff.md`, this log,
`docs/research-logs/README.md` index entry, and the `STATUS.md` append. No frozen file
(`docs/extension-freeze.md` and the 54 hash-table files) was modified; `.gitignore`, `AGENTS.md`
and `scripts/make_packet.py` remain the only unstaged working-tree modifications.
