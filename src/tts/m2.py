"""Fixed-depth M2 trajectories over verified initial candidates."""

import asyncio
import json
from collections import defaultdict
from pathlib import Path
from random import Random
from uuid import uuid4

from .deepseek import RetryPolicy
from .jsonl import JSONLWriter, iter_jsonl
from .pilot_run import (
    AIME_LATE_MODE, FINISHED, OLYMMATH_MODE, RUN_ROOT, _digest, _durable_append, _json_bytes, _message,
    load_run, pilot_config, prompt_questions, read_candidates, run_lock, write_json, write_rows,
)
from .request_schema import CompletionRequest, Message


M2_ROOT = Path("artifacts/refinement-runs")
SOURCE_RUNS = (
    (AIME_LATE_MODE, RUN_ROOT / "pilot-ac8fffa00b9f42cc9995e7dc398d02a4",
     "evaluation-f2659d6ce0e94b9bb38ed55bfeba1cf6"),
    (OLYMMATH_MODE, RUN_ROOT / "pilot-8498fa5f49ee4ff4b10a20151254a292",
     "evaluation-df4c13ac303843baa99c98bf44757232"),
)
AIME_QUESTIONS = 10
DEPTHS = (1, 2, 4)
REFINEMENT_PROMPT = """Review the following proposed solution to the mathematical problem.

Carefully check its reasoning, assumptions, calculations, and final answer. Correct any errors you identify. If the existing solution is correct, preserve its valid reasoning and answer.

You may revise the existing reasoning or adopt an entirely different solution approach if appropriate.

Produce a complete, self-contained solution to the original problem.

Problem:
{question}

Previous solution:
{previous_solution}

{answer_format}"""


def configuration(max_depth: int = 4, *, variant: str | None = None) -> dict:
    if max_depth not in (2, 4, 8):
        raise ValueError("M2 supports maximum depths 2, 4, and 8")
    if variant is not None and (variant != "olymmath-16384" or max_depth != 4):
        raise ValueError("The 16384-token OlymMATH variant requires D=4")
    examples = pilot_config(AIME_LATE_MODE)["format_examples"]
    config = {
        "method": "M2", "prompt_version": "m2-unrestricted-v1", "prompt_template": REFINEMENT_PROMPT,
        "seed": 42, "selection": "Sort question IDs lexicographically; Random(42).sample 10 AIME IDs; emit sorted. "
                                 "Use all OlymMATH IDs sorted. Reuse candidate index 1 for each question.",
        "max_depth": max_depth, "depths": [d for d in (*DEPTHS, 8) if d <= max_depth],
        "request_parameters": pilot_config(AIME_LATE_MODE)["request_parameters"],
        "answer_formats": {
            "aime": "End with exactly one FINAL_ANSWER line giving one integer from 0 to 999. "
                    f"Formatting example: {examples['aime']}",
            "olymmath-hard": "End with exactly one FINAL_ANSWER line containing a single boxed LaTeX answer. "
                             f"Formatting example: {examples['math']}",
        },
    }
    if variant:
        config.update(
            variant=variant, depths=[1, 2, 3, 4],
            selection="Use all OlymMATH IDs sorted. Reuse candidate index 1 for each question.",
            initial_request_parameters=config["request_parameters"],
            request_parameters={**config["request_parameters"], "max_tokens": 16384},
        )
    return config


def refinement_message(config: dict, benchmark: str, question: str, previous_solution: str) -> Message:
    return Message("user", config["prompt_template"].format(
        question=question, previous_solution=previous_solution, answer_format=config["answer_formats"][benchmark],
    ))


