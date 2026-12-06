"""Offline score selection, correctness analysis and resource attribution for M3-V1."""

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from functools import cache
import json
import math
from statistics import mean, median

from .answer_evaluation import compare_candidates, question_answer_format
from . import m3, m3_process
from .jsonl import iter_jsonl
from .m3 import CORRECTED_SCORE_POLICY, eligibility_counts, frozen_answer, load_m3, read_verifications
from .pilot_evaluation import _grade, evaluation_snapshot, make_subsample_plan, parse_pilot_answer, select_prefix
from .pilot_metrics import _ratio, generation_metrics, summarize_subsamples
from .pilot_run import _digest, run_lock, write_json, write_rows

METHODS = ("m1", "m3", "group_sum", "group_mean", "oracle")
V2_METHODS = tuple(f"v2_{name}" for name in m3_process.AGGREGATIONS)
PROCESS_METHODS = ("m1", *V2_METHODS, "group_sum", "group_mean", "oracle")


def select_scored(rows: list[dict], m1: dict, scores: dict, compare) -> dict:
    """Select using answer groups and verifier scores. Grades and references are unavailable here."""
    indices = {r["candidate_id"]: r["candidate_index"] for r in rows}
    eligible = [r["candidate_id"] for r in rows if r["parse_status"] == "parsed"]
    scored = {cid: scores[cid]["score"] for cid in eligible if scores[cid]["score"] is not None}
    statuses = Counter(scores[cid]["score_status"] for cid in eligible)
    result = {
        "m1": m1, "eligible_count": len(eligible), "scored_count": len(scored),
        "score_status_counts": dict(statuses), "pending": bool(statuses["unfinished"]),
    }

    def pick(cid, *, status="selected", tie=False):
        return {"selected_candidate_id": cid, "selection_status": status, "tie": tie}

    if not scored:
        fallback = bool(eligible)
        selection = pick(m1["selected_candidate_id"] if fallback else None, status=m1["selection_status"],
                         tie=m1["tie"] if fallback else False)
        result.update({method: {**selection, "fallback": fallback} for method in METHODS[1:-1]})
        return result

    top = max(scored.values())
    leaders = [cid for cid in scored if scored[cid] == top]
    result["m3"] = {**pick(min(leaders, key=indices.get), tie=len(leaders) > 1), "fallback": False}
    scored_selection = select_prefix([row for row in rows if row["candidate_id"] in scored], compare)
    result["scored_grouping"] = scored_selection
    groups = scored_selection["groups"] if len(scored) > 1 else [list(scored)]
    for method in ("group_sum", "group_mean"):
        if scored_selection["selection_status"] != "selected":
            result[method] = {**pick(None, status="unresolved"), "fallback": False}
            continue
        ranked = [
            (Fraction(sum(scored[cid] for cid in group), 1 if method == "group_sum" else len(group)),
             min(group, key=indices.get))
            for group in groups
        ]
        best = max(value for value, _ in ranked)
        leaders = [cid for value, cid in ranked if value == best]
        result[method] = {**pick(min(leaders, key=indices.get), tie=len(leaders) > 1), "fallback": False}
    return result


def _select_process(rows, m1, scores, compare):
    result = select_scored(rows, m1, scores, compare)
    result["v2_min"] = result.pop("m3")
    available = [row["candidate_id"] for row in rows
                 if row["parse_status"] == "parsed" and scores[row["candidate_id"]]["score"] is not None]
    for aggregation, method in zip(m3_process.AGGREGATIONS[1:], V2_METHODS[1:], strict=True):
        if not available:
            result[method] = result["v2_min"].copy()
            continue
        ranks = [scores[cid]["process_ranks"][aggregation] for cid in available]
        top = max(ranks)
        leaders = [cid for cid, rank in zip(available, ranks, strict=True) if rank == top]
        result[method] = {"selected_candidate_id": leaders[0], "selection_status": "selected",
                          "tie": len(leaders) > 1, "fallback": False}
    return result


