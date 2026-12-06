"""Frozen held-out protocol and orchestration over the existing method runners."""

import json
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from . import m2, m3, m3_process, pilot_run as pilot
from .answer_evaluation import OFFLINE_SYMBOLIC_TIMEOUTS, SymbolicEvaluation
from .jsonl import JSONLWriter, iter_jsonl
from .pilot_evaluation import EVALUATOR_FAILURES, make_subsample_plan
from .heldout_resources import Budget, TARIFF

ROOT = Path("artifacts/held-out")
RESOURCE_PLAN = Path("artifacts/held-out-planning/resource-plan.json")
COUNTS = {"main": {"aime": 100, "olymmath-hard": 50}, "repeat": {"aime": 25, "olymmath-hard": 25}}
STAGES = {"A": ("generation", pilot.generate_run), "B": ("m2", m2.refine_run),
          "C": ("m3-v1", m3.verify_run), "D": ("m3-v2", m3.verify_run)}


def read(path):
    return json.loads(path.read_bytes())


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(value):
    return pilot._digest(pilot._json_bytes(value))


def file_digest(path):
    return pilot._digest(path.read_bytes())


def read_frozen(data):
    manifest = read(data / "manifest.json")
    require(manifest["status"] == "frozen_offline_before_inference" and manifest["schema_version"] == 1,
            "Unsupported held-out dataset freeze")
    hashes = manifest["file_sha256"]
    required = {f"{b}/{name}" for b in COUNTS["main"] for name in ("questions.jsonl", "references.jsonl", "manifest.json")}
    require(required | {"repeat.manifest.json", "latency.manifest.json", "reference-validation.json"} <= hashes.keys(),
            "Required frozen dataset checksums are missing")
    for name, expected in hashes.items():
        path = data / name
        require(path.resolve().is_relative_to(data.resolve()) and file_digest(path) == expected,
                f"Frozen dataset checksum failed for {name}")
    repeat = read(data / "repeat.manifest.json")["selection"]
    latency = read(data / "latency.manifest.json")
    require(latency["identical_to"] == "repeat.manifest.json" and
            latency["repeat_manifest_sha256"] == hashes["repeat.manifest.json"], "Latency membership changed")
    cohorts = {name: [] for name in COUNTS}
    for b, count in COUNTS["main"].items():
        questions = list(iter_jsonl(data / b / "questions.jsonl"))
        by_id = {r["question_id"]: r for r in questions}
        frozen_ids = [r["question_id"] for source in read(data / b / "manifest.json")["sources"] for r in source["selected"]]
        require(len(questions) == len(by_id) == count and list(by_id) == frozen_ids and
                all(r["benchmark"] == b and "reference_answer" not in r for r in questions), "Frozen question identities changed")
        subset = repeat[b]
        require(len(subset) == len(set(subset)) == COUNTS["repeat"][b] and set(subset) < set(by_id),
                "Invalid independent repeat membership")
        cohorts["main"].extend(asdict(q) for q in pilot.prompt_questions(questions))
        cohorts["repeat"].extend(asdict(q) for q in pilot.prompt_questions([by_id[qid] for qid in subset]))
    require(len({r["question_id"] for r in cohorts["main"]}) == len(cohorts["main"]), "Duplicate frozen question ID")
    return file_digest(data / "manifest.json"), cohorts


