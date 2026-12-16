"""Extension M2 refinements: 180 new slots (D = 2, 3, 4) on the 60 uncovered questions.

Reuses the frozen M2 prompt, answer formats and request parameters. Only the cohort label and the
question selection differ from the accepted M2 run, which is why this is a separate run rather than an
edit of the existing one.
"""

import json
from pathlib import Path

from . import m2
from .extension_pool import M2_SOURCE_RUN, covered_question_ids, refinement_plan
from .pilot_run import _digest, _json_bytes, _message, prompt_questions


def configuration() -> dict:
    base = m2.configuration(4)
    return {
        **base, "cohort": "extension-n10",
        "selection": ("Use all 80 extension question IDs sorted, minus the 20 that already have a trajectory "
                      f"in {M2_SOURCE_RUN.name}; reuse candidate index 1 for each question."),
    }


def provenance(pool: dict) -> list[dict]:
    """One seed per uncovered question, with the same identity checks the core M2 runner applies."""
    covered = set(covered_question_ids())
    config = configuration()
    initial_params = config.get("initial_request_parameters", config["request_parameters"])
    by_path = {run["path"]: run for run in pool["runs"].values()}
    questions = {question.question_id: question for question in prompt_questions(pool["questions"].values())}
    seeds = []
    for question_id in sorted(pool["questions"]):
        if question_id in covered:
            continue
        candidate = pool["candidates"][question_id][0]
        if candidate["candidate_index"] != 1:
            raise ValueError(f"{question_id} does not start at candidate index 1")
        row, record = pool["originals"][candidate["candidate_id"]]
        if row["execution_status"] != "completed" or not (row["content"] or "").strip() or not record:
            raise ValueError(f"Missing completed candidate 1 for {question_id}")
        response = record[-1]["response"]
        source_run = Path(pool["candidate_run"][candidate["candidate_id"]])
        source = by_path[source_run]
        expected_message = _message(questions[question_id], source["manifest"]["config"])
        expected = [{"role": expected_message.role, "content": expected_message.content}]
        if not response or response["model"] != initial_params["model"] or any(
            attempt["request"]["messages"] != expected or attempt["parameters"] != initial_params
            for attempt in record
        ):
            raise ValueError(f"Initial model, settings, or logged prompt mismatch for {question_id}")
        subset = source["manifest"].get("subset") or source["manifest"].get("pool") or {}
        seeds.append({
            "question_id": question_id, "benchmark": candidate["benchmark"],
            "source_run": source_run.as_posix(), "source_run_id": source_run.name,
            "source_config_id": source["manifest"]["config_id"],
            "source_subset_sha256": subset.get("questions_sha256"),
            "source_manifest_sha256": _digest((source_run / "manifest.json").read_bytes()),
            "source_evaluation": None, "candidate_id": candidate["candidate_id"],
            "request_id": candidate["request_id"], "response_id": response["provider_response_id"],
            "attempt_ids": [attempt["attempt_id"] for attempt in record],
            "attempts_sha256": _digest(_json_bytes(record)),
            "initial_parameters": record[-1]["parameters"], "returned_model": response["model"],
            "initial_response_usage": response["usage"],
            "logical_latency_seconds": candidate["logical_latency_seconds"],
        })
    if len(seeds) != 60:
        raise ValueError(f"Extension M2 covers {len(seeds)} seeds, expected 60")
    return seeds


def prepare(pool: dict) -> dict:
    seeds = provenance(pool)
    questions = {question_id: row for question_id, row in pool["questions"].items()}
    initial = {seed["question_id"]: pool["originals"][seed["candidate_id"]] for seed in seeds}
    return {"config": configuration(), "provenance": seeds, "questions": questions, "initial": initial}


def create_run(prepared: dict, *, run_id: str | None = None) -> Path:
    return m2.create_m2(m2.M2_ROOT, prepared["config"], prepared["provenance"], run_id=run_id)


def loader(prepared: dict):
    return lambda path: m2.load_m2(
        path, expected_config=prepared["config"],
        source=(prepared["provenance"], prepared["questions"], prepared["initial"]),
    )


def plan_rows() -> list[dict]:
    return refinement_plan()
