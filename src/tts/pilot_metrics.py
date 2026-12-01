"""Report resolved accuracy and recorded generation resources for a pilot pool."""

import math
from collections import Counter, defaultdict
from statistics import mean, median


def _timing(label: str, values: list[float]) -> dict:
    values = sorted(values)
    return {
        f"{label}_count": len(values),
        f"{label}_mean_seconds": mean(values) if values else None,
        f"{label}_median_seconds": median(values) if values else None,
        f"{label}_p95_seconds": values[math.ceil(len(values) * 0.95) - 1] if values else None,
    }


def generation_metrics(candidates: list[dict], attempts: list[dict]) -> dict:
    """Sum observed tokens over all logged attempts, including failed retries."""
    usage = [(attempt.get("response") or {}).get("usage") for attempt in attempts]
    metrics = {
        "planned_candidates": len(candidates), "recorded_attempts": len(attempts),
        "recorded_retry_attempts": sum(attempt["attempt_number"] > 1 for attempt in attempts),
        "attempts_without_usage": sum(value is None for value in usage),
        "ambiguous_attempt_history_candidates": sum(row["execution_status"] == "ambiguous" for row in candidates),
    }
    for label, field in (
        ("cached_input", "prompt_cache_hit_tokens"), ("uncached_input", "prompt_cache_miss_tokens"),
        ("output", "completion_tokens"),
    ):
        known = [value[field] for value in usage if value is not None and value.get(field) is not None]
        metrics.update({
            f"{label}_tokens_known_total": sum(known) if known else None,
            f"{label}_tokens_known_attempts": len(known),
            f"{label}_tokens_unknown_attempts": len(usage) - len(known),
            f"{label}_tokens_mean_per_known_attempt": mean(known) if known else None,
        })
    metrics.update(_timing("http_attempt_duration", [attempt["attempt_duration_seconds"] for attempt in attempts]))
    metrics.update(_timing("terminal_logical_latency", [
        row["logical_latency_seconds"] for row in candidates if row["logical_latency_seconds"] is not None
    ]))
    return metrics


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def summarize_pilot(candidates: list[dict], questions: list[dict], attempts: list[dict]) -> dict:
    by_benchmark = defaultdict(list)
    by_prefix = defaultdict(list)
    by_request = defaultdict(list)
    for row in candidates:
        by_benchmark[row["benchmark"]].append(row)
    for row in questions:
        by_prefix[row["benchmark"], row["n"]].append(row)
    for attempt in attempts:
        by_request[attempt["request"]["request_id"]].append(attempt)

    def attributed(rows):
        return generation_metrics(rows, [attempt for row in rows for attempt in by_request[row["request_id"]]])

    prefixes = []
    for (benchmark, n), rows in by_prefix.items():
        prefix = [row for row in by_benchmark[benchmark] if row["candidate_index"] <= n]
        references = Counter(row["reference_status"] for row in rows)
        decisions = Counter(row["selection_status"] for row in rows)
        execution = Counter(row["execution_status"] for row in prefix)
        parsing = Counter(row["parse_status"] for row in prefix)
        grading = Counter(row["correctness_status"] for row in prefix
                          if row["reference_parse_status"] == "parsed" and row["parse_status"] == "parsed")
        pair_failures = Counter(issue["status"] for row in rows for issue in row["comparison_issues"])
        applicable = [row for row in rows if row["selected_correct"] is not None and row["oracle_correct"] is not None]
        resolved = sum(row["selected_correct"] is not None for row in rows)
        oracle_resolved = sum(row["oracle_correct"] is not None for row in rows)
        correct = sum(row["selected_correct"] is True for row in rows)
        oracle_correct = sum(row["oracle_correct"] is True for row in rows)
        paired_correct = sum(row["selected_correct"] for row in applicable)
        paired_oracle = sum(row["oracle_correct"] for row in applicable)
        ties = sum(row["tie"] for row in rows)
        truncations = sum(row["finish_reason"] == "length" for row in prefix)
        prefixes.append({
            "benchmark": benchmark, "n": n, "method": rows[0]["method"],
            "planned_questions": len(rows), "completed_questions": sum(row["prefix_complete"] for row in rows),
            "automatic_evaluation_coverage": _ratio(resolved, len(rows)),
            "unresolved_questions": len(rows) - resolved,
            "accuracy_numerator": correct, "accuracy_denominator": resolved, "accuracy": _ratio(correct, resolved),
            "oracle_numerator": oracle_correct, "oracle_denominator": oracle_resolved,
            "oracle_accuracy": _ratio(oracle_correct, oracle_resolved),
            "oracle_unresolved_questions": len(rows) - oracle_resolved,
            "paired_denominator": len(applicable), "paired_method_correct": paired_correct,
            "paired_oracle_correct": paired_oracle, "oracle_gap": _ratio(paired_oracle - paired_correct, len(applicable)),
            "unsupported_references": references["invalid"], "reference_errors": references["evaluator_error"],
            "reference_timeouts": references["timeout"],
            "extraction_failures": sum(row["extraction_status"] not in (None, "extracted") for row in prefix),
            "unsupported_candidate_answers": parsing["invalid"], "candidate_parse_errors": parsing["evaluator_error"],
            "candidate_parse_timeouts": parsing["timeout"], "grading_errors": grading["evaluator_error"],
            "grading_timeouts": grading["timeout"], "grouping_errors": pair_failures["evaluator_error"],
            "grouping_timeouts": pair_failures["timeout"],
            "api_execution_failures": execution["transient_failure"] + execution["terminal_failure"],
            "transient_execution_failures": execution["transient_failure"],
            "terminal_execution_failures": execution["terminal_failure"],
            "unfinished_candidates": execution["unfinished"], "ambiguous_candidates": execution["ambiguous"],
            "truncated_outputs": truncations, "completed_responses": execution["completed"],
            "truncation_rate": _ratio(truncations, execution["completed"]),
            "self_consistency_ties": ties,
            "self_consistency_tie_denominator": decisions["selected"] if n > 1 else 0,
            "self_consistency_tie_rate": _ratio(ties, decisions["selected"]) if n > 1 else None,
            "ambiguous_group_assignments": sum(len(row["ambiguities"]) for row in rows),
            **attributed(prefix),
        })
    return {
        "actual_generation": {"total": generation_metrics(candidates, attempts),
                              "by_benchmark": {name: attributed(rows) for name, rows in by_benchmark.items()}},
        "prefix_attribution": prefixes,
    }


