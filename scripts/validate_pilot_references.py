"""Check that prepared pilot references parse and compare equal to themselves."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from tts.answer_evaluation import compare_candidates, question_answer_format
from tts.jsonl import iter_jsonl
from tts.pilot_evaluation import parse_pilot_answer


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("questions", type=Path, nargs="?", default=Path("artifacts/pilot-data/seed-42/questions.jsonl"))
    args = parser.parse_args()
    counts = defaultdict(Counter)
    for row in iter_jsonl(args.questions):
        benchmark = row["benchmark"]
        tally = counts[benchmark]
        answer_format = question_answer_format(row["question_text"], benchmark)
        parsed = parse_pilot_answer(row["reference_answer"], benchmark, answer_format=answer_format)
        tally[parsed.status] += 1
        if parsed.status != "parsed":
            print(f"{row['question_id']}: reference {parsed.status}: {parsed.reason}")
            continue
        checked = compare_candidates(parsed, parsed)
        tally[f"self_{checked.status}"] += 1
        if checked.status != "equivalent":
            print(f"{row['question_id']}: self-comparison {checked.status}: {checked.reason}")

    all_verified = bool(counts)
    for benchmark, tally in sorted(counts.items()):
        total = sum(tally[status] for status in ("parsed", "invalid", "evaluator_error", "timeout"))
        self_failures = tally["parsed"] - tally["self_equivalent"]
        print(f"{benchmark}: {tally['parsed']}/{total} parsed, {tally['invalid']} unsupported, "
              f"{tally['evaluator_error']} parse errors, {tally['timeout']} parse timeouts, "
              f"{tally['self_equivalent']} self-equivalent, {self_failures} self-comparison failures")
        all_verified &= tally["self_equivalent"] == total
    raise SystemExit(0 if all_verified else 1)


if __name__ == "__main__":
    main()
