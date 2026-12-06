"""Plan, prepare, execute one authorized held-out stage, or evaluate offline."""

import argparse
import asyncio
import json
from pathlib import Path

from tts import heldout
from tts.deepseek import DeepSeekClient
from tts.heldout_evaluation import evaluate
from tts.jsonl import iter_jsonl
from tts.pilot_run import write_json

if __package__:
    from .evaluate_pilot import evaluate_run
else:
    from evaluate_pilot import evaluate_run


def preview(data, resource_path):
    frozen, _ = heldout.read_frozen(data)
    config = heldout.configuration()
    resources = heldout.read(resource_path)
    heldout.require(resources["tariffs_usd_per_million_in_hit_miss_output_order"]["off_peak"] == [0.003, 0.15, 0.60],
                    "Resource forecast uses different reference tariffs")
    maxima = heldout.maximum_requests()
    estimates = {}
    for assumption, scenario in resources["plans"]["agreed"].items():
        blocks = scenario["blocks"]
        stages = {cohort: {stage: {"expected_logical_requests": row["logical_requests"],
                                  "expected_retries": row["expected_retries_at_observed_rate"],
                                  "idealized_service_hours": {k: row["ideal_hours"][k] for k in ("5", "10")},
                                  "known_token_cost_projection_usd": row["cost"]["off_peak"]["observed_cache_mix"]["usd"]}
                           for stage, row in zip(heldout.STAGES, (blocks[block]["stages"][k]
                                                               for k in ("generation", "m2", "v1", "v2")), strict=True)}
                  for cohort, block in (("main", "main"), ("repeat", "repeat_1"))}
        total = sum(row["known_token_cost_projection_usd"] for group in stages.values() for row in group.values())
        estimates[assumption] = {"by_stage": stages, "combined_projected_usd": total,
                                 "projected_cny_at_planning_rate": total * resources["planning_cny_per_usd"]}
    return {"frozen_dataset_manifest_sha256": frozen, "configuration": config,
            "configuration_sha256": heldout.digest(config), "maximum_logical_requests": maxima,
            "combined_maximum_logical_requests": sum(sum(stages.values()) for stages in maxima.values()),
            "planning_cny_per_usd": resources["planning_cny_per_usd"],
            "team_ceiling_cny": resources["team_ceiling_cny"], "recorded_development_cny": resources["recorded_development_cny"],
            "resource_plan_sha256": heldout.file_digest(resource_path), "reference_cost_forecasts": estimates,
            "authoritative_development": heldout.authoritative_configs(resource_path)}


def stage_preview(path, cohort, stage):
    experiment = heldout.Experiment(path)
    if stage == "E":
        return {"cohort": cohort, "stage": stage, "maximum_new_logical_requests": 0}
    directory = experiment.stage(cohort, stage)
    stage_limit = heldout.maximum_requests()[cohort][stage]
    reserved = 0
    if directory.exists():
        manifest = heldout.read(directory / "manifest.json")
        stage_limit = manifest.get("planned_verifier_requests", manifest.get("planned_refinements", stage_limit))
        reserved = sum(1 for _ in iter_jsonl(directory / "dispatch.jsonl"))
    _, originals = experiment.originals(cohort, require_final=False)
    return {"cohort": cohort, "stage": stage, "run_id": directory.name,
            "generation_status_counts": dict(heldout.Counter(r["execution_status"] for r, _ in originals.values())),
            "stage_manifest_exists": directory.exists(), "reserved_logical_requests": reserved,
            "maximum_new_logical_requests": stage_limit - reserved}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("plan", help="Validate and preview the frozen configuration without network access")
    commands.add_parser("prepare", help="Freeze a main and repeat run locally without dispatch")
    run = commands.add_parser("run", help="Preview, dispatch one stage, or run an offline evaluation")
    run.add_argument("experiment", type=Path)
    run.add_argument("--cohort", required=True, choices=tuple(heldout.COUNTS))
    run.add_argument("--stage", required=True, choices=(*heldout.STAGES, "E"))
    authorization = run.add_mutually_exclusive_group()
    authorization.add_argument("--live", action="store_true", help="Authorize paid calls for exactly this stage")
    authorization.add_argument("--offline", action="store_true", help="Execute stage E using only stored journals")
    run.add_argument("--concurrency", choices=(5, 10), default=10, type=int)
    run.add_argument("--max-logical", type=int, help="Experiment-wide cap on durable logical reservations")
    run.add_argument("--max-attempt-reservations", type=int, help="Experiment-wide cap counting the worst retry allowance per reservation")
    run.add_argument("--stop-known-usd", help="Pause new dispatch at this recorded standardized-cost subtotal")
    args = parser.parse_args(argv)
    if args.command != "run":
        plan = preview(heldout.ROOT / "data", heldout.RESOURCE_PLAN)
        if args.command == "prepare":
            path = heldout.prepare(heldout.ROOT / "runs", heldout.ROOT / "data",
                                   sources=plan["authoritative_development"], resource_sha256=plan["resource_plan_sha256"])
            planning = heldout.ROOT / "planning"
            planning.mkdir(parents=True, exist_ok=True)
            plan["experiment"] = path.as_posix()
            write_json(planning / f"{path.name}.json", plan)
        print(json.dumps(plan, indent=2))
        return 0
    path = args.experiment.resolve()
    if path.parent != (heldout.ROOT / "runs").resolve():
        parser.error("Choose an experiment directly under artifacts/held-out/runs")
    if args.stage == "E" and args.live or args.stage != "E" and args.offline:
        parser.error("Use --live only for stages A–D and --offline only for stage E")
    if args.offline:
        output = evaluate(path, args.cohort, evaluate_generation=evaluate_run)
        print(f"Saved offline evaluation to {output}")
    elif args.live:
        asyncio.run(heldout.execute_stage(path, args.cohort, args.stage, client_factory=DeepSeekClient, paid_authorized=True,
                                          workers=args.concurrency, logical_limit=args.max_logical,
                                          attempt_reservation_limit=args.max_attempt_reservations,
                                          known_cost_limit=args.stop_known_usd))
        print(json.dumps(stage_preview(path, args.cohort, args.stage), indent=2))
    else:
        print(json.dumps(stage_preview(path, args.cohort, args.stage), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
