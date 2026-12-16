"""Plan or explicitly run the 220-slot extension generation (paid only with --live).

Dry run by default: prints the slot ledger and the logical request count and makes no request.
"""

import argparse
import asyncio
import sys
from pathlib import Path

from tts import extension_pool

REPO_ROOT = Path(__file__).resolve().parents[1]


def assert_ledger(manifest: dict) -> None:
    """Refuse to spend if any existing question is asked for a slot outside 9-10."""
    existing, new = extension_pool.split_questions(manifest)
    slots = extension_pool.authorized_slots(manifest)
    by_question = {}
    for question_id, index in slots:
        by_question.setdefault(question_id, []).append(index)
    for question_id in existing:
        if sorted(by_question.get(question_id, [])) != [9, 10]:
            raise SystemExit(f"STOP: existing question {question_id} is planned for {by_question.get(question_id)}")
    for question_id in new:
        if sorted(by_question.get(question_id, [])) != list(range(1, extension_pool.N + 1)):
            raise SystemExit(f"STOP: new question {question_id} is planned for {by_question.get(question_id)}")
    untouched = {question_id: list(range(1, 9)) for question_id in existing}
    for question_id, indices in untouched.items():
        if set(indices) & set(by_question[question_id]):
            raise SystemExit(f"STOP: slots 1-8 of {question_id} would be re-requested")


def print_ledger(manifest: dict) -> None:
    existing, new = extension_pool.split_questions(manifest)
    ledger = extension_pool.slot_ledger(manifest)
    print("Slot ledger (question -> candidate indices to request)")
    for label, ids in (("existing (slots 1-8 reused, untouched)", existing), ("new", new)):
        print(f"  {label}:")
        for question_id in ids:
            print(f"    {question_id} -> {ledger['generation'][question_id]}")
    print(f"  totals: generation {ledger['totals']['generation']} | refinement {ledger['totals']['refinement']} "
          f"| V1 slots {ledger['totals']['scoring']} | V2 slots {ledger['totals']['scoring']}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--plan", action="store_true", help="Dry run: print the ledger and the call count.")
    operation.add_argument("--resume", type=Path, help="Preview or continue a saved extension run.")
    parser.add_argument("--live", action="store_true", help="Authorize paid generation requests.")
    parser.add_argument("--max-requests", type=int, default=None,
                        help="Dispatch at most this many requests in this session (canary).")
    parser.add_argument("--canary", default=None,
                        help="Dispatch only this question's slots (the ten-slot canary of one new question).")
    args = parser.parse_args(argv)
    if Path.cwd() != REPO_ROOT:
        parser.error("Run from the repository root")

    manifest, rows = extension_pool.load_pool()
    assert_ledger(manifest)
    if args.canary:
        _, new = extension_pool.split_questions(manifest)
        if args.canary not in new:
            parser.error("--canary must name one of the twenty new questions")
    config = extension_pool.generation_config()
    path = args.resume.resolve() if args.resume else None
    if path is not None:
        if path.parent != extension_pool.GENERATION_ROOT.resolve():
            parser.error("Choose a run directly under artifacts/extension-runs")
        run_manifest, plan, _ = extension_pool.load_generation_run(path)
    else:
        run_manifest, plan = None, extension_pool.make_plan("preview", manifest, rows)

    parameters = config["request_parameters"]
    print(f"{config['mode']} | {len(extension_pool.pool_questions())} questions | {len(plan)} planned logical "
          f"requests | slots {config['slot_policy']['existing_questions']} (existing) / "
          f"{config['slot_policy']['new_questions']} (new)")
    print(f"{parameters['model']} | thinking disabled | temperature {parameters['temperature']} | "
          f"{parameters['max_tokens']} max output tokens | concurrency {parameters['max_concurrency']} | "
          f"{parameters['max_retries']} retries | {parameters['timeout_seconds']:g} s HTTP timeout")
    print_ledger(manifest)
    if not args.live:
        print("Dry run. Add --live to authorize paid inference.")
        return 0
    if path is None:
        path = extension_pool.create_generation_run(extension_pool.GENERATION_ROOT)
        print(f"Run directory {path}", flush=True)
        run_manifest, plan, _ = extension_pool.load_generation_run(path)
    print(f"Authorized run {path.name} | {len(plan)} logical requests in the frozen plan", flush=True)
    from tts.deepseek import DeepSeekClient

    budget = args.max_requests
    dispatched = {"n": 0}

    def admit() -> bool:
        if budget is None:
            return True
        if dispatched["n"] >= budget:
            print(f"Reached --max-requests {budget}; stopping with the run resumable.", flush=True)
            return False
        dispatched["n"] += 1
        return True

    candidates = asyncio.run(extension_pool.generate_run(
        path, client_factory=DeepSeekClient, admit=admit,
        only={args.canary} if args.canary else None,
    ))
    counts = {}
    for row in candidates:
        counts[row["execution_status"]] = counts.get(row["execution_status"], 0) + 1
    print(f"Saved candidate states {dict(sorted(counts.items()))}")
    failed = counts.get("transient_failure", 0) + counts.get("terminal_failure", 0) + counts.get("ambiguous", 0)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
