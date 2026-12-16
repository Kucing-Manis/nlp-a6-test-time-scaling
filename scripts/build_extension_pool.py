"""Build the frozen 30-question OlymMATH-Hard extension pool (offline, zero cost).

Ten rows are copied byte-for-byte from the accepted seed-42 subset; twenty rows are added from the
pinned source using the core owner's `remaining_eligible_question_ids`. Nothing here calls an API.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

SOURCE_URL = ("https://huggingface.co/datasets/RUC-AIBOX/OlymMATH/resolve/"
              "b30d1a2812371c1675d3f1ea28b9026a3b0b4eea/data/OlymMATH-EN-HARD.jsonl")
SOURCE_SHA256 = "f43b48f5569a5e6d3068e110f8ce6c5ec641ba4d6ba06d9a91a1c944526b7be4"
SOURCE_DATASET = "RUC-AIBOX/OlymMATH"
SOURCE_REVISION = "b30d1a2812371c1675d3f1ea28b9026a3b0b4eea"
SOURCE_CONFIG = "en-hard"
SOURCE_SPLIT = "test"
BENCHMARK = "olymmath-hard"
QUESTION_PREFIX = "olymmath-hard:"
SCALAR_TYPES = {"integer", "rational", "radical", "numeric_expression", "decimal", "symbolic_constant"}
FIELDS = ("question_id", "benchmark", "question_text", "reference_answer", "source_dataset", "source_config",
          "source_split", "source_example_id", "source_revision", "source_row_index", "template_id",
          "instance_id", "metadata")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def representation(answer: str) -> str:
    """Classify a scalar reference answer. The audit copy is absent from this checkout, so the label is
    derived here from the pinned answer string; it is provenance only and is never read by scoring."""
    value = answer.strip()
    if re.fullmatch(r"[+-]?\d+", value):
        return "integer"
    if re.fullmatch(r"[+-]?\d+\.\d+", value):
        return "decimal"
    if re.fullmatch(r"[+-]?\\frac\{[^{}]+\}\{[^{}]+\}", value):
        return "rational"
    if "\\sqrt" in value:
        return "radical"
    if value in {"\\pi", "e", "\\pi^2"}:
        return "symbolic_constant"
    return "numeric_expression"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--source", type=Path, default=Path("artifacts/external/OlymMATH-EN-HARD.jsonl"))
    parser.add_argument("--exclusions", type=Path,
                        default=Path("artifacts/teammate-dev/development/olymmath-exclusions.json"))
    parser.add_argument("--legacy", type=Path, default=Path("artifacts/pilot-data/olymmath-hard-seed-42"))
    parser.add_argument("--out", type=Path, default=Path("artifacts/pilot-data/olymmath-hard-30"))
    args = parser.parse_args(argv)
    if Path.cwd() != REPO_ROOT:
        parser.error("Run from the repository root")

    digest = sha256(args.source)
    if digest != SOURCE_SHA256:
        raise SystemExit(f"STOP: source sha256 {digest} != pinned {SOURCE_SHA256}")

    source_rows = read_rows(args.source)
    if len(source_rows) != 100:
        raise SystemExit(f"STOP: source has {len(source_rows)} rows, expected 100")
    by_example = {}
    for index, row in enumerate(source_rows):
        example = row.get("unique_id")
        if example != f"OlymMATH-HARD-{index}-EN" or not isinstance(row.get("problem"), str) \
                or not row["problem"].strip() or not isinstance(row.get("answer"), str) or not row["answer"].strip():
            raise SystemExit(f"STOP: malformed source row {index}")
        by_example[example] = (index, row)

    exclusions = json.loads(args.exclusions.read_text(encoding="utf-8"))
    def strip(question_id: str) -> str:
        return question_id.split(":", 1)[1]
    new_ids = [strip(q) for q in exclusions["remaining_eligible_question_ids"]]
    main_ids = {strip(q) for q in exclusions["frozen_main_question_ids"]}
    existing_ids = [strip(q) for q in exclusions["existing_development_question_ids"]]
    excluded_ids = {strip(q["question_id"]) for q in exclusions["previously_excluded_questions"]}

    if len(new_ids) != 20 or len(set(new_ids)) != 20:
        raise SystemExit("STOP: expected exactly 20 distinct remaining-eligible question IDs")
    if len(existing_ids) != 10 or len(set(existing_ids)) != 10:
        raise SystemExit("STOP: expected exactly 10 existing development question IDs")
    for group, ids in (("new", set(new_ids)), ("existing", set(existing_ids))):
        overlap = ids & main_ids
        if overlap:
            raise SystemExit(f"STOP: {group} IDs overlap the frozen held-out main set: {sorted(overlap)}")
    if set(new_ids) & set(existing_ids):
        raise SystemExit("STOP: new and existing development IDs overlap")
    if set(new_ids) & excluded_ids:
        raise SystemExit("STOP: new IDs overlap previously excluded questions")
    missing = [example for example in new_ids + existing_ids if example not in by_example]
    if missing:
        raise SystemExit(f"STOP: IDs missing from the pinned source: {missing}")

    legacy_path = args.legacy / "questions.jsonl"
    legacy_lines = [line for line in legacy_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    legacy_rows = [json.loads(line) for line in legacy_lines]
    legacy_by_id = {row["question_id"]: (line, row) for line, row in zip(legacy_lines, legacy_rows, strict=True)}
    if len(legacy_by_id) != 10 or {row["source_example_id"] for row in legacy_rows} != set(existing_ids):
        raise SystemExit("STOP: legacy subset is not the 10 recorded existing development questions")
    for row in legacy_rows:
        index, source_row = by_example[row["source_example_id"]]
        if index != row["source_row_index"] or normalize(source_row["problem"]) != normalize(row["question_text"]):
            raise SystemExit(f"STOP: legacy question {row['question_id']} disagrees with the pinned source")

    if args.out.exists():
        raise SystemExit(f"STOP: {args.out} already exists; the pool is immutable once built")

    plan_rows = []
    for example in existing_ids:
        plan_rows.append(("existing", by_example[example][0], example))
    for example in new_ids:
        plan_rows.append(("new", by_example[example][0], example))
    plan_rows.sort(key=lambda item: item[1])

    out_lines = []
    for group, index, example in plan_rows:
        question_id = f"{QUESTION_PREFIX}{example}"
        if group == "existing":
            out_lines.append(legacy_by_id[question_id][0])
            continue
        row = by_example[example][1]
        record = {
            "question_id": question_id, "benchmark": BENCHMARK, "question_text": row["problem"],
            "reference_answer": row["answer"], "source_dataset": SOURCE_DATASET, "source_config": SOURCE_CONFIG,
            "source_split": SOURCE_SPLIT, "source_example_id": example, "source_revision": SOURCE_REVISION,
            "source_row_index": index, "template_id": None, "instance_id": None,
            "metadata": {"subject": row["subject"], "evaluation_representation": representation(row["answer"])},
        }
        if tuple(record) != FIELDS:
            raise SystemExit("STOP: field order drifted from the legacy schema")
        out_lines.append(json.dumps(record, ensure_ascii=False))

    questions_bytes = ("\n".join(out_lines) + "\n").encode("utf-8")
    args.out.mkdir(parents=True)
    (args.out / "questions.jsonl").write_bytes(questions_bytes)

    manifest = {
        "schema_version": 1,
        "benchmark": BENCHMARK,
        "questions": len(out_lines),
        "slots_per_question": 10,
        "source": {
            "dataset": SOURCE_DATASET, "config": SOURCE_CONFIG, "split": SOURCE_SPLIT,
            "revision": SOURCE_REVISION, "source_file": "data/OlymMATH-EN-HARD.jsonl",
            "pinned_raw_url": SOURCE_URL, "source_sha256": SOURCE_SHA256, "source_row_count": len(source_rows),
            "local_copy": args.source.as_posix(),
        },
        "existing_development_question_ids": [f"{QUESTION_PREFIX}{example}" for example in existing_ids],
        "new_question_ids": [f"{QUESTION_PREFIX}{example}" for example in new_ids],
        "question_ids": [f"{QUESTION_PREFIX}{example}" for _, _, example in plan_rows],
        "frozen_main_question_ids_count": len(main_ids),
        "previously_excluded_count": len(excluded_ids),
        "disjointness_checks": {
            "new_vs_frozen_main": len(set(new_ids) & main_ids),
            "new_vs_existing": len(set(new_ids) & set(existing_ids)),
            "new_vs_previously_excluded": len(set(new_ids) & excluded_ids),
        },
        "legacy_subset": {
            "path": args.legacy.as_posix(), "questions_sha256": sha256(legacy_path),
            "byte_identical_rows": len(existing_ids),
            "note": "The ten existing rows are copied verbatim; their question_id and text are unchanged.",
        },
        "rows": [
            {"question_id": f"{QUESTION_PREFIX}{example}", "source_row_index": index, "group": group}
            for group, index, example in plan_rows
        ],
        "representation_note": ("metadata.evaluation_representation is derived locally from the pinned answer "
                                "string; the dataset audit copy referenced by the exclusions file is absent from "
                                "this checkout. The field is provenance only and is never read by scoring."),
        "build_command": ("python scripts/build_extension_pool.py --source artifacts/external/OlymMATH-EN-HARD.jsonl "
                          "--exclusions artifacts/teammate-dev/development/olymmath-exclusions.json "
                          "--legacy artifacts/pilot-data/olymmath-hard-seed-42 "
                          "--out artifacts/pilot-data/olymmath-hard-30"),
        "questions_sha256": hashlib.sha256(questions_bytes).hexdigest(),
    }
    (args.out / "manifest.json").write_bytes(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8") + b"\n")

    groups = {group: sum(1 for item in plan_rows if item[0] == group) for group in ("existing", "new")}
    print(f"Pool {args.out.as_posix()} | {len(out_lines)} rows | {groups['existing']} existing "
          f"(byte-identical) + {groups['new']} new")
    print(f"Source sha256 {digest} | questions sha256 {manifest['questions_sha256']}")
    print(f"Order (source_row_index): {', '.join(str(index) for _, index, _ in plan_rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
