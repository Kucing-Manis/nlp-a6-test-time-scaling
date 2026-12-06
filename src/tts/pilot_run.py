"""Plan, dispatch, and reconstruct a shared development candidate pool."""

import asyncio
import hashlib
import json
import os
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import uuid4

from .deepseek import RetryPolicy
from .jsonl import JSONLWriter, iter_jsonl
from .pilot_data import (
    AIME_ALLOCATION, AIME_AMENDED_ELIGIBLE, AIME_ELIGIBLE, AIME_LATE_ALLOCATION, AIME_SOURCE, MATH_LEVEL5,
    MATH_SOURCE, OLYMMATH_SOURCE, SOURCES, aime_example_id, aime_position_band, validate_olymmath_subset,
)
from .request_schema import CompletionRequest, Message, RequestParameters


DEFAULT_SUBSET = Path("artifacts/pilot-data/seed-42")
RUN_ROOT = Path("artifacts/pilot-runs")
BENCHMARKS = tuple(source.benchmark for source in SOURCES)
LEVEL5_MODE = "math-level5"
AIME_MODE = "aime"
AIME_LATE_MODE = "aime-late"
OLYMMATH_MODE = "olymmath-hard"
FINISHED = {"completed", "transient_failure", "terminal_failure"}
PROMPT_RULE = (
    "Solve the problem using natural reasoning. End with exactly one final-answer line. "
    "Use the following line only as a formatting example and substitute your own answer:\n{example}\n\n{question_text}"
)


@dataclass(frozen=True)
class PromptQuestion:
    question_id: str
    benchmark: str
    question_text: str


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_bytes(value) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"


def write_json(path: Path, value) -> None:
    path.write_bytes(_json_bytes(value))


def _mode_benchmarks(mode: str) -> tuple[str, ...]:
    if mode == LEVEL5_MODE:
        return (MATH_SOURCE.benchmark,)
    if mode in (AIME_MODE, AIME_LATE_MODE):
        return (AIME_SOURCE.benchmark,)
    if mode == OLYMMATH_MODE:
        return (OLYMMATH_SOURCE.benchmark,)
    return BENCHMARKS


def _validate_level5_subset(metadata: dict, questions: list[dict]) -> None:
    source = metadata["sources"][0]
    if (
        len(questions) != 20 or metadata.get("questions_per_benchmark") != 20
        or metadata.get("seed") != 42 or metadata.get("difficulty_filter") != MATH_LEVEL5
        or any(source.get(field) != value for field, value in asdict(MATH_SOURCE).items())
    ):
        raise ValueError("Expected the 20-question seed-42 subset from the pinned Level 5 MATH source")
    for item, question in zip(source["selected"], questions, strict=True):
        if (
            question["metadata"]["difficulty"] != MATH_LEVEL5
            or question["source_dataset"] != MATH_SOURCE.dataset
            or question["source_config"] != MATH_SOURCE.config
            or question["source_split"] != MATH_SOURCE.split
            or question["source_revision"] != MATH_SOURCE.revision
            or question["source_example_id"] != item["source_example_id"]
            or question["source_row_index"] != item["source_row_index"]
        ):
            raise ValueError("Level 5 question difficulty or source provenance disagrees with the manifest")