def summarize_subsamples(draws: list[dict]) -> list[dict]:
    """Average resolved draws within each question, then weight questions equally."""
    by_budget = defaultdict(lambda: defaultdict(list))
    for row in draws:
        by_budget[row["benchmark"], row["n"]][row["question_id"]].append(row)

    def estimate(per_question: dict, *, name: str, value) -> dict:
        rates = []
        resolved = 0
        for rows in per_question.values():
            values = [result for row in rows if (result := value(row)) is not None]
            resolved += len(values)
            if values:
                rates.append(mean(values))
        return {
            name: mean(rates) if rates else None,
            f"{name}_questions_with_resolved_draws": len(rates),
            f"{name}_resolved_draws": resolved,
        }

    return [{
        "benchmark": benchmark, "n": n, "method": "baseline" if n == 1 else "self_consistency",
        "questions": len(per_question), "draws": sum(len(rows) for rows in per_question.values()),
        **estimate(per_question, name="accuracy", value=lambda row: row["selected_correct"]),
        **estimate(per_question, name="oracle_accuracy", value=lambda row: row["oracle_correct"]),
        **estimate(per_question, name="oracle_gap", value=lambda row: (
            int(row["oracle_correct"]) - int(row["selected_correct"])
            if row["selected_correct"] is not None and row["oracle_correct"] is not None else None
        )),
    } for (benchmark, n), per_question in by_budget.items()]
