"""Offline assessment and cost attribution for M2 trajectory prefixes."""

import csv
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from .answer_evaluation import question_answer_format
from .jsonl import iter_jsonl
from .m2 import load_m2, trajectory_rows
from .pilot_evaluation import EVALUATOR_FAILURES, _grade, _parse_candidate, evaluation_snapshot, parse_pilot_answer
from .pilot_metrics import _timing, generation_metrics
from .pilot_run import FINISHED, run_lock, write_json, write_rows


STOPPED = {"blocked_api_failure", "blocked_empty_parent"}


def assess_chain(question: dict, chain: list[dict]) -> tuple[list[dict], list[dict]]:
    fmt = question_answer_format(question["question_text"], question["benchmark"])
    parsed = [_parse_candidate(row, fmt) for row in chain]
    reference = parse_pilot_answer(question["reference_answer"], question["benchmark"], answer_format=fmt)
    assessments = []
    outcomes = []
    latest_valid = None
    unknown_validity = None
    for row, answer in parsed:
        _grade(row, answer, reference)
        status = row["execution_status"]
        resolved_execution = status in FINISHED | STOPPED
        if status in STOPPED:
            row["correctness_status"] = status
            row["correct"] = False if reference.status == "parsed" else None
        if row["parse_status"] == "parsed":
            latest_valid = row
            unknown_validity = None
        elif row["parse_status"] in EVALUATOR_FAILURES:
            unknown_validity = row["parse_status"]
        depth = row["candidate_index"]
        selected = latest_valid if resolved_execution and not unknown_validity else None
        if not resolved_execution:
            outcome, correctness = "pending", None
        elif unknown_validity:
            outcome, correctness = unknown_validity, None
        elif selected is None:
            outcome, correctness = "no_valid_solution", False if reference.status == "parsed" else None
        else:
            outcome = "latest" if selected is row else "fallback"
            correctness = selected["correct"]
        assessments.append(row)
        outcomes.append({
            "question_id": row["question_id"], "benchmark": row["benchmark"], "depth": depth,
            "execution_status": status, "execution_resolved": resolved_execution,
            "latest_candidate_id": row["candidate_id"] if status == "completed" else None,
            "latest_correct": row["correct"], "latest_correctness_status": row["correctness_status"],
            "method_correct": correctness, "selection_status": outcome,
            "selected_candidate_id": selected["candidate_id"] if selected else None,
            "fallback_depth": selected["candidate_index"] if outcome == "fallback" else None,
            "reference_status": reference.status, "reference_reason": reference.reason,
        })
    return assessments, outcomes


def _accuracy(rows, field):
    known = [r[field] for r in rows if r[field] is not None]
    return {"correct": sum(known), "resolved": len(known), "planned": len(rows),
            "accuracy": sum(known) / len(known) if known else None,
            "coverage": len(known) / len(rows) if rows else None}


def _resources(rows, attempts):
    resources = generation_metrics(rows, attempts)
    resources["recorded_logical_requests"] = len({a["request"]["request_id"] for a in attempts})
    by_question = defaultdict(list)
    for row in rows:
        if row["logical_latency_seconds"] is not None:
            by_question[row["question_id"]].append(row["logical_latency_seconds"])
    resources.update(_timing("observed_trajectory_latency_sum", [sum(v) for v in by_question.values()]))
    resources["recorded_logical_requests_without_terminal_latency"] = (
        resources["recorded_logical_requests"] - resources["terminal_logical_latency_count"]
    )
    responses = [a["response"] for a in attempts if a.get("response") and a.get("status", "success") == "success"]
    resources["returned_models"] = dict(Counter(r.get("model") or "unavailable" for r in responses))
    resources["system_fingerprints"] = dict(Counter(
        (r.get("raw") or {}).get("system_fingerprint") or "unavailable" for r in responses
    ))
    return resources


def _transitions(by_question, pairs):
    def label(value):
        return "unresolved" if value is None else "correct" if value else "incorrect"

    return [{
        "from_depth": before, "to_depth": after,
        **{field: dict(Counter(f"{label(chain[before][field])}_to_{label(chain[after][field])}"
                               for chain in by_question.values()))
           for field in ("latest_correct", "method_correct")},
    } for before, after in pairs]


