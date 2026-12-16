# 2026-12-16 — Freeze preflight: clean-checkout verification, verification rate vs call counts, held-out protocol

Task: post-provisional-accept revision of the stage-5 freeze block. Offline, zero API cost, no GPU, no
generation, no re-scoring, development data only; the held-out archive was not opened and
`artifacts/held-out/` does not exist. The main method (gate, primary rules, convention B) is unchanged;
the freeze block remains DRAFT — pending owner sign-off.

## 1. Clean-checkout verification of the frozen execution path

Method: `git worktree add --detach D:/tmp/a6_clean_74b02e9 74b02e9` (clean detached checkout of the
pre-review commit `74b02e9`; only committed files in the worktree). The gitignored `artifacts/` data
directory was exposed to the clean worktree as a directory junction (data inputs only, no working-tree
code). Commands run from the clean worktree with `PYTHONPATH=src` and the repository venv interpreter
(`D:/my_world/学习/NLP/a6/.venv/Scripts/python.exe`; `tts` resolved to
`D:/tmp/a6_clean_74b02e9/src/tts/__init__.py`). Outputs were written to a temporary directory in the
clean worktree, leaving the main `artifacts/` untouched.

| Entry point | Clean-checkout result | Compared with current |
|---|---|---|
| `scripts/phase3_gate_per_benchmark.py` | acceptance 54/54 PASS, 0 FAIL | JSON `04bf4dea694272d41d5c272c9bbfe1479dfd8c12e5d162f6c7b5e3320c0b53ba` identical; md `57328bd89e02897d58f73233dbd2a1ba0b9eed97b56b48905e754d82f2ef5b3d` identical |
| `scripts/phase3_gate_tau.py` | ran; wrote `gate-tau-b.json` | `80cfdf9c66502fb9863438f68d1984daca188c6fecdaa673ec6841aa78374319` identical |
| `scripts/phase3_gate_tau_v1v2_candidate.py` | acceptance 58/59 PASS, 1 known FAIL (handoff "8 V1" vs actual 1 under `best`; diagnosed to secondary `sum`) | JSON `32b7a32ceeaa88ad9675d060d273c406e58befc9cf44f19979cbf6ebbd3bc970` identical; md `90cb6c69e32dd7f3af9885ce19bc301704b109ca937800549a0b656a0d0120a7` identical |
| `scripts/check_dev_scores.py` | `RESULT: PASS - every row reproduces the reference table exactly.` | same PASS |
| `scripts/check_n10_determinism.py` | `RESULT: PASS` (6/6, 0 mismatches, max\|d\| 0.000000) | same PASS |
| `pytest -p no:cacheprovider tests/test_extension_pool.py tests/test_v4_prm.py -q` | **22 passed** (142.61 s) | same 22 passed |

### `scripts/make_packet.py` dependency check

`scripts/build_extension_packet.py` mentions `make_packet.py` only in its module docstring (a manual
packet-preparation step). A repository-wide search finds no import or subprocess call to `make_packet`
from any script, source module or test; no frozen entrypoint invokes `build_extension_packet.py`
either. To test the runtime path directly, `scripts/make_packet.py` was temporarily renamed out of the
way in the clean worktree and `scripts/phase3_gate_per_benchmark.py` was re-run: acceptance 54/54 PASS
with byte-identical JSON (`04bf4dea…`) and markdown (`57328bd8…`). Conclusion: **`scripts/make_packet.py`
is not a runtime dependency of the frozen execution path**; no commit of that file is required.

`.gitignore` and `AGENTS.md` contain ignore rules / repository instructions only and are not read by
any runtime entrypoint: **无影响** (no runtime impact).

## 2. Verification rate vs verifier call counts (development, saved-score replay)

Reproduction: `PYTHONPATH=src .venv/Scripts/python.exe scripts/report_gate_calls.py`. Data are read
from the frozen gate JSON `gate-gonly-per-benchmark-b-v4min-v1v2candidate.json` and the saved N=10
records/pools; no labels are read by the report script.

Definitions: verification rate = verified questions / `Q_b`. Local ORM/PRM calls = candidate-slot
scoring calls on verified questions (10 candidate slots per verified question at N=10; the dev exports
hold a scored row for every slot, including unparseable and input-truncated rows). V1/V2 calls = one
judge call per parseable candidate slot on a verified question (`len(parsed_ids)`), the documented cost
rule; unparseable candidates incur no call. Fallback verified questions = verified questions where the
verifier has no usable pick and the rule outputs the vote; reported separately.

