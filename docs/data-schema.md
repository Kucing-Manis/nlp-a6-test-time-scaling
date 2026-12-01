# Experimental data schema

The async client writes one UTF-8 JSON object per API attempt. Pilot preparation writes a separate question JSONL and subset manifest. Comparative runs add candidate and evaluation artifacts described below. Verifier scores are future work.

## Pilot questions and manifest

Each `questions.jsonl` row records a `question_id`, `benchmark`, original `question_text`, and `reference_answer` for evaluation. Model-facing construction should read `question_text` alone. Source provenance includes the dataset, config, split, revision, example ID, zero-based row index, and, for GSM-Symbolic, template and instance IDs. `metadata` holds the original GSM8K test question ID for GSM-Symbolic, or the source subject and difficulty for MATH. The two GSM datasets supply a final number after `####`. MATH supplies a short answer directly.

The manifest records seed, count, sampling strategy, Python and `datasets` versions, pinned source commits, and selected row and example IDs in output order. GSM8K IDs include the revision and row index. GSM-Symbolic IDs use the template and instance pair, and MATH IDs use `unique_id`. Sampling uses a separate `random.Random` initialized with seed 42 for each benchmark. GSM8K and MATH are emitted in source-row order. GSM-Symbolic samples one instance per selected template and emits rows in template-ID order. Match the recorded Python version for exact reruns and retain the manifest as the authoritative selection record.

The MATH Level 5 subset uses the same question and manifest schema with a single `math` source. Its manifest also records `difficulty_filter`, `eligible_question_count`, `selected_subject_distribution`, and `exclusion`. The exclusion record includes the original comparative question and manifest hashes, every original development question ID considered, and the Level 5 source IDs removed. Text matches compare exact text after collapsing whitespace. Sampling and output use pinned source-row order. Reference answers are normalized only after sampling and are audited separately.

The AIME subset uses IDs of the form `aime:<year>:<exam-variant>:<two-digit-problem-number>`. The metadata records `year`, `exam_variant`, `problem_number`, and `difficulty_band`. Statements are copied verbatim and the source integer is stored as a decimal string. Human-written solutions stay in the local source snapshot. The manifest records the pinned repository revision, snapshot and audit hashes, hashes of the prior development inputs, reason codes by excluded ID, eligible band counts, software versions, and any selected-row validation issues. Sampling calls `Random(42).sample` once per band on ascending source row indices, drawing 5, 5, and 10 in band order. Output is sorted by source row index.

The late-position AIME subset keeps the 10 original position 11–15 rows and records the prior subset hashes and retained IDs under `previous_aime`. It draws 40 additional IDs using a fresh `Random(42).sample` call over the remaining 298 eligible late rows in ascending source index order. The manifest records these under `new_question_ids`. Output remains in source order. Statement review flags accompany the retained source text and reference values.

The original late-position proposal and frozen audit remain available for provenance. The v2 eligibility amendment excludes one confirmed incomplete statement, leaving 931 eligible rows, including 307 at positions 11–15. The corrected preparation retains 49 proposal records and draws one replacement with a fresh `Random(42).sample` over the remaining 258 eligible late rows in ascending source order. The corrected manifest records the original selection and hashes, amendment and source checks, replacement ID, and corrected question-file hash. New late-position live runs use the corrected subset. Historical configurations remain readable.

## Pilot answer evaluation

`extract_final_answer` requires one `FINAL_ANSWER:` marker on the last nonblank line. It accepts a matched Markdown bold wrapper around the label with its colon or around the entire line. It strips this presentation wrapper and surrounding whitespace while preserving the answer's spelling and LaTeX. Ordinary `Final answer:` prose does not count as a marker. Its statuses are `extracted`, `missing_marker`, `empty_answer`, `repeated_marker`, `malformed_marker`, and `invalid_box`. MATH candidates require a single balanced `\boxed{...}`, optionally enclosed in matched math dollars or `\(...\)`. Malformed wrappers and content outside the box are rejected.

