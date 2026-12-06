"""Immutable planning and execution of independent prompted verification."""

import asyncio
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from fractions import Fraction
import json
from pathlib import Path
import re
from uuid import uuid4

from . import m3_process
from .answer_evaluation import ParsedAnswer, question_answer_format
from .deepseek import RetryPolicy
from .jsonl import JSONLWriter, iter_jsonl
from .m2 import M2_ROOT, _client_options, load_m2
from .pilot_evaluation import _parse_candidate
from .pilot_run import (
    FINISHED, _digest, _durable_append, _json_bytes, _message, load_run, prompt_questions,
    read_candidates, run_lock, write_json, write_rows,
)
from .request_schema import CompletionRequest, Message, RequestParameters

M3_ROOT = Path("artifacts/verifier-runs")
M2_SOURCE = M2_ROOT / "m2-ab2dffe7b8a049478d5bb918511a9c43"
PURPOSE = "m3-v1-outcome-scoring"
V2_PURPOSE = "m3-v2-process-scoring"
V1_RUN_ID = "m3-v1-136ebcd32e2844af8a2054ad9e30318f"
V1_EVALUATION_ID = "evaluation-0d0e3b0f18944be0a2460faab7f96a91"
PROMPT = """Evaluate the following proposed solution to a mathematical problem.

Assess whether the reasoning and calculations support a correct final answer to the original problem. Check for mathematical errors, unsupported assumptions, missing cases, and inconsistencies.

You may independently derive a solution to cross-check the proposed answer if necessary. Assess the correctness of the proposed answer, rather than substituting your own answer.

Assign an overall correctness score between 0 and 100, where:

- 0 indicates that the final answer is certainly incorrect.
- 50 indicates substantial uncertainty about the correctness of the final answer.
- 100 indicates that the final answer is certainly correct.

Do not revise or replace the proposed solution. Briefly explain the main reasons for your assessment.

Problem:
{question}

Proposed solution:
{candidate_solution}

Conclude with exactly one line in the following format:

FINAL_SCORE: <integer between 0 and 100>"""


def configuration() -> dict:
    retry = RetryPolicy(max_retries=2)
    parameters = RequestParameters(
        model="deepseek-flash", temperature=0.0, max_tokens=4096, timeout_seconds=60,
        max_concurrency=5, max_retries=retry.max_retries,
        initial_backoff_seconds=retry.initial_backoff_seconds, max_backoff_seconds=retry.max_backoff_seconds,
    )
    return {
        "method": "M3-V1", "prompt_version": "independent-outcome-score-v1", "prompt": PROMPT,
        "request_parameters": asdict(parameters), "pool_size": 8, "budgets": list(range(1, 9)),
        "subsample_budgets": [1, 2, 4], "subsample_seed": 42, "subsample_draws": 100,
    }


def process_configuration() -> dict:
    return {
        **configuration(), "method": "M3-V2", "prompt_version": "independent-local-process-score-v1",
        "prompt": m3_process.PROMPT, "score_extraction_policy": m3_process.POLICY,
        "primary_aggregation": "min", "aggregations": list(m3_process.AGGREGATIONS),
        "response_mode": "prompt-only-json",
    }


def _purpose(config):
    return V2_PURPOSE if config["method"] == "M3-V2" else PURPOSE


def verifier_message(config: dict, question: str, candidate_solution: str) -> Message:
    return Message("user", config["prompt"].format(question=question, candidate_solution=candidate_solution))


def score_response(content: str | None, finish_reason: str | None) -> tuple[str, int | None]:
    if finish_reason == "length":
        return "truncated", None
    content = (content or "").strip()
    markers = re.findall(r"\bFINAL_SCORE\b", content, re.IGNORECASE)
    if not markers:
        return "missing_score", None
    if len(markers) > 1:
        return "duplicate_score", None
    match = re.fullmatch(r"FINAL_SCORE:[ \t]*(-?)([0-9]+)", content.splitlines()[-1].strip())
    if match is None:
        return "malformed_score", None
    digits = match[2].lstrip("0") or "0"
    if (match[1] and digits != "0") or len(digits) > 3 or int(digits) > 100:
        return "out_of_range", None
    return "scored", int(digits)