def _validate_aime_subset(metadata: dict, questions: list[dict], mode: str) -> None:
    source = metadata["sources"][0]
    late = mode == AIME_LATE_MODE
    amended = late and "eligibility_amendment" in metadata
    allocation = AIME_LATE_ALLOCATION if late else AIME_ALLOCATION
    count = sum(allocation.values())
    if (
        len(questions) != count or metadata.get("questions_per_benchmark") != count or metadata.get("seed") != 42
        or metadata.get("eligibility_policy") != "conservative_text_only" or metadata.get("band_allocation") != allocation
        or metadata.get("eligible_band_counts") != (AIME_AMENDED_ELIGIBLE if amended else AIME_ELIGIBLE)
        or any(source.get(field) != value for field, value in asdict(AIME_SOURCE).items())
    ):
        raise ValueError(f"Expected the audited {count}-question seed-42 AIME subset from the pinned source")

    counts = Counter()
    for item, question in zip(source["selected"], questions, strict=True):
        fields = question["metadata"]
        number = fields["problem_number"]
        example_id = aime_example_id(fields["year"], fields["exam_variant"], number)
        band = aime_position_band(number)
        if (
            question["question_id"] != f"aime:{example_id}" or question["source_example_id"] != example_id
            or question["source_dataset"] != AIME_SOURCE.dataset or question["source_config"] != AIME_SOURCE.config
            or question["source_split"] != AIME_SOURCE.split or question["source_revision"] != AIME_SOURCE.revision
            or question["source_example_id"] != item["source_example_id"]
            or question["source_row_index"] != item["source_row_index"] or fields["difficulty_band"] != band
        ):
            raise ValueError("AIME competition ID, band or source provenance disagrees with the manifest")
        counts[band] += 1
    if counts != Counter(allocation):
        raise ValueError("AIME subset does not have the expected band allocation")
    if late:
        retained = metadata["previous_aime"]["retained_question_ids"]
        new = metadata["new_question_ids"]
        if len(retained) != 10 or len(new) != 40 or set(retained + new) != {q["question_id"] for q in questions}:
            raise ValueError("Expected 10 retained and 40 new late-position AIME questions")
    if amended:
        amendment = metadata["eligibility_amendment"]
        removed = amendment["exclusion"]["question_id"]
        replacement = metadata["replacement_question_id"]
        proposal = set(metadata["original_proposal"]["question_ids"])
        if (
            amendment["schema_version"] != 2 or removed not in proposal or replacement in proposal
            or metadata.get("eligible_question_count") != sum(AIME_AMENDED_ELIGIBLE.values())
            or metadata.get("selected_validation_issues") != {}
            or set(retained + new) != (proposal - {removed}) | {replacement}
        ):
            raise ValueError("Corrected AIME subset disagrees with its eligibility amendment")


def load_subset(directory: Path, *, mode: str = "full") -> tuple[dict, list[dict]]:
    manifest = (directory / "manifest.json").read_bytes()
    questions = (directory / "questions.jsonl").read_bytes()
    metadata = json.loads(manifest)
    by_id = {}
    for line in questions.splitlines():
        row = json.loads(line)
        question_id = row["question_id"]
        if question_id in by_id or not isinstance(row["question_text"], str) or not row["question_text"].strip():
            raise ValueError("Duplicate or invalid subset question")
        by_id[question_id] = row
    ordered = []
    benchmarks = []
    for source in metadata["sources"]:
        benchmarks.append(source["benchmark"])
        for item in source["selected"]:
            row = by_id.pop(item["question_id"], None)
            if row is None or row["benchmark"] != source["benchmark"]:
                raise ValueError("Subset manifest and question IDs disagree")
            ordered.append(row)
    if by_id or sorted(benchmarks) != sorted(_mode_benchmarks(mode)):
        raise ValueError("Subset benchmarks do not match the pilot mode")
    if mode == LEVEL5_MODE:
        _validate_level5_subset(metadata, ordered)
    elif mode in (AIME_MODE, AIME_LATE_MODE):
        _validate_aime_subset(metadata, ordered, mode)
        if "eligibility_amendment" in metadata and metadata.get("corrected_questions_sha256") != _digest(questions):
            raise ValueError("Corrected AIME question content differs from its manifest")
    elif mode == OLYMMATH_MODE:
        validate_olymmath_subset(metadata, ordered, _digest(questions))
    identity = {"manifest_sha256": _digest(manifest), "questions_sha256": _digest(questions), "metadata": metadata}
    return identity, ordered


def prompt_questions(rows: list[dict]) -> list[PromptQuestion]:
    return [PromptQuestion(row["question_id"], row["benchmark"], row["question_text"]) for row in rows]


