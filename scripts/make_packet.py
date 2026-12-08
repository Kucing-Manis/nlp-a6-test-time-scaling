"""Build a sanitized packet (questions + candidate text) from local run artifacts.

Strips reference answers, correctness labels and any other evaluation field so the packet can be
handed to a blind scorer. Refuses to write a packet if a reference or label field survives.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

QUESTION_FIELDS = ("question_id", "question_text")
CANDIDATE_FIELDS = ("candidate_id", "question_id", "candidate_index", "content")
FORBIDDEN = {"correct", "correctness_status", "reference_answer", "reference", "label", "score"}


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf8") as f:
        return [json.loads(line) for line in f if line.strip()]


def check(rows: list[dict], name: str) -> None:
    for row in rows:
        leaked = FORBIDDEN & set(row)
        if leaked:
            raise SystemExit(f"{name} still carries {sorted(leaked)}; refusing to write the packet")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", required=True, help="questions.jsonl with question_id/question_text")
    ap.add_argument("--candidates", required=True,
                    help="candidates.jsonl or candidate-evaluations.jsonl")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    questions = [
        {k: q[k] for k in QUESTION_FIELDS if k in q} for q in read_jsonl(Path(args.questions))
    ]
    candidates = []
    for c in read_jsonl(Path(args.candidates)):
        if c.get("execution_status", "completed") != "completed":
            continue
        record = {k: c[k] for k in CANDIDATE_FIELDS if k in c}
        record["candidate_index"] = int(record["candidate_index"])
        candidates.append(record)

    check(questions, "questions")
    check(candidates, "candidates")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("questions.jsonl", questions), ("candidates.jsonl", candidates)):
        with (out / name).open("w", encoding="utf8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"packet written to {out}: {len(questions)} questions, {len(candidates)} candidates")


if __name__ == "__main__":
    main()
