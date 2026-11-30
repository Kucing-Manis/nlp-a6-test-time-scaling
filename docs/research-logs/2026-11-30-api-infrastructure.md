# 2026-11-30 — API infrastructure

## Objective

Establish and validate reusable API request infrastructure for the test-time scaling experiments.

## Work and evidence

- Set up the Python project and development environment. Implemented an asynchronous DeepSeek client with configurable request parameters, concurrency limits, and retry policies. Credentials come from the environment, with opt-in loading from an ignored `.env` file. [Development setup](../../README.md#development-setup) · [API client](../../src/tts/deepseek.py)
- Added structured request, response, and token usage schemas. The JSONL writer records each attempt and preserves the raw provider payload with credential redaction. [Experimental data schema](../data-schema.md) · [JSONL writer](../../src/tts/jsonl.py)
- Added a smoke-test script that requires explicit `--live` authorization for a paid request. The implementation is recorded in commit `51f8dc0`. [Smoke-test script](../../scripts/smoke_test_deepseek.py)
- All 69 offline tests passed. `pip check` and Git whitespace checks passed. Independent source code review and independent review of the saved JSONL record were completed.

## Experimental setup

On November 30, 2026, the smoke test sent one logical request for “What is 17 + 25?” and asked for a `FINAL_ANSWER:` line. It requested `deepseek-flash` with thinking disabled, temperature `0.0`, a maximum of 128 output tokens, concurrency 1, and zero retries.

The invocation used `scripts/smoke_test_deepseek.py --live`. Run `deepseek-smoke-7f624a8e903b4409a344a740a539cb75` retained its [local JSONL record](../../artifacts/smoke-tests/deepseek-smoke-7f624a8e903b4409a344a740a539cb75/requests.jsonl) under the ignored `artifacts/` directory. [Run instructions](../../README.md#manual-deepseek-smoke-test)

## Results and findings

The single live API attempt succeeded. The returned model was `deepseek-flash`, the generated final answer was `42`, and the finish reason was `stop`.

| Metric | Observed value |
| --- | ---: |
| Prompt tokens | 29 |
| Cache-hit input tokens | 0 |
| Cache-miss input tokens | 29 |
| Completion tokens | 15 |
| Total tokens | 44 |
| API attempt duration | 1.078 s |
| Logical request latency | 1.078 s |

The token usage checks reported no inconsistencies. The raw provider response preserves `system_fingerprint`, which may help identify backend changes across experiments.

## Limitations and open questions

Verification covers one short successful live request. Large-scale concurrency and real-world API failure behavior remain untested, and monetary cost accounting remains future work. This observation provides no basis for estimating benchmark inference latency or claiming mathematical reasoning benchmark performance.

## Next steps

1. Select a pilot mathematical reasoning benchmark.
2. Implement dataset loading and answer evaluation.
3. Implement baseline generation, self-consistency, and Oracle Best-of-N.
4. Conduct initial pilot experiments.
