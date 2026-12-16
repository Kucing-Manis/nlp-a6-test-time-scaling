# 2026-12-09 — Nightly re-run of the local verifier exports: timings and reproducibility

## Objective

Phase 1 accepted the six exported score files. This entry records the one thing phase 1 did not
measure cleanly: **what a local verifier call actually costs on this machine when nothing else is
running**. The extension's claim is "zero API cost", and that claim is only meaningful if the local
cost per candidate is measured rather than assumed.

The re-run had a second purpose, and it is the reason the numbers below are worth trusting: it is a
reproducibility check. If the same model at the same dtype on the same candidates produced a
different score for even one candidate, then something in the scoring path is non-deterministic and
every downstream comparison inherits that noise.

Nothing was regenerated, no reference answer was read by the scoring path, and the held-out archive
stayed sealed. Every number here is copied from `artifacts/extension-scores/logs/nightly-timing.log`
and the six `manifest.json` files; no export was re-run to write this entry.

## Work and evidence

The six exports were re-run **serially** — one process at a time, so no two runs could contend for
the GPU — into a fresh staging directory, then gated against the accepted files and copied over only
where the gate passed.

| File | Purpose |
|---|---|
| `artifacts/extension-scores/logs/nightly-timing.log` | Append-only run log: idle evidence, canary, per-run timings, gate result, acceptance table |
| `artifacts/extension-scores-staging/<name>/` | The re-run outputs, kept for audit |
| `artifacts/extension-scores/<name>/` | The accepted files, replaced only after the gate passed |
| `scripts/export_scores.py` | Unchanged; the entrypoint that produced both runs |

## Experimental setup

- **Data** — the frozen development pools at N = 8: AIME 50 questions (800 scored candidates, 800
  unused `future_stage` slots), OlymMATH-Hard 10 questions (80 candidates).
- **Models** — ORM `Skywork/Skywork-Reward-V2-Qwen3-0.6B` (revision `8c14a4e9e632…`), ORM
  `E:/models/skywork-1.7b` (local weights, no revision), PRM
  `ZaandaTeika/Qwen2.5-Math-1.5B-SHARP-Step` (revision `0a13e2756ae0…`). bf16, batch size 1,
  `max_tokens` 8192.
- **Method and budget** — one scorer call per candidate, no batching, no cache. 2,640 calls total.
- **Measurement conditions** — idle machine, `HF_HUB_OFFLINE=1`, RTX 3060 Laptop 6 GB, GPU
  interpreter `E:/a6-gpu/Scripts/python.exe`. `seconds_per_candidate` is `score_seconds / rows`,
  i.e. model loading is excluded; `load_seconds` is reported separately in each manifest.
- **Reproducibility** — the exact commands are in the timing log. The gate and the copy were
  scripted; the copy used `shutil.copy2` only, and the staging directory was left in place.

### Idle evidence and the canary

The run was authorised by evidence, not by assumption:

- `nvidia-smi --query-gpu=utilization.gpu,memory.used,temperature.gpu` → `0 %, 0 MiB, 53.81`
  (0 % utilisation, nothing resident, well below thermal throttling).
- `Get-Process python*` → no matching processes.
- **Canary** `dev-olymmath-orm-0.6b` → **0.670 s/candidate**, against a pre-registered threshold of
  1.2. Under the threshold, so the batch proceeded. Had it exceeded 1.2 the run would have stopped
  without touching any accepted file.

## Results and findings

### Timings

| Directory | s/cand | scored | failed | skipped | coverage | pool_coverage | daytime s/cand | speed-up |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `dev-aime-orm-0.6b` | **0.539** | 800 | 0 | 800 | 1.0 | 0.5 | 0.946 | 1.76× |
| `dev-aime-orm-1.7b` | **0.914** | 800 | 0 | 800 | 1.0 | 0.5 | 2.099 | 2.30× |
| `dev-aime-prm` | **0.671** | 800 | 0 | 800 | 1.0 | 0.5 | 0.684 | 1.02× |
| `dev-olymmath-orm-0.6b` | **0.670** | 80 | 0 | 0 | 1.0 | 1.0 | 1.311 | 1.96× |
| `dev-olymmath-orm-1.7b` | **1.295** | 80 | 0 | 0 | 1.0 | 1.0 | 2.480 | 1.92× |
| `dev-olymmath-prm` | **0.807** | 80 | 0 | 0 | 1.0 | 1.0 | 1.081 | 1.34× |

Two wording points that the table would otherwise get wrong:

1. **The AIME `skipped = 800` are not failures.** They are the planned-but-unauthorised generation
   slots (`future_stage`) that the packet deliberately leaves out. The correct reading is **0 failed,
   800 unused slots, `pool_coverage` 0.5** — never "no skips". `coverage` (1.0) is the share of
   *attempted* candidates that scored; `pool_coverage` (0.5) is the share of the whole planned pool.
