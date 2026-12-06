import asyncio
import json
from collections import Counter
from decimal import Decimal

import pytest
from openai import APIStatusError
from httpx2 import Request, Response

from scripts import run_heldout
from scripts.evaluate_pilot import evaluate_run
from tts import answer_evaluation, heldout
from tts.deepseek import DeepSeekClient
from tts.heldout_evaluation import evaluate, method_jobs
from tts.heldout_resources import Budget, known_cost, schedule
from tts.jsonl import JSONLWriter, iter_jsonl
from tts.pilot_run import write_json, write_rows


@pytest.fixture
def experiment(tmp_path, monkeypatch):
    monkeypatch.setattr(heldout, "COUNTS", {"main": {"aime": 2, "olymmath-hard": 2},
                                          "repeat": {"aime": 1, "olymmath-hard": 1}})
    data = tmp_path / "data"
    data.mkdir()
    repeat = {}
    for benchmark in ("aime", "olymmath-hard"):
        directory = data / benchmark
        directory.mkdir()
        rows = [{"question_id": f"{benchmark}-{i}", "benchmark": benchmark, "question_text": f"Problem {benchmark} {i}?"}
                for i in range(2)]
        selected = [{"question_id": r["question_id"]} for r in rows]
        write_rows(directory / "questions.jsonl", rows)
        write_rows(directory / "references.jsonl", [{"question_id": r["question_id"], "reference_answer": "7"} for r in rows])
        write_json(directory / "manifest.json", {"sources": [{"selected": selected}]})
        repeat[benchmark] = [rows[1]["question_id"]]
    write_json(data / "repeat.manifest.json", {"selection": repeat})
    write_json(data / "latency.manifest.json", {"identical_to": "repeat.manifest.json",
                                              "repeat_manifest_sha256": heldout.file_digest(data / "repeat.manifest.json")})
    write_json(data / "reference-validation.json", {"fixture_marker": "PRIVATE_GRADING_ONLY"})
    write_json(data / "manifest.json", {"schema_version": 1, "status": "frozen_offline_before_inference",
                                        "file_sha256": {p.relative_to(data).as_posix(): heldout.file_digest(p)
                                                        for p in data.rglob("*") if p.is_file()}})
    path = heldout.prepare(tmp_path / "runs", data, sources={}, resource_sha256="fixture")
    return path, data


def test_production_counts_and_draw_identities():
    assert heldout.maximum_requests() == {"main": {"A": 1800, "B": 450, "C": 1500, "D": 1500},
                                          "repeat": {"A": 600, "B": 150, "C": 500, "D": 500}}
    config = heldout.configuration()["stage_configs"]
    draws = heldout.shared_draws(config["A"])
    expected = heldout.make_subsample_plan(10, config["C"]["subsample_budgets"], seed=42, rounds=100)
    assert {n: draws[n] for n in expected} == expected
    assert len(draws[10]) == 100 and any(12 in indices for indices in draws[10])
    assert all(len(set(indices)) == n for n, subsets in draws.items() for indices in subsets)


def test_manifest_drift_and_plan_isolation(experiment):
    path, data = experiment
    run = heldout.Experiment(path)
    main, repeat = [run.load_generation(c)[1] for c in ("main", "repeat")]
    assert {r["request_id"] for r in main}.isdisjoint(r["request_id"] for r in repeat)
    assert {r["question_id"] for r in repeat} < {r["question_id"] for r in main}
    assert len(main) == 48 and len(repeat) == 24
    refs = data / "aime" / "references.jsonl"
    refs.write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        heldout.Experiment(path)


def test_dry_run_and_unauthorized_dispatch(experiment):
    path, _ = experiment
    report = run_heldout.stage_preview(path, "main", "B")
    assert report["maximum_new_logical_requests"] == 12 and not report["stage_manifest_exists"]
    assert heldout.Experiment(path).stage("main", "B").exists() is False
    with pytest.raises(ValueError, match="authorization"):
        asyncio.run(heldout.execute_stage(path, "main", "A", client_factory=None))