def configuration():
    """Use development settings verbatim except for the explicitly frozen held-out budgets."""
    modes = {"aime": pilot.AIME_LATE_MODE, "olymmath-hard": pilot.OLYMMATH_MODE}
    prompts = {b: pilot.pilot_config(mode) for b, mode in modes.items()}
    generator = prompts["aime"]["request_parameters"]
    require(generator == prompts["olymmath-hard"]["request_parameters"], "Development generator settings disagree")
    refinement = m2.configuration()
    require(refinement["request_parameters"] == generator, "M2 initial settings disagree with generation")
    draw = {"seed": 42, "rounds": 100, "shared_budgets": [1, 2, 4, 6, 8], "shared_pool_size": 10,
            "m1_only_budget": 10, "m1_full_pool_size": 12}
    stage_configs = {
        "A": {"mode": "held-out", "candidates_per_question": 12, "prefixes": list(range(1, 13)),
              "benchmark_prompts": {b: {k: p[k] for k in ("prompt_rule", "format_examples")} for b, p in prompts.items()},
              "request_parameters": {**generator, "max_concurrency": 10}, "draw_protocol": draw},
        "B": {**refinement, "selection": "Reuse candidate 1 on every frozen question", "depths": list(range(1, 5)),
              "request_parameters": {**generator, "max_concurrency": 10}},
        "C": {**m3.configuration(), "score_extraction_policy": m3.CORRECTED_SCORE_POLICY},
        "D": {**m3.process_configuration(), "score_extraction_policy": m3_process.CORRECTED_POLICY},
    }
    for stage in ("C", "D"):
        c = stage_configs[stage]
        c.update(pool_size=10, budgets=list(range(1, 11)), subsample_budgets=draw["shared_budgets"], defer_ambiguous=True,
                 subsample_seed=draw["seed"], subsample_draws=draw["rounds"],
                 request_parameters={**c["request_parameters"], "max_concurrency": 10})
    return {"schema_version": 1, "stage_configs": stage_configs, "cohorts": COUNTS, "tariff": TARIFF,
            "concurrency_options": [10, 5], "estimated_latency_concurrency": 5,
            "symbolic_timeouts": list(OFFLINE_SYMBOLIC_TIMEOUTS),
            "primary": {"B1": "first_original", "M1": "complete_link_vote", "M2": "latest_valid_fallback",
                        "M3-V1": "highest_individual_score", "M3-V2": "min_step_score"}}


def authoritative_configs(resource_path=RESOURCE_PLAN):
    plan = read(resource_path)
    expected = {"generation_aime": pilot.pilot_config(pilot.AIME_LATE_MODE),
                "generation_olymmath": pilot.pilot_config(pilot.OLYMMATH_MODE), "m2": m2.configuration(),
                "v1": m3.configuration(), "v2": m3.process_configuration()}
    sources = {}
    for key, config in expected.items():
        entry = plan["source_artifacts"][key]
        run = Path(entry["run"])
        manifest = run / "manifest.json"
        sha = file_digest(manifest)
        require(read(manifest)["config"] == config and sha == entry["files_sha256"][manifest.as_posix()],
                f"Authoritative development configuration differs for {key}")
        sources[key] = {"path": manifest.as_posix(), "sha256": sha}
    return sources


def maximum_requests():
    return {name: {s: sum(counts.values()) * n for s, n in zip(STAGES, (12, 3, 10, 10), strict=True)}
            for name, counts in COUNTS.items()}


def shared_draws(config):
    d = config["draw_protocol"]
    opts = {k: d[k] for k in ("seed", "rounds")}
    return {**make_subsample_plan(d["shared_pool_size"], d["shared_budgets"], **opts),
            **make_subsample_plan(d["m1_full_pool_size"], [d["m1_only_budget"]], **opts)}


def stage_names(run_id):
    return {cohort: {stage: f"{name}-{run_id}-{cohort}" for stage, (name, _) in STAGES.items()} for cohort in COUNTS}


def prepare(root, data, *, sources, resource_sha256):
    data = data.resolve()
    frozen, cohorts = read_frozen(data)
    config = configuration()
    run_id = f"core-{uuid4().hex}"
    path = root / run_id
    path.mkdir(parents=True)
    names = stage_names(run_id)
    for cohort, rows in cohorts.items():
        wire = {**config["stage_configs"]["A"], "question_counts": COUNTS[cohort]}
        subset = {"dataset_manifest_sha256": frozen, "questions_sha256": digest(rows), "cohort": cohort}
        pilot.create_run(path, data, subset, pilot.prompt_questions(rows), wire, run_id=names[cohort]["A"])
    pilot.write_json(path / "manifest.json", {"run_id": run_id, "data_path": data.as_posix(),
                     "frozen_sha256": frozen, "configuration": config, "configuration_sha256": digest(config),
                     "stage_names": names, "authoritative_development": sources,
                     "resource_plan_sha256": resource_sha256, "maximum_logical_requests": maximum_requests()})
    return path