def pilot_config(mode: str) -> dict:
    if mode not in ("mini", "full", LEVEL5_MODE, AIME_MODE, AIME_LATE_MODE, OLYMMATH_MODE):
        raise ValueError("Unknown pilot mode")
    mini = mode == "mini"
    late = mode == AIME_LATE_MODE
    retry = RetryPolicy()
    prompt = PROMPT_RULE
    examples = {"gsm": "FINAL_ANSWER: 42", "math": r"FINAL_ANSWER: $\boxed{\frac{1}{2}}$"}
    if mode in (AIME_MODE, AIME_LATE_MODE):
        prompt = PROMPT_RULE.replace("End with exactly one final-answer line.",
                                     "End with exactly one final-answer line containing one integer from 0 to 999.")
        examples["aime"] = "FINAL_ANSWER: 007"
    elif mode == OLYMMATH_MODE:
        prompt = PROMPT_RULE.replace("End with exactly one final-answer line.",
                                     "End with exactly one FINAL_ANSWER line containing a single boxed LaTeX answer.")
    config = {
        "mode": mode,
        "questions_per_benchmark": 1 if mini else 20,
        "candidates_per_question": 2 if mini else 4,
        "prefixes": [1, 2] if mini else [1, 2, 4],
        "request_parameters": asdict(RequestParameters(
            "deepseek-flash", 0.7, 4096 if mode in (LEVEL5_MODE, AIME_MODE) else 2048, 60.0, 5, retry.max_retries,
            retry.initial_backoff_seconds, retry.max_backoff_seconds,
        )),
        "prompt_rule": prompt,
        "format_examples": examples,
    }
    if late:
        config.update(questions_per_benchmark=50, candidates_per_question=32, prefixes=[1, 2, 4, 8, 16, 32],
                      stage_limits=[8, 16, 32], subsampling={"seed": 42, "rounds": 100})
        config["request_parameters"]["max_tokens"] = 8192
    elif mode == OLYMMATH_MODE:
        config.update(questions_per_benchmark=10, candidates_per_question=8, prefixes=[1, 2, 4, 8],
                      subsampling={"seed": 42, "rounds": 100})
        config["request_parameters"]["max_tokens"] = 8192
    return config


def make_plan(questions: list[PromptQuestion], config: dict, run_id: str) -> list[dict]:
    counts = defaultdict(int)
    plan = []
    expected = config.get("question_counts")
    if expected is None:
        expected = dict.fromkeys(_mode_benchmarks(config["mode"]), config["questions_per_benchmark"])
    for question in questions:
        if counts[question.benchmark] == expected.get(question.benchmark, 0):
            continue
        counts[question.benchmark] += 1
        for index in range(1, config["candidates_per_question"] + 1):
            candidate_id = f"{run_id}/{question.question_id}/{index}"
            plan.append({
                "question_id": question.question_id, "benchmark": question.benchmark,
                "candidate_index": index, "candidate_id": candidate_id,
                "request_id": _digest(candidate_id.encode("utf-8")),
            })
    if counts != expected:
        raise ValueError("Question counts differ from the plan")
    return plan


def _message(question: PromptQuestion, config: dict) -> Message:
    if "benchmark_prompts" in config:
        config = config["benchmark_prompts"][question.benchmark]
    examples = config["format_examples"]
    benchmark = "math" if question.benchmark == OLYMMATH_SOURCE.benchmark else question.benchmark
    example = examples.get(benchmark, examples["gsm"])
    return Message("user", config["prompt_rule"].format(example=example, question_text=question.question_text))


def create_run(root: Path, subset_path: Path, identity: dict, questions: list[PromptQuestion], config: dict,
               *, run_id=None) -> Path:
    run_id = run_id or f"pilot-{uuid4().hex}"
    plan = make_plan(questions, config, run_id)
    path = root / run_id
    path.mkdir(parents=True)
    write_json(path / "plan.json", plan)
    JSONLWriter(path / "dispatch.jsonl").prepare()
    JSONLWriter(path / "requests.jsonl").prepare()
    if "stage_limits" in config:
        JSONLWriter(path / "stages.jsonl").prepare()
    write_json(path / "manifest.json", {
        "schema_version": 1, "run_id": run_id, "subset_path": subset_path.as_posix(), "subset": identity,
        "config": config, "config_id": f"pilot-{_digest(_json_bytes(config))}",
        "plan_sha256": _digest(_json_bytes(plan)), "planned_requests": len(plan),
    })
    return path


