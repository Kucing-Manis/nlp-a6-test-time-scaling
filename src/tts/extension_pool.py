"""Extension pool: 80 development questions at N = 10, assembled from the accepted runs.

The extension does not regenerate anything that already exists. Three generation runs supply the pool:

- ``pilot-ac8fffa00b9f42cc9995e7dc398d02a4`` — AIME 50 questions, 16 saved slots, truncated to 10.
- ``pilot-8498fa5f49ee4ff4b10a20151254a292`` — OlymMATH-Hard 10 questions, 8 saved slots (1-8).
- the extension run — OlymMATH-Hard slots 9-10 for those ten questions and slots 1-10 for the twenty new
  ones, i.e. 220 new logical generation requests.

Slots 1-8 of the ten existing OlymMATH questions are never planned, dispatched or rewritten: their
``candidate_id`` and text stay exactly as the accepted run recorded them, which is what keeps the
existing V1/V2/M2 joins valid.
"""

import asyncio
import hashlib
import json
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

from .deepseek import RetryPolicy
from .jsonl import JSONLWriter, iter_jsonl
from .pilot_run import (
    OLYMMATH_MODE, RUN_ROOT, _digest, _durable_append, _json_bytes, _message, pilot_config, prompt_questions,
    read_candidates, run_lock, write_json,
)
from .request_schema import CompletionRequest, RequestParameters

V1_EXPORT = Path("artifacts/teammate-dev/development/scores/development/v1.jsonl")
V2_EXPORT = Path("artifacts/teammate-dev/development/scores/development/v2.jsonl")
M2_SOURCE_RUN = Path("artifacts/refinement-runs/m2-ab2dffe7b8a049478d5bb918511a9c43")
DEPTHS = (2, 3, 4)
POOL_DIR = Path("artifacts/pilot-data/olymmath-hard-30")
LEGACY_POOL_DIR = Path("artifacts/pilot-data/olymmath-hard-seed-42")
AIME_POOL_DIR = Path("artifacts/pilot-data/aime-late-dev50-seed-42-v2")
AIME_RUN = RUN_ROOT / "pilot-ac8fffa00b9f42cc9995e7dc398d02a4"
LEGACY_RUN = RUN_ROOT / "pilot-8498fa5f49ee4ff4b10a20151254a292"
GENERATION_ROOT = Path("artifacts/extension-runs")
EXTENSION_MODE = "extension-olymmath-hard"
BENCHMARK = "olymmath-hard"
AIME_BENCHMARK = "aime"
N = 10
SLOT_POLICY = {"existing_questions": "9-10", "new_questions": "1-10"}
PLANNED_QUESTIONS = {AIME_BENCHMARK: 50, BENCHMARK: 30}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rows(path: Path) -> list[dict]:
    return list(iter_jsonl(path))


def _parse_slots(spec: str) -> list[int]:
    start, _, end = spec.partition("-")
    low, high = int(start), int(end or start)
    if not 1 <= low <= high <= N:
        raise ValueError(f"Slot range {spec} falls outside 1-{N}")
    return list(range(low, high + 1))


def load_pool(directory: Path | None = None) -> tuple[dict, list[dict]]:
    """Load and re-validate the 30-question pool against its own manifest."""
    directory = directory or POOL_DIR
    manifest = json.loads((directory / "manifest.json").read_bytes())
    questions = (directory / "questions.jsonl").read_bytes()
    if manifest.get("questions_sha256") != hashlib.sha256(questions).hexdigest():
        raise ValueError("Extension pool content differs from its manifest")
    rows = list(iter_jsonl(directory / "questions.jsonl"))
    if len(rows) != 30 or len({row["question_id"] for row in rows}) != 30:
        raise ValueError("Extension pool must hold 30 distinct questions")
    if [row["question_id"] for row in rows] != manifest["question_ids"]:
        raise ValueError("Extension pool order differs from the manifest")
    existing = set(manifest["existing_development_question_ids"])
    if len(existing) != 10 or not existing <= {row["question_id"] for row in rows}:
        raise ValueError("Extension pool does not contain the ten existing development questions")
    legacy_lines = {line for line in (LEGACY_POOL_DIR / "questions.jsonl").read_text(encoding="utf-8").splitlines()
                    if line.strip()}
    current = {line for line in questions.decode("utf-8").splitlines() if line.strip()}
    if not legacy_lines <= current:
        raise ValueError("The ten existing rows are not byte-identical to the accepted subset")
    return manifest, rows