class Experiment:
    def __init__(self, path):
        self.path = path.resolve()
        manifest = read(self.path / "manifest.json")
        self.config = configuration()
        require(manifest["run_id"] == self.path.name and manifest["stage_names"] == stage_names(self.path.name) and
                manifest["configuration"] == self.config and manifest["configuration_sha256"] == digest(self.config) and
                manifest["maximum_logical_requests"] == maximum_requests(), "Held-out run or protocol identity changed")
        self.data = Path(manifest["data_path"])
        self.frozen, self.cohorts = read_frozen(self.data)
        require(self.frozen == manifest["frozen_sha256"], "Held-out frozen dataset identity changed")
        self.stage_names = manifest["stage_names"]

    def stage(self, cohort, stage):
        return self.path / self.stage_names[cohort][stage]

    def stage_config(self, stage):
        return self.config["stage_configs"][stage]

    def questions(self, cohort):
        return {r["question_id"]: r for r in self.cohorts[cohort]}

    def grading_questions(self, cohort):
        selected = self.questions(cohort)
        references = {r["question_id"]: r["reference_answer"] for b in COUNTS["main"]
                      for r in iter_jsonl(self.data / b / "references.jsonl") if r["question_id"] in selected}
        require(references.keys() == selected.keys(), "Frozen grading references are incomplete")
        return {qid: {**r, "reference_answer": references[qid]} for qid, r in selected.items()}

    def load_generation(self, cohort):
        path = self.stage(cohort, "A")
        c = {**self.stage_config("A"), "question_counts": COUNTS[cohort]}
        rows = self.cohorts[cohort]
        manifest, plan = read(path / "manifest.json"), read(path / "plan.json")
        require(manifest == {"schema_version": 1, "run_id": path.name, "subset_path": self.data.as_posix(),
                             "subset": {"dataset_manifest_sha256": self.frozen, "questions_sha256": digest(rows), "cohort": cohort},
                             "config": c, "config_id": f"pilot-{digest(c)}", "plan_sha256": digest(plan),
                             "planned_requests": len(plan)} and
                plan == pilot.make_plan(pilot.prompt_questions(rows), c, path.name), "Generation manifest or plan changed")
        return manifest, plan, rows

    def originals(self, cohort, *, require_final=True):
        path = self.stage(cohort, "A")
        manifest, plan, rows = self.load_generation(cohort)
        candidates, attempts = pilot.read_candidates(path, manifest, plan)
        by_request = defaultdict(list)
        prompts = {q.question_id: [asdict(pilot._message(q, manifest["config"]))] for q in pilot.prompt_questions(rows)}
        for a in attempts:
            request = a["request"]
            require(request["purpose"] == "pilot-generation" and request["messages"] == prompts[request["question_id"]],
                    "Generation request prompt or purpose changed")
            by_request[request["request_id"]].append(a)
        if require_final:
            require(all(r["execution_status"] in pilot.FINISHED for r in candidates),
                    "Stage A requires finished generation or explicit reconciliation of ambiguous reservations")
        return manifest, {r["candidate_id"]: (r, by_request[r["request_id"]]) for r in candidates}

    def m2_source(self, cohort):
        manifest, originals = self.originals(cohort)
        path = self.stage(cohort, "A")
        source_sha256 = file_digest(path / "manifest.json")
        initial, provenance = {}, []
        for candidate, attempts in originals.values():
            if candidate["candidate_index"] != 1:
                continue
            qid = candidate["question_id"]
            response = (attempts[-1]["response"] or {}) if attempts else {}
            initial[qid] = (candidate, attempts)
            provenance.append({"question_id": qid, "benchmark": candidate["benchmark"], "source_run": path.as_posix(),
                               "source_run_id": path.name, "source_config_id": manifest["config_id"],
                               "source_subset_sha256": manifest["subset"]["questions_sha256"],
                               "source_manifest_sha256": source_sha256,
                               "candidate_id": candidate["candidate_id"], "request_id": candidate["request_id"],
                               "response_id": response.get("provider_response_id"), "returned_model": response.get("model"),
                               "attempt_ids": [a["attempt_id"] for a in attempts], "attempts_sha256": digest(attempts),
                               "initial_parameters": manifest["config"]["request_parameters"],
                               "initial_response_usage": response.get("usage"),
                               "logical_latency_seconds": candidate["logical_latency_seconds"]})
        return provenance, self.questions(cohort), initial

    def m3_source(self, cohort):
        manifest, originals = self.originals(cohort)
        path = self.stage(cohort, "A")
        source = {"generation_run_id": path.name, "generation_config_id": manifest["config_id"],
                  "generation_manifest_sha256": file_digest(path / "manifest.json")}
        originals = {cid: (r, a) for cid, (r, a) in originals.items() if r["candidate_index"] <= 10}
        slots = [{**{k: r[k] for k in ("question_id", "benchmark", "candidate_id", "candidate_index")},
                  "source_run": path.as_posix(), "generation_request_id": r["request_id"],
                  "generation_response_id": (attempts[-1]["response"] or {}).get("provider_response_id") if attempts else None,
                  "generation_attempt_ids": [a["attempt_id"] for a in attempts], "generation_attempts_sha256": digest(attempts)}
                 for r, attempts in originals.values()]
        return source, self.questions(cohort), slots, originals

    def loader(self, cohort, stage, *, grade=False):
        """Build a validated loader. Only the offline caller can ask for references."""
        path = self.stage(cohort, stage)
        config = self.stage_config(stage)
        grading = self.grading_questions(cohort) if grade else None
        if stage == "A":
            self.originals(cohort, require_final=False)
            manifest, plan, rows = self.load_generation(cohort)
            result = manifest, plan, list(grading.values()) if grading is not None else rows
        elif stage == "B":
            provenance, questions, initial = self.m2_source(cohort)
            if not path.exists():
                m2.create_m2(self.path, config, provenance, run_id=path.name)
            result = m2.load_m2(path, expected_config=config, source=(provenance, grading or questions, initial))
        else:
            source, questions, slots, originals = self.m3_source(cohort)
            v1 = self.stage(cohort, "C")
            if not v1.exists():
                symbolic = SymbolicEvaluation(self.config["symbolic_timeouts"])
                eligibility = m3.assess_eligibility(questions, originals, symbolic=symbolic)
                report = self.path / f"eligibility-{cohort}-{uuid4().hex}.json"
                pilot.write_json(report, {"policy": symbolic.provenance(), "attempts": symbolic.attempts,
                                         "unresolved": [r for r in eligibility if r["parse_status"] in EVALUATOR_FAILURES]})
                require(not any(r["parse_status"] in EVALUATOR_FAILURES for r in eligibility),
                        f"Verifier eligibility remains unresolved. See {report.name}")
                m3.create_m3(self.path, self.stage_config("C"), source, slots, eligibility, run_id=v1.name)
            eligibility = list(iter_jsonl(v1 / "eligibility.jsonl"))
            require(not any(r["parse_status"] in EVALUATOR_FAILURES for r in eligibility), "Unresolved frozen verifier eligibility")
            args = (source, grading or questions, slots, originals, eligibility)
            result = m3.load_m3(v1, expected_config=self.stage_config("C"), source=args)
            if stage == "D":
                v1_manifest = result[0]
                source = {**source, "frozen_v1_pool": {"run_id": v1.name, "config_id": v1_manifest["config_id"],
                          "manifest_sha256": file_digest(v1 / "manifest.json"), "plan_sha256": v1_manifest["plan_sha256"],
                          "eligibility_sha256": v1_manifest["eligibility_sha256"]}}
                if not path.exists():
                    m3.create_m3(self.path, config, source, slots, eligibility, run_id=path.name)
                result = m3.load_m3(path, expected_config=config, source=(source, grading or questions, slots, originals, eligibility))

        def load(requested):
            require(requested == path, "Incorrect held-out stage or cohort")
            return result

        return load

    def journals(self):
        for cohort in COUNTS:
            for stage in STAGES:
                path = self.stage(cohort, stage)
                if path.is_dir():
                    yield cohort, stage, path


