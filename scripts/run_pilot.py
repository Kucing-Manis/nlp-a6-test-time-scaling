"""Plan or explicitly dispatch the comparative development pilot."""

import argparse
import asyncio
from collections import Counter
from pathlib import Path

from tts.pilot_data import AIME_LATE_SUBSET, AIME_SUBSET, MATH_LEVEL5_SUBSET, OLYMMATH_SUBSET
from tts.pilot_run import (
    AIME_LATE_MODE, AIME_MODE, DEFAULT_SUBSET, FINISHED, LEVEL5_MODE, OLYMMATH_MODE, RUN_ROOT, create_run, generate_run, load_run,
    load_subset, make_plan, pilot_config, prompt_questions, read_authorized_stage, read_candidates, untouched_slots,
    validate_stage,
)


REPO_ROOT = Path(__file__).resolve().parents[1]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--mini", action="store_true", help="Plan six logical requests across three questions.")
    mode.add_argument("--math-level5", action="store_true", help="Plan 80 logical requests across 20 Level 5 MATH questions.")
    mode.add_argument("--aime", action="store_true", help="Plan 80 logical requests across 20 audited AIME questions.")
    mode.add_argument("--aime-late", action="store_true", help="Plan the 1,600-slot late-position AIME experiment.")
    mode.add_argument("--olymmath-hard", action="store_true", help="Plan 80 logical requests across 10 OlymMATH-Hard questions.")
    mode.add_argument("--resume", type=Path, help="Continue the untouched slots in a saved run.")
    parser.add_argument("--stage", type=int, choices=(8, 16, 32), help="Authorize up to this candidate index per question.")
    parser.add_argument("--live", action="store_true", help="Authorize paid API requests.")
    args = parser.parse_args(argv)
    if Path.cwd() != REPO_ROOT:
        parser.error("Run from the repository root")
    path = None
    try:
        if args.resume:
            path = args.resume.resolve()
            if path.parent != RUN_ROOT.resolve():
                parser.error("Choose an existing run directly under artifacts/pilot-runs")
            manifest, plan, _ = load_run(path)
            config = manifest["config"]
            identity = manifest["subset"]
            authorized = read_authorized_stage(path, config)
        else:
            run_mode = LEVEL5_MODE if args.math_level5 else "mini" if args.mini else "full"
            subset_path = MATH_LEVEL5_SUBSET if args.math_level5 else DEFAULT_SUBSET
            if args.aime:
                run_mode, subset_path = AIME_MODE, AIME_SUBSET
            elif args.aime_late:
                run_mode, subset_path = AIME_LATE_MODE, AIME_LATE_SUBSET
            elif args.olymmath_hard:
                run_mode, subset_path = OLYMMATH_MODE, OLYMMATH_SUBSET
            config = pilot_config(run_mode)
            identity, rows = load_subset(subset_path, mode=run_mode)
            questions = prompt_questions(rows)
            plan = make_plan(questions, config, "preview")
            authorized = 0
        try:
            validate_stage(config, authorized, args.stage)
        except ValueError as error:
            parser.error(str(error))
        parameters = config["request_parameters"]
        print(f"{config['mode']} configuration | {len({row['question_id'] for row in plan})} questions | "
              f"{len(plan)} planned logical requests | prefixes {config['prefixes']}")
        print(f"{parameters['model']} | thinking disabled | temperature {parameters['temperature']} | "
              f"{parameters['max_tokens']} max output tokens | concurrency {parameters['max_concurrency']} | "
              f"{parameters['max_retries']} retries | {parameters['timeout_seconds']:g} s HTTP timeout")
        issues = identity["metadata"].get("selected_validation_issues")
        if config["mode"] == AIME_LATE_MODE and args.live and "eligibility_amendment" not in identity["metadata"]:
            parser.error("Late-position AIME live generation requires the corrected v2 subset")
        if config["mode"] in (AIME_MODE, AIME_LATE_MODE) and issues:
            print(f"Review flagged AIME questions before live use: {', '.join(issues)}")
        if args.stage is not None:
            current = read_candidates(path, manifest, plan)[0] if path is not None else plan
            stage_slots = sum(row["candidate_index"] <= args.stage for row in plan)
            additional = len(untouched_slots(current, args.stage))
            print(f"Stage {args.stage} | {stage_slots} cumulative slots | {additional} additional logical requests")
        if not args.live:
            print("Dry run. Add --live to authorize paid inference.")
            return 0
        if path is None:
            path = create_run(RUN_ROOT, subset_path, identity, questions, config)
        print(f"Run directory {path}", flush=True)
        from tts.deepseek import DeepSeekClient

        candidates = asyncio.run(generate_run(path, client_factory=DeepSeekClient, stage=args.stage))
    except FileExistsError:
        parser.exit(1, "Run is locked or a destination exists. Check the run directory before resuming.\n")
    except KeyboardInterrupt:
        parser.exit(130, "Generation interrupted. Review saved candidates before resuming.\n")
    except Exception as error:
        parser.exit(1, f"Pilot stopped ({type(error).__name__}). Check the run files and configuration before resuming.\n")
    counts = Counter(row["execution_status"] for row in candidates)
    print(f"Saved candidate states {dict(sorted(counts.items()))}")
    return 0 if all(status in FINISHED or status == "future_stage" for status in counts) else 1


if __name__ == "__main__":
    raise SystemExit(main())
