"""Plan or explicitly run the fixed-depth unrestricted refinement pilot."""

import argparse
import asyncio
from pathlib import Path

from tts.m2 import M2_ROOT, configuration, create_m2, load_m2, refine_run, source_inputs, trajectory_rows


REPO_ROOT = Path(__file__).resolve().parents[1]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--prepare", action="store_true", help="Create the run manifest and plan offline.")
    operation.add_argument("--resume", type=Path, help="Preview or continue a saved M2 run.")
    parser.add_argument("--max-depth", type=int, choices=(2, 4, 8), help="Maximum total calls in a new trajectory, default 4.")
    parser.add_argument("--olymmath-16384", action="store_true", help="Plan the OlymMATH-only D=4 output-limit variant.")
    parser.add_argument("--live", action="store_true", help="Authorize paid refinement and configured retries.")
    args = parser.parse_args(argv)
    if Path.cwd() != REPO_ROOT:
        parser.error("Run from the repository root")
    if (args.prepare and args.live) or (args.resume and (args.max_depth is not None or args.olymmath_16384)):
        parser.error("--prepare is offline and --resume uses its recorded configuration")
    try:
        path = args.resume.resolve() if args.resume else None
        if path:
            if path.parent != M2_ROOT.resolve():
                parser.error("Choose a run directly under artifacts/refinement-runs")
            manifest, plan, questions, initial = load_m2(path)
            config = manifest["config"]
            provenance = manifest["initial_solutions"]
            chains, _ = trajectory_rows(path, manifest, plan, questions, initial)
            capacity = sum(
                len(chain) - next((i for i, r in enumerate(chain) if r["execution_status"] == "unfinished"), len(chain))
                for chain in chains.values()
            )
        else:
            config = configuration(args.max_depth or 4, variant="olymmath-16384" if args.olymmath_16384 else None)
            provenance, _, initial = source_inputs(config)
            capacity = (config["max_depth"] - 1) * sum(
                bool(row["content"] and row["content"].strip()) for row, _ in initial.values()
            )
        params = config["request_parameters"]
        print(f"M2 {config['prompt_version']} | {len(provenance)} reused initial solutions | 0 new initial requests")
        print(f"Maximum D={config['max_depth']} | evaluated depths {config['depths']} | "
              f"up to {capacity} additional logical refinement requests")
        print(f"{params['model']} | thinking disabled | temperature {params['temperature']} | "
              f"{params['max_tokens']} output tokens | concurrency {params['max_concurrency']} | "
              f"{params['timeout_seconds']:g} s HTTP timeout | {params['max_retries']} retries")
        if config.get("variant"):
            print(f"{config['variant']} | initial output cap {config['initial_request_parameters']['max_tokens']} "
                  f"| refinement output cap {params['max_tokens']}")
        for seed in provenance:
            print(f"{seed['question_id']} | {seed['candidate_id']} | request {seed['request_id']} | response {seed['response_id']}")
        if not args.live and not args.prepare:
            print("Dry run. Add --live to authorize paid refinement.")
            return 0
        if path is None:
            path = create_m2(M2_ROOT, config, provenance)
        print(f"M2 run directory {path}", flush=True)
        if args.prepare:
            return 0
        from tts.deepseek import DeepSeekClient

        chains = asyncio.run(refine_run(path, client_factory=DeepSeekClient))
        return int(any(row["execution_status"] in ("unfinished", "ambiguous", "blocked_pending_parent")
                       for chain in chains.values() for row in chain))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"M2 stopped ({type(error).__name__}). Check the saved run, source manifests and journals.\n")
    except KeyboardInterrupt:
        parser.exit(130, "M2 interrupted. Inspect saved reservations before continuing.\n")


if __name__ == "__main__":
    raise SystemExit(main())
