# 2026-12-08 — Local verifier pilots (V3 ORM, V4 PRM) against majority vote

## Objective

Optional extension track: can a pretrained local verifier — a reward model run on the team's own
GPU — improve answer selection over majority vote on the frozen development pools, at zero API
cost? Two questions: does it beat the vote when used alone, and does it help when combined with it.

All work used development data only. No held-out question, label, or per-question result was
requested, received, or inspected.

## Work and evidence

Working scripts, uncommitted at the time of writing:

| File | Purpose |
|---|---|
| `scripts/v3_pilot.py` | Score saved candidates with a Bradley-Terry ORM (reference-free) |
| `scripts/v4_pilot.py` | Score saved candidates step by step with a process reward model |
| `scripts/v3_combos.py` | Selection rules over vote counts and ORM scores (fast grouping) |
| `scripts/v3_combos_symbolic.py` | Same rules with symbolic answer grouping (authoritative) |
| `scripts/v4_combos.py` | Selection accuracy for PRM aggregations |
| `src/tts/v3_orm.py`, `tests/test_v3_orm.py` | Adapter + 12 offline tests (ordering, failure policy, ties, AUROC) |

Models, all Apache-2.0:

- `Skywork/Skywork-Reward-V2-Qwen3-0.6B` and `...-1.7B` — Bradley-Terry reward models; score is
  `logits[0][0]` of `AutoModelForSequenceClassification(num_labels=1)`; no system prompt.
- `ZaandaTeika/Qwen2.5-Math-1.5B-SHARP-Step` — step-level PRM (`Qwen2ForProcessRewardModel`,
  `trust_remote_code`); `<extra_0>` after each step; positive-class probability at each marker;
  4096 positions.

## Experimental setup

- **Data** — OlymMATH-Hard development subset, 10 questions × 8 candidates (80 candidates);
  late-position AIME development subset, 50 questions × 16 candidates (800 candidates). Both are
  the frozen development pools already used for B1/M1; no new generation was performed.
- **Method and budget** — Selection only. Every rule ranks the same saved candidates at
  N ∈ {4, 8, 16}; no method generated or regenerated answers. Reference answers were used only by
  the existing evaluator to label candidates correct/incorrect after selection.
- **Reproducibility** — Runs under `artifacts/v3-orm/pilot-{olym,aime}*` and
  `artifacts/v4-prm/pilot-{olym,aime}`; parsed-answer cache under `artifacts/v3-orm/parsed/`.
  Hardware: RTX 3060 Laptop, 6 GB, bf16.
- **Measurement conditions** — Grouping by parsed value via `tts.answer_evaluation` and
  `tts.pilot_evaluation.parse_pilot_answer`; the correctness label never enters grouping.
  Throughput: ORM 0.42 s/candidate (0.6B) and 0.65 s/candidate (1.7B); PRM 0.49 s/candidate;
  the same ORM on CPU took 24 s/candidate, so local evaluation is GPU-only.
- **Failure policy** — A failed or NaN score is recorded as `failed`, never as a zero; truncated
  PRM inputs are flagged (`truncated`, `steps_dropped`, `chars_capped`).

## Results and findings

AIME, 50 questions, correct out of 50 (oracle: 47 at N=4, 49 at N=8 and N=16):

| Rule | N=4 | N=8 | N=16 |
|---|---|---|---|
| majority vote | 44 | 45 | 45 |
| ORM 0.6B argmax | 43 | 43 | 42 |
| ORM 1.7B argmax | 44 | 45 | 44 |
| vote → 0.6B tie-break | 44 | 46 | 46 |
| vote → 1.7B tie-break | 45 | **47** | 45 |
| score sum, 0.6B | 44 | 45 | **47** |
| score sum, 1.7B | 45 | **47** | **47** |
| score mean, 1.7B | 41 | 44 | 38 |

OlymMATH, 10 questions, N=8 (oracle 8): vote 4; ORM 0.6B and 1.7B argmax 4; vote → tie-break 5;
score sum 5; PRM mean 5; PRM last 4; **PRM min 2**. For reference, the core owner's prompted
judges V1 and V2 both reach 6 on this pool.

1. **A local verifier used alone does not beat the vote.** 0.6B loses by two questions on AIME
   (43 vs 45 at N=8); 1.7B ties (45). On OlymMATH both tie the vote at 4.
2. **The prompted judges do win where headroom exists.** On OlymMATH, V1/V2 reach 6 against a
   vote of 4; the local models reach 5. The local verifier's weakness coincides with the only
   pool that has room to improve.
3. **Tie-breaking is a strict refinement and its opportunity shrinks with N.** At N=8 there were 6
   tied questions on AIME, 4 of them containing a correct tied candidate: the 0.6B fixed 1, the
   1.7B fixed 2. At N=16 there was 1 tie: the 0.6B fixed it, the 1.7B missed it. So there is no
   evidence of a systematic size effect — the two models split one win each.
4. **Score-sum is a different mechanism, not a stronger tie-breaker.** It can override a plural
   vote, which is why it reaches 47 at N=16; the tie-break rule can only act on ties, which is why
   its best point is N=8. Both land on 47/50 by different routes.
5. **Aggregation is tied to the scorer's error structure, not to the method.** The core owner's
   V2 `min` rule reaches 6/10 with the prompted judge; the same rule on the pretrained PRM
   reaches 2/10, because a long solution almost always contains one low-probability step. `mean`
   and `last` behave normally on the PRM (5 and 4).
6. **AUROC improves with model size while top-1 does not.** AIME 0.738 → 0.793 and OlymMATH
   0.719 → 0.771 from 0.6B to 1.7B, yet argmax accuracy stays at or below the vote. The ranking
   carries signal; "take the highest score" is the wrong way to use it.

## Limitations and open questions

- 60 development questions in total. A one- or two-question difference is noise; no paired
  confidence interval has been computed yet, and the tie-break's effect is measured on 4
  opportunities (AIME, N=8), not on a sample that supports a significance claim.
- An earlier version of this analysis grouped candidates by the correctness label rather than by
  symbolic equivalence and reported 49/50 for score-sum. That was an artefact: it merged every
  correct candidate into one group. Symbolic grouping gives 47/50. The 49 figure must not be cited.
- The ORM is a general preference model, not a math verifier; nothing here shows that a
  math-specialised ORM would behave the same.
- The PRM has a 4096-position limit. Steps are capped at 600/400/250/150 characters to keep every
  step; 3/80 OlymMATH and 43/800 AIME candidates still dropped trailing steps.
- OlymMATH has 10 questions, so the 5-versus-6 comparison against V1/V2 is descriptive only.

## Next steps

- Promote the adapter from `src/tts/v3_orm.py` into the documented extension interface (per
  `docs/EXTENSION_WORKFLOW.md` §3) before any submission; the pilot scripts are not yet in that
  shape.
- Ask the core owner for the frozen extension protocol (blind execution or sanitized packet) and
  freeze the primary rule prospectively: vote → score tie-break on the N where ties exist.
- Decide with the core owner whether a zero-API-cost verifier that matches the vote is worth an
  optional section, given that the prompted judges remain stronger on the only pool with headroom.
