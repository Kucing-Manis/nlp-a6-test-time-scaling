"""Offline answer assessment and selection over saved candidate prefixes."""

import re
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import replace
from functools import cache
from random import Random
from time import perf_counter
from uuid import uuid4

from .answer_evaluation import (
    AnswerFormat, ParsedAnswer, SymbolicEvaluation, compare_candidates, compare_to_reference, extract_final_answer,
    parse_answer, question_answer_format,
)
from .pilot_run import FINISHED, OLYMMATH_MODE, write_json, write_rows


EVALUATOR_FAILURES = {"timeout", "evaluator_error"}


@contextmanager
def evaluation_snapshot(path, output_root, symbolic_timeouts):
    """Save symbolic diagnostics even when an invariant blocks the evaluation."""
    symbolic = SymbolicEvaluation() if symbolic_timeouts is None else SymbolicEvaluation(symbolic_timeouts)
    output = (path if output_root is None else output_root) / f"evaluation-{uuid4().hex}"
    output.mkdir(parents=True, exist_ok=False)
    started = perf_counter()
    failure = None
    try:
        with symbolic.activate():
            yield output, symbolic
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        write_rows(output / "symbolic-attempts.jsonl", symbolic.attempts)
        write_json(output / "evaluation-diagnostics.json", {
            "source_run": path.as_posix(), "elapsed_seconds": perf_counter() - started,
            "failure": failure, "symbolic_evaluation": symbolic.provenance(),
        })


def add_symbolic_timeout_option(parser):
    parser.add_argument("--symbolic-timeouts", type=float, nargs="+", metavar="SECONDS",
                        help="One to three increasing symbolic worker timeouts. Default: 15 30 60.")


def parse_pilot_answer(text: str, benchmark: str, *, answer_format: AnswerFormat = "expression") -> ParsedAnswer:
    if benchmark != OLYMMATH_MODE:
        return parse_answer(text, benchmark, answer_format=answer_format)
    parsed = parse_answer(text, "math")
    if parsed.status == "parsed":
        body = parsed.value
        assert isinstance(body, str)
        grouped_number = re.fullmatch(r"[+-]?[1-9][0-9]{0,2}(?:,[0-9]{3})+(?:\.[0-9]+)?", body)
        if ("," in body and not grouped_number) or re.search(r"\\(?:[{}]|cup\b|cap\b)", body):
            return replace(parsed, status="invalid", value=None, reason="OlymMATH development answers must be scalar")
    return parsed


def _parse_candidate(row: dict, answer_format: AnswerFormat) -> tuple[dict, ParsedAnswer | None]:
    result = {**row, "answer_format": answer_format, "extraction_status": None, "answer_text": None,
              "parse_status": None, "parse_reason": None}
    if row["execution_status"] != "completed":
        return result, None
    benchmark = row["benchmark"]
    extraction = extract_final_answer(row["content"], "math" if benchmark == OLYMMATH_MODE else benchmark)
    result.update(extraction_status=extraction.status, answer_text=extraction.answer_text)
    if row["finish_reason"] == "length":
        result.update(parse_status="truncated", parse_reason="output ended at the token limit")
        return result, None
    if extraction.status != "extracted":
        result.update(parse_status="extraction_failure", parse_reason=extraction.reason)
        return result, None
    parsed = parse_pilot_answer(extraction.answer_text, benchmark, answer_format=answer_format)
    result.update(parse_status=parsed.status, parse_reason=parsed.reason)
    return result, parsed


def select_prefix(candidates: list[dict], compare) -> dict:
    """Select in plan order using complete-link groups and earliest-first ties."""
    count = len(candidates)
    baseline = count == 1
    ids = [row["candidate_id"] for row in candidates]
    complete = all(row["execution_status"] in FINISHED for row in candidates)
    result = {
        "n": count, "method": "baseline" if baseline else "self_consistency",
        "prefix_complete": complete, "selected_candidate_id": ids[0] if baseline else None,
        "selection_status": "incomplete", "groups": [], "group_sizes": [], "tie": False,
        "ambiguities": [], "comparison_issues": [],
        "invalid_candidate_ids": [row["candidate_id"] for row in candidates if row["parse_status"] in (
            "invalid", "truncated", "extraction_failure",
        )],
    }
    if not complete:
        return result
    uncertain = any(row["parse_status"] in EVALUATOR_FAILURES for row in candidates)
    if baseline:
        result["selection_status"] = (
            "unresolved" if uncertain else "selected" if candidates[0]["parse_status"] == "parsed" else "unsuccessful"
        )
        return result

    groups: list[list[str]] = []
    for row in candidates:
        if row["parse_status"] != "parsed":
            continue
        current = row["candidate_id"]
        matches = []
        for index, members in enumerate(groups):
            comparisons = [compare(member, current) for member in members]
            statuses = [comparison.status for comparison in comparisons]
            for member, comparison in zip(members, comparisons):
                if comparison.status in EVALUATOR_FAILURES:
                    result["comparison_issues"].append({
                        "candidate_ids": [member, current], "status": comparison.status, "reason": comparison.reason,
                    })
            if all(status == "equivalent" for status in statuses):
                matches.append(index)
            elif "different" not in statuses:
                uncertain = True
        if matches:
            if len(matches) > 1:
                result["ambiguities"].append({"candidate_id": current, "group_indices": matches})
            groups[matches[0]].append(current)
        else:
            groups.append([current])
    result.update(groups=groups, group_sizes=[len(group) for group in groups])
    if uncertain:
        result["selection_status"] = "unresolved"
    elif groups:
        winner = max(groups, key=len)
        result.update(selection_status="selected", selected_candidate_id=winner[0],
                      tie=sum(len(group) == len(winner) for group in groups) > 1)
    else:
        result["selection_status"] = "unsuccessful"
    return result