def assess_question(question, rows, answers, scores, budgets, draws, *, process=False, defer_ambiguous=False):
    """Freeze choices at each budget before reading the reference for grading."""
    by_index = {r["candidate_index"]: r for r in rows}
    normalized = {cid: replace(answer, answer_text=None) if answer else None for cid, answer in answers.items()}

    @cache
    def compare_answers(left, right):
        return compare_candidates(left, right)

    def compare(left, right):
        return compare_answers(normalized[left], normalized[right])

    @cache
    def select(indices):
        subset = [by_index[index] for index in indices]
        selector = _select_process if process else select_scored
        decision = selector(subset, select_prefix(subset, compare), scores, compare)
        if defer_ambiguous and decision["score_status_counts"].get("ambiguous"):
            decision["pending"] = True
        return decision

    selections = [(tuple(range(1, n + 1)), None) for n in budgets]
    selections.extend((tuple(indices), index) for group in draws.values() for index, indices in enumerate(group, start=1))
    chosen = [(indices, draw, select(indices)) for indices, draw in selections]
    fmt = question_answer_format(question["question_text"], question["benchmark"])
    reference = parse_pilot_answer(question["reference_answer"], question["benchmark"], answer_format=fmt)
    graded = {r["candidate_id"]: r.copy() for r in rows}
    grades_by_answer = {}
    for cid, row in graded.items():
        answer = normalized[cid]
        if answer is not None and answer in grades_by_answer:
            row.update(grades_by_answer[answer])
        else:
            _grade(row, answer, reference)
            if answer is not None:
                grades_by_answer[answer] = {key: row[key] for key in (
                    "correct", "correctness_status", "correctness_reason", "reference_parse_status",
                )}
    outputs = []
    for indices, draw, result in chosen:
        subset = [graded[by_index[index]["candidate_id"]] for index in indices]
        truths = [r["correct"] for r in subset]
        oracle = True if True in truths else None if None in truths else False
        output = {
            **result, "benchmark": question["benchmark"], "question_id": question["question_id"],
            "n": len(indices), "draw": draw, "candidate_indices": indices, "oracle_correct": oracle,
            "reference_status": reference.status,
        }
        for method in (PROCESS_METHODS if process else METHODS)[:-1]:
            selection = result[method]
            status = selection["selection_status"]
            cid = selection["selected_candidate_id"]
            if reference.status != "parsed" or status not in ("selected", "unsuccessful"):
                correct = None
            else:
                correct = graded[cid]["correct"] if status == "selected" else False
            if correct is True and oracle is not True:
                raise ValueError("Selected candidate correctness conflicts with the same-pool oracle")
            if method != "m1":
                output[f"{method}_correct_if_stopped"] = correct
                if result["pending"]:
                    correct = None
            output[f"{method}_correct"] = correct
        outputs.append(output)
    return list(graded.values()), outputs


def _accuracy(rows: list[dict], method: str) -> dict:
    known = [row[f"{method}_correct"] for row in rows if row[f"{method}_correct"] is not None]
    return {"correct": sum(known), "resolved": len(known), "planned": len(rows),
            "accuracy": _ratio(sum(known), len(known)), "coverage": _ratio(len(known), len(rows))}


def paired_metrics(rows: list[dict], method="m3", baseline="m1") -> dict:
    first, second = f"{baseline}_correct", f"{method}_correct"
    paired = [row for row in rows if row[first] is not None and row[second] is not None]
    both_correct = sum(row[first] and row[second] for row in paired)
    improved = sum(not row[first] and row[second] for row in paired)
    regressed = sum(row[first] and not row[second] for row in paired)
    comparable = [row for row in paired if row["oracle_correct"] is not None]
    base = sum(row[first] for row in comparable)
    selected = sum(row[second] for row in comparable)
    oracle = sum(row["oracle_correct"] for row in comparable)
    return {
        "both_correct": both_correct, f"{baseline}_incorrect_{method}_correct": improved,
        f"{baseline}_correct_{method}_incorrect": regressed,
        "both_incorrect": len(paired) - both_correct - improved - regressed, "paired_unresolved": len(rows) - len(paired),
        "oracle_comparable_questions": len(comparable), "oracle_gap_correct_count": oracle - base,
        "fraction_oracle_gap_recovered": (selected - base) / (oracle - base) if oracle > base else None,
    }


def _distribution(values):
    return {"count": len(values), "distribution": dict(sorted(Counter(values).items())),
            "mean": mean(values) if values else None, "median": median(values) if values else None}