def source_inputs(config: dict) -> tuple[list[dict], dict, dict]:
    """Return immutable provenance, assessment questions, and actual reused attempts."""
    provenance = []
    questions_by_id = {}
    initial = {}
    initial_params = config.get("initial_request_parameters", config["request_parameters"])
    for expected_mode, path, evaluation in SOURCE_RUNS:
        if config.get("variant") and expected_mode != OLYMMATH_MODE:
            continue
        manifest, plan, rows = load_run(path)
        source_config = manifest["config"]
        if source_config["mode"] != expected_mode or source_config["request_parameters"] != initial_params:
            raise ValueError(f"Incompatible M2 initial generation configuration in {path.name}")
        if manifest["run_id"] != path.name or (
            source_config["prompt_rule"], source_config["format_examples"]
        ) != (pilot_config(expected_mode)["prompt_rule"], pilot_config(expected_mode)["format_examples"]):
            raise ValueError(f"Incompatible M2 initial prompt identity in {path.name}")
        pool, attempts = read_candidates(path, manifest, plan)
        by_id = {row["question_id"]: row for row in pool if row["candidate_index"] == 1}
        by_request = defaultdict(list)
        for attempt in attempts:
            by_request[attempt["request"]["request_id"]].append(attempt)
        lookup = {row["question_id"]: row for row in rows}
        prompts = {row.question_id: row for row in prompt_questions(rows)}
        ids = sorted(lookup)
        if expected_mode == AIME_LATE_MODE:
            ids = sorted(Random(config["seed"]).sample(ids, AIME_QUESTIONS))
        for question_id in ids:
            candidate = by_id[question_id]
            record = by_request[candidate["request_id"]]
            if candidate["execution_status"] != "completed" or not record:
                raise ValueError(f"Missing completed candidate 1 for {question_id}")
            response = record[-1]["response"]
            expected_message = _message(prompts[question_id], source_config)
            expected = [{"role": expected_message.role, "content": expected_message.content}]
            if not response or response["model"] != initial_params["model"] or any(
                a["request"]["messages"] != expected or a["parameters"] != initial_params for a in record
            ):
                raise ValueError(f"Initial model, settings, or logged prompt mismatch for {question_id}")
            provenance.append({
                "question_id": question_id, "benchmark": candidate["benchmark"], "source_run": path.as_posix(),
                "source_run_id": manifest["run_id"], "source_config_id": manifest["config_id"],
                "source_subset_sha256": manifest["subset"]["questions_sha256"],
                "source_manifest_sha256": _digest((path / "manifest.json").read_bytes()),
                "source_evaluation": evaluation, "candidate_id": candidate["candidate_id"],
                "request_id": candidate["request_id"], "response_id": response["provider_response_id"],
                "attempt_ids": [a["attempt_id"] for a in record], "attempts_sha256": _digest(_json_bytes(record)),
                "initial_parameters": record[-1]["parameters"], "returned_model": response["model"],
                "initial_response_usage": response["usage"], "logical_latency_seconds": candidate["logical_latency_seconds"],
            })
            questions_by_id[question_id] = lookup[question_id]
            initial[question_id] = (candidate, record)
    return provenance, questions_by_id, initial


def _plan(run_id: str, config: dict, provenance: list[dict]) -> list[dict]:
    slots = []
    for seed in provenance:
        parent = seed["candidate_id"]
        for depth in range(2, config["max_depth"] + 1):
            candidate_id = f"{run_id}/{seed['question_id']}/D{depth}"
            slots.append({
                "benchmark": seed["benchmark"], "question_id": seed["question_id"], "candidate_index": depth,
                "candidate_id": candidate_id, "request_id": _digest(candidate_id.encode()), "parent_solution_id": parent,
            })
            parent = candidate_id
    return slots


def create_m2(root: Path, config: dict, provenance: list[dict], *, run_id=None) -> Path:
    run_id = run_id or f"m2-{uuid4().hex}"
    path = root / run_id
    path.mkdir(parents=True)
    plan = _plan(run_id, config, provenance)
    write_json(path / "manifest.json", {
        "schema_version": 1, "run_id": run_id, "config": config, "config_id": f"m2-{_digest(_json_bytes(config))}",
        "initial_solutions": provenance, "plan_sha256": _digest(_json_bytes(plan)), "planned_refinements": len(plan),
    })
    write_json(path / "plan.json", plan)
    for filename in ("dispatch.jsonl", "requests.jsonl"):
        JSONLWriter(path / filename).prepare()
    return path


def load_m2(path: Path, *, expected_config=None, source=None):
    manifest = json.loads((path / "manifest.json").read_bytes())
    config = manifest["config"]
    if (
        manifest["schema_version"] != 1 or manifest["run_id"] != path.name
        or config != (expected_config if expected_config is not None else
                      configuration(config["max_depth"], variant=config.get("variant")))
        or manifest["config_id"] != f"m2-{_digest(_json_bytes(config))}"
    ):
        raise ValueError("M2 configuration or run identity changed")
    provenance, questions, initial = source if source is not None else source_inputs(config)
    if provenance != manifest["initial_solutions"]:
        raise ValueError("M2 initial solution provenance changed")
    plan = json.loads((path / "plan.json").read_bytes())
    if (
        plan != _plan(path.name, config, provenance) or _digest(_json_bytes(plan)) != manifest["plan_sha256"]
        or len(plan) != manifest["planned_refinements"]
    ):
        raise ValueError("M2 refinement plan changed")
    return manifest, plan, questions, initial


def _missing_parent(status: str, content: str | None) -> str | None:
    if status == "completed":
        return None if content and content.strip() else "blocked_empty_parent"
    if status in FINISHED or status in ("blocked_api_failure", "blocked_empty_parent"):
        return status if status.startswith("blocked_") else "blocked_api_failure"
    return "blocked_pending_parent"


