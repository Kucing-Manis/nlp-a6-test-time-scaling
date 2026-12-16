"""Write the N=10 packet inputs (questions + candidate text) for the 80-question pool.

Only the four blind fields are written; ``make_packet.py`` then sanitises and counts them. Nothing
here reads a reference answer or a correctness label.
"""

import argparse
import json
import sys
from pathlib import Path

from tts import extension_pool

REPO_ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("candidate_id", "question_id", "candidate_index", "content")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--out", type=Path, default=Path("artifacts/packets"))
    parser.add_argument("--extension-run", type=Path, default=None)
    args = parser.parse_args(argv)
    if Path.cwd() != REPO_ROOT:
        parser.error("Run from the repository root")

    run = args.extension_run or extension_pool.default_extension_run()
    pool = extension_pool.candidate_pool(run)
    for benchmark in sorted({row["benchmark"] for row in pool["questions"].values()}):
        questions = [{"question_id": qid, "question_text": row["question_text"]}
                     for qid, row in pool["questions"].items() if row["benchmark"] == benchmark]
        candidates = []
        for row in questions:
            for candidate in pool["candidates"][row["question_id"]]:
                record = {key: candidate[key] for key in FIELDS}
                record["candidate_index"] = int(record["candidate_index"])
                record["execution_status"] = candidate["execution_status"]
                candidates.append(record)
        directory = args.out / f"ext-n10-{benchmark}-src"
        directory.mkdir(parents=True, exist_ok=True)
        for name, rows in (("questions.jsonl", questions), ("candidates.jsonl", candidates)):
            with (directory / name).open("w", encoding="utf-8", newline="\n") as stream:
                for row in rows:
                    stream.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"{benchmark}: {len(questions)} questions, {len(candidates)} candidates -> {directory.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
