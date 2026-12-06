"""Run held-out evaluation on stored journals and report shared and standalone resources."""

from collections import Counter, defaultdict
from time import perf_counter
from uuid import uuid4

from . import m2, m3, pilot_run as pilot
from .heldout import COUNTS, Experiment, STAGES, shared_draws
from .heldout_resources import TARIFF, latency_summary, schedule, summarize_resources
from .jsonl import iter_jsonl
from .m2_evaluation import STOPPED, evaluate_m2
from .m3_evaluation import evaluate_m3


def _journal(path):
    return list(iter_jsonl(path / "requests.jsonl")), {r["request_id"] for r in iter_jsonl(path / "dispatch.jsonl")}


def _observations(experiment, cohort, loaders):
    paths = {stage: experiment.stage(cohort, stage) for stage in STAGES}
    manifests = {k: load(paths[k]) for k, load in loaders.items()}
    gen = pilot.read_candidates(paths["A"], *manifests["A"][:2])[0]
    chains, _ = m2.trajectory_rows(paths["B"], *manifests["B"])
    scores = {k: m3.read_verifications(paths[k], *manifests[k][:4],
                                        score_policy=experiment.stage_config(k)["score_extraction_policy"])[0] for k in ("C", "D")}
    rows = {"A": gen, "B": [r for chain in chains.values() for r in chain[1:]],
            **{k: list(v.values()) for k, v in scores.items()}}
    attempts, dispatched = {}, {}
    for stage, path in paths.items():
        attempts[stage], dispatched[stage] = _journal(path)
    return rows, attempts, dispatched, scores


def _by_question(rows):
    result = defaultdict(list)
    for row in rows:
        result[row["question_id"]].append(row)
    return result


def _duration(row):
    return row["logical_latency_seconds"]


def method_jobs(method, budget, generation, refinement, verification):
    """Build standalone jobs for a single question, using terminal logical durations."""
    if method == "M2":
        jobs = [(_duration(generation[0]), None)]
        for row in refinement[:budget - 1]:
            if row["execution_status"] in STOPPED:
                break
            jobs.append((_duration(row), len(jobs) - 1))
        return jobs
    jobs = [(_duration(r), None) for r in generation[:budget]]
    if method.startswith("M3-"):
        jobs.extend((_duration(verification[r["candidate_id"]]), index)
                    for index, r in enumerate(generation[:budget]) if r["candidate_id"] in verification)
    return jobs


def _methods(experiment):
    yield "B1", [1], "A"
    yield "M1", experiment.stage_config("A")["prefixes"], "A"
    yield "M2", experiment.stage_config("B")["depths"], "B"
    yield "M3-V1", experiment.stage_config("C")["budgets"], "C"
    yield "M3-V2", experiment.stage_config("D")["budgets"], "D"


def _standalone(experiment, cohort, rows, attempts, dispatched, scores):
    by_attempt = defaultdict(list)
    for a in (a for stage in attempts.values() for a in stage):
        by_attempt[a["request"]["request_id"]].append(a)
    by_stage_question = {s: _by_question(group) for s, group in rows.items()}
    known_reservations = set().union(*dispatched.values())
    latency_ids = {r["question_id"] for r in experiment.cohorts["repeat"]}
    latency, costs = [], []
    for method, budgets, stage in _methods(experiment):
        for n in budgets:
            for benchmark in COUNTS[cohort]:
                qs = [q["question_id"] for q in experiment.cohorts[cohort] if q["benchmark"] == benchmark]
                workload = []
                latency_values = []
                selection_stage = by_stage_question[stage]
                for qid in qs:
                    generation = by_stage_question["A"][qid]
                    if stage == "B":
                        workload += generation[:1] + [r for r in selection_stage[qid] if r["candidate_index"] <= n]
                    else:
                        workload += generation[:n]
                        if stage != "A":
                            workload += [r for r in selection_stage[qid] if r["candidate_index"] <= n]
                    if qid in latency_ids:
                        jobs = method_jobs(method, n, generation, by_stage_question["B"][qid], scores.get(stage, {}))
                        seconds = schedule(jobs, concurrency=experiment.config["estimated_latency_concurrency"])
                        latency_values.append(seconds)
                        latency.append({"benchmark": benchmark, "question_id": qid, "method": method,
                                        "budget": n, "estimated_seconds": seconds})
                ids = {r["request_id"] for r in workload}
                require_attempts = [a for request in sorted(ids) for a in by_attempt[request]]
                cost = summarize_resources(workload, require_attempts, dispatched=ids & known_reservations)
                label = "depth" if method == "M2" else "candidate_prefix"
                costs.append({"benchmark": benchmark, "method": method, "budget": n, "budget_kind": label,
                              "questions": len(qs), **cost,
                              "known_standardized_usd_per_planned_question": cost["known_standardized_usd"] / len(qs),
                              "estimated_method_latency": latency_summary(latency_values)})
    return costs, latency


