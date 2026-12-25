# Local verifiers V3/V4 — development results, 2026-12-07

Development pools only. No held-out data was used. Scripts are uncommitted working files in
`scripts/v3_pilot.py`, `scripts/v4_pilot.py`, `scripts/v3_combos.py`,
`scripts/v3_combos_symbolic.py`, `scripts/v4_combos.py`.

## Candidates scored

| Pool | Questions | Candidates | Model |
|---|---:|---:|---|
| OlymMATH-Hard (dev) | 10 | 80 | ORM 0.6B + PRM 1.5B |
| Late-position AIME (dev) | 50 | 800 | ORM 0.6B + PRM 1.5B |

GPU: RTX 3060 Laptop 6 GB. ORM 0.42 s/candidate, PRM 0.49 s/candidate. CPU was 24 s/candidate,
so CPU is unusable for real runs.

## Selection accuracy

AIME, N=16:

| Rule | Correct / 50 |
|---|---:|
| Oracle | 49 |
| vote → ORM tie-break | 46 |
| majority vote | 45 |
| ORM 0.6B argmax | 42 |
| PRM 1.5B mean / last | 40 |
| PRM 1.5B min | 39 |

OlymMATH, N=8:

| Rule | Correct / 10 |
|---|---:|
| Oracle | 8 |
| V1 / V2 prompted judges (core owner) | 6 |
| ORM tie-break, ORM score-sum, PRM mean | 5 |
| majority vote, ORM argmax | 4 |
| PRM min | 2 |

## Findings

1. Both local verifiers used alone lose to majority voting. The prompted judges (V1/V2) do not:
   they win on OlymMATH by two questions.
2. A small local verifier is useful as a **tie-breaker**, not as the primary selector:
   vote-then-ORM beats plain vote by one question on both pools (46 vs 45, 5 vs 4).
3. PRM `min` aggregation does not transfer from the prompted judge to the pretrained PRM
   (6/10 vs 2/10). Long solutions almost always contain one low-probability step, and `min`
   is dominated by it. `mean` and `last` behave normally.
4. Difficulty sets the headroom: AIME vote is 90% against a 98% oracle, so nothing much can be
   won there; OlymMATH vote is 40% against an 80% oracle, and only the stronger judge converts
   part of that gap.

## Caveats

- 60 questions total; a 1-2 question difference is noise. Paired per-question comparison and a
  confidence interval are still missing.
- An earlier run used the correctness label to form answer groups and reported 49/50 for
  score-sum. That was an artefact of the grouping shortcut; symbolic grouping gives 47/50.
  Do not cite the 49.
- PRM context is 4096 positions. Steps are capped at 600/400/250/150 chars to keep every step,
  and 3/80 (OlymMATH) and 43/800 (AIME) candidates still dropped trailing steps. Scores for
  those are recorded with `truncated: true`.
- ORM scores come from a general preference model, not a math verifier.

## Next

- 1.7B ORM (`Skywork-Reward-V2-Qwen3-1.7B`) downloading to `E:\models\skywork-1.7b`.
- Promote the verifier to `src/tts/` with offline tests before anything is submitted.
- Ask the core owner for the frozen extension protocol before touching held-out data.
