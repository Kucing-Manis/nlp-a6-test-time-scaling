# Experimental data schema

The async client writes one UTF-8 JSON object per API attempt. Pilot preparation writes a separate question JSONL and subset manifest. Comparative runs add candidate and evaluation artifacts described below. Verifier scores are future work.

## Pilot questions and manifest

Each `questions.jsonl` row records a `question_id`, `benchmark`, original `question_text`, and `reference_answer` for evaluation. Model-facing construction should read `question_text` alone. Source provenance includes the dataset, config, split, revision, example ID, zero-based row index, and, for GSM-Symbolic, template and instance IDs. `metadata` holds the original GSM8K test question ID for GSM-Symbolic, or the source subject and difficulty for MATH. The two GSM datasets supply a final number after `####`. MATH supplies a short answer directly.

The manifest records seed, count, sampling strategy, Python and `datasets` versions, pinned source commits, and selected row and example IDs in output order. GSM8K IDs include the revision and row index. GSM-Symbolic IDs use the template and instance pair, and MATH IDs use `unique_id`. Sampling uses a separate `random.Random` initialized with seed 42 for each benchmark. GSM8K and MATH are emitted in source-row order. GSM-Symbolic samples one instance per selected template and emits rows in template-ID order. Match the recorded Python version for exact reruns and retain the manifest as the authoritative selection record.

The MATH Level 5 subset uses the same question and manifest schema with a single `math` source. Its manifest also records `difficulty_filter`, `eligible_question_count`, `selected_subject_distribution`, and `exclusion`. The exclusion record includes the original comparative question and manifest hashes, every original development question ID considered, and the Level 5 source IDs removed. Text matches compare exact text after collapsing whitespace. Sampling and output use pinned source-row order. Reference answers are normalized only after sampling and are audited separately.

The AIME subset uses IDs of the form `aime:<year>:<exam-variant>:<two-digit-problem-number>`. The metadata records `year`, `exam_variant`, `problem_number`, and `difficulty_band`. Statements are copied verbatim and the source integer is stored as a decimal string. Human-written solutions stay in the local source snapshot. The manifest records the pinned repository revision, snapshot and audit hashes, hashes of the prior development inputs, reason codes by excluded ID, eligible band counts, software versions, and any selected-row validation issues. Sampling calls `Random(42).sample` once per band on ascending source row indices, drawing 5, 5, and 10 in band order. Output is sorted by source row index.

The late-position AIME subset keeps the 10 original position 11–15 rows and records the prior subset hashes and retained IDs under `previous_aime`. It draws 40 additional IDs using a fresh `Random(42).sample` call over the remaining 298 eligible late rows in ascending source index order. The manifest records these under `new_question_ids`. Output remains in source order. Statement review flags accompany the retained source text and reference values.

The original late-position proposal and frozen audit remain available for provenance. The v2 eligibility amendment excludes one confirmed incomplete statement, leaving 931 eligible rows, including 307 at positions 11–15. The corrected preparation retains 49 proposal records and draws one replacement with a fresh `Random(42).sample` over the remaining 258 eligible late rows in ascending source order. The corrected manifest records the original selection and hashes, amendment and source checks, replacement ID, and corrected question-file hash. New late-position live runs use the corrected subset. Historical configurations remain readable.

The `olymmath-hard` subset preserves the English hard problem, reference, and source example ID verbatim. Its stable project ID has the form `olymmath-hard:OlymMATH-HARD-<row>-EN`. Metadata includes `subject` and the audited `evaluation_representation`. The manifest pins the original source, audit inputs, and subset question-file SHA-256. It also records the approved stratified allocation and the known shared-template group for source rows 38 and 54. Keep known groups on one side of any future development/test split, and prefer at most one representative per group in the test set.

## Pilot answer evaluation

`extract_final_answer` requires one `FINAL_ANSWER:` marker on the last nonblank line. It accepts a matched Markdown bold wrapper around the label with its colon or around the entire line. It strips this presentation wrapper and surrounding whitespace while preserving the answer's spelling and LaTeX. Ordinary `Final answer:` prose does not count as a marker. Its statuses are `extracted`, `missing_marker`, `empty_answer`, `repeated_marker`, `malformed_marker`, and `invalid_box`. MATH candidates require a single balanced `\boxed{...}`, optionally enclosed in matched math dollars or `\(...\)`. Malformed wrappers and content outside the box are rejected.

