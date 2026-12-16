# Extension plan — adaptive verification over local and prompted verifiers

Branch: `extension/local-verifiers`. Development data only. Nothing here authorizes paid inference,
access to the held-out pool, or a change to the core experiments.

Last rewritten: 2026-12-09, after the design discussion. Phase 1 is specified separately in
`docs/extension-phase1-scoring-task.md`.

## 1. Goal and thesis

Two questions, both answerable without touching the held-out pool:

1. Do pretrained local verifiers (V3 ORM, V4 PRM) match the core owner's prompted verifiers
   (V1 outcome, V2 process) at the same candidate slots?
2. Can an **agreement-based gate** cut verifier calls without losing accuracy, by deciding *before*
   paying whether verification is worth it?

The second question is the extension's own contribution. The first is a comparison the core table
does not contain.

## 2. What exists today

| Pool | Questions | Scorable candidates | N | Labels | V1/V2 coverage | M2 coverage |
|---|---:|---:|---:|---|---|---|
| dev AIME | 50 | 800 (file has 1,600 rows; 800 are `future_stage`) | 16 | ours | 10 q × 8 | 10 q, D=1–4 |
| dev OlymMATH-Hard | 10 | 80 | 8 | ours | 10 q × 8 | 10 q, D=1–4 |
| main held-out | 150 | 1,800 | 12 | core owner only | frozen at N=10 | D=1–4 |
| repeat | 50 (25+25 subset of main) | 600 | 12 | core owner only | frozen at N=10 | — |

Facts that constrain the design:

- The repository contains **no question or candidate data**; everything is local to each owner.
- Development M3 evidence is at **N = 8** because the OlymMATH pool had only eight candidates, and
  AIME was pinned to eight to keep the two benchmarks comparable (160 slots = 20 questions × 8,
  157 eligible). The held-out protocol evaluates V1/V2 at **N = 10**.
- The `repeat` cohort is the same 25+25 questions re-sampled, not new questions. It measures
  variance, not transfer, and cannot serve as a question-level test split.
- Models and environments are recorded in `docs/research-logs/2026-12-08-local-verifier-pilots.md`:
  ORM `Skywork-Reward-V2-Qwen3-{0.6B,1.7B}`, PRM `Qwen2.5-Math-1.5B-SHARP-Step`, RTX 3060 Laptop
  6 GB, bf16, `E:\a6-gpu` interpreter, `E:\hf` cache.

## 3. Phase 0 — inputs

Two private packages from the core owner, validated against branch commit `f8673f7`:

1. **Development package** — OlymMATH exclusion inventory, the 20 remaining eligible question IDs,
   dataset provenance, and the existing development V1/V2 scores. Available now.
2. **Held-out package** — sanitized `main` and `repeat` candidate packets plus reference-free V1/V2
   scores. **Sent only after the rule is frozen.** That ordering is correct and now binds the plan:
   nothing about the held-out candidates may be inspected before freeze, not even their score
   distribution.

Recorded coverage in the V1/V2 downloads (usable scores, not slots):

| Cohort | Slots | V1 | V2 |
|---|---:|---:|---:|
| Development | 160 | 135 | 156 |
| Main | 1,500 | 1,231 | 1,422 |
| Repeat | 500 | 394 | 480 |

Partial coverage is expected. The frozen rule must select only among scored candidates and fall back
to the vote when a question has no usable score at all; coverage is reported, not imputed.

V2 exports step indices, descriptions, individual ratings and completeness scores, but **never
recorded source-text boundaries**. The segmentation difference against the pretrained PRM is
therefore a documented confounding factor, not something we can eliminate.

## 4. Phase 1 — reference-free scoring (development only, before freeze)

Specified in `docs/extension-phase1-scoring-task.md`. Summary:

- `src/tts/v4_prm.py` adapter mirroring `src/tts/v3_orm.py`, copying the pilot's segmentation and
  truncation policy exactly.
- `scripts/export_scores.py --verifier {orm,prm}` emitting the agreed per-candidate record: cohort,
  benchmark, ids, index, verifier, model/revision/config, raw score, step scores, `min`/`mean`/
  `last`, step counts, dropped/capped/truncated flags, latency, status, error.
- `manifest.json` with hardware, dtype, batch size, context limit, segmentation policy, coverage and
  timings.
- Acceptance gate `scripts/check_dev_scores.py`: reproduce the pilot numbers in the phase-1 document
  exactly. A one-question miss means the pipeline changed something; diagnose, do not tune.

