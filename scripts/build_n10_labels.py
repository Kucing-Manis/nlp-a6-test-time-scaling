"""Assemble the N=10 label directories for the 80-question pool.

AIME: the accepted evaluation file, restricted to slots 1-10 (500 rows).
OlymMATH: the 80 accepted rows (slots 1-8) plus the 220 rows graded by
``scripts/grade_extension_candidates.py`` (300 rows).

Output layout matches what ``v3_combos_symbolic.parsed_groups`` reads: ``<out>/<benchmark>/candidate-evaluations.jsonl``.
"""

import argparse
import json
import sys
from pathlib import Path

AIME_EVAL = Path("artifacts/pilot-runs/pilot-ac8fffa00b9f42cc9995e7dc398d02a4/"
                 "evaluation-d7e58a4f40cf4e8d8df660488dc54400/candidate-evaluations.jsonl")
OLYMMATH_EVAL = Path("artifacts/pilot-runs/pilot-8498fa5f49ee4ff4b10a20151254a292/"
                     "evaluation-df4c13ac303843baa99c98bf44757232/candidate-evaluations.jsonl")
EXTENSION_EVAL = Path("artifacts/extension-scores-n10/labels/extension-candidate-evaluations.jsonl")
DEV_V1 = Path("artifacts/teammate-dev/development/scores/development/v1.jsonl")
DEV_V2 = Path("artifacts/teammate-dev/development/scores/development/v2.jsonl")
NEW_V1 = Path("artifacts/extension-verifier-runs/m3-v1-d6c62a5e00764dcd9224ef480006a926/scores.jsonl")
NEW_V2 = Path("artifacts/extension-verifier-runs/m3-v2-349c0e3fde684879867ae122d1ae9432/scores.jsonl")
N = 10


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--out", type=Path, default=Path("artifacts/extension-scores-n10/labels"))
    args = parser.parse_args(argv)

    aime = [row for row in read(AIME_EVAL) if int(row["candidate_index"]) <= N]
    olymmath = read(OLYMMATH_EVAL) + read(EXTENSION_EVAL)
    olymmath.sort(key=lambda row: (row["question_id"], int(row["candidate_index"])))

    if len(aime) != 500 or len(olymmath) != 300:
        raise SystemExit(f"Unexpected label counts: aime {len(aime)}, olymmath {len(olymmath)}")
    if len({row["candidate_id"] for row in aime + olymmath}) != 800:
        raise SystemExit("Duplicate candidate IDs in the N=10 label set")
    if {row["benchmark"] for row in aime} != {"aime"} or {row["benchmark"] for row in olymmath} != {"olymmath-hard"}:
        raise SystemExit("Benchmark labels do not match the two pools")

    write(args.out / "aime" / "candidate-evaluations.jsonl", aime)
    write(args.out / "olymmath" / "candidate-evaluations.jsonl", olymmath)
    print(f"aime {len(aime)} rows | olymmath {len(olymmath)} rows -> {args.out.as_posix()}")
    print(f"correct: aime {sum(1 for row in aime if row['correct'])}/{len(aime)} | "
          f"olymmath {sum(1 for row in olymmath if row['correct'])}/{len(olymmath)}")

    prompted_dir = args.out.parent / "prompted"
    for name, dev_path, new_path in (("v1", DEV_V1, NEW_V1), ("v2", DEV_V2, NEW_V2)):
        merged = {row["candidate_id"]: row for row in read(dev_path)}
        for row in read(new_path):
            if row["candidate_id"] in merged:
                raise SystemExit(f"{name}: duplicate candidate_id {row['candidate_id']}")
            merged[row["candidate_id"]] = row
        rows = sorted(merged.values(), key=lambda row: (row["question_id"], int(row["candidate_index"])))
        if len(rows) != 800 or len({row["question_id"] for row in rows}) != 80:
            raise SystemExit(f"{name}: expected 800 rows over 80 questions, got {len(rows)}")
        write(prompted_dir / f"{name}.jsonl", rows)
        usable = sum(1 for row in rows if row.get("score_status") == "scored" and row.get("raw_score") is not None)
        print(f"{name}: {len(rows)} rows, {usable} usable -> {(prompted_dir / f'{name}.jsonl').as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
