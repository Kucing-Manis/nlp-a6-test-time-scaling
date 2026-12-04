"""Export fixed-prefix agreement and unanimous correctness from an offline evaluation."""

import argparse
import csv
from pathlib import Path

from tts.jsonl import iter_jsonl


def agreement_rows(evaluation: Path):
    candidates = {row["candidate_id"]: row for row in iter_jsonl(evaluation / "candidate-evaluations.jsonl")}
    for row in iter_jsonl(evaluation / "question-results.jsonl"):
        n = row["n"]
        valid = largest = rate = unanimous = unanimous_correct = None
        if row["prefix_complete"] and row["selection_status"] in ("selected", "unsuccessful"):
            sizes = row["group_sizes"]
            if n == 1 and candidates[row["selected_candidate_id"]]["parse_status"] == "parsed":
                sizes = [1]
            valid = sum(sizes)
            largest = max(sizes, default=0)
            rate = largest / valid if valid else None
            unanimous = valid > 0 and largest == valid
            unanimous_correct = row["selected_correct"] if unanimous else None
        yield {
            "question_id": row["question_id"], "benchmark": row["benchmark"], "n": n,
            "selection_status": row["selection_status"], "valid_answers": valid, "largest_group": largest,
            "valid_answer_agreement": rate, "valid_answers_unanimous": unanimous,
            "full_budget_unanimous": unanimous and valid == n if unanimous is not None else None,
            "unanimous_answer_correct": unanimous_correct,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("evaluation", type=Path)
    parser.add_argument("output", type=Path, help="New CSV file to write.")
    args = parser.parse_args()
    rows = list(agreement_rows(args.evaluation))
    if not rows:
        parser.error("No fixed-prefix question results are available")
    with args.output.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