def trajectory_rows(path: Path, manifest: dict, plan: list[dict], questions: dict, initial: dict):
    revisions, attempts = read_candidates(path, manifest, plan)
    events = {e["request_id"]: (i, e) for i, e in enumerate(iter_jsonl(path / "dispatch.jsonl"))}
    by_request = defaultdict(list)
    for a in attempts:
        by_request[a["request"]["request_id"]].append(a)
    by_question = {
        question_id: [{**c, "parent_solution_id": None, "reused_initial": True}]
        for question_id, (c, _) in initial.items()
    }
    for row in revisions:
        question_id = row["question_id"]
        parent = by_question[question_id][-1]
        blocked = _missing_parent(parent["execution_status"], parent["content"])
        if row["request_id"] in events:
            index, event = events[row["request_id"]]
            if (
                blocked or event.get("parent_solution_id") != parent["candidate_id"]
                or (not parent["reused_initial"] and events[parent["request_id"]][0] >= index)
            ):
                raise ValueError("M2 dispatch journal conflicts with the recorded parent")
            message = refinement_message(manifest["config"], row["benchmark"], questions[question_id]["question_text"],
                                         parent["content"])
            for attempt in by_request[row["request_id"]]:
                if (attempt["request"]["purpose"] != "m2-refinement"
                    or attempt["request"]["messages"] != [{"role": message.role, "content": message.content}]):
                    raise ValueError("M2 attempt prompt differs from the recorded parent")
        elif blocked:
            row["execution_status"] = blocked
        by_question[question_id].append({**row, "reused_initial": False})
    return by_question, attempts


def _client_options(config: dict) -> dict:
    params = config["request_parameters"]
    return {
        **{k: params[k] for k in ("base_url", "model", "temperature", "max_tokens", "timeout_seconds", "max_concurrency")},
        "retry": RetryPolicy(**{k: params[k] for k in ("max_retries", "initial_backoff_seconds", "max_backoff_seconds")}),
        "load_env_file": True,
    }


async def refine_run(path: Path, *, client_factory, progress=print, loader=None, admit=None, workers=None) -> dict:
    with run_lock(path):
        manifest, plan, questions, initial = (loader or load_m2)(path)
        config = manifest["config"]
        trajectories, _ = trajectory_rows(path, manifest, plan, questions, initial)
        # Keep only model-visible text in the dispatch worker.
        problems = {key: row["question_text"] for key, row in questions.items()}
        queue = iter(chain for chain in trajectories.values() if any(r["execution_status"] == "unfinished" for r in chain))
        journal = JSONLWriter(path / "dispatch.jsonl", append=True)
        writer = JSONLWriter(path / "requests.jsonl", append=True)
        stopped = False

        async def worker(client):
            nonlocal stopped
            for chain in queue:
                parent_content = chain[0]["content"]
                parent_status = chain[0]["execution_status"]
                for row in chain[1:]:
                    if stopped or _missing_parent(parent_status, parent_content):
                        break
                    if row["execution_status"] == "unfinished" or row["execution_status"] == "blocked_pending_parent":
                        message = refinement_message(config, row["benchmark"], problems[row["question_id"]], parent_content)
                        request = CompletionRequest(
                            (message,), manifest["run_id"], row["question_id"], manifest["config_id"], "m2-refinement",
                            candidate_id=row["candidate_id"], request_id=row["request_id"],
                        )
                        if admit is not None and not admit():
                            stopped = True
                            return
                        _durable_append(journal, {k: row[k] for k in ("request_id", "candidate_id", "parent_solution_id")})
                        final = (await client.complete(request)).final_attempt
                        progress(f"{row['question_id']} D={row['candidate_index']} {final.status}")
                        if final.error and final.error.http_status == 402:
                            stopped = True
                            progress("HTTP 402 insufficient balance. Draining active refinements.")
                        if final.status != "success":
                            break
                        parent_content = final.response.content
                        parent_status = "completed"
                    else:
                        parent_content, parent_status = row["content"], row["execution_status"]

        try:
            if any(r["execution_status"] == "unfinished" for chain in trajectories.values() for r in chain):
                async with client_factory(writer, **_client_options(config)) as client:
                    async with asyncio.TaskGroup() as group:
                        for _ in range(workers or config["request_parameters"]["max_concurrency"]):
                            group.create_task(worker(client))
        finally:
            trajectories, _ = trajectory_rows(path, manifest, plan, questions, initial)
            snapshot = path / f"trajectories-{uuid4().hex}.tmp"
            write_rows(snapshot, (row for chain in trajectories.values() for row in chain))
            snapshot.replace(path / "trajectories.jsonl")
        return trajectories