STRICT_SCORE_POLICY = "strict-v1"
CORRECTED_SCORE_POLICY = "conservative-v2"
_SCORE_MARKER = re.compile(r"\bFINAL_SCORE\b", re.IGNORECASE)
_ANSWER_MARKER = re.compile(r"FINAL_ANSWER\b", re.IGNORECASE)
_ANSWER_SUFFIX = re.compile(r"FINAL_ANSWER:[ \t]*\S.*")


def score_extraction(content: str | None, finish_reason: str | None, policy: str) -> dict:
    """Return the applied score and separate compliance and recovery diagnostics."""
    if policy not in (STRICT_SCORE_POLICY, CORRECTED_SCORE_POLICY):
        raise ValueError(f"Unknown score policy {policy}")
    strict_status, strict_score = score_response(content, finish_reason)
    lines = [line.strip() for line in (content or "").splitlines() if line.strip()]
    marked = [(i, line) for i, line in enumerate(lines) if _SCORE_MARKER.search(line)]
    answers = [i for i, line in enumerate(lines) if _ANSWER_MARKER.match(line)]
    declarations = []
    bold = 0
    for _, line in marked:
        if line.startswith("**FINAL_SCORE:**"):
            normalized = "FINAL_SCORE:" + line[len("**FINAL_SCORE:**"):]
        elif line.startswith("**") and line.endswith("**"):
            normalized = line[2:-2]
        else:
            normalized = line
        parsed = score_response(normalized, None) if normalized == normalized.strip() else ("malformed_score", None)
        bold += parsed[0] == "scored" and normalized != line
        declarations.append(parsed)

    duplicate = sum(len(_SCORE_MARKER.findall(line)) for _, line in marked) > 1
    status, score = strict_status, strict_score
    reason = None
    suffix = bool(marked and answers and answers[-1] > marked[-1][0])
    if strict_score is None and strict_status not in ("truncated", "missing_score"):
        values = {value for result, value in declarations if result == "scored"}
        if len(values) > 1:
            status = "conflicting_scores"
        elif any(result == "out_of_range" for result, _ in declarations):
            status = "out_of_range"
        elif any(result != "scored" for result, _ in declarations):
            status = "malformed_score"
        elif marked[-1][0] == len(lines) - 1:
            status, score = "scored", next(iter(values))
            reason = ("duplicate_markdown" if bold else "duplicate_identical") if duplicate else "markdown"
        elif (len(marked) == 1 and not bold and marked[0][0] == len(lines) - 2
              and answers == [len(lines) - 1] and _ANSWER_SUFFIX.fullmatch(lines[-1])):
            status, score, reason = "scored", next(iter(values)), "final_answer_suffix"
        else:
            status = "unexpected_trailing_output"
    corrected_status, corrected_score = status, score
    if policy == STRICT_SCORE_POLICY:
        status, score = strict_status, strict_score
    return {
        "score_status": status, "score": score, "strict_score_status": strict_status, "strict_score": strict_score,
        "strict_protocol_compliant": strict_status == "scored", "corrected_score_status": corrected_status,
        "corrected_score_recoverable": corrected_score is not None, "recovery_reason": reason,
        "duplicate_score_marker": duplicate, "markdown_score_marker": bool(bold),
        "extra_final_answer_suffix": suffix, "final_answer_marker_count": len(answers),
    }