Reference-free means the scoring path never reads `correct`, `reference_answer`, `answer`, `gold`,
`is_correct` or `label`. Labels are read only by the offline check script, on development data.

### Primary rule and the replacement procedure

Tuning a rule on development and then reporting it on held-out is the intended workflow. What must not
happen is naming the headline rule **after** seeing which one scored highest, on either pool. So the
primary rule is named now, before the 80-question comparison runs:

- **V3 primary**: verifier argmax (`orm` rule) — follows the inventory's wording, "score existing
  full solutions with a trained verifier" (`docs/TEAM_HANDOFF.md`, method table).
- **V4 primary**: step minimum (`min` aggregation).

Everything else — vote → tie-break, score sum, PRM `mean` and `last` — is secondary: computed and
tabulated on the 80-question development pool, reported as secondary, never promoted silently.

A secondary replaces the primary only if, on development, it beats it by a margin whose chance under
"both rules equally good" is **below 5%** (exact one-sided sign test over the discordant questions,
the same arithmetic used for the fix/break counts). The replacement is written to the research log
with the discordant counts and that chance, and only the replacement is then reported on held-out. No
rule may be nominated, replaced or reordered once held-out results are visible.

The reason the threshold is stated in advance: on the current 60-question development pool the rules
differ on one to four questions, and a 2:0 split under "equally good" has a 25% chance of occurring by
luck. Picking the maximum of that noise is picking luck, and the luck does not survive held-out.

## 5. Phase 2 — free signals and buckets

Specified for delegation in `docs/extension-phase2-buckets-task.md` — one handoff covering the offline
analysis (prompted and pretrained verifiers in one table, two-level gate) and the discipline for any
re-run of the scoring exports (canary, staging, exact-match gate, append-only timing log).

The gate is two-level, not a flat rank cut: a bucket filter (`tie` and `near` only, since that is
where the AIME headroom sits) followed by a cost cap on how many questions may be verified. On the
current development pool the filter never costs accuracy relative to a flat cut and spends fewer
calls; the comparison is part of the phase-2 deliverable.

Prompted and pretrained verifiers are reported in one table. On the 20 questions where V1/V2 exist,
the vote scores 14/20, both prompted judges 16/20, and the local verifiers 14/14/12 (ORM 0.6B, ORM
1.7B, PRM), which is the comparison the extension exists to make; none of those gaps is significant
at this sample size.

Question being answered: **before spending a call, can we tell from the candidates alone whether the
vote is trustworthy?**

Signals (all computable before any verifier call):

| Signal | Definition | Role |
|---|---|---|
| `p1` | share of candidates holding the most frequent parsed answer | primary |
| `margin` | `(n1 − n2) / N` | robustness |
| `c` | share of candidates that parsed to a valid answer | orthogonal, robustness |
| `H`, `1/Σp²`, `k` | entropy, inverse Simpson, distinct-answer count | descriptive only |

`p1` is the maximum of the observed shares, so it is biased **upward** as an estimate of the true top
probability, more so at small N. It is a ranking signal, not a calibrated confidence: with two
answers truly split 50/50 at N = 10, the observed split is 5:5 only 24.6% of the time. Therefore the
gate threshold is valid only at the N it was calibrated on — which is one reason to align
development and held-out at N = 10.

Gate definition: verify when `p1 < g`, where `g` is a **quantile of the development `p1`
distribution**, so the verify fraction is set by cost, not by an accuracy search. Evaluate **30%,
50%, 70%**. The verified sets are nested, so one pass over per-question decisions yields all three;
accuracy need not be monotone in the fraction, and that is itself informative.

Buckets, at a fixed N = 10:

- **Primary, structural**: `unanimous` (p1 = 1), `tie` (n1 = n2), `near` (n1 − n2 = 1),
  `clear` (n1 − n2 ≥ 2); ties inside a bucket broken by `question_id`.
- **Secondary, equal-frequency**: five equal-count bins by `(p1, question_id)`.

Every bucket reports: vote accuracy, verifier accuracy, **fix count** (vote wrong, verifier right),
**break count** (vote right, verifier wrong), oracle headroom. A bucket where fixes do not exceed
breaks is evidence that verification is not worth its cost there.

Deliverables: the bucket tables (AIME and OlymMATH reported separately), the cost–accuracy frontier
at 0 / 30 / 50 / 70 / 100%, and a local JSON of per-question signals plus labels (never committed).

