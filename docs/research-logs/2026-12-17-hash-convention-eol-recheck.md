# 2026-12-17 — Integrity check: CRLF/mixed line endings and the hash convention

Task: core-author integrity check reported 7 Git-tracked files whose SHA-256 differed from the freeze
block table (5 explained as CRLF; 2 unexplained: `scripts/v3_combos_symbolic.py` and
`src/tts/v3_orm.py`). Offline read-only probe first, then classification and hash-convention update.
No API/GPU, no held-out access, no `artifacts/held-out/`, no push, no implementation change.

## 1. Read-only probe (results in `artifacts/integrity-probe-2026-12-17/`)

Probe files (gitignored): `probe.json`, `probe_7_files.json`, `probe_table_consistency.json`,
`summary.json`, and `runs/{clean_run1,clean_run2,current_run1,current_run2}/` logs + outputs.
Probe commands read raw bytes via `git cat-file blob <commit>:<path>` (not `git show` text) and
`Path.read_bytes()` for the working tree.

### The two files named by the core author

| path | version | bytes | SHA-256 |
|---|---|---:|---|
| `scripts/v3_combos_symbolic.py` | working tree (disk) | 6409 | `f4332b9af30a32479c02bb5a99b4a23b8050a9a87f4424f28fe1951f13f98a69` |
| `scripts/v3_combos_symbolic.py` | `git cat-file blob 4da6f05:...` | 6406 | `42541813164ea0123f9b84f2c8652a7e84a7bf5fc66617e8f4c2353a0e6b6495` |
| `scripts/v3_combos_symbolic.py` | `git cat-file blob 74b02e9:...` | 6406 | `42541813164ea0123f9b84f2c8652a7e84a7bf5fc66617e8f4c2353a0e6b6495` |
| `scripts/v3_combos_symbolic.py` | `git cat-file blob f8673f7:...` | 6406 | `42541813164ea0123f9b84f2c8652a7e84a7bf5fc66617e8f4c2353a0e6b6495` |
| `scripts/v3_combos_symbolic.py` | freeze table (old) | 6409 | `f4332b9af30a32479c02bb5a99b4a23b8050a9a87f4424f28fe1951f13f98a69` |
| `src/tts/v3_orm.py` | working tree (disk) | 7444 | `843d4671e1f4058c28f0a7072d4bf6ae99698ea78885605be8af6a4abb7e0210` |
| `src/tts/v3_orm.py` | `git cat-file blob 4da6f05:...` | 7442 | `53b779a6c8ee2f69ae4b40d192ce8fe34f9ae97000258dc7ef128497836de211` |
| `src/tts/v3_orm.py` | `git cat-file blob 74b02e9:...` | 7442 | `53b779a6c8ee2f69ae4b40d192ce8fe34f9ae97000258dc7ef128497836de211` |
| `src/tts/v3_orm.py` | `git cat-file blob f8673f7:...` | 7442 | `53b779a6c8ee2f69ae4b40d192ce8fe34f9ae97000258dc7ef128497836de211` |
| `src/tts/v3_orm.py` | freeze table (old) | 7444 | `843d4671e1f4058c28f0a7072d4bf6ae99698ea78885605be8af6a4abb7e0210` |

`git status --porcelain -- <path>` is empty and `git diff --quiet -- <path>` exits 0 for both;
`git diff --cached --quiet` exits 0. `git ls-files --eol` shows `i/lf w/mixed attr/` for both;
`git check-attr -a` shows no attributes; `core.autocrlf=true`. `git log --follow --oneline`:
- `scripts/v3_combos_symbolic.py`: `87ae98a Add local verifier pilots (V3 ORM, V4 PRM) and results log`
- `src/tts/v3_orm.py`: `f8673f7 Add reference-free V3 scoring interface and packet builder`,
  `87ae98a Add local verifier pilots (V3 ORM, V4 PRM) and results log`

Line-ending statistics (UTF-8, no BOM, final newline present in all versions):
- `scripts/v3_combos_symbolic.py`: working tree 6409 bytes, 177 LF total, 174 lone LF + **3 CRLF**
  (lines 175-177); commit blob 6406 bytes, 177 LF, 0 CRLF. Every working-tree line equals the blob
  line or the blob line + CR; LF-normalized working tree == blob byte-for-byte.
- `src/tts/v3_orm.py`: working tree 7444 bytes, 192 LF total, 190 lone LF + **2 CRLF** (lines
  191-192); commit blob 7442 bytes, 192 LF, 0 CRLF. Every working-tree line equals the blob line or
  the blob line + CR; LF-normalized working tree == blob byte-for-byte.

