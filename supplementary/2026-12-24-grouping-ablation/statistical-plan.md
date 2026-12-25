# Statistical plan — predeclared before looking at ablation results

Date: 2026-12-24 (UTC+8). This plan is written before the A/B/C1/C2/D1/D2 grid is computed.
All new tests are **post-hoc exploratory** (the experiment was designed after seeing held-out
results). They are not confirmatory evidence and must not be reported as such.

## 1. Data and design (fixed)

- Cohorts: Dev (80 q = 50 AIME + 30 OlymMATH), Main (150 q = 100 AIME + 50 OlymMATH-Hard),
  Repeat (50 q = 25 AIME + 25 OlymMATH-Hard). Internal benchmark keys `aime` / `olymmath`
  (Main/Repeat `olymmath` is displayed as `olymmath-hard`).
- N=10 prefix, candidate indices 1–10; p1 denominator fixed at 10; labels only used after
  selection/gating for scoring; same candidates and same labels in every version.
- Versions: A (parsed-value groups, invalid singletons), B (parsed-value, invalid excluded),
  C1 (Core M1 math groups + invalid singletons; verifier internal groups = parsed-value),
  C2 (Core M1 math groups + invalid singletons; ORM/PRM internal groups = Core M1),
  D1 (Core M1 math groups, invalid excluded; ORM/PRM internal = parsed-value),
  D2 (Core M1 math groups, invalid excluded; ORM/PRM internal = Core M1).
- Verifiers: `orm_0.6b`, `orm_1.7b`, `prm` (V4 PRM-Min), `v1`, `v2` (V2-Min).
- Methods (7): `Vote only`, `Full Verification`, `Margin-only Verification`,
  `BCAV @5%`, `BCAV @10%`, `BCAV @30%`, `BCAV @50%`.
- Scopes: per benchmark (`aime`, `olymmath`) and `pooled` (question-count weighted).
- Main vs Repeat is only compared on matched `question_id` subsets (25 per benchmark, 50
  pooled); they are never treated as independent samples.

## 2. Tests

- Two-sided exact McNemar test on paired correctness:
  `p = min(1, 2 * sum_{k=0}^{min(b,c)} C(b+c,k) / 2^(b+c))`, where `b` = baseline correct &
  new wrong (regression), `c` = baseline wrong & new correct (repair).
- Paired accuracy difference 95% CI: paired bootstrap over questions (resample questions with
  replacement), 20,000 replicates, seed `20261206`, percentile interval (2.5%, 97.5%).
  For Main vs Repeat comparisons, bootstrap over the matched question pairs only.

## 3. Multiplicity families (fixed before results)

1. **F_primary** — 3 contrasts × 7 methods × 5 verifiers × 3 cohorts × 3 scopes = **945 tests**:
   - `A_vs_D1` (grouping + invalid handling combined),
   - `D1_vs_D2` (pure verifier internal answer-group change),
   - `A_vs_D2` (all changes).
   Holm adjustment within F_primary (945 tests), report raw p and Holm q for both.
   The Vote method does not depend on the verifier; it is kept under each verifier so the
   factorial grid is complete (identical tests repeated 5 times), as specified in the handoff.

2. **F_mechanism (exploratory)** — 4 contrasts × 7 methods × 5 verifiers × 3 cohorts ×
   3 scopes = **1260 tests**:
   - `A_vs_B` (pure invalid handling under parsed-value groups),
   - `A_vs_C1` (pure grouping change while keeping invalid singletons),
   - `B_vs_D1` (pure grouping change under invalid exclusion),
   - `C1_vs_D1` (pure invalid handling under Core M1 groups).
   Holm adjustment within F_mechanism; these are labelled exploratory and are not used for
   confirmatory claims. `D1_vs_D2` (pure verifier internal grouping) is already in F_primary.

3. **F_method (exploratory)** — 4 within-version method contrasts × 6 versions × 5 verifiers
   × 3 cohorts × 3 scopes = **1080 tests**:
   - `Full_vs_Vote`, `Margin_vs_Vote`, `Margin_vs_Full`, `BCAV10_vs_Margin`.
   Holm adjustment within F_method; labelled exploratory.

4. **Matched Main-vs-Repeat (exploratory)** — 6 versions × 5 verifiers × 7 methods ×
   3 scopes = **630 tests** on matched question_ids; raw p and paired bootstrap CI, no
   multiplicity claim (descriptive only).

5. **2×2 interaction** — descriptive point estimate of
   `(A - B) - (C1 - D1)` (invalid-handling effect under parsed minus invalid-handling effect
   under Core M1), computed from paired correctness; raw exploratory only.

6. **Bucket breakdown** — descriptive counts/accuracies plus raw McNemar p for Full vs Vote
   within each bucket; exploratory only, no significance claims.

7. **BCAV@f G-only vs Full (existing 320/48 families)** — not recomputed here; this ablation
   reports its own predeclared families above. Any reference to the paper's existing
   significance conclusions is explicitly marked as not re-verified.

## 4. Cost / latency

- Simulated calls: V1/V2 = number of parse-eligible candidates on verified questions; local
  verifiers = 10 slots per verified question (same counting as the prior audit).
- API cost: only if saved token usage exists; otherwise N/A (not fabricated from call counts).
- GPU time: only from saved per-candidate `latency_s`; sum over selected candidates on verified
  questions for local verifiers; N/A for V1/V2 (no saved duration).

## 5. Rules fixed before results

- No choosing a budget, verifier, benchmark, bucket or correction scope after seeing results.
- B is diagnostic only. A remains the current frozen implementation; D2 is a hypothetical
  future standard and is never written as a result already reported by the paper.
