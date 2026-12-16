"""Plan, run or export the extension V1/V2 prompted scoring at N = 10 (paid only with --live)."""

import argparse
import asyncio
import sys
from collections import Counter
from pathlib import Path

from tts import extension_pool, extension_scores

REPO_ROOT = Path(__file__).resolve().parents[1]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--plan", action="store_true", help="Dry run: print the scoring plan.")
    operation.add_argument("--resume", type=Path, help="Preview or continue a saved scoring run.")
    operation.add_argument("--prepare", action="store_true",
                           help="Freeze the verifier plan and its eligibility offline (no requests).")
    parser.add_argument("--live", action="store_true", help="Authorize paid verifier requests.")
    parser.add_argument("--export", type=Path, help="Write scores.jsonl for a finished run.")
    parser.add_argument("--method", choices=("v1", "v2"), default=None, help="Which prompted verifier.")
    parser.add_argument("--extension-run", type=Path, default=None,
                        help="Extension generation run (default: the single run under artifacts/extension-runs).")
    parser.add_argument("--v1-run", type=Path, default=None,
                        help="V1 run whose frozen eligibility V2 reuses (default: the single m3-v1-* run).")
    args = parser.parse_args(argv)
    if Path.cwd() != REPO_ROOT:
        parser.error("Run from the repository root")

    plan = extension_scores.scoring_plan(extension_pool.pool_questions())
    if args.plan or (not args.live and not args.export and not args.resume and not args.prepare):
        for method, label in (("M3-V1", "V1 outcome"), ("M3-V2", "V2 process")):
            config = extension_scores.configuration(method)
            params = config["request_parameters"]
            counts = Counter(row["question_id"] for row in plan)
            ten = sum(1 for count in counts.values() if count == 10)
            two = sum(1 for count in counts.values() if count == 2)
            print(f"{label} | {len(plan)} planned slots | {len(counts)} questions "
                  f"({ten} at slots 1-10, {two} at slots 9-10) | policy {extension_scores.policy(method)}")
            print(f"  {params['model']} | thinking disabled | temperature {params['temperature']} | "
                  f"{params['max_tokens']} output tokens | concurrency {params['max_concurrency']} | "
                  f"{params['max_retries']} retries")
        print(f"Per benchmark: {dict(sorted(Counter(row['benchmark'] for row in plan).items()))}")
        print("Eligibility is evaluated after generation: a candidate whose own answer does not parse gets no "
              "verifier request and stays in the denominator as unscored.")
        print("Dry run. Add --live --method v1|v2 to authorize paid scoring.")
        return 0

    run = args.extension_run or extension_pool.default_extension_run()
    pool = extension_pool.candidate_pool(run)

    if args.export:
        rows = extension_scores.export_scores(args.export, pool, args.export / "scores.jsonl")
        scored = sum(1 for row in rows if row["score_available"])
        print(f"Exported {len(rows)} rows | scored {scored} | ineligible "
              f"{sum(1 for row in rows if row['score_status'] == 'ineligible')} | {args.export.as_posix()}")
        return 0

    if args.method is None:
        parser.error("--live and --prepare require --method v1 or v2")
    target = "M3-V1" if args.method == "v1" else "M3-V2"
    v1_run = args.v1_run
    if target == "M3-V2" and v1_run is None:
        found = sorted(path for path in extension_scores.SCORES_ROOT.glob("m3-v1-*")
                       if (path / "eligibility.jsonl").exists())
        if len(found) != 1:
            parser.error(f"Expected exactly one V1 run under {extension_scores.SCORES_ROOT}, found {len(found)}")
        v1_run = found[0]

    if args.prepare:
        prepared = extension_scores.prepare(pool, target, v1_run=v1_run)
        path = extension_scores.create_run(prepared)
        eligible = sum(1 for row in prepared["eligibility"] if row["parse_status"] == "parsed")
        print(f"{target} | {len(prepared['slots'])} slots | {eligible} eligible | "
              f"{len(prepared['slots']) - eligible} ineligible | frozen {path.name}")
        return 0

    path = args.resume.resolve() if args.resume else None
    if path is not None:
        if path.parent != extension_scores.SCORES_ROOT.resolve():
            parser.error("Choose a run directly under artifacts/extension-verifier-runs")
        loader = extension_scores.loader(path, pool)
        _, frozen_plan, _, _, eligibility = loader(path)
        print(f"{target} | {len(frozen_plan)} slots | "
              f"{sum(1 for row in eligibility if row['parse_status'] == 'parsed')} eligible | resume {path.name}")
    else:
        prepared = extension_scores.prepare(pool, target, v1_run=v1_run)
        path = extension_scores.create_run(prepared)
        loader = extension_scores.loader(path, pool)
        eligible = sum(1 for row in prepared["eligibility"] if row["parse_status"] == "parsed")
        print(f"{target} | {len(prepared['slots'])} slots | {eligible} eligible | frozen {path.name}")
    print(f"Verifier run directory {path}", flush=True)
    from tts.deepseek import DeepSeekClient

    rows = asyncio.run(extension_scores.m3.verify_run(path, client_factory=DeepSeekClient, loader=loader))
    pending = sum(1 for row in rows.values() if row["execution_status"] in
                  ("unfinished", "ambiguous", "terminal_failure", "transient_failure"))
    print(f"Verifier rows {len(rows)} | unfinished or failed {pending}")
    return int(pending > 0)


if __name__ == "__main__":
    sys.exit(main())