`parse_candidate` uses that protocol. `parse_answer` accepts an isolated answer such as a reference. Both report `parsed`, `invalid`, `evaluator_error`, or `timeout`, with the source text and a reason when available. GSM8K and GSM-Symbolic support signed integers, properly grouped thousands separators, finite decimals, and simple slash or LaTeX fractions. Comparisons use exact rational values.

AIME applies the same exact rational parser to references and candidates and requires an integer value from 0 to 999. It accepts leading zeros, integral decimals or simple fractions, and matched math delimiters and optional single boxes. Commas, multiple answers, and general arithmetic expressions are rejected. Candidate grouping uses the normalized integer without consulting the reference.

MATH supports a conservative LaTeX subset for arithmetic, radicals, algebraic expressions, and explicitly delimited collections. Parenthesized comma lists are ordered tuples. The expression parser rejects bare answer lists, prose, relations, and unsupported commands. The Math-Verify LaTeX backend parses the whole expression with normalization and extraction fallback disabled. Math-Verify compares symbolic values in strict mode, with variable renaming disabled and its numerical tolerance still applicable. `compare_candidates` requires agreement in both directions and can be used without a reference. Pairwise symbolic comparison can miss equivalences and does not guarantee transitivity. [Math-Verify](https://github.com/huggingface/Math-Verify)

An explicit MATH comma-list instruction in the question enables `numeric_list` or `increasing_numeric_list` for both candidates and references. This mode accepts two or more signed integers or finite decimals and the exact final separator form `\text{, and }`. Unordered lists compare as exact multisets, and an increasing-order instruction requires strictly increasing values. Spaces after commas disambiguate lists containing three-digit items. Inputs like `1,200` remain valid scalars in expression mode and are rejected as ambiguous in list mode. Candidate and question evaluation rows record the applied `answer_format`.

`evaluate_answer` first validates the reference, then parses the candidate and compares the pair. `ComparisonResult.status` is `equivalent`, `different`, `invalid_candidate`, `invalid_reference`, `evaluator_error`, or `timeout`. The `stage` and `reason` identify failures. Symbolic parsing and comparison each run in a local subprocess with a 15-second default deadline, including startup. This replaces Math-Verify 0.9.0's failing Windows timeout wrapper and uses `raise_on_error=True` for comparison. The subprocess is stopped on timeout. [Windows timeout issue](https://github.com/huggingface/Math-Verify/issues/79)

## Comparative pilot runs

Each run lives under `artifacts/pilot-runs/<run-id>/`. `manifest.json` records the effective client parameters, exact prompt template and examples, source manifest metadata, SHA-256 hashes of both subset files, planned count, and configuration and plan identities. `plan.json` fixes question IDs, one-based candidate indices, candidate IDs, and logical request IDs before dispatch. Question order comes from the subset manifest. Candidate IDs are scoped to the run and completion order has no effect on analysis.

The `mini` and `full` modes use the comparative subset and retain their 2,048-token output limit. `math-level5` requires the 20-question seed-42 Level 5 MATH subset and validates its pinned source provenance against the manifest. It plans 80 requests with a 4,096-token output limit and evaluates prefixes 1, 2, and 4. Resume and offline evaluation validate the saved mode, configuration, and subset identity. The Level 5 summary has one benchmark row per prefix.

The `aime` mode validates the pinned AIME source, competition IDs, and 5/5/10 band allocation. It uses 20 questions, four candidates each, the same 4,096-token output limit, and prefixes 1, 2, and 4. Summary rows use benchmark `aime`. To analyze bands, join the question-level results to the subset metadata by `question_id`.

`dispatch.jsonl` records each reservation before `complete()` starts. `requests.jsonl` contains the existing client attempt records, including exact prompts and any incurred retries. The reconstructed `candidates.jsonl` reports the planned IDs, `execution_status`, attempt count, generated content, finish reason, terminal latency, and latest recorded error. Statuses are `completed` for a successful envelope, `transient_failure` for a retryable failure after retry exhaustion, `terminal_failure` for a permanent failure, `unfinished` for a slot without a reservation, and `ambiguous` for a reservation without a recorded terminal result. Empty and truncated successful responses are retained. The plan and journals are authoritative if the candidate snapshot is stale.

Generation holds an exclusive local `active.lock` and flushes each reservation before dispatch. Resume requires matching subset hashes, configuration, and plan. It continues only `unfinished` slots and retains all earlier outcomes, including rejected HTTP 402 requests and exhausted retries. A 402 pauses assignment of new candidates while active logical requests finish under the client retry policy. Forced termination may leave a stale lock or damaged log. Check for a live process before removing a stale lock and investigate damaged or ambiguous records before any manual action. The client can retry transient transport errors within a logical request, and provider-side billing cannot be inferred exactly from local records.

Offline evaluation snapshots the saved records under the same lock and writes a fresh `evaluation-*` directory.

| File | Contents |
| --- | --- |
| `candidates.jsonl` | Reconstructed candidate snapshot in plan order. |
| `candidate-evaluations.jsonl` | Extraction, parse and correctness statuses, answer text, and diagnostics for each candidate. |
| `question-results.jsonl` | For each prefix, selection, groups, ties, ambiguities, evaluator issues, and selected and oracle correctness. |
| `manual-candidates.jsonl` | Question text, candidate IDs and raw generated content, and reference-free selection diagnostics for manual review. |
| `manual-references.jsonl` | Reference answers and evaluation diagnostics for the same manual review questions. |
| `summary.json`, `summary.csv` | Machine-readable completeness and resource summaries in JSON and flat benchmark-prefix metrics in CSV. |

Baseline uses the first predetermined slot. Self-consistency considers parsed candidates in plan order and admits a candidate only when it is equivalent to every member of a group. If several groups qualify, it records the ambiguity and chooses the earliest group. The largest group wins, with earliest group breaking a tie and its first candidate serving as representative. Parse or pairwise evaluator failures that could affect selection leave the prefix unresolved. An output ending with `finish_reason=length` is preserved and treated as invalid for automatic evaluation. The oracle uses reference grading after selection and reports whether any candidate in a finished prefix is correct. A known correct candidate resolves the oracle even when another candidate has an evaluator error.

A finished prefix has final outcomes for all its slots, including terminal execution failures. On questions with supported references, invalid outputs and final execution failures remain in the attempted budget, and an unsuccessful selection counts as incorrect. Incomplete prefixes, unsupported references, and unresolved evaluator outcomes remain visible with null correctness where applicable. Accuracy divides by automatically adjudicated questions and reports coverage against all planned questions. Oracle gap uses only questions where both method and oracle are resolved. Truncation divides by completed responses, and self-consistency tie frequency divides by decided selections with a representative.

Actual generation totals include all recorded attempts across the full saved pool, including retries. Prefix attribution uses only attempts associated with that prefix and must not be summed across prefixes. Each token counter has its own known-attempt denominator and unknown-attempt count. Timings report count, mean, median, and nearest-rank P95 for API attempt duration and terminal logical request latency. These are recorded request timings. Standalone method latency and monetary expenditure require separate measurement.

In the tables, **optional** means a field can have a missing value. The writer includes all table keys and encodes missing values as JSON `null`. Required fields have no missing value. Python tuples become JSON arrays.

### Staged late-position AIME runs

`aime-late` fixes 32 slots each for 50 questions in one plan. `stages.jsonl` records live grants in order 8, 16, 32, corresponding to cumulative capacities of 400, 800, and 1,600. Each invocation takes only untouched slots up to the requested limit. The latest grant can be resumed, or the next limit can be authorized explicitly. A grant can outlast an interruption. Earlier terminal outcomes and ambiguous reservations are preserved. A later grant can include previously authorized untouched slots.

Slots beyond the latest grant have `execution_status=future_stage`. Authorized slots without reservations are `unfinished`. The summary records both capacities and reports fixed-prefix metrics only through the authorized limit. `generation_complete` describes the authorized stage and `staging.full_pool_complete` describes all 32 slots per question. Staged candidate rows include `returned_model` from the successful provider response, which may be null. Request journals retain per-attempt model, retry, usage, and timing data as recorded.

For subsampling, the pool size is the largest common contiguous prefix whose slots all have terminal outcomes across all 50 questions. Terminal API failures and invalid answers still occupy slots. For each budget below that size, one `Random(42)` draws 100 subsets in budget order without replacement within each draw. The same sorted one-based indices apply to every question and applicable method. Draws can recur. At N=1 the sampled slot is used directly. Selection at larger budgets uses the existing reference-free grouping and original-order tie breaking. `subsample-plan.json` records actual indices and `subsample-results.jsonl` records each question and draw. `summary.json` reports their estimates separately from fixed prefixes, averaging resolved draws within each question and weighting those questions equally. It reports question and draw coverage. Repeated draws are conditional on the saved pool and do not add independent questions.

## Request and parameters

`request` is a required object constructed from `CompletionRequest`. `parameters` is the required `RequestParameters` object recording client settings for the attempt.

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `request.messages` | array of objects | Yes | Ordered input messages. No reference-answer field is defined. |
| `request.messages[].role` | string | Yes | `system`, `user`, or `assistant`. |
| `request.messages[].content` | string | Yes | Message text. |
| `request.run_id` | string | Yes | Identifies the enclosing experimental run. |
| `request.question_id` | string | Yes | Stable question identifier reused across methods and runs as applicable. |
| `request.config_id` | string | Yes | Identifies the experiment configuration supplied by the caller. |
| `request.purpose` | string | Yes | Caller-defined purpose, for example `generation`. |
| `request.candidate_id` | string | No | Candidate associated with the request, when applicable. |
| `request.request_id` | string | Yes | Logical request identifier. The client schema generates a UUID hex string if omitted by the caller. |
| `parameters.base_url` | string | Yes | Configured API base URL. Real requests accept `https://api.deepseek.com` and `https://api.deepseek.com/v1`, with an optional trailing slash. Redirects are disabled. |
| `parameters.model` | string | Yes | Requested model, default `deepseek-flash`. |
| `parameters.temperature` | number | No | Unitless sampling temperature. Null means the parameter was omitted and the provider default applies. |
| `parameters.max_tokens` | integer | No | Requested output limit in tokens. Null means the provider default applies. |
| `parameters.timeout_seconds` | number | Yes | SDK HTTP timeout setting, in seconds. |
| `parameters.max_concurrency` | integer | Yes | Maximum in-flight API attempts for this client instance. |
| `parameters.max_retries` | integer | Yes | Maximum additional attempts after the initial attempt. |
| `parameters.initial_backoff_seconds` | number | Yes | Initial client backoff in seconds. |
| `parameters.max_backoff_seconds` | number | Yes | Maximum client-calculated backoff in seconds. A valid longer provider hint takes precedence. |
| `parameters.thinking_enabled` | boolean | Yes | Always false. The SDK sends `thinking.type = "disabled"` in the body. |
| `parameters.stream` | boolean | Yes | Always false. |
| `parameters.completions` | integer | Yes | Always 1, the provider default for Chat Completions. |

A run can contain many requests for one or more questions and configurations. Reuse the question, configuration, and candidate IDs when they refer to the same entities. Assign a new logical request ID for each new call to `complete`, including distinct calls involving the same candidate. Retries preserve the logical ID and receive new attempt IDs. The provider response ID belongs to the response and is independent of those IDs.

`timeout_seconds` sets the SDK transport's connect, read, write, and connection-pool timeouts. Read and write timeouts apply to individual chunks, so total attempt duration can exceed the configured value. Client queueing, retry delays, and logging are outside the HTTP timeout. [HTTPX2 timeout semantics](https://pydantic.dev/docs/httpx2/advanced/timeouts/)

## Attempt and error

Each JSONL line has the shape of `RequestAttempt`. Elapsed values use a monotonic clock. Wall-clock strings are ISO 8601 timestamps with a UTC offset.

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `request`, `parameters` | object | Yes | Request identity, messages, and effective settings listed above. |
| `attempt_id` | string | Yes | New UUID hex string for this individual attempt. |
| `attempt_number` | integer | Yes | Sequence within the logical request, starting at 1. |
| `request_started_at_utc` | string | Yes | Logical timer start, after log preparation and request serialization. |
| `attempt_started_at_utc` | string | Yes | Time just before dispatch, after acquiring a concurrency slot. |
| `attempt_finished_at_utc` | string | Yes | Time the API attempt returned, failed, or was cancelled. |
| `queue_wait_seconds` | number | Yes | Seconds from joining the client's concurrency queue until dispatch, excluding retry sleep. |
| `attempt_duration_seconds` | number | Yes | Seconds spent awaiting the API operation, including transport and decoding, excluding queueing, retries, and log writes. |
| `status` | string | Yes | `success` for a valid completion envelope, `error` for a handled failure, or `cancelled` for cancellation inside an attempt. |
| `response` | object | No | `ProviderResponse`, if a provider body was available. |
| `error` | object | No | `AttemptError` for a handled failure or cancellation. |
| `error.kind` | string | Yes if error present | `timeout`, `connection`, `http`, `sdk`, `invalid_response`, `provider`, or `cancelled`. |
| `error.http_status` | integer | No | HTTP response status code when known. |
| `error.retryable` | boolean | Yes if error present | Whether the failure classified as transient. Can be true after retry exhaustion. |
| `error.retry_after_seconds` | number | No | Applicable parsed `Retry-After` in seconds. |
| `retry_delay_seconds` | number | No | Planned sleep in seconds before another attempt. Null indicates a terminal attempt. A cancellation during sleep can prevent the next attempt. |
| `logical_latency_seconds` | number | No | Terminal attempt only. Seconds from logical start through the final attempt, including queue waits, earlier logging, and retry delays. Excludes the final log write. |

A caller receives a `CompletionResult` containing `attempts` (an ordered tuple of `RequestAttempt`), `final_attempt` (the last attempt), `request_id` (string), and `logical_latency_seconds` (number in seconds). The latter three are derived properties. Method-level end-to-end latency will cover an entire experimental strategy and is outside this interface.

The completion check requires a JSON object with exactly one choice, a message object containing string or null `content`, and a nonblank string `finish_reason`. A non-null top-level `error` in an otherwise successful HTTP response yields `provider`. A body that fails the completion shape check yields `invalid_response`. Both are terminal and retain the available body and usage. HTTP status failures are classified separately by the existing retry policy. Mathematical answer extraction, correctness, and truncation handling happen downstream. A completed envelope with empty, unparseable, or truncated content records one successful attempt and triggers no retry. [DeepSeek Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/) · [DeepSeek error envelopes](https://api-docs.deepseek.com/guides/web_tools/#generation-failures)

## Response and token usage

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `response.raw` | JSON value | Yes if response present | Decoded provider payload with credentials redacted. Non-JSON bodies are stored as decoded text when available. A returned JSON `null` has `response.raw: null`, distinct from a missing `response`. |
| `response.content` | string | No | First choice's message text when present. Empty or whitespace-only text is preserved. |
| `response.model` | string | No | Model identifier returned by the provider. |
| `response.provider_response_id` | string | No | Provider's completion ID. |
| `response.finish_reason` | string | No | Provider finish reason, for example `length` for truncation. |
| `response.usage` | object | No | `TokenUsage` when a usage payload exists, including usage returned with an error. |
| `usage.prompt_tokens` | integer | No | Total prompt tokens reported. |
| `usage.prompt_cache_hit_tokens` | integer | No | Input tokens reported as cache hits. |
| `usage.prompt_cache_miss_tokens` | integer | No | Input tokens reported as cache misses. |
| `usage.completion_tokens` | integer | No | Total output tokens reported. |
| `usage.total_tokens` | integer | No | Combined token count reported by the API. |
| `usage.completion_tokens_details` | object | No | Provider detail fields when available, for example `reasoning_tokens` or `safety_tokens`, in tokens. |
| `usage.raw` | JSON value | Yes if usage present | Original usage value after credential redaction, including provider extensions and inconsistent values. |
| `usage.issues` | array of strings | Yes if usage present | Diagnostics for detected type and accounting inconsistencies. An empty array means none were detected by the implemented checks. |

Counts are in tokens. A missing or invalid count is unknown. A provider-reported zero stays zero. No counts are imputed. The reader can use `issues` and `raw` to audit inconsistencies, including cache hit plus miss versus prompt total, or prompt plus completion versus grand total. Completion-token details describe counts already included in the output total, so do not add them again. A timeout or failed attempt with missing usage has unknown cost.

DeepSeek currently publishes peak and off-peak rates. Retain UTC attempt timestamps for later price-band attribution. Pricing and monetary calculations belong in resource accounting.

## Synthetic JSONL

The first line is an independent success. The next two lines share a logical ID and show a timeout followed by a successful retry. All values are illustrative.

```jsonl
{"request":{"messages":[{"role":"user","content":"What is 2 + 2?"}],"run_id":"run-demo","question_id":"q-1","config_id":"cfg-demo","purpose":"generation","candidate_id":"candidate-1","request_id":"req-1"},"parameters":{"model":"deepseek-flash","temperature":null,"max_tokens":null,"timeout_seconds":60,"max_concurrency":1,"max_retries":2,"initial_backoff_seconds":0.5,"max_backoff_seconds":8,"base_url":"https://api.deepseek.com","thinking_enabled":false,"stream":false,"completions":1},"attempt_id":"att-1-1","attempt_number":1,"request_started_at_utc":"2026-11-30T06:00:00+00:00","attempt_started_at_utc":"2026-11-30T06:00:00+00:00","attempt_finished_at_utc":"2026-11-30T06:00:01+00:00","queue_wait_seconds":0,"attempt_duration_seconds":1,"status":"success","response":{"raw":{"id":"provider-1","model":"deepseek-flash","choices":[{"message":{"content":"4"},"finish_reason":"stop"}],"usage":{"prompt_tokens":12,"prompt_cache_hit_tokens":7,"prompt_cache_miss_tokens":5,"completion_tokens":1,"total_tokens":13,"completion_tokens_details":null}},"content":"4","model":"deepseek-flash","provider_response_id":"provider-1","finish_reason":"stop","usage":{"prompt_tokens":12,"prompt_cache_hit_tokens":7,"prompt_cache_miss_tokens":5,"completion_tokens":1,"total_tokens":13,"completion_tokens_details":null,"raw":{"prompt_tokens":12,"prompt_cache_hit_tokens":7,"prompt_cache_miss_tokens":5,"completion_tokens":1,"total_tokens":13,"completion_tokens_details":null},"issues":[]}},"error":null,"retry_delay_seconds":null,"logical_latency_seconds":1}
{"request":{"messages":[{"role":"user","content":"What is 2 + 2?"}],"run_id":"run-demo","question_id":"q-2","config_id":"cfg-demo","purpose":"generation","candidate_id":"candidate-2","request_id":"req-2"},"parameters":{"model":"deepseek-flash","temperature":null,"max_tokens":null,"timeout_seconds":60,"max_concurrency":1,"max_retries":2,"initial_backoff_seconds":0.5,"max_backoff_seconds":8,"base_url":"https://api.deepseek.com","thinking_enabled":false,"stream":false,"completions":1},"attempt_id":"att-2-1","attempt_number":1,"request_started_at_utc":"2026-11-30T06:00:00+00:00","attempt_started_at_utc":"2026-11-30T06:00:00+00:00","attempt_finished_at_utc":"2026-11-30T06:00:00.500000+00:00","queue_wait_seconds":0,"attempt_duration_seconds":0.5,"status":"error","response":null,"error":{"kind":"timeout","http_status":null,"retryable":true,"retry_after_seconds":null},"retry_delay_seconds":0.5,"logical_latency_seconds":null}
{"request":{"messages":[{"role":"user","content":"What is 2 + 2?"}],"run_id":"run-demo","question_id":"q-2","config_id":"cfg-demo","purpose":"generation","candidate_id":"candidate-2","request_id":"req-2"},"parameters":{"model":"deepseek-flash","temperature":null,"max_tokens":null,"timeout_seconds":60,"max_concurrency":1,"max_retries":2,"initial_backoff_seconds":0.5,"max_backoff_seconds":8,"base_url":"https://api.deepseek.com","thinking_enabled":false,"stream":false,"completions":1},"attempt_id":"att-2-2","attempt_number":2,"request_started_at_utc":"2026-11-30T06:00:00+00:00","attempt_started_at_utc":"2026-11-30T06:00:01+00:00","attempt_finished_at_utc":"2026-11-30T06:00:01.500000+00:00","queue_wait_seconds":0,"attempt_duration_seconds":0.5,"status":"success","response":{"raw":{"id":"provider-2","model":"deepseek-flash","choices":[{"message":{"content":"4"},"finish_reason":"stop"}],"usage":{"prompt_tokens":12,"prompt_cache_hit_tokens":7,"prompt_cache_miss_tokens":5,"completion_tokens":1,"total_tokens":13,"completion_tokens_details":null}},"content":"4","model":"deepseek-flash","provider_response_id":"provider-2","finish_reason":"stop","usage":{"prompt_tokens":12,"prompt_cache_hit_tokens":7,"prompt_cache_miss_tokens":5,"completion_tokens":1,"total_tokens":13,"completion_tokens_details":null,"raw":{"prompt_tokens":12,"prompt_cache_hit_tokens":7,"prompt_cache_miss_tokens":5,"completion_tokens":1,"total_tokens":13,"completion_tokens_details":null},"issues":[]}},"error":null,"retry_delay_seconds":null,"logical_latency_seconds":1.5}
```

## Persistence and sources

`complete()` prepares the log before dispatch. `JSONLWriter(path, append=False)` reserves a new file exclusively on first use. `append=True` allows an existing file and requires any final line to end with a newline. Synchronous UTF-8 writes share a process-wide lock. Each attempt is written before a retry or result is returned. A storage failure propagates and stops that call, even if the provider has already processed the request. `iter_jsonl(path)` streams JSON objects and reports malformed records with file and line number.

Use a new path below `artifacts/` from the repository root for real requests. Keep the reserved file in place for the life of the writer. Preparing a writer checks the destination once. Appending checks the final newline and leaves earlier rows unvalidated. Cross-process coordination, crash recovery, and fsync durability are outside this milestone. A crash or cancellation while queueing or sleeping can leave a logical request without a terminal record.

Returned attempts and JSONL rows redact exact matches of the configured DeepSeek key from recorded request metadata and provider bodies, along with values under recognized credential fields in provider bodies. Authentication headers are excluded from records. Raw rows still contain prompt and response text. Keep logs local and keep credentials out of prompts.

- [DeepSeek Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/)
- [DeepSeek Thinking Mode](https://api-docs.deepseek.com/guides/thinking_mode/)
- [DeepSeek Error Codes](https://api-docs.deepseek.com/quick_start/error_codes/)
- [DeepSeek Models and Pricing](https://api-docs.deepseek.com/quick_start/pricing/)
