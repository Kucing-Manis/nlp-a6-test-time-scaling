"""Evaluate a saved pilot run entirely offline."""

import argparse
import csv
from pathlib import Path

from tts.pilot_evaluation import add_symbolic_timeout_option, evaluate_pool, evaluation_snapshot, make_subsample_plan
from tts.pilot_metrics import summarize_pilot, summarize_subsamples
from tts.pilot_run import FINISHED, RUN_ROOT, load_run, read_authorized_stage, read_candidates, run_lock, write_json, write_rows


def evaluate_run(path: Path, *, output_root=None, symbolic_timeouts=None, loader=None, draws=None) -> Path:
    with evaluation_snapshot(path, output_root, symbolic_timeouts) as (output, symbolic):
        _evaluate_run(path, output, symbolic, loader, draws)
    return output


def _evaluate_run(path, output, symbolic, loader, draws):
    with run_lock(path):
        manifest, plan, questions = (loader or load_run)(path)
        candidates, attempts = read_candidates(path, manifest, plan)
        authorized = read_authorized_stage(path, manifest["config"])
    config = manifest["config"]
    prefixes = config["prefixes"]
    stage_status = {}
    subsamples = None
    if authorized is not None:
        prefixes = [n for n in prefixes if n <= authorized]
    if "subsampling" in config:
        limit = config["candidates_per_question"] if authorized is None else authorized
        active = [row for row in candidates if row["candidate_index"] <= limit]
        first_pending = min((row["candidate_index"] for row in active if row["execution_status"] not in FINISHED),
                            default=limit + 1)
        completed_pool_size = first_pending - 1
        subsamples = make_subsample_plan(completed_pool_size, prefixes, **config["subsampling"])
    if draws is not None:
        subsamples = draws
    if authorized is not None:
        stage_status = {"staging": {
            "authorized_candidate_limit": authorized, "authorized_slots": len(active),
            "future_stage_slots": len(candidates) - len(active), "completed_pool_size": completed_pool_size,
            "full_pool_complete": completed_pool_size == config["candidates_per_question"],
        }}
    assessments, all_results, review_candidates, review_references = evaluate_pool(
        candidates, questions, prefixes, subsamples=subsamples,
    )
    results = [row for row in all_results if "subsample_round" not in row]
    summary = summarize_pilot(assessments, results, attempts)
    for filename, rows in (
        ("candidates.jsonl", candidates), ("candidate-evaluations.jsonl", assessments),
        ("question-results.jsonl", results), ("manual-candidates.jsonl", review_candidates),
        ("manual-references.jsonl", review_references),
    ):
        write_rows(output / filename, rows)
    prefix_rows = summary["prefix_attribution"]
    if prefix_rows:
        with (output / "summary.csv").open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=prefix_rows[0].keys())
            writer.writeheader()
            writer.writerows(prefix_rows)
    draws = []
    if subsamples is not None:
        draws = [row for row in all_results if "subsample_round" in row]
        draw_metadata = {**config["subsampling"], "pool_size": completed_pool_size} if "subsampling" in config else config["draw_protocol"]
        write_json(output / "subsample-plan.json", {**draw_metadata, "indices_by_budget": subsamples})
        write_rows(output / "subsample-results.jsonl", draws)
        summary["subsample_estimates"] = summarize_subsamples(draws)
    write_json(output / "summary.json", {
        "run_id": manifest["run_id"],
        "generation_complete": (all(row["execution_status"] in FINISHED for row in candidates)
                                if authorized is None else authorized > 0 and completed_pool_size == authorized),
        "automatic_evaluation_complete": bool(prefix_rows) and all(
            not row["unresolved_questions"] and not row["oracle_unresolved_questions"] for row in prefix_rows
        ) and all(row["selected_correct"] is not None and row["oracle_correct"] is not None for row in draws),
        "symbolic_evaluation": symbolic.provenance(),
        **stage_status,
        **summary,
    })


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("run", type=Path, help="Saved run under artifacts/pilot-runs.")
    add_symbolic_timeout_option(parser)
    args = parser.parse_args(argv)
    path = args.run.resolve()
    if path.parent != RUN_ROOT.resolve():
        parser.error("Choose an existing run directly under artifacts/pilot-runs")
    try:
        output = evaluate_run(path, symbolic_timeouts=args.symbolic_timeouts)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Offline evaluation stopped ({type(error).__name__}). See evaluation-diagnostics.json in the new snapshot if created.\n")
    print(f"Saved offline evaluation to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