def test_mocked_core_pipeline_and_safe_resume(experiment, monkeypatch):
    path, _ = experiment
    seen, generation_counts = [], Counter()
    read_refs = heldout.Experiment.grading_questions

    def no_grading(*args):
        pytest.fail("Inference loaded the grading view")

    monkeypatch.setattr(heldout.Experiment, "grading_questions", no_grading)
    real_worker = answer_evaluation._math_attempt
    timeouts = []

    def one_timeout(payload, timeout):
        if not timeouts:
            timeouts.append(timeout)
            return {"status": "timeout", "reason": "synthetic transient worker timeout"}
        return real_worker(payload, timeout)

    async def send(**wire):
        prompt = wire["messages"][0]["content"]
        assert "reference_answer" not in prompt and "PRIVATE_GRADING_ONLY" not in prompt
        assert wire["extra_body"] == {"thinking": {"type": "disabled"}}
        seen.append(prompt)
        if "FINAL_SCORE" in prompt:
            output = "Assessment\n**FINAL_SCORE: 90**"
            assert wire["temperature"] == 0 and wire["max_tokens"] == 4096
        elif '"steps"' in prompt:
            output = '{"steps":[{"description":"Reasoned","score":90}],"completeness_score":100}'
        else:
            assert wire["temperature"] == .7 and wire["max_tokens"] == 8192
            output = r"FINAL_ANSWER: $\boxed{7}$" if "olymmath-hard" in prompt else "FINAL_ANSWER: 7"
            if "Previous solution:" not in prompt:
                generation_counts[prompt] += 1
                if generation_counts[prompt] == 2:
                    output = "no answer"
        return {"id": f"mock-{len(seen)}", "model": "deepseek-flash",
                "choices": [{"message": {"content": output}, "finish_reason": "stop"}],
                "usage": {"prompt_cache_hit_tokens": 3, "prompt_cache_miss_tokens": 80, "completion_tokens": 20}}

    def run(cohort, stage, **limits):
        return asyncio.run(heldout.execute_stage(path, cohort, stage, paid_authorized=True, workers=5,
                           client_factory=lambda writer, **kw: DeepSeekClient(writer, send=send, **kw),
                           progress=lambda _: None, **limits))

    run("main", "A", attempt_reservation_limit=3)
    assert len(seen) == 1
    run("main", "A", known_cost_limit="0.00001")
    assert len(seen) == 1
    run("main", "A")
    run("main", "A")
    assert len(seen) == 48

    stage_host = heldout.Experiment(path)
    repeat = stage_host.stage("repeat", "A")
    first = stage_host.load_generation("repeat")[1][0]
    JSONLWriter(repeat / "dispatch.jsonl", append=True).write({k: first[k] for k in ("request_id", "candidate_id")})
    repeat_outcomes = run("repeat", "A", logical_limit=50)
    assert len(seen) == 49 and repeat_outcomes[0]["execution_status"] == "ambiguous"
    assert len(list(iter_jsonl(repeat / "requests.jsonl"))) == 1

    run("main", "B")
    assert len(seen) == 61
    monkeypatch.setattr(answer_evaluation, "_math_attempt", one_timeout)
    run("main", "D")  # V2 may prepare an offline shared pool with no V1 requests.
    assert not list(iter_jsonl(stage_host.stage("main", "C") / "requests.jsonl"))
    assert timeouts == [15]
    assert (stage_host.stage("main", "C") / "eligibility.jsonl").read_bytes() == (
        stage_host.stage("main", "D") / "eligibility.jsonl").read_bytes()
    run("main", "C")
    assert len(seen) == 133  # 49 generations, 12 refinements, 36 eligible calls per verifier.
    run("main", "C")
    assert len(seen) == 133
    monkeypatch.setattr(heldout.Experiment, "grading_questions", read_refs)
    result = evaluate(path, "main", evaluate_generation=evaluate_run)
    summary = json.loads((result / "summary.json").read_bytes())
    assert summary["actual_recorded_resources"]["cohort_total"]["recorded_attempts"] == 132
    assert summary["actual_recorded_resources"]["experiment_total"]["recorded_attempts"] == 133
    b = json.loads((result / summary["accuracy_snapshots"]["B"] / "summary.json").read_bytes())
    assert b["d1_matches_saved_b1"]
    for stage in ("C", "D"):
        results = list(iter_jsonl(result / summary["accuracy_snapshots"][stage] / "question-results.jsonl"))
        assert len(results) == 40 and all(r["oracle_correct"] for r in results)
    depths = [r for r in summary["standalone_prefix_resources"] if r["benchmark"] == "aime" and r["method"] == "M2"]
    assert [r["recorded_attempts"] for r in depths] == [2, 4, 6, 8]
    assert depths[0]["known_standardized_usd"] > 0
    assert any(r["estimated_seconds"] is not None for r in iter_jsonl(result / "estimated-latency.jsonl"))


def test_latency_order_limits_and_unknown():
    assert schedule([(3, None)] * 12, 5) == 9
    assert schedule([(2, None), (3, 0), (4, 1)], 5) == 9
    assert schedule([(3, None), (1, None), (4, 0), (2, 1)], 2) == 7
    assert schedule([(3, None), (None, 0)]) is None
    gen = [{"candidate_id": str(i), "logical_latency_seconds": 3} for i in range(6)]
    scores = {"0": {"logical_latency_seconds": 2}, "5": {"logical_latency_seconds": 4}}
    assert schedule(method_jobs("M3-V2", 6, gen, [], scores)) == 10


def test_tariff_and_resource_caps():
    attempt = {"response": {"usage": {"prompt_cache_hit_tokens": 1_000_000,
                                      "prompt_cache_miss_tokens": 1_000_000, "completion_tokens": 1_000_000}}}
    assert known_cost(attempt) == Decimal("0.753")
    assert known_cost({"response": None}) == 0
    cap = Budget([], 3, None, 5, None)
    assert cap.admit() and not cap.admit()
    assert cap.status()["budget_stop_reason"] == "worst_case_attempt_reservation_cap"


def test_insufficient_balance_does_not_launch_or_repeat_work(experiment):
    path, _ = experiment
    seen = []

    async def send(**wire):
        seen.append(wire)
        request = Request("POST", "https://api.deepseek.com/chat/completions")
        raise APIStatusError("balance", response=Response(402, request=request, json={"error": {"code": "insufficient_balance"}}), body=None)

    options = {"paid_authorized": True, "workers": 5, "progress": lambda _: None,
               "client_factory": lambda writer, **kw: DeepSeekClient(writer, send=send, **kw)}
    run = heldout.Experiment(path)
    directory = run.stage("main", "A")
    first = asyncio.run(heldout.execute_stage(path, "main", "A", **options))
    reservations = [r["request_id"] for r in iter_jsonl(directory / "dispatch.jsonl")]
    assert first[0]["execution_status"] == "terminal_failure" and len(seen) == len(reservations) == 1
    asyncio.run(heldout.execute_stage(path, "main", "A", **options))
    after = [r["request_id"] for r in iter_jsonl(directory / "dispatch.jsonl")]
    assert after[:1] == reservations and len(set(after)) == len(after) == 2