def ranking_metrics(candidates: list[dict], *, rank=lambda row: row["score"]) -> dict:
    scored = [r for r in candidates if r["score"] is not None and r["correct"] is not None]

    def pairs(rows):
        correct = [rank(r) for r in rows if r["correct"]]
        incorrect = [rank(r) for r in rows if not r["correct"]]
        return sum(2 if a > b else int(a == b) for a in correct for b in incorrect), len(correct) * len(incorrect)

    wins, total = pairs(scored)
    by_question = defaultdict(list)
    for row in scored:
        by_question[row["question_id"]].append(row)
    within = [pairs(rows) for rows in by_question.values()]
    within_total = sum(count for _, count in within)
    return {
        "correct_scores": _distribution([r["score"] for r in scored if r["correct"]]),
        "incorrect_scores": _distribution([r["score"] for r in scored if not r["correct"]]),
        "scored_with_unresolved_grade": sum(r["score"] is not None for r in candidates) - len(scored),
        "auroc": _ratio(wins, 2 * total), "auroc_pairs": total,
        "within_question_pairwise_accuracy": _ratio(sum(won for won, _ in within), 2 * within_total),
        "within_question_pairs": within_total, "within_question_count": sum(count > 0 for _, count in within),
        "within_question_details": [
            {"question_id": qid, "pairs": count, "accuracy": _ratio(won, 2 * count)}
            for qid, (won, count) in zip(by_question, within, strict=True) if count
        ],
    }


def _resources(rows, attempts):
    result = generation_metrics(rows, attempts)
    responses = [a["response"] for a in attempts if a.get("response") is not None]
    known = [(response.get("usage") or {}).get("total_tokens") for response in responses]
    known = [tokens for tokens in known if tokens is not None]
    lengths = [len(r["content"]) for r in responses if isinstance(r.get("content"), str)]
    return {
        **result, "known_total_tokens": sum(known) if known else None,
        "total_tokens_unknown_attempts": len(attempts) - len(known),
        "recorded_logical_requests": len({a["request"]["request_id"] for a in attempts}),
        "output_characters": {"count": len(lengths), "max": max(lengths, default=None),
                              "median": median(lengths) if lengths else None},
        "returned_models": dict(Counter(r.get("model") or "unavailable" for r in responses)),
        "system_fingerprints": dict(Counter((r.get("raw") or {}).get("system_fingerprint") or "unavailable"
                                            for r in responses)),
    }


def _prefix_metrics(rows, candidates, generation, verifier, original_attempts, verify_attempts, *, process):
    score_status = Counter(r["score_status"] for r in candidates)
    sources = Counter(r["parse_status"] or "api" for r in candidates if r["score_status"] == "ineligible")
    eligible = len(candidates) - score_status["ineligible"]
    nonpending = sum(not row["pending"] for row in rows)
    methods = PROCESS_METHODS if process else METHODS
    fallbacks = {m: sum(row[m]["fallback"] and not row["pending"] for row in rows) for m in methods[1:-1]}
    if process:
        comparisons = {
            "v1": _accuracy(rows, "v1"),
            "v1_scoring_coverage": _ratio(sum(r["v1_score"] is not None for r in candidates), eligible),
            "paired_against_m1": {m: paired_metrics(rows, m) for m in methods[1:-1]},
            "paired_against_v1": {m: paired_metrics(rows, m, "v1") for m in methods[1:-1]},
            "verifier_truncation_rate": _ratio(score_status["truncated"], sum(r["execution_status"] == "completed" for r in verifier)),
        }
    else:
        comparisons = {"paired_m1_m3": paired_metrics(rows)}
    verification_resources = _resources(verifier, verify_attempts)
    if process:
        lengths = sorted(usage["completion_tokens"] for attempt in verify_attempts
                         if (usage := (attempt.get("response") or {}).get("usage"))
                         and usage.get("completion_tokens") is not None)
        verification_resources["output_token_lengths"] = {
            **_distribution(lengths), "max": max(lengths, default=None),
            "p95": lengths[math.ceil(len(lengths) * .95) - 1] if lengths else None,
        }
    return {
        **{method: _accuracy(rows, method) for method in methods},
        **comparisons,
        "invalid_or_ineligible_source_candidates": dict(sources), "score_status_counts": dict(score_status),
        "eligible_candidates": eligible, "scored_candidates": score_status["scored"],
        "scoring_coverage": _ratio(score_status["scored"], eligible),
        "partial_scoring_questions": sum(0 < r["scored_count"] < r["eligible_count"] for r in rows),
        "provisional_questions": sum(r["pending"] for r in rows),
        "fallbacks": fallbacks, "fallback_rate_denominator": nonpending,
        "fallback_rates": {m: _ratio(count, nonpending) for m, count in fallbacks.items()},
        "ties": {m: sum(row[m]["tie"] and not row["pending"] and not row[m]["fallback"] for row in rows)
                 for m in methods[1:-1]},
        "standalone": {
            "generation": _resources(generation, original_attempts), "verification": verification_resources,
            "combined": _resources(generation + verifier, original_attempts + verify_attempts),
        },
    }