def split_questions(manifest: dict) -> tuple[list[str], list[str]]:
    existing = list(manifest["existing_development_question_ids"])
    new = [question_id for question_id in manifest["question_ids"] if question_id not in set(existing)]
    return existing, new


def generation_config() -> dict:
    """Frozen generator settings: deepseek-flash, thinking disabled, temperature 0.7, cap 8192."""
    base = pilot_config(OLYMMATH_MODE)
    parameters = asdict(RequestParameters(
        base["request_parameters"]["model"], base["request_parameters"]["temperature"],
        base["request_parameters"]["max_tokens"], base["request_parameters"]["timeout_seconds"],
        base["request_parameters"]["max_concurrency"], base["request_parameters"]["max_retries"],
        base["request_parameters"]["initial_backoff_seconds"], base["request_parameters"]["max_backoff_seconds"],
    ))
    return {
        "mode": EXTENSION_MODE, "method": "M1-extension", "prompt_version": "pilot-prompt-v1",
        "questions_per_benchmark": 30, "candidates_per_question": N, "prefixes": list(range(1, N + 1)),
        "request_parameters": parameters, "prompt_rule": base["prompt_rule"],
        "format_examples": base["format_examples"], "slot_policy": dict(SLOT_POLICY),
        "note": ("Authorizes slot subsets only: slots 9-10 for the ten existing OlymMATH questions and 1-10 "
                 "for the twenty new ones. Slots 1-8 of the existing questions are reused from "
                 f"{LEGACY_RUN.name} and are never requested."),
    }


def authorized_slots(manifest: dict) -> list[tuple[str, int]]:
    existing, new = split_questions(manifest)
    slots = [(question_id, index) for question_id in existing
             for index in _parse_slots(SLOT_POLICY["existing_questions"])]
    slots += [(question_id, index) for question_id in new
              for index in _parse_slots(SLOT_POLICY["new_questions"])]
    return slots


def make_plan(run_id: str, manifest: dict, rows: list[dict]) -> list[dict]:
    by_id = {row["question_id"]: row for row in rows}
    plan = []
    for question_id, index in authorized_slots(manifest):
        candidate_id = f"{run_id}/{question_id}/{index}"
        plan.append({
            "question_id": question_id, "benchmark": by_id[question_id]["benchmark"], "candidate_index": index,
            "candidate_id": candidate_id, "request_id": _digest(candidate_id.encode("utf-8")),
        })
    return plan


def create_generation_run(root: Path, *, run_id: str | None = None, pool: Path | None = None) -> Path:
    pool = pool or POOL_DIR
    manifest, rows = load_pool(pool)
    run_id = run_id or f"pilot-{uuid4().hex}"
    path = root / run_id
    path.mkdir(parents=True)
    plan = make_plan(run_id, manifest, rows)
    write_json(path / "plan.json", plan)
    write_json(path / "manifest.json", {
        "schema_version": 1, "run_id": run_id, "pool_path": pool.as_posix(),
        "pool": {"manifest_sha256": _sha256(pool / "manifest.json"),
                 "questions_sha256": _sha256(pool / "questions.jsonl"),
                 "existing_question_ids": manifest["existing_development_question_ids"],
                 "new_question_ids": manifest["new_question_ids"]},
        "config": generation_config(), "config_id": f"pilot-{_digest(_json_bytes(generation_config()))}",
        "plan_sha256": _digest(_json_bytes(plan)), "planned_requests": len(plan),
    })
    for filename in ("dispatch.jsonl", "requests.jsonl"):
        JSONLWriter(path / filename).prepare()
    return path


