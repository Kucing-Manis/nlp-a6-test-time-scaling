# Held-out research results

This bundle contains the verified aggregate tables used for the paper. The CSVs and consolidated [JSON](data/results.json) are exact copies of the reviewed manuscript inputs. They contain no raw benchmark questions, reference keys, individual responses, or provider billing receipts.

| Result family | Entry points |
| --- | --- |
| Core fixed budgets and oracles | [Fixed results](data/core-fixed.csv) · [Figure-ready prefixes](data/fixed-prefix-results.csv) |
| Cost, latency and independent repeat | [Frontiers](data/core-frontiers.csv) · [Matched configurations](data/core-matched-configurations.csv) · [Cost caps](data/core-matched-cost.csv) · [Repeat](data/core-independent-repeat.csv) |
| Subsampling and paired comparisons | [Subsamples](data/core-subsamples.csv) · [Core paired tests](data/core-paired.csv) |
| Full N=10 verification | [Matched primary results](data/matched-n10-results.csv) · [Prompted score coverage](data/core-verifier-coverage.csv) · [Local coverage](data/local-ungated-results.csv) · [Measured GPU runtime](data/local-runtime.csv) |
| BCAV cap grid | [Complete grid](data/bcav-complete-grid.csv) · [Paired comparisons](data/bcav-paired.csv) · [Replayed API usage](data/bcav-api-usage.csv) · [Local replay](data/local-gated-results.csv) |
| Exploratory results | [Core secondary aggregations](data/core-exploratory.csv) · [Local PRM aggregations](data/local-prm-aggregations.csv) · [Prompted common support](data/prompted-ranking-metrics.csv) · [Local rankings](data/local-ranking.csv) |

## How to read the tables

- `main` is the full held-out cohort. `repeat` uses fresh candidates on the fixed 25 questions per benchmark. The `main_matched` and `repeat_matched` latency populations contain these same question identities. All rows are held-out. The `role` and aggregation fields mark primary, reference and exploratory results where applicable.
- `accuracy`, Wilson limits and coverage are proportions. Fields ending in `_pp` are percentage-point differences. A blank is unavailable or inapplicable. Zero is a recorded value. An oracle uses reference grades for an upper-bound comparison. The original-pool oracle and M2 trajectory oracle are distinct.
- `budget` denotes candidate prefix size N or refinement depth D. `fraction_pct` is the nominal BCAV cap as a whole percentage. `verification_rate` is the realized fraction of questions verified after rounding and eligibility. `simulated_calls` counts candidate slots, using parsed slots for prompted judges and ten slots per selected question for local judges. Stage-level `attempts` and `actual_logical_requests` describe recorded executions. Repeated budget rows may reflect eligibility saturation.
- `known_usd` and equivalent standalone fields price saved cached-input, uncached-input and output tokens at the frozen reference tariff. Rates are USD 0.003, 0.15 and 0.60 per million tokens, respectively. Missing usage is excluded from the known subtotal. Recorded retries contribute when token counts are available. Standalone costs attribute required calls to each method. Shared stage accounting counts each actual logged attempt once. These standardized prices provide no measurement of real billed expenditure.
- Estimated API latency is reconstructed per matched question from saved durations at concurrency five. `invocation_wall_seconds`, `load_seconds` and `score_seconds` report distinct measured stage or scoring intervals. Replayed gated GPU time sums saved scorer durations for selected slots and excludes model load and gate overhead. Local scoring time and monetary API cost are separate metrics.
- Paired differences use exact two-sided McNemar tests where reported. The core adjusts one 138-test main family. The original BCAV adjustment uses four benchmark-by-cohort families of 80. Local ungated and gated-to-own-ungated contrasts use separate 12-test families within each panel. All intervals are pointwise. Nonsignificant results do not establish equivalence.

## Provenance and reproduction

[Source provenance](data/source-provenance.json) records authoritative aggregate SHA-256 digests, row counts, and core and extension freeze identifiers. The [methodology note](../docs/methodology.md) identifies the later executable blind runner and documents grouping and tie-break clarifications. The owner-side publication package reconciles these aggregates with the canonical core Stage E analysis, original blind evaluation, full local replay, and prompted-verifier diagnostic analysis. Private file inventories do not form part of this bundle.

Run `python results/verify.py` from the repository root to validate the bundle. See [reproduction](../docs/reproduction.md) for figure rendering with these aggregates and for the inputs required to reconstruct the private experiment.
