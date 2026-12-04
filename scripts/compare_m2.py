"""Compare saved OlymMATH refinement evaluations at the two output limits."""

import argparse
import json
from pathlib import Path

from tts.jsonl import iter_jsonl
from tts.m2 import M2_ROOT, load_m2


def comparison(original: Path, variant: Path) -> dict:
    seeds, coverage, matching_configs, rows = [], [], [], []
    for directory, limit in ((original, 8192), (variant, 16384)):
        manifest, _, _, _ = load_m2(directory.parent)
        config = manifest["config"]
        params = config["request_parameters"]
        summary = json.loads((directory / "summary.json").read_bytes())
        if (
            params["max_tokens"] != limit or config["max_depth"] != 4
            or (limit == 16384 and config.get("variant") != "olymmath-16384")
            or summary["run_id"] != manifest["run_id"] or summary["config_id"] != manifest["config_id"]
        ):
            raise ValueError("Evaluation identity or refinement configuration does not match")
        selected = {s["question_id"]: s for s in manifest["initial_solutions"] if s["benchmark"] == "olymmath-hard"}
        data = next(group for group in summary["by_benchmark"] if group["benchmark"] == "olymmath-hard")
        if [d["depth"] for d in data["depths"]] != [1, 2, 3, 4]:
            raise ValueError("Reevaluate both runs at every integer depth first")
        entries = [r for r in iter_jsonl(directory / "depth-outcomes.jsonl") if r["benchmark"] == "olymmath-hard"]
        indexed = {(r["question_id"], r["depth"]): r for r in entries}
        if set(indexed) != {(q, d) for q in selected for d in range(1, 5)} or len(indexed) != len(entries):
            raise ValueError("Evaluation rows do not match the paired plan")
        seeds.append(selected)
        rows.append(indexed)
        matching_configs.append((
            config["prompt_template"], config["answer_formats"], {k: v for k, v in params.items() if k != "max_tokens"},
        ))
        coverage.append({"evaluation": directory.as_posix(), "run_id": manifest["run_id"],
                         "config_id": manifest["config_id"], "refinement_max_tokens": limit, **data})
    if seeds[0] != seeds[1] or matching_configs[0] != matching_configs[1]:
        raise ValueError("The two runs do not share initial provenance, prompts, and non-limit settings")
    pairs = []
    fields = ("latest_correct", "method_correct", "execution_status", "latest_correctness_status", "fallback_depth")
    for qid, depth in sorted(rows[0]):
        pair = {label: {k: saved[qid, depth][k] for k in fields}
                for label, saved in zip(("8192", "16384"), rows, strict=True)}
        if depth == 1 and pair["8192"] != pair["16384"]:
            raise ValueError(f"D=1 grades disagree for {qid}")
        pairs.append({"question_id": qid, "depth": depth, **pair})
    return {
        "benchmark": "olymmath-hard", "configurations": coverage, "paired_outcomes": pairs,
        "interpretation": "Matched questions and reused initials, with separate stochastic refinement responses.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("original", type=Path, help="Saved 8192-token integer-depth evaluation directory.")
    parser.add_argument("variant", type=Path, help="Saved 16384-token integer-depth evaluation directory.")
    parser.add_argument("output", type=Path, help="New JSON report path.")
    args = parser.parse_args()
    paths = [p.resolve() for p in (args.original, args.variant)]
    if any(p.parent.parent != M2_ROOT.resolve() or not p.name.startswith("evaluation-") for p in paths):
        parser.error("Choose evaluation directories directly under saved refinement runs")
    try:
        report = comparison(*paths)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"M2 comparison stopped. {error}\n")
    print(f"Saved paired M2 comparison to {args.output}")


if __name__ == "__main__":
    main()