def _grade(row: dict, parsed, reference) -> None:
    row["correct"] = None
    row["correctness_reason"] = None
    row["reference_parse_status"] = reference.status
    if row["execution_status"] == "future_stage":
        status = "future_stage"
    elif row["execution_status"] not in FINISHED:
        status = "incomplete"
    elif reference.status != "parsed":
        status = "invalid_reference" if reference.status == "invalid" else reference.status
        row["correctness_reason"] = reference.reason
    elif row["parse_status"] in EVALUATOR_FAILURES:
        status = row["parse_status"]
        row["correctness_reason"] = row["parse_reason"]
    elif row["parse_status"] != "parsed":
        status = row["parse_status"] or "api_execution_failure"
        row["correct"] = False
    else:
        compared = compare_to_reference(parsed, reference)
        status = compared.status
        row["correctness_reason"] = compared.reason
        if status in ("equivalent", "different"):
            row["correct"] = status == "equivalent"
    row["correctness_status"] = status


def make_subsample_plan(pool_size: int, budgets: list[int], *, seed: int, rounds: int) -> dict[int, list[list[int]]]:
    """Use shared, sorted, one-based index draws over the completed pool."""
    rng = Random(seed)
    return {n: [sorted(rng.sample(range(1, pool_size + 1), n)) for _ in range(rounds)]
            for n in budgets if n < pool_size}


def evaluate_pool(
    candidates: list[dict], questions: list[dict], prefixes: list[int], *,
    subsamples: dict[int, list[list[int]]] | None = None,
) -> tuple[list, list, list, list]:
    """Build reference-free selections first, then grade without changing the selections."""
    by_question = defaultdict(list)
    for candidate in candidates:
        by_question[candidate["question_id"]].append(candidate)
    assessments = []
    question_results = []
    review_candidates = []
    review_references = []
    prepared = []
    for question in questions:
        pool = by_question[question["question_id"]]
        if not pool:
            continue
        pool = sorted(pool, key=lambda candidate: candidate["candidate_index"])
        answer_format = question_answer_format(question["question_text"], question["benchmark"])
        parsed_pairs = [_parse_candidate(row, answer_format) for row in pool]
        rows = [row for row, _ in parsed_pairs]
        parsed = {row["candidate_id"]: answer for row, answer in parsed_pairs}

        @cache
        def compare(left, right):
            # Preserve a consistent unresolved decision across draws after recovery is exhausted.
            return compare_candidates(parsed[left], parsed[right])

        selections = [(None, rows[:n], select_prefix(rows[:n], compare)) for n in prefixes]
        if subsamples:
            for draws in subsamples.values():
                for round_number, indices in enumerate(draws, 1):
                    draw = [rows[index - 1] for index in indices]
                    selected = select_prefix(draw, compare)
                    # The full fixed-pool results carry the grouping diagnostics.
                    decision = {key: selected[key] for key in (
                        "n", "method", "prefix_complete", "selected_candidate_id", "selection_status", "tie",
                    )}
                    if selected["comparison_issues"]:
                        decision["comparison_issues"] = selected["comparison_issues"]
                    selections.append((round_number, draw, decision))
        prepared.append((question, answer_format, parsed_pairs, selections))

    for question, answer_format, parsed_pairs, selections in prepared:
        reference = parse_pilot_answer(question["reference_answer"], question["benchmark"], answer_format=answer_format)
        rows = [row for row, _ in parsed_pairs]
        by_id = {row["candidate_id"]: row for row in rows}
        for row, parsed_candidate in parsed_pairs:
            _grade(row, parsed_candidate, reference)
        assessments.extend(rows)
        for round_number, prefix, selection in selections:
            selected_id = selection["selected_candidate_id"]
            selected_correct = oracle_correct = None
            if selection["prefix_complete"] and reference.status == "parsed":
                if selection["selection_status"] == "unsuccessful":
                    selected_correct = False
                elif selection["selection_status"] == "selected":
                    selected_correct = by_id[selected_id]["correct"]
                correctness = [row["correct"] for row in prefix]
                if True in correctness:
                    oracle_correct = True
                elif None not in correctness:
                    oracle_correct = False
            question_results.append({
                "question_id": question["question_id"], "benchmark": question["benchmark"],
                "answer_format": answer_format, **selection,
                **({"subsample_round": round_number} if round_number is not None else {}),
                "reference_status": reference.status, "reference_reason": reference.reason,
                "selected_correct": selected_correct, "oracle_correct": oracle_correct,
            })
        if (
            reference.status != "parsed"
            or any(row["correctness_status"] in EVALUATOR_FAILURES for row in rows)
            or any(selection["selection_status"] == "unresolved" for _, _, selection in selections)
        ):
            review_candidates.append({
                "question_id": question["question_id"], "benchmark": question["benchmark"],
                "question_text": question["question_text"],
                "candidates": [{key: value for key, value in row.items()
                                if key not in ("correct", "correctness_status", "correctness_reason", "reference_parse_status")}
                               for row in rows],
                "selections": [selection for _, _, selection in selections if "groups" in selection],
            })
            review_references.append({
                "question_id": question["question_id"], "benchmark": question["benchmark"],
                "reference_answer": question["reference_answer"], "reference_status": reference.status,
                "reference_reason": reference.reason,
                "grading": [{"candidate_id": row["candidate_id"], "status": row["correctness_status"],
                             "reason": row["correctness_reason"]} for row in rows],
            })
    return assessments, question_results, review_candidates, review_references