def source_inputs(config: dict) -> tuple[dict, dict, list[dict], dict]:
    """Read precisely the original-generation slots on the frozen M2 questions."""
    m2, _, questions, _ = load_m2(M2_SOURCE)
    sources = {"m2_run_id": m2["run_id"], "m2_manifest_sha256": _digest((M2_SOURCE / "manifest.json").read_bytes()),
               "generation_runs": {}}
    pools = {}
    slots = []
    by_candidate = {}
    for seed in m2["initial_solutions"]:
        source = seed["source_run"]
        if source not in pools:
            path = Path(source)
            manifest, plan, rows = load_run(path)
            candidates, attempts = read_candidates(path, manifest, plan)
            by_question, by_request = defaultdict(list), defaultdict(list)
            for candidate in candidates:
                by_question[candidate["question_id"]].append(candidate)
            for attempt in attempts:
                by_request[attempt["request"]["request_id"]].append(attempt)
            pools[source] = (by_question, by_request, {row.question_id: row for row in prompt_questions(rows)})
            sources["generation_runs"][source] = {
                "run_id": manifest["run_id"], "config_id": manifest["config_id"], "config": manifest["config"],
                "manifest_sha256": _digest((path / "manifest.json").read_bytes()), "subset": manifest["subset"],
            }
        by_question, by_request, prompts = pools[source]
        question_id = seed["question_id"]
        pool = by_question[question_id][:config["pool_size"]]
        if (not pool or pool[0]["candidate_id"] != seed["candidate_id"]
                or [r["candidate_index"] for r in pool] != list(range(1, config["pool_size"] + 1))):
            raise ValueError(f"Incompatible original candidate slots for {question_id}")
        generation_config = sources["generation_runs"][source]["config"]
        expected_messages = [asdict(_message(prompts[question_id], generation_config))]
        for candidate in pool:
            attempts = by_request[candidate["request_id"]]
            if candidate["execution_status"] not in FINISHED or not attempts or any(
                a["request"]["messages"] != expected_messages for a in attempts
            ):
                raise ValueError(f"Unresolved or incompatible original generation for {question_id}")
            response = attempts[-1]["response"] or {}
            identity = {key: candidate[key] for key in ("question_id", "benchmark", "candidate_id", "candidate_index")}
            slots.append({
                **identity, "source_run": source, "generation_request_id": candidate["request_id"],
                "generation_response_id": response.get("provider_response_id"),
                "generation_attempt_ids": [a["attempt_id"] for a in attempts],
                "generation_attempts_sha256": _digest(_json_bytes(attempts)),
            })
            by_candidate[candidate["candidate_id"]] = (candidate, attempts)
    return sources, questions, slots, by_candidate


def assess_eligibility(questions: dict, originals: dict, *, symbolic=None) -> list[dict]:
    def assess(row):
        answer_format = question_answer_format(questions[row["question_id"]]["question_text"], row["benchmark"])
        if symbolic is None:
            result, parsed = _parse_candidate(row, answer_format)
        else:
            with symbolic.activate(row["question_id"]):
                result, parsed = _parse_candidate(row, answer_format)
        return {
            **{key: result[key] for key in ("candidate_id", "answer_format", "extraction_status", "answer_text",
                                           "parse_status", "parse_reason")},
            "parsed_benchmark": parsed.benchmark if parsed else None,
            "parsed_value": str(parsed.value) if parsed and parsed.status == "parsed" else None,
        }

    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(assess, (row for row, _ in originals.values())))


def process_inputs():
    """Reuse V1's validated plan and source-answer eligibility without reading V1 verifier scores."""
    path = M3_ROOT / V1_RUN_ID
    manifest, plan, questions, originals, eligibility = load_m3(path, expected_method="M3-V1")
    sources = {**manifest["sources"], "frozen_v1_pool": {
        "run_id": manifest["run_id"], "config_id": manifest["config_id"],
        "manifest_sha256": _digest((path / "manifest.json").read_bytes()),
        "plan_sha256": manifest["plan_sha256"], "eligibility_sha256": manifest["eligibility_sha256"],
    }}
    slots = [{key: value for key, value in row.items() if key not in ("eligible", "request_id", "source_parse_status")}
             for row in plan]
    return sources, questions, slots, originals, eligibility


