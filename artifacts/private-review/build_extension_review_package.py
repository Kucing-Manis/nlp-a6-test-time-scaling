"""Build the private review package for the 220 new development candidates (offline, private).

Reads the 220 development labels produced by scripts/grade_extension_candidates.py and joins the
question text and reference answer from the development OlymMATH-Hard pool. Writes one JSONL row per
candidate under artifacts/private-review/ (gitignored). Development-only: no held-out rows, no
credentials, no artifact outside the 220 candidates. Private to the core author; do not commit.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LABELS = REPO_ROOT / "artifacts/extension-scores-n10/labels/extension-candidate-evaluations.jsonl"
DEFAULT_QUESTIONS = REPO_ROOT / "artifacts/pilot-data/olymmath-hard-30/questions.jsonl"
DEFAULT_OUT = REPO_ROOT / "artifacts/private-review/extension-220-candidate-review.jsonl"


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--labels", type=Path, default=DEFAULT_LABELS)
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    labels = read_jsonl(args.labels)
    questions = {row["question_id"]: row for row in read_jsonl(args.questions)}
    if len(labels) != 220:
        raise SystemExit(f"Expected 220 labels, found {len(labels)}")
    if len({row["candidate_id"] for row in labels}) != 220:
        raise SystemExit("Duplicate candidate_id in labels")

    rows = []
    for label in labels:
        question_id = label["question_id"]
        if question_id not in questions:
            raise SystemExit(f"Question {question_id} not in the development question pool")
        question = questions[question_id]
        if question["benchmark"] != label["benchmark"]:
            raise SystemExit(f"Benchmark mismatch for {label['candidate_id']}")
        correct = bool(label["correct"])
        rows.append({
            "package": "extension-220-candidate-private-review",
            "benchmark": label["benchmark"],
            "question_id": question_id,
            "question_text": question["question_text"],
            "reference_answer": question["reference_answer"],
            "candidate_id": label["candidate_id"],
            "candidate_index": label["candidate_index"],
            "generated_answer": label["content"],
            "execution_status": label.get("execution_status"),
            "extraction_status": label.get("extraction_status"),
            "answer_text": label.get("answer_text"),
            "parse_status": label.get("parse_status"),
            "parse_reason": label.get("parse_reason"),
            "answer_format": label.get("answer_format"),
            "assigned_grade": "correct" if correct else "incorrect",
            "correct": correct,
            "correctness_status": label.get("correctness_status"),
            "correctness_reason": label.get("correctness_reason"),
            "reference_parse_status": label.get("reference_parse_status"),
        })

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")

    digest = hashlib.sha256(args.out.read_bytes()).hexdigest()
    print(f"rows: {len(rows)}")
    print(f"benchmarks: {dict(Counter(row['benchmark'] for row in rows))}")
    print(f"grades: {dict(Counter(row['assigned_grade'] for row in rows))}")
    print(f"questions: {len({row['question_id'] for row in rows})}")
    print(f"sha256: {digest}")
    print(f"bytes: {args.out.stat().st_size}")
    print(f"out: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
