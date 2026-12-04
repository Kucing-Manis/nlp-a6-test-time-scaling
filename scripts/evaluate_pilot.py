"""Evaluate a saved pilot run entirely offline."""

import argparse
import csv
from pathlib import Path
from uuid import uuid4

from tts.pilot_evaluation import evaluate_pool, make_subsample_plan
from tts.pilot_metrics import summarize_pilot, summarize_subsamples
from tts.pilot_run import FINISHED, RUN_ROOT, load_run, read_authorized_stage, read_candidates, run_lock, write_json, write_rows


def evaluate_run(path: Path) -> Path:
    with run_lock(path):
        manifest, plan, questions = load_run(path)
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
    output = path / f"evaluation-{uuid4().hex}"
    output.mkdir()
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
    if subsamples is not None:
        draws = [row for row in all_results if "subsample_round" in row]
        write_json(output / "subsample-plan.json", {
            **config["subsampling"], "pool_size": completed_pool_size, "indices_by_budget": subsamples,
        })
        write_rows(output / "subsample-results.jsonl", draws)
        summary["subsample_estimates"] = summarize_subsamples(draws)
    write_json(output / "summary.json", {
        "run_id": manifest["run_id"],
        "generation_complete": (all(row["execution_status"] in FINISHED for row in candidates)
                                if authorized is None else authorized > 0 and completed_pool_size == authorized),
        "automatic_evaluation_complete": bool(prefix_rows) and all(
            not row["unresolved_questions"] and not row["oracle_unresolved_questions"] for row in prefix_rows
        ),
        **stage_status,
        **summary,
    })
    return output


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("run", type=Path, help="Saved run under artifacts/pilot-runs.")
    path = parser.parse_args(argv).run.resolve()
    if path.parent != RUN_ROOT.resolve():
        parser.error("Choose an existing run directly under artifacts/pilot-runs")
    try:
        output = evaluate_run(path)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Offline evaluation stopped ({type(error).__name__}). Check the saved run and lock.\n")
    print(f"Saved offline evaluation to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