def _summaries(candidates, fixed, originals, verified, verifier_attempts, budgets, *, process):
    by_benchmark = defaultdict(list)
    for row in candidates:
        by_benchmark[row["benchmark"]].append(row)
    result = {}
    for benchmark, rows in by_benchmark.items():
        prefixes = {}
        for n in budgets:
            members = [row for row in rows if row["candidate_index"] <= n]
            source = [originals[r["candidate_id"]] for r in members]
            verifier = [verified[r["candidate_id"]] for r in members if r["candidate_id"] in verified]
            prefixes[n] = _prefix_metrics(
                [r for r in fixed if r["benchmark"] == benchmark and r["n"] == n], members,
                [row for row, _ in source], verifier, [a for _, attempts in source for a in attempts],
                [a for row in verifier for a in verifier_attempts[row["request_id"]]],
                process=process,
            )
        result[benchmark] = {
            "b1": prefixes[1]["m1"], "fixed_prefix": prefixes,
            "ranking": _process_diagnostics(rows, verified) if process else ranking_metrics(rows),
            "actual_additional_research_usage": prefixes[max(budgets)]["standalone"]["verification"],
            "score_extraction": {
                "responses": sum(row["strict_protocol_compliant"] is not None for row in rows),
                "strict_compliant": sum(row["strict_protocol_compliant"] is True for row in rows),
                "corrected_recoverable": sum(row["corrected_score_recoverable"] is True for row in rows),
                "recoveries_by_reason": dict(Counter(row["recovery_reason"] for row in rows if row["recovery_reason"])),
                "remaining_failures": dict(Counter(row["corrected_score_status"] for row in rows
                                                   if row["corrected_score_recoverable"] is False)),
            },
        }
        if process:
            result[benchmark]["score_extraction"] = {
                "strict_compliant": sum(row["strict_protocol_compliant"] is True for row in rows),
                "normalized_fenced_responses": sum(row["score_status"] == "scored" and row["markdown_fence"] for row in rows),
                "score_status_counts": dict(Counter(row["score_status"] for row in rows)),
                "original_process_status_counts": dict(Counter(r["original_process_status"] for r in rows
                                                              if r["original_process_status"] is not None)),
                "recoveries_by_reason": dict(Counter(reason for r in rows for reason in (r["recovery_reasons"] or []))),
            }
    return result


def _process_diagnostics(rows, verified):
    scored = [row for row in rows if row["score_status"] == "scored"]
    joint = [row for row in scored if row["v1_score"] is not None]
    by_count = defaultdict(list)
    for row in scored:
        by_count[len(row["steps"])].append(row)

    def distribution_for(group, field):
        return _distribution([(len(r["steps"]) if field == "step_count" else r["completeness_score"]) for r in group])

    def process_ranking(group, key):
        ranked = [{**r, "score": Decimal(r["aggregate_scores"][key])} for r in group]
        metrics = ranking_metrics(ranked, rank=lambda r: verified[r["candidate_id"]]["process_ranks"][key])
        for name in ("correct_scores", "incorrect_scores"):
            stats = metrics[name]
            stats["distribution"] = {str(value): count for value, count in stats["distribution"].items()}
            for label in ("mean", "median"):
                if stats[label] is not None:
                    stats[label] = str(stats[label])
        return metrics

    by_correctness = {
        label: {key: distribution_for(group, key) for key in ("step_count", "completeness_score")}
        for label, truth in (("correct", True), ("incorrect", False))
        if (group := [row for row in scored if row["correct"] is truth])
    }
    step_counts = distribution_for(scored, "step_count")
    step_counts["max"] = max(by_count, default=None)
    zero_count = sum(step["score"] == 0 for row in scored for step in row["steps"])
    total_steps = sum(len(row["steps"]) for row in scored)
    return {
        "step_count": step_counts, "by_correctness": by_correctness,
        "zero_step_scores": zero_count, "total_steps": total_steps,
        "zero_step_score_rate": _ratio(zero_count, total_steps),
        "candidates_with_zero_step": sum(row["score"] == 0 for row in scored),
        "aggregate_means_by_step_count": {
            k: {"candidates": len(group), "means": {
                name: str(sum(Decimal(r["aggregate_scores"][name]) for r in group) / len(group))
                for name in m3_process.AGGREGATIONS}}
            for k, group in sorted(by_count.items())
        },
        "all_v2_scored": {key: process_ranking(scored, key) for key in m3_process.AGGREGATIONS},
        "jointly_scored": {
            "candidates": len(joint), "resolved_candidates": sum(r["correct"] is not None for r in joint),
            "v1": ranking_metrics([{**r, "score": r["v1_score"]} for r in joint]),
            "v2": {key: process_ranking(joint, key) for key in m3_process.AGGREGATIONS},
        },
    }