def frozen_answer(row: dict) -> ParsedAnswer | None:
    if row["parse_status"] != "parsed":
        return None
    benchmark = row["parsed_benchmark"]
    value = row["parsed_value"]
    return ParsedAnswer(benchmark, "parsed", row["answer_text"], Fraction(value) if benchmark == "aime" else value)


def _plan(run_id: str, slots: list[dict], eligibility: list[dict]) -> list[dict]:
    plan = []
    for item, answer in zip(slots, eligibility, strict=True):
        if item["candidate_id"] != answer["candidate_id"]:
            raise ValueError("Frozen eligibility does not match original candidate IDs")
        eligible = answer["parse_status"] == "parsed"
        request_id = _digest(f"{run_id}/{item['candidate_id']}".encode()) if eligible else None
        plan.append({**item, "eligible": eligible, "source_parse_status": answer["parse_status"], "request_id": request_id})
    return plan


def create_m3(root: Path, config: dict, sources: dict, slots: list[dict], eligibility: list[dict], *, run_id=None) -> Path:
    prefix = config["method"].lower()
    run_id = run_id or f"{prefix}-{uuid4().hex}"
    path = root / run_id
    plan = _plan(run_id, slots, eligibility)
    path.mkdir(parents=True)
    write_json(path / "manifest.json", {
        "schema_version": 1, "run_id": run_id, "config": config, "config_id": f"{prefix}-{_digest(_json_bytes(config))}",
        "sources": sources, "plan_sha256": _digest(_json_bytes(plan)), "eligibility_sha256": _digest(_json_bytes(eligibility)),
        "candidate_slots": len(plan), "planned_verifier_requests": sum(item["eligible"] for item in plan),
    })
    write_json(path / "plan.json", plan)
    write_rows(path / "eligibility.jsonl", eligibility)
    for filename in ("dispatch.jsonl", "requests.jsonl"):
        JSONLWriter(path / filename).prepare()
    return path


def load_m3(path: Path, *, expected_method=None, expected_config=None, source=None):
    manifest = json.loads((path / "manifest.json").read_bytes())
    method = manifest["config"]["method"]
    if method not in ("M3-V1", "M3-V2") or (expected_method is not None and method != expected_method):
        raise ValueError("Unexpected verifier method")
    process = method == "M3-V2"
    config = expected_config if expected_config is not None else (process_configuration() if process else configuration())
    if (manifest["schema_version"] != 1 or manifest["run_id"] != path.name or manifest["config"] != config
            or not path.name.startswith(method.lower() + "-")
            or manifest["config_id"] != f"{method.lower()}-{_digest(_json_bytes(config))}"):
        raise ValueError("Verifier configuration or run identity changed")
    if source is not None:
        sources, questions, slots, originals, expected_eligibility = source
    elif process:
        sources, questions, slots, originals, expected_eligibility = process_inputs()
    else:
        sources, questions, slots, originals = source_inputs(config)
    plan = json.loads((path / "plan.json").read_bytes())
    eligibility = list(iter_jsonl(path / "eligibility.jsonl"))
    if (((process or source is not None) and eligibility != expected_eligibility) or sources != manifest["sources"]
            or plan != _plan(path.name, slots, eligibility)
            or manifest["plan_sha256"] != _digest(_json_bytes(plan))
            or manifest["eligibility_sha256"] != _digest(_json_bytes(eligibility))
            or manifest["candidate_slots"] != len(plan)
            or manifest["planned_verifier_requests"] != sum(item["eligible"] for item in plan)):
        raise ValueError("Original generation, verifier plan, or frozen eligibility changed")
    return manifest, plan, questions, originals, eligibility