def load_run(path: Path) -> tuple[dict, list[dict], list[dict]]:
    manifest = json.loads((path / "manifest.json").read_bytes())
    config = manifest["config"]
    if config != pilot_config(config["mode"]) or manifest["config_id"] != f"pilot-{_digest(_json_bytes(config))}":
        raise ValueError("Saved run configuration differs from the supported configuration")
    identity, rows = load_subset(Path(manifest["subset_path"]), mode=config["mode"])
    if manifest["schema_version"] != 1 or identity != manifest["subset"]:
        raise ValueError("Run version or subset identity changed")
    plan = json.loads((path / "plan.json").read_bytes())
    expected = make_plan(prompt_questions(rows), config, manifest["run_id"])
    if plan != expected or _digest(_json_bytes(plan)) != manifest["plan_sha256"] or len(plan) != manifest["planned_requests"]:
        raise ValueError("Saved candidate plan changed")
    return manifest, plan, rows


@contextmanager
def run_lock(path: Path):
    lock = path / "active.lock"
    with lock.open("x", encoding="utf-8"):
        pass
    try:
        yield
    finally:
        lock.unlink()


def read_authorized_stage(path: Path, config: dict) -> int | None:
    if "stage_limits" not in config:
        return None
    stage = 0
    for index, row in enumerate(iter_jsonl(path / "stages.jsonl")):
        stage = row["candidate_limit"]
        if index >= len(config["stage_limits"]) or stage != config["stage_limits"][index]:
            raise ValueError("Stage journal does not follow the configured authorization order")
    return stage


def validate_stage(config: dict, authorized: int | None, requested: int | None) -> None:
    limits = config.get("stage_limits")
    if limits is None:
        if requested is not None:
            raise ValueError("--stage is only supported for the late-position AIME mode")
        return
    start = limits.index(authorized) if authorized else 0
    choices = limits[start:start + 2] if authorized else limits[:1]
    if requested not in choices:
        raise ValueError(f"Choose --stage {' or '.join(map(str, choices))} for this run")


def untouched_slots(candidates: list[dict], stage: int | None) -> list[dict]:
    return [row for row in candidates if row.get("execution_status", "unfinished") in ("unfinished", "future_stage")
            and (stage is None or row["candidate_index"] <= stage)]


def read_candidates(path: Path, manifest: dict, plan: list[dict]) -> tuple[list[dict], list[dict]]:
    authorized = read_authorized_stage(path, manifest["config"])
    planned = {row["request_id"]: row for row in plan}
    dispatched = set()
    for event in iter_jsonl(path / "dispatch.jsonl"):
        request_id = event["request_id"]
        if request_id not in planned or request_id in dispatched or event["candidate_id"] != planned[request_id]["candidate_id"]:
            raise ValueError("Dispatch journal conflicts with the plan")
        if authorized is not None and planned[request_id]["candidate_index"] > authorized:
            raise ValueError("A dispatch reservation exceeds the authorized stage")
        dispatched.add(request_id)
    records = defaultdict(list)
    attempts = list(iter_jsonl(path / "requests.jsonl"))
    for attempt in attempts:
        request = attempt["request"]
        request_id = request["request_id"]
        if request_id not in dispatched:
            raise ValueError("Attempt has no dispatch reservation")
        item = planned[request_id]
        previous = records[request_id]
        if (
            request["run_id"] != manifest["run_id"] or request["config_id"] != manifest["config_id"]
            or request["question_id"] != item["question_id"] or request["candidate_id"] != item["candidate_id"]
            or attempt["parameters"] != manifest["config"]["request_parameters"]
            or attempt["attempt_number"] != len(previous) + 1
            or (previous and previous[-1]["retry_delay_seconds"] is None)
        ):
            raise ValueError("Attempt records conflict with the run plan or configuration")
        previous.append(attempt)

    candidates = []
    for item in plan:
        saved = records[item["request_id"]]
        final = saved[-1] if saved else None
        response = None
        error = final["error"] if final else None
        status = "ambiguous" if item["request_id"] in dispatched else "unfinished"
        if final and final["retry_delay_seconds"] is None and final["status"] != "cancelled":
            if final["status"] == "success":
                status, response = "completed", final["response"]
            elif final["status"] == "error":
                status = "transient_failure" if error["retryable"] else "terminal_failure"
        if authorized is not None and item["candidate_index"] > authorized:
            status = "future_stage"
        candidate = {
            **item, "execution_status": status, "attempt_count": len(saved),
            "content": response["content"] if response else None,
            "finish_reason": response["finish_reason"] if response else None,
            "error": error, "logical_latency_seconds": final["logical_latency_seconds"] if status in FINISHED else None,
        }
        if authorized is not None:
            candidate["returned_model"] = response.get("model") if response else None
        candidates.append(candidate)
    return candidates, attempts