def load_generation_run(path: Path, *, pool: Path | None = None) -> tuple[dict, list[dict], list[dict]]:
    pool = pool or POOL_DIR
    manifest = json.loads((path / "manifest.json").read_bytes())
    config = manifest["config"]
    if config != generation_config() or manifest["config_id"] != f"pilot-{_digest(_json_bytes(config))}":
        raise ValueError("Extension generation configuration changed")
    if manifest["run_id"] != path.name:
        raise ValueError("Extension generation run identity changed")
    pool_manifest, rows = load_pool(Path(manifest["pool_path"]))
    if manifest["pool"]["questions_sha256"] != _sha256(Path(manifest["pool_path"]) / "questions.jsonl"):
        raise ValueError("Extension pool content changed after the run was created")
    plan = json.loads((path / "plan.json").read_bytes())
    expected = make_plan(manifest["run_id"], pool_manifest, rows)
    if plan != expected or _digest(_json_bytes(plan)) != manifest["plan_sha256"] or len(plan) != manifest["planned_requests"]:
        raise ValueError("Extension generation plan changed")
    return manifest, plan, rows


async def generate_run(path: Path, *, client_factory, progress=print, loader=None, admit=None, workers=None,
                       only: set[str] | None = None) -> list[dict]:
    """Dispatch only untouched extension slots. Mirrors the core runner's failure and 402 handling.

    A slot reserved in ``dispatch.jsonl`` without a final attempt is ``ambiguous`` and is deliberately
    left alone: re-dispatching it could pay twice for one candidate. Such slots must be reviewed by a
    human before the run is resumed.
    """
    with run_lock(path):
        manifest, plan, rows = (loader or load_generation_run)(path)
        questions = {question.question_id: question for question in prompt_questions(rows)}
        parameters = manifest["config"]["request_parameters"]
        candidates, _ = read_candidates(path, manifest, plan)
        pending = [row for row in candidates if row["execution_status"] == "unfinished"
                   and (only is None or row["question_id"] in only)]
        if not pending:
            return candidates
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
                candidate = next(queue, None)
                if candidate is None:
                    return
                request = CompletionRequest(
                    (_message(questions[candidate["question_id"]], manifest["config"]),), manifest["run_id"],
                    candidate["question_id"], manifest["config_id"], "extension-generation",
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
                progress(f"Generation {done}/{len(pending)} this session ({result.final_attempt.status})")

        try:
            retry = RetryPolicy(**{key: parameters[key] for key in (
                "max_retries", "initial_backoff_seconds", "max_backoff_seconds",
            )})
            async with client_factory(
                writer, retry=retry, load_env_file=True, **{key: parameters[key] for key in (
                    "base_url", "model", "temperature", "max_tokens", "timeout_seconds", "max_concurrency",
                )},
            ) as client:
                async with asyncio.TaskGroup() as group:
                    for _ in range(min(len(pending), workers or parameters["max_concurrency"])):
                        group.create_task(worker(client))
        finally:
            candidates, _ = read_candidates(path, manifest, plan)
            snapshot = path / f"candidates-{uuid4().hex}.tmp"
            with snapshot.open("x", encoding="utf-8", newline="\n") as stream:
                for row in candidates:
                    stream.write(json.dumps(dict(row), ensure_ascii=False, allow_nan=False) + "\n")
            snapshot.replace(path / "candidates.jsonl")
    return candidates


def load_generation_sources(extension_run: Path) -> dict:
    """Read the three generation runs once and index them by question and by candidate."""
    runs = {}
    for label, path in (("aime", AIME_RUN), ("legacy-olymmath", LEGACY_RUN), ("extension", extension_run)):
        manifest = json.loads((path / "manifest.json").read_bytes())
        plan = json.loads((path / "plan.json").read_bytes())
        candidates, attempts = read_candidates(path, manifest, plan)
        by_question = defaultdict(dict)
        by_candidate = {}
        attempts_by_request = defaultdict(list)
        for attempt in attempts:
            attempts_by_request[attempt["request"]["request_id"]].append(attempt)
        for row in candidates:
            by_question[row["question_id"]][row["candidate_index"]] = row
            by_candidate[row["candidate_id"]] = (row, attempts_by_request[row["request_id"]])
        runs[label] = {
            "path": path, "manifest": manifest, "plan": plan, "candidates": candidates,
            "by_question": by_question, "by_candidate": by_candidate,
            "manifest_sha256": _sha256(path / "manifest.json"),
        }
    return runs


def aime_questions() -> list[dict]:
    return _rows(AIME_POOL_DIR / "questions.jsonl")


def pool_questions() -> dict[str, dict]:
    """All 80 development questions at the extension budget, keyed by question_id."""
    questions = {}
    for row in aime_questions():
        if row["question_id"] in questions:
            raise ValueError("Duplicate AIME question in the development pool")
        questions[row["question_id"]] = row
    _, rows = load_pool()
    for row in rows:
        if row["question_id"] in questions:
            raise ValueError("Duplicate OlymMATH question in the development pool")
        questions[row["question_id"]] = row
    if {benchmark: sum(1 for row in questions.values() if row["benchmark"] == benchmark)
            for benchmark in PLANNED_QUESTIONS} != PLANNED_QUESTIONS:
        raise ValueError("Extension pool is not AIME 50 + OlymMATH-Hard 30")
    return questions


def candidate_pool(extension_run: Path) -> dict:
    """Assemble the 80 x 10 candidate pool, truncating AIME to the first ten saved slots.

    Returns questions, ordered candidates per question, originals by candidate_id, and run provenance.
    """
    runs = load_generation_sources(extension_run)
    pool_manifest, pool_rows = load_pool()
    existing, new = split_questions(pool_manifest)
    questions = pool_questions()
    candidates = {}
    originals = {}
    candidate_run = {}

    def take(label: str, question_id: str, indices: list[int]) -> list[dict]:
        source = runs[label]["by_question"].get(question_id, {})
        picked = []
        for index in indices:
            row = source.get(index)
            if row is None:
                raise ValueError(f"{label} run has no slot {index} for {question_id}")
            if row["execution_status"] != "completed" or not (row["content"] or "").strip():
                raise ValueError(f"{label} slot {index} for {question_id} is {row['execution_status']}")
            picked.append(row)
            originals[row["candidate_id"]] = runs[label]["by_candidate"][row["candidate_id"]]
            candidate_run[row["candidate_id"]] = runs[label]["path"].as_posix()
        return picked

    for question_id, row in questions.items():
        if row["benchmark"] == AIME_BENCHMARK:
            candidates[question_id] = take("aime", question_id, list(range(1, N + 1)))
        elif question_id in set(existing):
            candidates[question_id] = (take("legacy-olymmath", question_id, list(range(1, 9)))
                                       + take("extension", question_id, [9, 10]))
        else:
            candidates[question_id] = take("extension", question_id, list(range(1, N + 1)))
        indices = [candidate["candidate_index"] for candidate in candidates[question_id]]
        if indices != list(range(1, N + 1)):
            raise ValueError(f"{question_id} does not have slots 1-{N} in order")
    if len(candidates) != 80 or len(originals) != 800:
        raise ValueError("Assembled pool is not 80 questions with 800 candidates")
    sources = {
        "generation_runs": {
            label: {
                "path": run["path"].as_posix(), "run_id": run["manifest"]["run_id"],
                "config_id": run["manifest"]["config_id"], "config": run["manifest"]["config"],
                "manifest_sha256": run["manifest_sha256"],
                "subset": run["manifest"].get("subset", run["manifest"].get("pool")),
            } for label, run in runs.items()
        },
        "pool": {"path": POOL_DIR.as_posix(), "questions_sha256": _sha256(POOL_DIR / "questions.jsonl"),
                 "existing_question_ids": existing, "new_question_ids": new},
        "n": N,
    }
    return {"questions": questions, "candidates": candidates, "originals": originals, "sources": sources,
            "runs": runs, "existing": existing, "new": new, "candidate_run": candidate_run}


def default_extension_run() -> Path:
    """The single extension generation run on disk, or a clear error."""
    runs = sorted(path for path in GENERATION_ROOT.glob("pilot-*") if (path / "manifest.json").exists())
    if len(runs) != 1:
        raise SystemExit(f"Expected exactly one run under {GENERATION_ROOT.as_posix()}, found {len(runs)}")
    return runs[0]


def covered_question_ids() -> list[str]:
    """The 20 questions that already carry V1/V2 scores and M2 refinements at slots 1-8."""
    ids = sorted({row["question_id"] for row in _rows(V1_EXPORT)})
    v2_ids = sorted({row["question_id"] for row in _rows(V2_EXPORT)})
    m2 = json.loads((M2_SOURCE_RUN / "manifest.json").read_bytes())
    m2_ids = sorted({seed["question_id"] for seed in m2["initial_solutions"]})
    if not ids == v2_ids == m2_ids or len(ids) != 20:
        raise ValueError("Existing V1, V2 and M2 coverage is not the same 20 questions")
    return ids


def refinement_plan(questions: dict | None = None) -> list[dict]:
    """180 new M2 slots: D = 2, 3, 4 for the 60 questions without an existing trajectory."""
    covered = set(covered_question_ids())
    questions = questions or pool_questions()
    plan = [{"question_id": question_id, "benchmark": row["benchmark"], "depth": depth}
            for question_id, row in questions.items() if question_id not in covered for depth in DEPTHS]
    if len(plan) != 180:
        raise ValueError(f"M2 extension plan is {len(plan)} slots, expected 180")
    return plan


def scoring_plan(questions: dict | None = None) -> list[dict]:
    """640 new V1/V2 slots: slots 9-10 on the 20 covered questions, slots 1-10 on the other 60."""
    covered = set(covered_question_ids())
    questions = questions or pool_questions()
    plan = []
    for question_id, row in questions.items():
        for index in ([9, 10] if question_id in covered else list(range(1, N + 1))):
            plan.append({"question_id": question_id, "benchmark": row["benchmark"], "candidate_index": index})
    if len(plan) != 640:
        raise ValueError(f"Scoring extension plan is {len(plan)} slots, expected 640")
    return plan


def slot_ledger(manifest: dict, questions: dict | None = None) -> dict:
    """Per-question record of exactly which slots each stage will request."""
    existing, new = split_questions(manifest)
    questions = questions or pool_questions()
    generation = defaultdict(list)
    for question_id, index in authorized_slots(manifest):
        generation[question_id].append(index)
    refinement = defaultdict(list)
    for row in refinement_plan(questions):
        refinement[row["question_id"]].append(row["depth"])
    scoring = defaultdict(list)
    for row in scoring_plan(questions):
        scoring[row["question_id"]].append(row["candidate_index"])
    return {
        "generation": {question_id: sorted(indices) for question_id, indices in generation.items()},
        "refinement": {question_id: sorted(indices) for question_id, indices in refinement.items()},
        "scoring": {question_id: sorted(indices) for question_id, indices in scoring.items()},
        "existing": existing, "new": new,
        "totals": {"generation": sum(map(len, generation.values())),
                   "refinement": sum(map(len, refinement.values())),
                   "scoring": sum(map(len, scoring.values()))},
    }