### Invalid candidates

A candidate that fails to parse is **not dropped**: it cannot be voted for, it stays in the accuracy
denominator as incorrect, and it feeds `c`. Dropping it would move the denominator and bias the
comparison. Only a question whose *statement* is defective is removed — a data decision, not a model
one. PRM rows with `steps_dropped > 0` are flagged and reported both included and excluded, because
the dropped tail can contain the lowest step score.

### Representative-subset variant (approved, comparison only)

Because all ten slots are already scored, simulate verifying only the representatives of the top two
answer groups, where a representative is the **lowest-index** candidate of its group — label-free and
deterministic, consistent with the project's existing earliest-index tie-break. Two calls per
question instead of ten (300 instead of 1,500 on the held-out pool).

## 6. Development pool extension — revised after the core owner's reply

**Source limit.** `RUC-AIBOX/OlymMATH`, revision `b30d1a2812371c1675d3f1ea28b9026a3b0b4eea`, config
`en-hard`, split `test` holds 100 questions: 50 held-out, 10 existing development, 20 previously
excluded, **20 remaining eligible**. Only 20 can be added, so the pool becomes
**AIME 50 / OlymMATH-Hard 30 (80 questions)**. Relaxing eligibility to reach 40 would make development
a different population from the held-out pool, which was drawn under the same rules; a smaller
comparable sample beats a larger incomparable one. The 20 eligible IDs arrive in the development
package, so we take them as given and verify disjointness instead of sampling.

**Scope at N = 10, all four methods:**

| Item | Needed | Already have | Added calls |
|---|---:|---:|---:|
| Generation (M1 slots) | 800 slots (80 q × 10) | 880 candidates (AIME 16 slots, OlymMATH 8) | 220 |
| M2 refinements (D=2–4) | 240 (80 q × 3) | 60 (20 q × 3) | 180 |
| V1 scores | 800 | 160 (20 q × 8) | 640 |
| V2 scores | 800 | 160 (20 q × 8) | 640 |
| **Total** | | | **1,680** |

At ~CNY 0.0115 per logical call plus ~2% retries: **≈ CNY 20**.

Execution (pool build, paid runs, N=10 scoring, calibration, freeze checklist) is specified in
`docs/extension-expansion-task.md`; that document also holds the money gate — stage 2 may not start
without an explicit go-ahead for the 1,680-call budget.

Trims, in order of how much evidence they cost:

- Skip M2 on the 60 newly covered questions: −180 calls, −CNY 2. Development then shows M2 on 20
  questions only, which breaks the single-table consistency the extension exists for.
- Keep V1/V2 on the existing 20-question subset: −1,280 calls, −CNY 15. That removes the
  prompted-versus-pretrained comparison and the cost story from the other 60 questions. Not
  recommended.

Generation must use the frozen generator settings (`deepseek-flash`, thinking disabled, temperature
0.7, cap 8192) and V1/V2 the frozen prompts (`conservative-v2`, `process-json-v2`), otherwise the new
rows are not comparable.

## 7. Phase 3 — rule and calibration

Both rule families start from the vote:

> Vote first. If the gate fires (`p1 < g`), score the candidates with the verifier. Then either take
> the verifier's answer unconditionally (**G only**), or override only when its lead exceeds `τ`
> within-question standard deviations (**G + τ**).

Six configurations, all from one pass: two families × three cost levels (30% / 50% / 70%). The
comparison answers a specific question — does `τ` add safety beyond the gate, or is the gate doing
all the work? If the two families are equal on development, ship the one-parameter version.

Endpoints: at `g = 100%`, **G only** degenerates to pure best-of-N selection and **G + τ** to the
threshold rule; at `τ = +∞` the second family degenerates to the vote. The existing tie-break rule
is the special case of **G + τ** that acts only when the vote is tied.

Two aggregations, one chosen: best candidate per answer group, or score sum per answer group. Sum
correlates with the vote (it rewards frequency), best-candidate rewards the single strongest witness.
Evaluate both in cross-validation and report the full grid rather than the winner.

Calibration: leave-one-question-out on development, or stratified 5-fold by question. With 60
questions the standard error on CV accuracy is roughly ±5–6 points, so expect a plateau of acceptable
`τ`; report the plateau, never a single "optimal" value.

If the pool is extended, calibrate on the original 60 and treat the 40 new questions as one-time
confirmation.