async def execute_stage(path, cohort, stage, *, client_factory, paid_authorized=False, workers=10,
                        logical_limit=None, attempt_reservation_limit=None, known_cost_limit=None, progress=print):
    require(paid_authorized, "Explicit paid execution authorization is required")
    require(cohort in COUNTS and stage in STAGES and workers in (5, 10), "Unsupported held-out stage, cohort or concurrency")
    path = path.resolve()
    with pilot.run_lock(path):
        experiment = Experiment(path)
        dispatch = experiment.stage(cohort, stage)
        loader = experiment.loader(cohort, stage)
        budget = Budget(experiment.journals(), experiment.stage_config(stage)["request_parameters"]["max_retries"] + 1,
                        logical_limit, attempt_reservation_limit, known_cost_limit)
        timing = JSONLWriter(path / "stage-invocations.jsonl", append=True)
        started = perf_counter()
        completed = False
        try:
            result = await STAGES[stage][1](dispatch, client_factory=budget.factory(client_factory), loader=loader,
                                             progress=progress, admit=budget.admit, workers=workers)
            completed = True
            return result
        finally:
            pilot._durable_append(timing, {"cohort": cohort, "stage": stage, "run_id": dispatch.name,
                                  "workers": workers, "elapsed_seconds": perf_counter() - started,
                                  "returned": completed, **budget.status()})
