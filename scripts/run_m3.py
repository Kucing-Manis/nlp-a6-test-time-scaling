"""Preview, freeze, or explicitly run the independent M3 verifier pilot."""

import argparse
import asyncio
from pathlib import Path

from tts import m3

REPO_ROOT = Path(__file__).resolve().parents[1]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--prepare", action="store_true", help="Freeze the verifier plan offline.")
    operation.add_argument("--resume", type=Path, help="Preview or continue the frozen run.")
    parser.add_argument("--v2", action="store_true", help="Use local process scoring for a new frozen run.")
    parser.add_argument("--live", action="store_true", help="Authorize paid verifier requests and transient retries.")
    args = parser.parse_args(argv)
    if Path.cwd() != REPO_ROOT:
        parser.error("Run from the repository root")
    if args.live and not args.resume:
        parser.error("Freeze the run with --prepare, then authorize it with --resume RUN --live")
    if args.v2 and args.resume:
        parser.error("--resume uses the frozen method and configuration")
    try:
        if args.resume:
            path = args.resume.resolve()
            if path.parent != m3.M3_ROOT.resolve():
                parser.error("Choose a run directly under artifacts/verifier-runs")
            manifest, plan, questions, originals, _ = m3.load_m3(path)
            config, sources = manifest["config"], manifest["sources"]
            verification, _ = m3.read_verifications(path, manifest, plan, questions, originals)
            remaining = sum(row["execution_status"] == "unfinished" for row in verification.values())
        else:
            if args.v2:
                config = m3.process_configuration()
                sources, questions, slots, originals, eligibility = m3.process_inputs()
            else:
                config = m3.configuration()
                sources, questions, slots, originals = m3.source_inputs(config)
                eligibility = m3.assess_eligibility(questions, originals)
            path = m3.create_m3(m3.M3_ROOT, config, sources, slots, eligibility) if args.prepare else None
            plan = m3._plan(path.name if path else "preview", slots, eligibility)
            remaining = sum(row["eligible"] for row in plan)
        params = config["request_parameters"]
        print(f"{config['method']} {config['prompt_version']} | {len(questions)} questions | {len(plan)} original candidate slots")
        if "frozen_v1_pool" in sources:
            print(f"Frozen V1 candidate pool {sources['frozen_v1_pool']['run_id']}")
        print(f"Question cohort {sources['m2_run_id']}")
        for source, provenance in sources["generation_runs"].items():
            print(f"Original pool {source} | configuration {provenance['config_id']}")
        for benchmark, counts in m3.eligibility_counts(plan).items():
            eligible = counts.get("eligible", 0)
            print(f"{benchmark} | {eligible}/{counts['slots']} eligible | {counts['slots'] - eligible} excluded")
        for item in plan:
            if not item["eligible"]:
                print(f"Excluded {item['question_id']} candidate {item['candidate_index']} ({item['source_parse_status'] or 'API failure'})")
        print(f"{sum(row['eligible'] for row in plan)} planned verifier requests | {remaining} untouched")
        print(f"{params['model']} | thinking disabled | temperature {params['temperature']} | "
              f"{params['max_tokens']} output tokens | concurrency {params['max_concurrency']} | "
              f"{params['timeout_seconds']:g} s HTTP timeout | {params['max_retries']} retries")
        if path:
            print(f"Run directory {path}", flush=True)
        if not args.live:
            print("Offline preview. Use --resume RUN --live to authorize paid scoring.")
            return 0
        from tts.deepseek import DeepSeekClient

        rows = asyncio.run(m3.verify_run(path, client_factory=DeepSeekClient))
        return int(any(row["execution_status"] in ("unfinished", "ambiguous", "terminal_failure", "transient_failure")
                       for row in rows.values()))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"M3 stopped ({type(error).__name__}). Check the source artifacts and frozen run journals.\n")
    except KeyboardInterrupt:
        parser.exit(130, "M3 interrupted. Inspect saved reservations before continuing.\n")


if __name__ == "__main__":
    raise SystemExit(main())