## 8. Phase 4 — freeze and blind evaluation

Freeze before any held-out access: rule code, `g`, `τ`, aggregation, the slot set, and the scoring
configuration — all hashed into a manifest. Hand over the frozen bundle and the exact commands.

### Execution and division of labour

We can run the rule ourselves; what we cannot do is grade, because the labels stay with the core
owner. The split is therefore: **we select, he grades.**

1. He sends the sanitized held-out packet (question ids, problem text, candidate ids and text) and
   his per-candidate V1/V2 scores, if the frozen rule consumes them.
2. We run the frozen rule and return, per question, the selected answer and whether the gate fired.
   No labels are involved at this step.
3. He grades against the references and returns aggregate accuracy, coverage and call count.

Aggregate results only. Per-question correctness would be a post-freeze look into the test set and is
not requested; per-question **gate decisions** are acceptable because they carry no label
information.

If results lead to a revision anyway, say so and use a new untouched confirmation set if one exists.
The `repeat` cohort cannot serve as one.

### The repeat cohort

The repeat cohort is the same 25+25 questions drawn again with fresh samples. Its purpose is to
measure **sampling variance** — how much the outcome moves between draws — and nothing else. It is
not an independent question-level test set: training on `main` and testing on `repeat` would evaluate
the same questions twice, so anything selected on `main` leaks into `repeat`. Report it as a variance
estimate beside the main number, never as a second confirmation.

## 9. Phase 5 — report

Claims in order of evidential strength:

1. **Cost.** Gating cuts verifier calls at no measured accuracy loss. Meaningful only for the
   prompted verifiers, which are billed per call.
2. **Safety, empirically.** Vote → verifier tie-breaking is treated as an empirical safety question,
   not a guaranteed non-regression property. The defensible statement is the observed one: zero
   regressions on the 80 development questions, which bounds the regression rate at roughly 3.7% at
   95% confidence. Any stronger wording needs the held-out numbers.
3. **Negative result.** PRM `min` aggregation fails because of length and step-count confounds; the
   same aggregation is right for the prompted process judge. Aggregation must match the scorer's
   error structure.
4. **Descriptive.** Pretrained versus prompted verifiers at matched slots: local models do not beat
   the vote alone; the prompted judges win where headroom exists.

The cost story and the local-verifier story are reported separately:

- **Prompted verifiers (V1/V2)** — billed per call; the gate is genuinely about money.
- **Local verifiers (V3/V4)** — the score is nearly free; the gate saves latency and GPU time, not
  money.

## 10. Standing constraints

- No held-out labels, per-question results, or core scores may guide design.
- Freeze before the blind run; no tuning afterwards.
- Failed or NaN scores stay `failed`, never zero.
- No API spend, no commits, no pushes without an explicit request.
- Windows: pytest needs a short basetemp (`C:\pt-...`).

## 11. Decision log

| # | Decision | Outcome | Date |
|---|---|---|---|
| 1 | Development pool extension | **AIME 50 / OlymMATH-Hard 30 (80 questions), N=10 everywhere, 1,680 calls, ~CNY 20** — the source only offers 20 more questions under the frozen eligibility protocol | 2026-12-09 |
| 2 | Where the 20 questions come from | **the core owner's development package lists them; we verify disjointness and do not sample** | 2026-12-09 |
| 3 | Gate cost target | **all three: 30% / 50% / 70%**, one pass, nested | 2026-12-09 |
| 4 | Rule family | **G only vs G + τ compared**; ship the simpler one if they tie | 2026-12-09 |
| 5 | Blind-run executor | **we select, the core owner grades** (aggregate results only) | 2026-12-09 |
| 6 | `repeat` cohort role | **variance only**, never a second test set | 2026-12-09 |
| 7 | Sequencing | **held-out package arrives only after freeze**; no pre-freeze inspection of held-out candidates or scores | 2026-12-09 |
| 8 | Local-verifier candidate convention | **convention B**: only candidates whose final answer parses may be selected by V3/V4; a local score computed on truncated input is missing, not a score (V1/V2 unchanged; candidates stay in the vote and in the denominator) | 2026-12-16 |

## 12. Remaining external dependencies

- Development package (OlymMATH inventory, 20 eligible IDs, dev V1/V2 scores) — announced, not yet
  downloaded.
- Held-out package — arrives after freeze.
- Budget approval for ~CNY 20 of generation and verifier calls, paid by the user's own key.