### All 7 tracked mismatches in the 53-row table

Comparing the old table against HEAD (`4da6f05`) blob bytes found exactly 7 tracked files; the
other 29 tracked rows match both disk and blob, and all 17 local-only `artifacts/` rows match disk.
All 7 are pure line-ending differences (LF-normalized working tree == commit blob):

| path | class | working tree bytes / CRLF lines | HEAD blob bytes | disk SHA-256 (old table) | blob SHA-256 |
|---|---|---:|---:|---|---|
| `scripts/v3_combos_symbolic.py` | mixed CRLF | 6409 / 3 | 6406 | `f4332b9af30a…` | `42541813164e…` |
| `src/tts/v3_orm.py` | mixed CRLF | 7444 / 2 | 7442 | `843d4671e1f4…` | `53b779a6c8ee…` |
| `scripts/v4_combos.py` | pure CRLF | 4663 / 117 | 4546 | `b3b9d2bea3fd…` | `ee9069cc3ffe…` |
| `scripts/export_scores.py` | pure CRLF | 11717 / 312 | 11405 | `dc72aa5a197e…` | `1071be970866…` |
| `src/tts/answer_evaluation.py` | pure CRLF | 17880 / 352 | 17528 | `24665a30a7dd…` | `3b021619cc47…` |
| `src/tts/pilot_evaluation.py` | pure CRLF | 13289 / 264 | 13025 | `dec819dafb4e…` | `1dee5dfab7ad…` |
| `src/tts/extension_pool.py` | pure CRLF | 21247 / 412 | 20835 | `d3b5277e9d0f…` | `7e617a6a95a6…` |

The old table was computed on working-tree disk bytes (with mixed/CRLF endings); the core author
recomputed from Git blob bytes (LF). Both are the same source content.

## 2. Which version produced the results (clean commit bytes vs working-tree bytes)

Method: clean `git worktree` at `4da6f05` (only committed files; gitignored `artifacts/` exposed as a
junction) vs the current working tree (mixed CRLF for the two files). Each condition ran the affected
offline checks **twice** with `PYTHONPATH=src` and the repository `.venv`; outputs went to separate
temp directories. Results are byte-identical across clean/current and across both runs, and match the
existing artifacts:

| check | clean 4da6f05 run1 / run2 | current run1 / run2 | existing artifact |
|---|---|---|---|
| `phase3_gate_per_benchmark.py` | 54/54 PASS | 54/54 PASS | JSON `04bf4dea…`, md `57328bd8…` (both conditions identical) |
| `phase3_gate_tau.py` | wrote `gate-tau-b.json` | wrote `gate-tau-b.json` | `80cfdf9c…` identical |
| `phase3_gate_tau_v1v2_candidate.py` | 58/59 PASS (1 known FAIL) | 58/59 PASS (1 known FAIL) | JSON `32b7a32c…`, md `90cb6c69…` identical |
| `check_dev_scores.py` | PASS | PASS | same PASS |
| `check_n10_determinism.py` | PASS | PASS | same PASS |
| `pytest tests/test_extension_pool.py tests/test_v4_prm.py -q` | **22 passed** (151.37 s) | **22 passed** (159.81 s) | same 22 passed |

## 3. Classification and resolution

**Class: line-ending/format difference** (5 pure CRLF + 2 mixed CRLF; all LF-normalized content is
byte-identical to the commit blobs). Not a real implementation difference. The mismatch came from
the old hash convention: the table hashed working-tree bytes while the core author hashed Git blob
bytes; no experiment result depends on the CRLF difference (clean LF blobs and mixed working-tree
bytes produce byte-identical outputs and identical tests).

Resolution (this commit, child of `4da6f05`, not an amend):
- Freeze block §9 now states the hash convention: **Git-tracked files use SHA-256 of the raw bytes of
  `git cat-file blob <commit>:<path>`** (no CRLF conversion, no LF normalization); **local-only
  artifacts under `artifacts/` use disk bytes** (they are gitignored and not in Git).
- Hash table recomputed under the new convention: the 36 tracked rows use blob bytes (7 changed:
  the two mixed-CRLF files + five pure-CRLF files), the 17 local-only artifact rows keep disk bytes,
  and this new research log row is added (54 rows total). The 51 pre-review rows from `74b02e9`
  remain in the table, with the 7 tracked rows recomputed to blob bytes.
- No source/config/test/artifact content changed; the three excluded working-tree files
  (`.gitignore`, `AGENTS.md`, `scripts/make_packet.py`) were not touched.
