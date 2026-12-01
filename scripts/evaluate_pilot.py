"""Evaluate a saved pilot run entirely offline."""

import argparse
import csv
from pathlib import Path
from uuid import uuid4

from tts.pilot_evaluation import evaluate_pool
from tts.pilot_metrics import summarize_pilot
from tts.pilot_run import FINISHED, RUN_ROOT, load_run, read_candidates, run_lock, write_json, write_rows


def evaluate_run(path: Path) -> Path:
    with run_lock(path):
        manifest, plan, questions = load_run(path)
        candidates, attempts = read_candidates(path, manifest, plan)
    assessments, results, review_candidates, review_references = evaluate_pool(
        candidates, questions, manifest["config"]["prefixes"],
    )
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
    with (output / "summary.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=prefix_rows[0].keys())
        writer.writeheader()
        writer.writerows(prefix_rows)
    write_json(output / "summary.json", {
        "run_id": manifest["run_id"],
        "generation_complete": all(row["execution_status"] in FINISHED for row in candidates),
        "automatic_evaluation_complete": all(not row["unresolved_questions"] and not row["oracle_unresolved_questions"]
                                             for row in prefix_rows),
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