def _actual(experiment, cohort, rows, attempts, dispatched):
    timing = experiment.path / "stage-invocations.jsonl"
    timing_rows = list(iter_jsonl(timing)) if timing.exists() else []
    stages = {}
    for stage, outcomes in rows.items():
        records = [r for r in timing_rows if r["cohort"] == cohort and r["stage"] == stage]
        stages[stage] = {**summarize_resources(outcomes, attempts[stage], dispatched=dispatched[stage]),
                         "execution_status_counts": dict(Counter(r["execution_status"] for r in outcomes)),
                         "invocation_count": len(records),
                         "summed_invocation_wall_seconds": sum(r["elapsed_seconds"] for r in records) if records else None}
    # Sum each request journal once, across both independent cohorts.
    journal_counts = Counter()
    experiment_attempts, experiment_dispatched = [], set()
    for name, _, path in experiment.journals():
        saved, reserved = _journal(path)
        experiment_attempts.extend(saved)
        experiment_dispatched.update(reserved)
        journal_counts[name] += len(saved)
    combined = summarize_resources([], experiment_attempts, dispatched=experiment_dispatched)
    for field in ("planned_candidates", "ambiguous_attempt_history_candidates", "terminal_logical_latency_count",
                  "terminal_logical_latency_mean_seconds", "terminal_logical_latency_median_seconds",
                  "terminal_logical_latency_p95_seconds"):
        combined.pop(field)
    return {"by_stage": stages,
            "cohort_total": summarize_resources([r for stage in rows.values() for r in stage],
                                                [a for stage in attempts.values() for a in stage],
                                                dispatched=set().union(*dispatched.values())),
            "experiment_total": {**combined, "recorded_attempts_by_cohort": dict(journal_counts)}}


def _output_quality(snapshot, stage):
    filename = {"A": "candidate-evaluations.jsonl", "B": "step-evaluations.jsonl"}.get(stage, "candidate-results.jsonl")
    rows = list(iter_jsonl(snapshot / filename))
    if stage in ("C", "D"):
        eligible = [r for r in rows if r["score_status"] != "ineligible"]
        complete = [r for r in eligible if r["verifier_execution_status"] == "completed"]
        status = Counter(r["score_status"] for r in eligible)
        truncated = sum(r["verifier_finish_reason"] == "length" for r in complete)
        invalid = sum(r["score_status"] != "scored" and r["verifier_finish_reason"] != "length" for r in complete)
        coverage = {"eligible_slots": len(eligible), "total_slots": len(rows), "scored_slots": status["scored"]}
    else:
        complete = [r for r in rows if r["execution_status"] == "completed" and (stage != "B" or not r["reused_initial"])]
        status = Counter(r["parse_status"] for r in complete)
        truncated = status["truncated"]
        invalid = status["invalid"] + status["extraction_failure"]
        coverage = {}
    return {"completed_outputs": len(complete), "truncated": truncated, "invalid_nontruncated": invalid,
            "truncation_rate": truncated / len(complete) if complete else None,
            "invalid_nontruncated_rate": invalid / len(complete) if complete else None,
            "status_counts": dict(status), **coverage}


def _refinement_oracle(snapshot):
    steps = _by_question(iter_jsonl(snapshot / "step-evaluations.jsonl"))
    result = []
    for row in iter_jsonl(snapshot / "depth-outcomes.jsonl"):
        truths = [r["correct"] for r in steps[row["question_id"]] if r["candidate_index"] <= row["depth"]]
        oracle = (True if True in truths else False if None not in truths else None) if row["execution_resolved"] else None
        result.append({k: row[k] for k in ("question_id", "benchmark", "depth")} | {"oracle_correct": oracle})
    return result


def evaluate(path, cohort, *, evaluate_generation):
    """Evaluate recorded responses only, retaining the native snapshots and coverage reports."""
    path = path.resolve()
    with pilot.run_lock(path):
        started = perf_counter()
        experiment = Experiment(path)
        loaders = {stage: experiment.loader(cohort, stage, grade=True) for stage in STAGES}
        output = path / "evaluations" / cohort / f"evaluation-{uuid4().hex}"
        output.mkdir(parents=True)
        options = {"symbolic_timeouts": experiment.config["symbolic_timeouts"]}
        a = evaluate_generation(experiment.stage(cohort, "A"), output_root=output / "A", loader=loaders["A"],
                                draws=shared_draws(experiment.stage_config("A")), **options)
        b = evaluate_m2(experiment.stage(cohort, "B"), output_root=output / "B", loader=loaders["B"],
                        baseline=a, **options)
        c = evaluate_m3(experiment.stage(cohort, "C"), output_root=output / "C", loader=loaders["C"],
                        score_policy=experiment.stage_config("C")["score_extraction_policy"], **options)
        d = evaluate_m3(experiment.stage(cohort, "D"), output_root=output / "D", loader=loaders["D"],
                        score_policy=experiment.stage_config("D")["score_extraction_policy"], v1_evaluation=c, **options)
        rows, attempts, dispatched, scores = _observations(experiment, cohort, loaders)
        costs, latency = _standalone(experiment, cohort, rows, attempts, dispatched, scores)
        snapshots = dict(zip(STAGES, (a, b, c, d), strict=True))
        pilot.write_rows(output / "estimated-latency.jsonl", latency)
        pilot.write_rows(output / "refinement-oracle.jsonl", _refinement_oracle(b))
        pilot.write_json(output / "summary.json", {"cohort": cohort, "evaluation_wall_seconds": perf_counter() - started,
                         "accuracy_snapshots": {k: p.relative_to(output).as_posix() for k, p in snapshots.items()},
                         "primary_methods": experiment.config["primary"], "tariff": TARIFF,
                         "actual_recorded_resources": _actual(experiment, cohort, rows, attempts, dispatched),
                         "output_quality": {stage: _output_quality(p, stage) for stage, p in snapshots.items()},
                         "standalone_prefix_resources": costs,
                         "estimated_latency_policy": {"concurrency": experiment.config["estimated_latency_concurrency"],
                             "population": "frozen repeat IDs within this cohort; one invocation per question",
                             "order": "ready-time FIFO with declared candidate order for ties",
                             "local_selection_and_grading_included": False}})
        return output