| benchmark | f | Q_b | eligible | m_b | verified | rate | ORM 0.6B calls | ORM 1.7B calls | PRM min calls | V1 calls | V2 calls | fallback (all) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| aime | 5% | 50 | 8 | 3 | 3 | 6.0% | 30 | 30 | 30 | 26 | 26 | 0 |
| aime | 10% | 50 | 8 | 5 | 5 | 10.0% | 50 | 50 | 50 | 46 | 46 | 0 |
| aime | 30% | 50 | 8 | 15 | 8 | 16.0% | 80 | 80 | 80 | 75 | 75 | 0 |
| aime | 50% | 50 | 8 | 25 | 8 | 16.0% | 80 | 80 | 80 | 75 | 75 | 0 |
| olymmath | 5% | 30 | 9 | 2 | 2 | 6.7% | 20 | 20 | 20 | 18 | 18 | 0 |
| olymmath | 10% | 30 | 9 | 3 | 3 | 10.0% | 30 | 30 | 30 | 27 | 27 | 0 |
| olymmath | 30% | 30 | 9 | 9 | 9 | 30.0% | 90 | 90 | 90 | 87 | 87 | 0 |
| olymmath | 50% | 30 | 9 | 15 | 9 | 30.0% | 90 | 90 | 90 | 87 | 87 | 0 |
| pooled (appendix) | 5% | 80 | 17 | n/a | 5 | 6.2% | 50 | 50 | 50 | 44 | 44 | 0 |
| pooled (appendix) | 10% | 80 | 17 | n/a | 8 | 10.0% | 80 | 80 | 80 | 73 | 73 | 0 |
| pooled (appendix) | 30% | 80 | 17 | n/a | 17 | 21.2% | 170 | 170 | 170 | 162 | 162 | 0 |
| pooled (appendix) | 50% | 80 | 17 | n/a | 17 | 21.2% | 170 | 170 | 170 | 162 | 162 | 0 |

Fallback verified questions: **0** in every benchmark/fraction cell for every verifier (no missing-score
fallback occurred on the verified sets). Calls differ from verified-question counts because each
question has multiple candidate slots (10 local candidate slots; parseable slots for V1/V2), not because
of fallback. Usable candidate slots on verified questions under convention B (smaller than calls where
candidates are unparseable, input-truncated or lack a usable judge row):

| verifier | AIME 5/10/30/50 | OlymMATH 5/10/30/50 |
|---|---|---|
| ORM 0.6B | 25/45/73/73 | 18/27/87/87 |
| ORM 1.7B | 25/45/73/73 | 18/27/87/87 |
| PRM min | 23/37/63/63 | 15/24/83/83 |
| V1 | 21/39/66/66 | 14/22/72/72 |
| V2 | 26/46/75/75 | 18/27/87/87 |

All development table numbers are a **saved-score replay**: the local V3/V4 scores and V1/V2 judge
scores were computed earlier; replaying the gate reads saved scores. The call counts are simulated
gated inference consumption (what a fresh gated run would invoke), **not actual new API spend**; new
verifier calls in this round = **0**.

## 3. Held-out protocol (confirmed by core author, 2026-12-16)

- Main blind test: **100 AIME + 50 OlymMATH-Hard = 150 questions**.
- Independent repeat: **25 AIME + 25 OlymMATH-Hard = 50 questions**, all drawn from the main cohort.
- `docs/TEAM_HANDOFF.md` §6's provisional 200-question wording (150 fresh AIME + 50 OlymMATH, not
  finalized) is voided by core author confirmation.
- Held-out `Q_b`: AIME 100, OlymMATH-Hard 50 (separate from development `Q_b` 50 / 30). Held-out cost
  caps `m_b = ceil(f * Q_b / 100)` at shared f = 5/10/30/50%: **AIME 5/10/30/50**; **OlymMATH-Hard
  3/5/15/25**. Development caps remain AIME 3/5/15/25 and OlymMATH 2/3/9/15.
- Blind-test division of labour accepted: core owner supplies the sanitized packet and V1/V2 scores;
  the extension computes local V3/V4 scores under the frozen configs; the core owner grades and
  returns aggregate accuracy, coverage and call count. The held-out package is sent only after final
  freeze approval; before that it is unsealed and unread (status none, §12).

## 4. Hash table update

The freeze block hash table is recomputed on the current bytes: the 51 pre-review rows are unchanged
and 2 rows are added (`scripts/report_gate_calls.py`, this research log), for **53 rows**. Commit
`74b02e9` is the pre-review version of the freeze block; the new commit on top of `74b02e9` is the
modified version. The frozen method, gate and table numbers are unchanged.
