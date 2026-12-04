# 2026-12-02 — M2 pilot and output token limit

## Objective

Verify the original unrestricted M2 pilot at every integer depth from D=1 through D=4. Use the observed truncation pattern to prepare a matched OlymMATH-Hard follow-up with a higher refinement cap.

## Work and evidence

The original pilot reused candidate 1 on 10 late-position AIME and 10 OlymMATH-Hard development questions. It used DeepSeek Flash with thinking disabled, temperature 0.7, an 8,192-token cap, concurrency 5, a configured 60-second HTTP timeout, and up to two retries. Each call reviewed and revised the immediate parent solution using the unrestricted prompt. The saved journal contains 60 successful refinement attempts and zero retries. [Run manifest](../../artifacts/refinement-runs/m2-ab2dffe7b8a049478d5bb918511a9c43/manifest.json) · [Request journal](../../artifacts/refinement-runs/m2-ab2dffe7b8a049478d5bb918511a9c43/requests.jsonl)

## Results and findings

All ten questions per benchmark were resolved at each depth. Raw and adjusted columns give the number correct out of ten. Truncations and fallbacks are counted at the target depth. D=1 describes the reused initial responses. The new snapshot reproduces the previously reported D=1, 2, and 4 results and explicitly reports D=3. [Integer-depth evaluation](../../artifacts/refinement-runs/m2-ab2dffe7b8a049478d5bb918511a9c43/evaluation-638a5740cda84437bbe911d4d94b4609/summary.json)

| Benchmark | D | Raw | Adjusted | Truncated | Fallbacks |
| --- | ---: | ---: | ---: | ---: | ---: |
| AIME | 1 | 10 | 10 | 0 | 0 |
| AIME | 2 | 10 | 10 | 0 | 0 |
| AIME | 3 | 10 | 10 | 0 | 0 |
| AIME | 4 | 9 | 10 | 0 | 1 |
| OlymMATH-Hard | 1 | 3 | 3 | 1 | 0 |
| OlymMATH-Hard | 2 | 4 | 5 | 2 | 4 |
| OlymMATH-Hard | 3 | 5 | 6 | 3 | 3 |
| OlymMATH-Hard | 4 | 5 | 6 | 4 | 4 |

OlymMATH-Hard truncated 9/30 new revisions, with 2/10, 3/10, and 4/10 at D=2, 3, and 4. Including its reused initial truncation gives 10/40 across the trajectory steps. Its two other invalid outputs at D=2 failed answer parsing after extraction. AIME had zero truncations in 30 revisions and one D=4 marker rejection. Adjusted OlymMATH outcomes gained two correct questions from D=1 to D=2 and one from D=2 to D=3, with no changes from D=3 to D=4. All 60 successful refinements returned `deepseek-flash` and shared recorded fingerprint `bc19ba97cbe016479903222bb1578db6`. [Saved evaluation](../../artifacts/refinement-runs/m2-ab2dffe7b8a049478d5bb918511a9c43/evaluation-bd359f695c4b4924bfae10c22eba6163/summary.json)

| Additional refinement usage through D=4 | Cached input | Uncached input | Output |
| --- | ---: | ---: | ---: |
| AIME | 512 | 42,549 | 35,798 |
| OlymMATH-Hard | 0 | 134,299 | 134,424 |

Reported expenditure for the original M2 pilot was CNY 0.86, bringing recorded development expenditure to CNY 10.88. These estimates use reported balance changes and remain unreconciled with provider invoices. They exclude earlier suitability pilots and teammate expenditure.

## Follow-up configuration

The prepared run uses all ten original OlymMATH-Hard candidate-1 responses and plans 30 fresh revision slots at D=2–4. Initial provenance retains the 8,192-token setting. Fresh refinements use 16,384 tokens with the same prompt, generator settings, and failure and fallback policies. The API documents `max_tokens` as the completion limit, and the published Flash model limit is above 16,384. [Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/) · [Model limits](https://api-docs.deepseek.com/quick_start/pricing/) · [Follow-up manifest](../../artifacts/refinement-runs/m2-13cb5fb997c94bb19b74313c10d70d61/manifest.json)

Offline evaluation now reports every integer depth in a fresh snapshot. The comparison pairs questions by ID and preserves target and cumulative truncation counts, raw and adjusted outcomes, output-length distributions, token usage, retries, and recorded timing. The follow-up was prepared offline. Its refinement outcomes remain unmeasured.

## Limitations and next steps

The ten-question OlymMATH sample and stochastic generation limit causal attribution. Backend changes can also affect comparability. Inspect returned model identifiers, system fingerprints, output lengths, and paired outcomes after an explicitly authorized run. Recorded request durations describe API activity and do not establish standalone deployment latency.

## 2026-12-04 — Completed follow-up

The saved 16,384-token run contains 30 fresh refinements and 31 logged attempts, including one retry. On the same ten OlymMATH-Hard questions, fallback-adjusted scores at D=1–4 were 3, 4, 5 and 5 correct, compared with 3, 5, 6 and 6 for the original 8,192-token run. Fresh revisions hit the output limit 5/30 times versus 9/30 in the original. The 8,192-token cap remains the working development baseline. The matched comparison is descriptive given stochastic generation and the small cohort. [Completed 16K evaluation](../../artifacts/refinement-runs/m2-13cb5fb997c94bb19b74313c10d70d61/evaluation-c1b5a62850784b12b0c3fd9bb35ee3b9/summary.json)

## 2026-12-04 — Pre-publication regression investigation

The first full pre-publication run passed 323 tests. Two M2 tests failed at the synthetic OlymMATH saved-B1 check, `test_fixed_trajectories_and_offline_accounting` and `test_integer_depth_comparison_and_higher_limit_resume`. The saved fixture IDs and expected grades matched. The failing evaluations stopped before writing the recomputed grades. A controlled symbolic comparison timeout reproduced the same exception by leaving the recomputed grade unresolved. Its role in the original failures remains unconfirmed. The saved-B1 check and mathematical evaluation policy remain intact.

The targeted rerun passed 28/28 tests, and the instrumented full rerun passed 325/325 with no unexpected symbolic-worker failures. Dependency and Git whitespace checks passed. SHA-256 verification matched 246 historical files, including saved evaluation outcomes. The investigation incurred no inference expenditure.