def _v1_baseline(manifest, draw_plan, plan, folder=None):
    pool = manifest["sources"]["frozen_v1_pool"]
    if folder is None:
        folder = m3.M3_ROOT / pool["run_id"] / m3.V1_EVALUATION_ID
    files = ("summary.json", "subsample-plan.json", "candidate-results.jsonl",
             "question-results.jsonl", "subsample-results.jsonl")
    contents = {name: (folder / name).read_bytes() for name in files[:2]}
    saved = json.loads(contents["summary.json"])
    if (saved["run_id"] != pool["run_id"] or saved["config_id"] != pool["config_id"]
            or saved["score_extraction_policy"] != CORRECTED_SCORE_POLICY
            or json.loads(contents["subsample-plan.json"]) != json.loads(json.dumps(draw_plan))):
        raise ValueError("Corrected V1 baseline identity or subsampling draws are incompatible")
    candidates = {r["candidate_id"]: r for r in iter_jsonl(folder / files[2])}
    if set(candidates) != {r["candidate_id"] for r in plan} or any(
        any(candidates[r["candidate_id"]][key] != r[key] for key in ("question_id", "benchmark", "candidate_index"))
        or (candidates[r["candidate_id"]]["score_status"] == "ineligible") == r["eligible"] for r in plan
    ):
        raise ValueError("Corrected V1 baseline candidate pool is incompatible")
    outcomes = {(r["question_id"], r["n"], r["draw"]): r
                for name in files[3:] for r in iter_jsonl(folder / name)}
    return candidates, outcomes, {
        "run_id": pool["run_id"], "evaluation_id": folder.name, "score_extraction_policy": CORRECTED_SCORE_POLICY,
        "artifacts_sha256": {name: _digest((folder / name).read_bytes()) for name in files},
    }


def evaluate_m3(path, *, score_policy=None, output_root=None, symbolic_timeouts=None, loader=None, v1_evaluation=None):
    with evaluation_snapshot(path, output_root, symbolic_timeouts) as (folder, symbolic):
        _evaluate_m3(path, folder, symbolic, score_policy, loader, v1_evaluation)
    return folder


