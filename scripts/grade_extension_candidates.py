"""Grade the 220 extension candidates against their references (offline, development only).

The accepted development labels cover the 160 slots that existed at N=8. The extension adds slots 9-10
to the ten existing OlymMATH questions and ten slots to twenty new ones, so those 220 candidates need a
label before any N=10 accuracy can be computed. Grading uses the frozen development policy unchanged
(``pilot_evaluation._parse_candidate`` + ``_grade``), never the verifier scores.

This is the only place in the extension path that reads a reference answer, and it writes labels to a
separate file that no scoring input reads.
"""

import argparse
import sys
from pathlib import Path

from tts import extension_pool
from tts.answer_evaluation import SymbolicEvaluation, question_answer_format
from tts.pilot_evaluation import _grade, _parse_candidate, parse_pilot_answer

REPO_ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("benchmark", "candidate_id", "candidate_index", "question_id", "request_id", "execution_status",
          "attempt_count", "content", "finish_reason", "error", "logical_latency_seconds", "answer_format",
          "extraction_status", "answer_text", "parse_status", "parse_reason", "correct",
          "correctness_reason", "reference_parse_status", "correctness_status")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--extension-run", type=Path, default=None)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if Path.cwd() != REPO_ROOT:
        parser.error("Run from the repository root")

    pool = extension_pool.candidate_pool(args.extension_run or extension_pool.default_extension_run())
    existing = set(pool["existing"])
    rows = []
    for question_id in pool["existing"] + pool["new"]:
        question = pool["questions"][question_id]
        answer_format = question_answer_format(question["question_text"], question["benchmark"])
        for candidate in pool["candidates"][question_id]:
            if question_id in existing and candidate["candidate_index"] <= 8:
                continue  # already labelled by the accepted development evaluation
            rows.append({"question_id": question_id, "benchmark": question["benchmark"],
                         "answer_format": answer_format, "candidate": candidate,
                         "reference": question["reference_answer"]})
    if len(rows) != 220:
        raise SystemExit(f"Expected 220 unlabelled candidates, found {len(rows)}")

    graded = []
    with SymbolicEvaluation().activate():
        for item in rows:
            candidate = item["candidate"]
            row = {key: candidate.get(key) for key in (
                "benchmark", "candidate_id", "candidate_index", "question_id", "request_id",
                "execution_status", "attempt_count", "content", "finish_reason", "error",
                "logical_latency_seconds",
            )}
            parsed_row, parsed = _parse_candidate(row, item["answer_format"])
            reference = parse_pilot_answer(item["reference"], item["benchmark"], answer_format=item["answer_format"])
            _grade(parsed_row, parsed, reference)
            graded.append({key: parsed_row.get(key) for key in FIELDS})

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="\n") as stream:
        for row in graded:
            stream.write(__import__("json").dumps(row, ensure_ascii=False) + "\n")
    from collections import Counter
    print(f"graded {len(graded)} candidates -> {args.out.as_posix()}")
    print(f"  correct {dict(Counter(r['correct'] for r in graded))}")
    print(f"  status  {dict(Counter(r['correctness_status'] for r in graded))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
