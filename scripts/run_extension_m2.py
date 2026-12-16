"""Plan or explicitly run the 180-slot extension M2 refinement (paid only with --live)."""

import argparse
import asyncio
import sys
from collections import Counter
from pathlib import Path

from tts import extension_m2, extension_pool

REPO_ROOT = Path(__file__).resolve().parents[1]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--plan", action="store_true", help="Dry run: print the refinement plan.")
    operation.add_argument("--resume", type=Path, help="Preview or continue a saved extension M2 run.")
    parser.add_argument("--live", action="store_true", help="Authorize paid refinement requests.")
    args = parser.parse_args(argv)
    if Path.cwd() != REPO_ROOT:
        parser.error("Run from the repository root")

    config = extension_m2.configuration()
    plan = extension_m2.plan_rows()
    params = config["request_parameters"]
    print(f"M2 extension | {len({row['question_id'] for row in plan})} questions | {len(plan)} planned "
          f"refinements | D={config['max_depth']} | depths {config['depths']}")
    print(f"{params['model']} | thinking disabled | temperature {params['temperature']} | "
          f"{params['max_tokens']} output tokens | concurrency {params['max_concurrency']} | "
          f"{params['max_retries']} retries | {params['timeout_seconds']:g} s HTTP timeout")
    counts = Counter(row["benchmark"] for row in plan)
    per_question = Counter(row["question_id"] for row in plan)
    print(f"Per benchmark: {dict(sorted(counts.items()))} | {len(per_question)} questions x "
          f"{sorted(set(per_question.values()))} depths")
    if not args.live:
        print("Dry run. Add --live to authorize paid refinement.")
        return 0

    pool = extension_pool.candidate_pool(extension_pool.default_extension_run())
    prepared = extension_m2.prepare(pool)
    path = args.resume.resolve() if args.resume else None
    if path is not None:
        if path.parent != extension_m2.m2.M2_ROOT.resolve():
            parser.error("Choose a run directly under artifacts/refinement-runs")
    else:
        path = extension_m2.create_run(prepared)
        print(f"M2 run directory {path}", flush=True)
    from tts.deepseek import DeepSeekClient

    chains = asyncio.run(extension_m2.m2.refine_run(path, client_factory=DeepSeekClient,
                                                    loader=extension_m2.loader(prepared)))
    states = Counter(row["execution_status"] for chain in chains.values() for row in chain)
    print(f"Saved trajectory states {dict(sorted(states.items()))}")
    return int(any(status in ("unfinished", "ambiguous", "blocked_pending_parent") for status in states))


if __name__ == "__main__":
    sys.exit(main())