def _evaluate_m3(path, folder, symbolic, score_policy, loader, v1_evaluation):
    with run_lock(path):
        manifest, plan, questions, originals, eligibility = (loader or load_m3)(path)
        config = manifest["config"]
        process = config["method"] == "M3-V2"
        if process:
            if score_policy not in (None, m3_process.POLICY, m3_process.CORRECTED_POLICY):
                raise ValueError("V2 uses a versioned process JSON parser")
            score_policy = score_policy or m3_process.CORRECTED_POLICY
        else:
            if score_policy not in (None, m3.STRICT_SCORE_POLICY, CORRECTED_SCORE_POLICY):
                raise ValueError("V1 uses an outcome score parser")
            score_policy = score_policy or CORRECTED_SCORE_POLICY
        verified, attempts = read_verifications(path, manifest, plan, questions, originals, score_policy=score_policy)
    if process:
        for row in verified.values():
            if row["score_status"] == "scored":
                row["process_ranks"] = m3_process.aggregate_process(row["steps"], row["completeness_score"])
    budgets = config["budgets"]
    draws = make_subsample_plan(config["pool_size"], config["subsample_budgets"],
                                seed=config["subsample_seed"], rounds=config["subsample_draws"])
    draw_plan = {"pool_size": config["pool_size"], "seed": config["subsample_seed"],
                 "rounds": config["subsample_draws"], "draws": draws}
    if process:
        baseline, baseline_outcomes, comparison_source = _v1_baseline(manifest, draw_plan, plan, v1_evaluation)
    by_question = defaultdict(list)
    for item, answer in zip(plan, eligibility, strict=True):
        cid = item["candidate_id"]
        row = originals[cid][0]
        by_question[item["question_id"]].append(({**row, **answer}, frozen_answer(answer)))

    def assess(entry):
        qid, rows = entry
        answers = {row["candidate_id"]: answer for row, answer in rows}
        with symbolic.activate(qid):
            return assess_question(questions[qid], [row for row, _ in rows], answers, verified, budgets, draws,
                                   process=process, defer_ambiguous=config.get("defer_ambiguous", False))

    candidate_results, fixed, subsamples = [], [], []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for graded, outcomes in pool.map(assess, by_question.items()):
            for row in graded:
                source = verified.get(row["candidate_id"], {"score_status": "ineligible", "score": None})
                # Full generation and verifier texts are available through the source journals.
                assessment = {key: value for key, value in row.items() if key != "content"}
                assessment.update({k: source.get(k) for k in (
                    "score_status", "score", "verifier_attempt_ids", "verifier_response_id", "verifier_model",
                    "verifier_system_fingerprint",
                    "strict_score_status", "strict_score", "strict_protocol_compliant", "corrected_score_status",
                    "corrected_score_recoverable", "recovery_reason", "duplicate_score_marker", "markdown_score_marker",
                    "extra_final_answer_suffix", "final_answer_marker_count",
                )})
                assessment["verifier_request_id"] = source.get("request_id")
                assessment["verifier_finish_reason"] = source.get("finish_reason")
                assessment["verifier_execution_status"] = source.get("execution_status")
                assessment["verifier_logical_latency_seconds"] = source.get("logical_latency_seconds")
                assessment["verifier_content_characters"] = (
                    len(source["content"]) if isinstance(source.get("content"), str) else None
                )
                if process:
                    v1 = baseline[row["candidate_id"]]
                    if any(row[key] != v1[key] for key in ("correct", "correctness_status")):
                        raise ValueError(f"Original candidate grades differ from the corrected V1 snapshot for "
                                         f"{row['candidate_id']}: saved={v1['correctness_status']}, "
                                         f"recomputed={row['correctness_status']}")
                    assessment.update(
                        steps=source.get("steps"), completeness_score=source.get("completeness_score"),
                        markdown_fence=source.get("markdown_fence"), v1_score=v1["score"], v1_score_status=v1["score_status"],
                        **{key: source.get(key) for key in (
                            "original_process_status", "corrected_process_status", "score_recoverable", "recovery_reasons",
                            "inferred_step_indices", "description_length_violation",
                        )},
                        aggregate_scores=m3_process.display_scores(source["process_ranks"])
                        if "process_ranks" in source else None,
                    )
                candidate_results.append(assessment)
            if process:
                for row in outcomes:
                    ref = baseline_outcomes.pop((row["question_id"], row["n"], row["draw"]))
                    if (list(row["candidate_indices"]) != ref["candidate_indices"] or row["benchmark"] != ref["benchmark"]
                            or any(row[key] != ref[key] for key in ("m1_correct", "oracle_correct"))):
                        raise ValueError(f"Corrected V1 baseline outcomes or draw indices are incompatible for "
                                         f"{row['question_id']}, N={row['n']}, draw={row['draw']}")
                    row.update(v1=ref["m3"], v1_correct=ref["m3_correct"])
            fixed.extend(row for row in outcomes if row["draw"] is None)
            subsamples.extend(row for row in outcomes if row["draw"] is not None)
    if process and baseline_outcomes:
        raise ValueError("Corrected V1 baseline has unmatched outcomes")
    write_rows(folder / "candidate-results.jsonl", candidate_results)
    write_rows(folder / "question-results.jsonl", fixed)
    write_rows(folder / "subsample-results.jsonl", subsamples)
    write_json(folder / "subsample-plan.json", draw_plan)
    subsample_methods = (*PROCESS_METHODS[:-1], "v1") if process else METHODS[:-1]
    write_json(folder / "summary.json", {
        "run_id": manifest["run_id"], "config_id": manifest["config_id"], "eligibility": eligibility_counts(plan),
        "score_extraction_policy": score_policy,
        "symbolic_evaluation": symbolic.provenance(),
        "benchmarks": _summaries(candidate_results, fixed, originals, verified, attempts, budgets, process=process),
        "actual_additional_research_usage": _resources(list(verified.values()), [a for group in attempts.values() for a in group]),
        "subsamples": {method: summarize_subsamples([{**row, "selected_correct": row[f"{method}_correct"]}
                                                     for row in subsamples]) for method in subsample_methods},
        **({"v1_comparison_source": comparison_source, "primary_method": "v2_min"} if process else {}),
    })