def summarize(assessments, outcomes, initial_attempts, refinement_attempts, depths):
    summaries = []
    for benchmark in sorted({row["benchmark"] for row in outcomes}) + ["all"]:
        candidate_rows = [row for row in assessments if benchmark == "all" or row["benchmark"] == benchmark]
        group = [row for row in outcomes if benchmark == "all" or row["benchmark"] == benchmark]
        by_question = defaultdict(dict)
        for row in group:
            by_question[row["question_id"]][row["depth"]] = row
        all_initial = [a for a in initial_attempts if a["request"]["question_id"] in by_question]
        all_refinements = [a for a in refinement_attempts if a["request"]["question_id"] in by_question]
        summaries.append({
            "benchmark": benchmark, "actual_additional_research_usage": _resources(
                [c for c in candidate_rows if not c["reused_initial"]], all_refinements,
            ),
            "depths": [_depth_summary(d, group, candidate_rows, all_initial, all_refinements) for d in depths],
            "adjacent_transitions": _transitions(by_question, [(d - 1, d) for d in range(2, max(depths) + 1)]),
            "initial_to_evaluated_depth_transitions": _transitions(by_question, [(1, d) for d in depths if d > 1]),
        })
    return summaries


def _depth_summary(depth, group, candidate_rows, all_initial, all_refinements):
    targets = [row for row in group if row["depth"] == depth]
    prefix = [row for row in candidate_rows if row["candidate_index"] <= depth]
    revised = [row for row in prefix if not row["reused_initial"]]
    requests = {row["request_id"] for row in revised}
    attempts = [a for a in all_refinements if a["request"]["request_id"] in requests]
    target_requests = {row["request_id"] for row in prefix if row["candidate_index"] == depth}
    target_attempts = [a for a in all_initial + attempts if a["request"]["request_id"] in target_requests]
    lengths = sorted(u["completion_tokens"] for a in target_attempts if a.get("status", "success") == "success"
                     and (u := (a.get("response") or {}).get("usage")) and u.get("completion_tokens") is not None)
    target_steps = [r for r in prefix if r["candidate_index"] == depth]
    completed = sum(r["execution_status"] == "completed" for r in target_steps)
    truncated = sum(r["parse_status"] == "truncated" for r in target_steps)
    failures = [row for row in prefix if row["execution_status"] in ("transient_failure", "terminal_failure")]
    return {
        "depth": depth,
        "attempted_trajectories": sum(row["execution_status"] in FINISHED | {"ambiguous"} for row in targets),
        "completed_trajectories": sum(row["execution_status"] == "completed" for row in targets),
        "execution_resolved_trajectories": sum(row["execution_resolved"] for row in targets),
        "raw_latest": _accuracy(targets, "latest_correct"), "fallback_adjusted": _accuracy(targets, "method_correct"),
        "fallback_count": sum(row["fallback_depth"] is not None for row in targets),
        "target_truncations": truncated, "target_truncation_rate": truncated / completed if completed else None,
        "target_other_extraction_failures": sum(r["parse_status"] == "extraction_failure" for r in target_steps),
        "target_output_tokens": {
            "known": len(lengths), "completed_without_usage": completed - len(lengths),
            "min": lengths[0] if lengths else None, "median": median(lengths) if lengths else None,
            "p95": lengths[math.ceil(0.95 * len(lengths)) - 1] if lengths else None,
            "max": lengths[-1] if lengths else None, "over_8192": sum(n > 8192 for n in lengths),
        },
        "fallback_depth_counts": dict(Counter(str(row["fallback_depth"]) for row in targets
                                              if row["fallback_depth"] is not None)),
        "target_execution_statuses": dict(Counter(row["execution_status"] for row in targets)),
        "prefix_terminal_api_failures": len(failures),
        "prefix_extraction_failures": sum(row["parse_status"] == "extraction_failure" for row in prefix),
        "prefix_truncations": sum(row["parse_status"] == "truncated" for row in prefix),
        "prefix_unsupported_answers": sum(row["parse_status"] == "invalid" for row in prefix),
        "prefix_parse_failures": dict(Counter(row["parse_status"] for row in prefix
                                              if row["parse_status"] in EVALUATOR_FAILURES)),
        "prefix_grading_failures": dict(Counter(row["correctness_status"] for row in prefix
                                                if row["correctness_status"] in EVALUATOR_FAILURES | {"invalid_reference"})),
        "cumulative_standalone_usage": _resources(prefix, all_initial + attempts),
        "cumulative_additional_research_usage": _resources(revised, attempts),
    }