def write_rows(path: Path, rows) -> None:
    """Write a new snapshot with one file handle; journals use JSONLWriter."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(dict(row), ensure_ascii=False, allow_nan=False) + "\n")


def _durable_append(journal: JSONLWriter, record: dict) -> None:
    journal.write(record)
    with journal.path.open("r+b") as stream:
        os.fsync(stream.fileno())


async def generate_run(path: Path, *, client_factory, progress=print, stage: int | None = None,
                       loader=None, admit=None, workers=None) -> list[dict]:
    """Dispatch only untouched slots and drain active logical requests on HTTP 402."""
    with run_lock(path):
        manifest, plan, rows = (loader or load_run)(path)
        questions = {question.question_id: question for question in prompt_questions(rows)}
        config = manifest["config"]
        if config["mode"] == AIME_LATE_MODE and manifest["subset"]["metadata"].get("selected_validation_issues"):
            raise ValueError("Late-position AIME generation requires all statement flags to be resolved")
        parameters = config["request_parameters"]
        authorized = read_authorized_stage(path, config)
        validate_stage(config, authorized, stage)
        candidates, _ = read_candidates(path, manifest, plan)
        untouched = untouched_slots(candidates, stage)
        if stage is not None:
            progress(f"Stage {stage} authorizes up to {len(untouched)} additional logical requests this session.")
            if stage != authorized:
                _durable_append(JSONLWriter(path / "stages.jsonl", append=True), {"candidate_limit": stage})
        queue = iter(untouched)
        stopped = False
        done = 0
        journal = JSONLWriter(path / "dispatch.jsonl", append=True)
        writer = JSONLWriter(path / "requests.jsonl", append=True)
        journal.prepare()
        writer.prepare()

        async def worker(client):
            nonlocal stopped, done
            while not stopped:
                candidate = next(queue, None)
                if candidate is None:
                    return
                request = CompletionRequest(
                    (_message(questions[candidate["question_id"]], config),), manifest["run_id"],
                    candidate["question_id"], manifest["config_id"], "pilot-generation",
                    candidate_id=candidate["candidate_id"], request_id=candidate["request_id"],
                )
                if admit is not None and not admit():
                    stopped = True
                    return
                _durable_append(journal, {"request_id": request.request_id, "candidate_id": request.candidate_id})
                result = await client.complete(request)
                error = result.final_attempt.error
                if error and error.http_status == 402 and not stopped:
                    stopped = True
                    progress("HTTP 402 insufficient balance. Draining active requests and pausing dispatch.")
                done += 1
                progress(f"Generation {done}/{len(untouched)} this session ({result.final_attempt.status})")

        try:
            if untouched:
                retry = RetryPolicy(**{key: parameters[key] for key in (
                    "max_retries", "initial_backoff_seconds", "max_backoff_seconds",
                )})
                async with client_factory(
                    writer, retry=retry, load_env_file=True, **{key: parameters[key] for key in (
                        "base_url", "model", "temperature", "max_tokens", "timeout_seconds", "max_concurrency",
                    )},
                ) as client:
                    async with asyncio.TaskGroup() as group:
                        for _ in range(min(len(untouched), workers or parameters["max_concurrency"])):
                            group.create_task(worker(client))
        finally:
            candidates, _ = read_candidates(path, manifest, plan)
            snapshot = path / f"candidates-{uuid4().hex}.tmp"
            write_rows(snapshot, candidates)
            snapshot.replace(path / "candidates.jsonl")
        return candidates