2. **The pilot's 0.42 s/candidate is not comparable to these numbers.** Different pool, different
   settings, and a cold start. This entry uses tonight's table only and makes no claim that
   contradicts the pilot; the two measure different things.

The daytime values were 1.0–2.3× slower. The two largest gaps (AIME ORM 1.7B 2.30×, OlymMATH ORM
1.7B 1.92×) are the two heaviest models, which is what contention looks like: the 0.6B and the 1.5B
PRM lose less because they were never the bottleneck. `dev-aime-prm` at 1.02× is the control — its
daytime run was already close to idle, so there was nothing to recover.

### Reproducibility

The gate compared `{candidate_id: score}` between the staging file and the accepted file for all six
directories, with failed rows (`score: null`) participating. All six passed: identical
`candidate_id` sets, **exact float equality** on every score, `max_abs_diff = 0.0`, zero
mismatches, across 2,640 rows. `scripts/check_dev_scores.py` then reproduced the phase-1 reference
table: **all 17 rows PASS, `RESULT: PASS`**.

**One correction to the handoff.** The task document asked for SHA-256 equality per file as the
proof of "byte-identical". That check cannot pass, and its failure would be meaningless: each
`scores.jsonl` row carries `latency_s`, the wall-clock time of that candidate's scorer call, and
each `manifest.json` carries `load_seconds`, `score_seconds`, `seconds_per_candidate` and the
platform string. Those fields are measurements of the run, so the file bytes necessarily change
every time the file is written. The evidence is direct: the mean `latency_s` in tonight's files
equals tonight's `seconds_per_candidate` (0.669 vs 0.670 on `dev-olymmath-orm-0.6b`, 1.295 vs 1.295
on `dev-olymmath-orm-1.7b`), whereas the daytime files were written at 1.311 and 2.480.

So the invariant that actually holds, and the one that matters, is **score equality, not file
equality**: the re-run changed no score. Recorded for future comparisons, since the files cannot be
compared byte-wise:

| Directory | `scores.jsonl` SHA-256 | `manifest.json` SHA-256 | score-projection SHA-256 |
|---|---|---|---|
| `dev-aime-orm-0.6b` | `900e64c976c4faae…` | `a710280a450b5c6f…` | `bb4cfc95e3de6206…` |
| `dev-aime-orm-1.7b` | `8adcfcfca95259ff…` | `8a014b4245a9204a…` | `10eb3f0e154b6506…` |
| `dev-aime-prm` | `db0173562a612c93…` | `976d59f4e93eaa37…` | `9f62ebca5e0fc5c1…` |
| `dev-olymmath-orm-0.6b` | `b380db018ef1c748…` | `a9f151f40a19bb23…` | `31a97dfed8a9b5e4…` |
| `dev-olymmath-orm-1.7b` | `41eebcbebb14fcd4…` | `47f713fd91448d19…` | `57ba6897b9838216…` |
| `dev-olymmath-prm` | `7ca38aaf657e409f…` | `544b7f0c571a9a0d…` | `f086b1260d4e5a6f…` |

The third column is the hash of the sorted `candidate_id\tscore` lines — the part of the file that
is supposed to be invariant across runs, and the column a future re-run should compare.

### Why these numbers matter

The extension argues that local verifiers buy verification without API spend; a per-candidate local
cost of 0.54–1.30 s is the price side of that trade, and without it "zero API cost" is a slogan
rather than a measurement.

## Limitations and open questions

- **One machine, one night.** These are RTX 3060 Laptop 6 GB numbers on an idle machine. They are
  not a throughput claim for any other hardware, and they will move if the GPU is shared.
- **N = 8 only.** AIME was scored at 8 of its 16 saved slots, so the per-candidate cost is measured
  at the development budget, not at the held-out N = 10.
- **`seconds_per_candidate` divides by attempted rows**, so a run with more failures would report a
  lower cost per candidate. All six runs had zero failures, so the comparison is clean here, but the
  denominator is worth remembering.
- **The 0.42 s/candidate pilot figure remains unexplained** relative to tonight's 0.539 on the same
  model. Different pool and cold start are plausible; this entry does not settle it.
- The byte-identity requirement in the handoff is unsatisfiable as written (see above). If a future
  run needs a hard equality gate, it should compare the score projection, not the file.

## Next steps

- Use the score-projection column above as the equality invariant in any future re-run, and amend
  the handoff's section 5 gate accordingly — comparing `latency_s`-bearing files byte-wise can only
  ever fail.
- If the timing figures are to be used in the report, re-measure at N = 10 on the extended pool once
  it exists, so the cost and the accuracy are quoted at the same budget.