`parse_candidate` uses that protocol. `parse_answer` accepts an isolated answer such as a reference. Both report `parsed`, `invalid`, `evaluator_error`, or `timeout`, with the source text and a reason when available. GSM8K and GSM-Symbolic support signed integers, properly grouped thousands separators, finite decimals, and simple slash or LaTeX fractions. Comparisons use exact rational values.

AIME applies the same exact rational parser to references and candidates and requires an integer value from 0 to 999. It accepts leading zeros, integral decimals or simple fractions, and matched math delimiters and optional single boxes. Commas, multiple answers, and general arithmetic expressions are rejected. Candidate grouping uses the normalized integer without consulting the reference.

OlymMATH-Hard development reuses the MATH boxed-answer extraction and symbolic equivalence for its approved scalar references. Its pilot adapter rejects collection syntax, including comma-delimited intervals and tuples, before using the parsed value for grading or voting. Standalone grouped thousands separators remain supported. This adapter leaves MATH and AIME answer behavior unchanged.

MATH supports a conservative LaTeX subset for arithmetic, radicals, algebraic expressions, and explicitly delimited collections. Parenthesized comma lists are ordered tuples. The expression parser rejects bare answer lists, prose, relations, and unsupported commands. The Math-Verify LaTeX backend parses the whole expression with normalization and extraction fallback disabled. Math-Verify compares symbolic values in strict mode, with variable renaming disabled and its numerical tolerance still applicable. `compare_candidates` requires agreement in both directions and can be used without a reference. Pairwise symbolic comparison can miss equivalences and does not guarantee transitivity. [Math-Verify](https://github.com/huggingface/Math-Verify)

An explicit MATH comma-list instruction in the question enables `numeric_list` or `increasing_numeric_list` for both candidates and references. This mode accepts two or more signed integers or finite decimals and the exact final separator form `\text{, and }`. Unordered lists compare as exact multisets, and an increasing-order instruction requires strictly increasing values. Spaces after commas disambiguate lists containing three-digit items. Inputs like `1,200` remain valid scalars in expression mode and are rejected as ambiguous in list mode. Candidate and question evaluation rows record the applied `answer_format`.

`evaluate_answer` first validates the reference, then parses the candidate and compares the pair. `ComparisonResult.status` is `equivalent`, `different`, `invalid_candidate`, `invalid_reference`, `evaluator_error`, or `timeout`. The `stage` and `reason` identify failures. Symbolic parsing and comparison each run in a local subprocess with a 15-second default deadline, including startup. This replaces Math-Verify 0.9.0's failing Windows timeout wrapper and uses `raise_on_error=True` for comparison. The subprocess is stopped on timeout. [Windows timeout issue](https://github.com/huggingface/Math-Verify/issues/79)

## Comparative pilot runs

Each run lives under `artifacts/pilot-runs/<run-id>/`. `manifest.json` records the effective client parameters, exact prompt template and examples, source manifest metadata, SHA-256 hashes of both subset files, planned count, and configuration and plan identities. `plan.json` fixes question IDs, one-based candidate indices, candidate IDs, and logical request IDs before dispatch. Question order comes from the subset manifest. Candidate IDs are scoped to the run and completion order has no effect on analysis.

The `mini` and `full` modes use the comparative subset and retain their 2,048-token output limit. `math-level5` requires the 20-question seed-42 Level 5 MATH subset and validates its pinned source provenance against the manifest. It plans 80 requests with a 4,096-token output limit and evaluates prefixes 1, 2, and 4. Resume and offline evaluation validate the saved mode, configuration, and subset identity. The Level 5 summary has one benchmark row per prefix.

The `aime` mode validates the pinned AIME source, competition IDs, and 5/5/10 band allocation. It uses 20 questions, four candidates each, the same 4,096-token output limit, and prefixes 1, 2, and 4. Summary rows use benchmark `aime`. To analyze bands, join the question-level results to the subset metadata by `question_id`.

The `olymmath-hard` mode fixes 8 slots for each of 10 questions, with budgets 1, 2, 4 and 8. It uses the existing non-staged authorization and resume rules. Seed-42 subsampling uses the same common completed-prefix rule as staged AIME and runs 100 draws for each smaller budget. `export_pilot_agreement.py` derives per-question fixed-prefix agreement and unanimous-answer correctness from saved results. Agreement is the largest answer group divided by parsed answers. Full-budget unanimity additionally requires every slot to have a parsed answer. Incomplete or unresolved selection leaves agreement unavailable, and unresolved grading leaves unanimous correctness unavailable.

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

## M2 unrestricted refinement runs

Each `artifacts/refinement-runs/<m2-run-id>/` holds an immutable `manifest.json` and `plan.json`. The manifest pins method, versioned prompt text and answer format, generator parameters, seed, evaluated depths, and source run and subset hashes. Initial provenance includes the candidate-1, request, response, and attempt IDs, an attempt-record digest, original parameters, returned model, usage, and recorded logical latency. The plan assigns each revision a candidate ID, request ID, depth (`candidate_index`), and immediate `parent_solution_id`. Source artifacts remain authoritative for reused text and attempts.

`dispatch.jsonl` saves each revision reservation and parent before dispatch. `requests.jsonl` stores the exact refinement prompt, response, finish reason, retries, usage, latency, and terminal error for each attempt. Reconstruction checks the saved parent, its completion, and the exact prompt before proceeding. Trajectories share the client's concurrency limit and each trajectory executes sequentially. An ambiguous reservation is preserved and blocks its descendants. Exhausted retries and permanent API errors block descendants, and HTTP 402 also pauses new dispatch across trajectories. An empty response has no usable parent text, so its descendants remain blocked. A usable malformed or truncated response can still be revised.

`trajectories.jsonl` is a derived execution snapshot. Each offline evaluation produces `step-evaluations.jsonl` for extraction, parse, and grading status, `depth-outcomes.jsonl` for target and fallback outcomes, `summary.json` for per-depth metrics and adjacent and initial-to-depth transitions, and `saved-b1-m1.csv` for fixed-prefix results on the same question IDs. D=1 is checked against saved candidate-1 B1 outcomes. Raw latest accuracy scores the target-depth response, counting a terminally absent response as incorrect when the reference is supported. The adjusted selection uses the most recent valid answer, including an earlier valid answer after a terminal stop. No valid answer counts as incorrect when evaluation is supported. Unknown validity that could change fallback, unsupported references, and pending or ambiguous execution remain unresolved. The report counts attempted target slots separately from completed responses and resolved execution paths.

Cumulative standalone usage counts original initial-generation attempts once plus actual refinements within the depth prefix, including logged retries. Additional research usage counts only logged refinement attempts. Token-usage denominators and missing timing counts remain explicit. The trajectory timing summary sums observed logical-request durations per question. This is recorded API timing, and billing and standalone wall-clock latency require separate measurement. Equal D and N do not guarantee equal cost.

New snapshots summarize every integer depth without changing saved run configuration. Target-depth truncation rates divide by completed responses, and other extraction failures exclude truncations. Output-length distributions use provider-reported completion tokens and count responses over 8,192 tokens. Returned models and fingerprints are counted where recorded. The OlymMATH 16,384-token variant pins separate initial and refinement parameters. The paired comparison checks source provenance and prompt compatibility and joins both snapshots by question ID and depth.

## M3-V1 independent outcome-scoring runs

Each `artifacts/verifier-runs/<m3-run-id>/` holds an immutable `manifest.json`, `plan.json`, and `eligibility.jsonl`. The manifest pins the M2 question cohort, original run configurations and subset identities, verifier parameters, exact versioned verifier prompt, and plan and eligibility digests. The plan retains every original candidate slot and its generation request, response and attempt IDs. It assigns a separate verifier request ID only to eligible candidates. `eligibility.jsonl` saves reference-free extraction and parsing diagnostics and normalized answers. The original generation journals remain authoritative for provenance, raw responses and generation resources.

`dispatch.jsonl` reserves each verifier request before dispatch. `requests.jsonl` holds every verifier attempt, including its exact prompt and full response. The prompt has the problem, one candidate solution and fixed instructions. The reference, grade and peer candidates are unavailable to this prompt. Resume validates source provenance and the immutable plan and dispatches only untouched slots. HTTP 402 pauses new dispatch while in-flight calls finish. Ambiguous reservations and terminal or exhausted calls require review and are preserved.

The requested score protocol is one standalone `FINAL_SCORE:` marker with an ASCII integer between 0 and 100 on the last nonblank line. Zero is valid. Offline snapshots record the applied `score_extraction_policy`. The default `conservative-v2` also recognizes balanced Markdown bold and repeated standalone score declarations that agree. The score must be terminal, with one narrow exception for a single canonical score on the penultimate nonblank line followed by one nonempty standalone `FINAL_ANSWER` line. The evaluator flags that suffix and ignores its payload. The `strict-v1` option reproduces the original parsing rule. Candidate records keep strict compliance, corrected recoverability, recovery reason and marker diagnostics alongside the applied result. Conflict, malformed markers, missing scores, out-of-range values, truncation, API failures and ambiguous requests remain distinguishable.

Primary selection takes the highest individual score and breaks ties by earliest original index. Secondary selection applies M1's reference-free complete-link procedure to valid scored candidates, sums or averages each group's scores, and represents the winning group by its earliest member. Among equal aggregate scores, the group with the earliest member wins. Unresolved group comparisons make grouped decisions unresolved. If there are eligible candidates but no scores, M3 falls back to M1. An empty eligible set is incorrect when grading is supported and eligibility is resolved.

Each offline `evaluation-*/` snapshot contains `candidate-results.jsonl`, `question-results.jsonl`, `subsample-plan.json`, `subsample-results.jsonl` and `summary.json`. Selections are made before reference grading. Untouched verifier slots make the affected M3 results provisional and leave their final correctness unresolved. The snapshot preserves the conditional choice and grade if scoring stops there. The summary reports per-benchmark B1, M1, primary and secondary M3, same-pool oracle, resolved denominators, verifier coverage, fallbacks, ties, and paired transitions. Oracle-gap recovery uses the paired resolved intersection with a positive oracle gap. Score diagnostics include class distributions, AUROC and within-question pairwise accuracy with half credit for ties. Undefined metrics are null. Seeded subsamples use the same indices for all questions and methods, and accuracy averages resolved draws within each question before averaging across questions.

Standalone fixed-prefix estimates include all original generation attempts for slots in the budget, including ineligible slots, and the verifier attempts attributable to that prefix. Actual additional research usage includes verifier attempts only, counted once. Token totals identify known and unknown usage. Recorded logical request latency and provider model/fingerprint counts come from saved attempts. Subsampling and reevaluation create no new usage. Recorded timings and token totals do not establish standalone wall-clock latency or provider charges.

## M3-V2 independent process-scoring runs

V2 uses the same run layout and API settings as V1. The V2 manifest identifies the method, exact prompt template, parser, aggregation rules, request settings and frozen V1 manifest, plan, and eligibility digests. V2 assigns its own request IDs to the same eligible slots. V1 responses and scores are unnecessary for planning or dispatch. Each V2 prompt includes one original candidate solution and asks the verifier to identify meaningful steps in order, assess local correctness separately from inherited errors, and score completeness. The call uses JSON requested in text through the ordinary Chat Completions response mode.

`process-json-v1` accepts one JSON object with exactly `steps` and `completeness_score`, optionally inside one balanced triple-backtick fence with an optional `json` tag. Each step has exactly `step`, `description` and `score`. Indices are consecutive from 1, descriptions contain 1–240 characters after trimming, and scores and completeness are JSON integers from 0 through 100. Duplicate keys, booleans, truncation, surrounding prose, multiple objects and invalid schema all fail without repair.

V2 offline evaluation defaults to `process-json-v2`. It can infer consecutive indices from array order when every step omits its index, and retains full nonempty descriptions that exceed 240 characters. Both departures are flagged and fail strict protocol compliance. Candidate records preserve original and corrected extraction status, recoverability, recovery reasons, normalization flags, original scores, and completeness. Full responses remain in the original verifier journal. Use `evaluate_m3.py <run> --score-policy process-json-v1` to replay the historical rule in a new snapshot.

The primary score is the minimum step score. The five alternate scores are arithmetic mean, geometric mean, product, last step and minimum of the step minimum and completeness. Scores are normalized to [0,1]. Candidate records serialize normalized aggregates as decimal strings, while selection and ranking use exact rational comparisons, including exact ordering of geometric means. Zero scores remain valid. V2-Min group-sum and group-mean diagnostics use the existing reference-free scored-group rules. Every variant prefers the earliest eligible index on ties and uses M1 when all scores are unavailable. Scores never replace the candidate's original answer.

The offline snapshot validates the corrected V1 baseline identity, original candidate grades and saved seed-42 draw indices. It records the baseline snapshot digests and uses that snapshot only for reporting. The summary includes fixed-prefix and shared-subsample accuracy, eligibility, scoring and resolved coverage, fallback and tie counts, paired correctness transitions, and oracle-gap recovery. Separate ranking diagnostics cover all scored V2 candidates and the jointly scored V1/V2 subset. Step-count and completeness statistics use candidate final-answer grades. These grades cannot validate individual steps, and verifier-generated step boundaries may vary or omit reasoning.

Fixed-prefix standalone totals include every original generation slot in the budget and actual V2 verifier attempts for eligible slots. V1 verifier usage is excluded. Actual additional V2 usage counts logged V2 attempts once across methods and draws. The reports use recorded token and API latency measurements. Equal candidate counts do not establish equal cost or wall-clock latency.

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