def saved_m1(provenance: list[dict], outcomes: list[dict], *, baseline=None) -> list[dict]:
    """Check D=1 against the saved B1 selection, and report M1 on the same IDs."""
    first = {row["question_id"]: row for row in outcomes if row["depth"] == 1}
    by_evaluation = defaultdict(list)
    for seed in provenance:
        directory = baseline if baseline is not None else Path(seed["source_run"]) / seed["source_evaluation"]
        by_evaluation[directory].append(seed)
    result = []
    for directory, seeds in by_evaluation.items():
        seeds_by_id = {s["question_id"]: s for s in seeds}
        saved = defaultdict(list)
        for row in iter_jsonl(directory / "question-results.jsonl"):
            if row["question_id"] in seeds_by_id:
                saved[row["n"]].append(row)
        b1 = {r["question_id"]: r for r in saved[1]}
        if set(b1) != set(seeds_by_id) or len(b1) != len(saved[1]):
            raise ValueError(f"M2 D=1 differs from saved B1 in {directory}: coverage or duplicate saved IDs")
        for qid, row in b1.items():
            expected = seeds_by_id[qid]["candidate_id"]
            actual = first[qid]
            if row["selected_candidate_id"] != expected or row["selected_correct"] != actual["method_correct"]:
                raise ValueError(
                    f"M2 D=1 differs from saved B1 in {directory} for {qid}: "
                    f"saved candidate={row['selected_candidate_id']}, planned candidate={expected}, "
                    f"saved correctness={row['selected_correct']}, recomputed correctness={actual['method_correct']}, "
                    f"recomputed grade={actual.get('latest_correctness_status')}, "
                    f"selection={actual.get('selection_status')}, reference={actual.get('reference_status')}"
                )
        for n, rows in sorted(saved.items()):
            if {r["question_id"] for r in rows} != set(seeds_by_id) or len(rows) != len(seeds):
                raise ValueError(f"Saved M1 subset coverage differs in {directory} at N={n}")
            result.append({
                "benchmark": seeds[0]["benchmark"], "n": n, "source_evaluation": directory.as_posix(),
                "method": "B1" if n == 1 else "M1", **_accuracy(rows, "selected_correct"),
            })
    return result


def evaluate_m2(path: Path, *, output_root=None, symbolic_timeouts=None, loader=None, baseline=None) -> Path:
    with evaluation_snapshot(path, output_root, symbolic_timeouts) as (output, symbolic):
        _evaluate_m2(path, output, symbolic, loader, baseline)
    return output


def _evaluate_m2(path, output, symbolic, loader, baseline):
    with run_lock(path):
        manifest, plan, questions, initial = (loader or load_m2)(path)
        chains, refinement_attempts = trajectory_rows(path, manifest, plan, questions, initial)
    assessments = []
    outcomes = []
    for qid, chain in chains.items():
        with symbolic.activate(qid):
            assessed, results = assess_chain(questions[qid], chain)
        assessments.extend(assessed)
        outcomes.extend(results)
    depths = list(range(1, manifest["config"]["max_depth"] + 1))
    initial_attempts = [attempt for _, attempts in initial.values() for attempt in attempts]
    comparison = (saved_m1(manifest["initial_solutions"], outcomes) if baseline is None else
                  saved_m1(manifest["initial_solutions"], outcomes, baseline=baseline))
    summaries = summarize(assessments, outcomes, initial_attempts, refinement_attempts, depths)
    write_rows(output / "step-evaluations.jsonl", assessments)
    write_rows(output / "depth-outcomes.jsonl", outcomes)
    with (output / "saved-b1-m1.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=comparison[0].keys())
        writer.writeheader()
        writer.writerows(comparison)
    write_json(output / "summary.json", {
        "run_id": manifest["run_id"], "config_id": manifest["config_id"], "method": "M2",
        "d1_matches_saved_b1": True, "by_benchmark": summaries, "saved_b1_m1": comparison,
        "symbolic_evaluation": symbolic.provenance(),
    })
