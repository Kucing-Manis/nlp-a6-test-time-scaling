"""Build a sanitized packet (questions + candidate text) from local run artifacts.

Strips reference answers, correctness labels and any other evaluation field so the packet can be
handed to a blind scorer. Refuses to write a packet if a reference or label field survives.

Also writes ``manifest.json`` next to the two JSONL files, recording how many input rows were
skipped and why. ``scripts/export_scores.py`` reads that count so the scoring manifest can report
``skipped`` without ever opening a run directory that holds labels.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

QUESTION_FIELDS = ("question_id", "question_text")
CANDIDATE_FIELDS = ("candidate_id", "question_id", "candidate_index", "content")
FORBIDDEN = {
    "correct",
    "correctness_status",
    "reference_answer",
    "reference",
    "label",
    "score",
    "answer",
    "final_answer",
    "gold",
    "is_correct",
}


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
    statuses: Counter[str] = Counter()
    candidates = []
    for c in read_jsonl(Path(args.candidates)):
        status = c.get("execution_status", "completed")
        statuses[status] += 1
        if status != "completed":
            continue
        record = {k: c[k] for k in CANDIDATE_FIELDS if k in c}
        record["candidate_index"] = int(record["candidate_index"])
        candidates.append(record)

    check(questions, "questions")
    check(candidates, "candidates")

    skipped = sum(n for status, n in statuses.items() if status != "completed")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("questions.jsonl", questions), ("candidates.jsonl", candidates)):
        with (out / name).open("w", encoding="utf8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    manifest = {
        "questions": len(questions),
        "candidates": len(candidates),
        "source_questions": str(args.questions),
        "source_candidates": str(args.candidates),
        "counts": {
            "input_rows": sum(statuses.values()),
            "completed": statuses.get("completed", 0),
            "skipped": skipped,
            "skipped_by_status": {
                status: n for status, n in sorted(statuses.items()) if status != "completed"
            },
        },
        "fields_kept": {"questions": list(QUESTION_FIELDS), "candidates": list(CANDIDATE_FIELDS)},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")

    print(
        f"packet written to {out}: {len(questions)} questions, {len(candidates)} candidates, "
        f"{skipped} skipped"
    )


if __name__ == "__main__":
    main()