def read_verifications(path: Path, manifest: dict, plan: list[dict], questions: dict, originals: dict,
                       *, score_policy: str = STRICT_SCORE_POLICY):
    planned = [item for item in plan if item["eligible"]]
    responses, attempts = read_candidates(path, manifest, planned)
    by_request = {r["request_id"]: r for r in planned}
    attempts_by_request = defaultdict(list)
    expected = {}
    for attempt in attempts:
        request = attempt["request"]
        item = by_request[request["request_id"]]
        if request["request_id"] not in expected:
            expected[request["request_id"]] = [asdict(verifier_message(
                manifest["config"], questions[item["question_id"]]["question_text"],
                originals[item["candidate_id"]][0]["content"],
            ))]
        if request["purpose"] != _purpose(manifest["config"]) or request["messages"] != expected[request["request_id"]]:
            raise ValueError("Saved verification prompt or purpose changed")
        attempts_by_request[request["request_id"]].append(attempt)
    verified = {}
    for row in responses:
        records = attempts_by_request[row["request_id"]]
        response = (records[-1]["response"] or {}) if records else {}
        status = row["execution_status"]
        extraction = {"score_status": status, "score": None}
        if status == "completed":
            if manifest["config"]["method"] == "M3-V2":
                policy = score_policy if score_policy in (m3_process.POLICY, m3_process.CORRECTED_POLICY) else m3_process.POLICY
                extraction = m3_process.parse_process(row["content"], row["finish_reason"], policy=policy)
            else:
                extraction = score_extraction(row["content"], row["finish_reason"], score_policy)
        verified[row["candidate_id"]] = {
            **row, **extraction,
            "verifier_attempt_ids": [a["attempt_id"] for a in records],
            "verifier_response_id": response.get("provider_response_id"), "verifier_model": response.get("model"),
            "verifier_system_fingerprint": (response.get("raw") or {}).get("system_fingerprint"),
        }
    return verified, attempts_by_request


def eligibility_counts(plan: list[dict]) -> dict:
    counts = defaultdict(Counter)
    for row in plan:
        counts[row["benchmark"]]["slots"] += 1
        counts[row["benchmark"]]["eligible" if row["eligible"] else f"excluded_{row['source_parse_status'] or 'api'}"] += 1
    return {benchmark: dict(values) for benchmark, values in counts.items()}


async def verify_run(path: Path, *, client_factory, progress=print, loader=None, admit=None, workers=None) -> dict:
    """Reserve before dispatch. Resume only entirely untouched eligible requests."""
    with run_lock(path):
        manifest, plan, questions, originals, _ = (loader or load_m3)(path)
        config = manifest["config"]
        existing, _ = read_verifications(path, manifest, plan, questions, originals)
        pending = [row for row in existing.values() if row["execution_status"] == "unfinished"]
        progress(f"This invocation authorizes up to {len(pending)} untouched logical verifier requests.")
        if not pending:
            return existing
        queue = iter(pending)
        stopped = False
        done = 0
        journal = JSONLWriter(path / "dispatch.jsonl", append=True)
        writer = JSONLWriter(path / "requests.jsonl", append=True)
        journal.prepare()
        writer.prepare()

        async def worker(client):
            nonlocal stopped, done
            while not stopped:
                row = next(queue, None)
                if row is None:
                    return
                message = verifier_message(config, questions[row["question_id"]]["question_text"],
                                           originals[row["candidate_id"]][0]["content"])
                request = CompletionRequest((message,), manifest["run_id"], row["question_id"], manifest["config_id"],
                                            _purpose(config), candidate_id=row["candidate_id"], request_id=row["request_id"])
                if admit is not None and not admit():
                    stopped = True
                    return
                _durable_append(journal, {"request_id": request.request_id, "candidate_id": request.candidate_id})
                result = await client.complete(request)
                error = result.final_attempt.error
                if error and error.http_status == 402 and not stopped:
                    stopped = True
                    progress("HTTP 402 insufficient balance. Draining active verifier requests and pausing dispatch.")
                done += 1
                progress(f"Verification {done}/{len(pending)} this session ({result.final_attempt.status})")

        async with client_factory(writer, **_client_options(config)) as client:
            async with asyncio.TaskGroup() as group:
                for _ in range(min(len(pending), workers or config["request_parameters"]["max_concurrency"])):
                    group.create_task(worker(client))
        return read_verifications(path, manifest, plan, questions, originals)[0]
