"""Offline M2 evaluation for the 80-question extension (60 new + 20 old questions).

The extension M2 run has its own config (cohort and question selection), so the core
``load_m2`` identity check rejects it. This script loads it with the extension loader,
runs the same frozen parser/grader/symbolic policy as ``evaluate_m2``, and merges the
new 60-question outcomes with the already accepted 20-question evaluation. No API call
is made.
"""

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from tts import extension_m2, extension_pool  # noqa: E402
from tts.m2 import trajectory_rows  # noqa: E402
from tts.m2_evaluation import assess_chain, summarize  # noqa: E402
from tts.pilot_evaluation import evaluation_snapshot  # noqa: E402
from tts.pilot_run import write_json, write_rows  # noqa: E402

EXTENSION_RUN = REPO_ROOT / "artifacts/refinement-runs/m2-865627ecd028416a8bb97d48b9a9c239"
OLD_EVALUATION = REPO_ROOT / (
    "artifacts/refinement-runs/m2-ab2dffe7b8a049478d5bb918511a9c43/"
    "evaluation-9ce4fa82bf1a4de5a80e241572a934de/summary.json"
)
OUT_ROOT = REPO_ROOT / "artifacts/extension-scores-n10/m2-eval"


def depth_rows(summary: dict) -> dict[tuple[str, int], dict]:
    rows = {}
    for block in summary["by_benchmark"]:
        for row in block["depths"]:
            rows[(block["benchmark"], row["depth"])] = row
    return rows


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--run", type=Path, default=EXTENSION_RUN)
    parser.add_argument("--old", type=Path, default=OLD_EVALUATION)
    parser.add_argument("--out", type=Path, default=OUT_ROOT)
    parser.add_argument("--symbolic-timeouts", type=float, nargs="+", default=None)
    args = parser.parse_args(argv)
    run = args.run.resolve()

    pool = extension_pool.candidate_pool(extension_pool.default_extension_run())
    prepared = extension_m2.prepare(pool)
    loader = extension_m2.loader(prepared)

    with evaluation_snapshot(run, None, args.symbolic_timeouts) as (output, symbolic):
        manifest, plan, questions, initial = loader(run)
        chains, refinement_attempts = trajectory_rows(run, manifest, plan, questions, initial)
        assessments = []
        outcomes = []
        for question_id, chain in chains.items():
            with symbolic.activate(question_id):
                assessed, results = assess_chain(questions[question_id], chain)
            assessments.extend(assessed)
            outcomes.extend(results)
        depths = list(range(1, manifest["config"]["max_depth"] + 1))
        initial_attempts = [attempt for _, attempts in initial.values() for attempt in attempts]
        summaries = summarize(assessments, outcomes, initial_attempts, refinement_attempts, depths)
        write_rows(output / "step-evaluations.jsonl", assessments)
        write_rows(output / "depth-outcomes.jsonl", outcomes)
        write_json(output / "summary.json", {
            "run_id": manifest["run_id"],
            "config_id": manifest["config_id"],
            "method": "M2",
            "questions": len(chains),
            "by_benchmark": summaries,
            "symbolic_evaluation": symbolic.provenance(),
            "note": "extension M2 run loaded with the extension config; saved-B1 columns are omitted",
        })
        print(f"new 60-question evaluation: {output}")
        new_summary = {"by_benchmark": summaries}

    old = json.loads(Path(args.old).read_text(encoding="utf8"))
    merged: dict[tuple[str, int], dict] = {}
    old_rows = depth_rows(old)
    new_rows = depth_rows(new_summary)
    for (bench, depth), old_row in old_rows.items():
        new_row = new_rows.get((bench, depth))
        if new_row is None:
            continue
        merged[bench, depth] = {
            "benchmark": bench,
            "depth": depth,
            "raw_latest": {
                "correct": old_row["raw_latest"]["correct"] + new_row["raw_latest"]["correct"],
                "planned": old_row["raw_latest"]["planned"] + new_row["raw_latest"]["planned"],
                "resolved": old_row["raw_latest"]["resolved"] + new_row["raw_latest"]["resolved"],
            },
            "fallback_adjusted": {
                "correct": old_row["fallback_adjusted"]["correct"] + new_row["fallback_adjusted"]["correct"],
                "planned": old_row["fallback_adjusted"]["planned"] + new_row["fallback_adjusted"]["planned"],
                "resolved": old_row["fallback_adjusted"]["resolved"] + new_row["fallback_adjusted"]["resolved"],
            },
            "fallback_count": old_row.get("fallback_count", 0) + new_row.get("fallback_count", 0),
            "target_truncations": old_row.get("target_truncations", 0) + new_row.get("target_truncations", 0),
        }

    print()
    print("### M2 at 80 questions (old 20 + new 60; raw / fallback-adjusted)")
    print()
    print("| benchmark | D | raw | adjusted | truncated | fallbacks |")
    print("|---|---:|---:|---:|---:|---:|")
    table = []
    for bench in ("aime", "olymmath-hard", "all"):
        for depth in (1, 2, 3, 4):
            if bench == "all":
                rows = [merged[(b, depth)] for b in ("aime", "olymmath-hard") if (b, depth) in merged]
                raw = sum(r["raw_latest"]["correct"] for r in rows)
                planned = sum(r["raw_latest"]["planned"] for r in rows)
                adjusted = sum(r["fallback_adjusted"]["correct"] for r in rows)
                trunc = sum(r["target_truncations"] for r in rows)
                fallbacks = sum(r["fallback_count"] for r in rows)
            else:
                row = merged.get((bench, depth))
                if row is None:
                    continue
                raw = row["raw_latest"]["correct"]
                planned = row["raw_latest"]["planned"]
                adjusted = row["fallback_adjusted"]["correct"]
                trunc = row["target_truncations"]
                fallbacks = row["fallback_count"]
            table.append({"benchmark": bench, "depth": depth, "raw": raw, "planned": planned,
                          "adjusted": adjusted, "truncated": trunc, "fallbacks": fallbacks})
            print(f"| {bench} | {depth} | {raw}/{planned} | {adjusted}/{planned} | {trunc} | {fallbacks} |")
    print()

    args.out.mkdir(parents=True, exist_ok=True)
    payload = {
        "questions": 80,
        "sources": {"old_20": str(Path(args.old).relative_to(REPO_ROOT)),
                    "new_60": str(Path(output).relative_to(REPO_ROOT))},
        "table": table,
        "merged": {f"{bench}|D{depth}": row for (bench, depth), row in merged.items()},
        "new_summary": new_summary,
    }
    path = args.out / "m2-80.json"
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
