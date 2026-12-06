import asyncio
import json
import subprocess
from collections import Counter
from dataclasses import asdict
from random import Random
from unittest.mock import Mock

import pytest
from openai import APIConnectionError, APIStatusError

from scripts import compare_m2, run_m2
from tts import answer_evaluation, m2
from tts.deepseek import DeepSeekClient
from tts.jsonl import JSONLWriter, iter_jsonl
from tts.m2_evaluation import assess_chain, evaluate_m2
from tts.pilot_run import AIME_LATE_MODE, OLYMMATH_MODE, PromptQuestion, _message, pilot_config, write_json, write_rows


@pytest.fixture
def sources(tmp_path, monkeypatch):
    specs = ((AIME_LATE_MODE, tmp_path / "aime-pool", "evaluation-aime"),
             (OLYMMATH_MODE, tmp_path / "olymmath-pool", "evaluation-olymmath"))
    monkeypatch.setattr(m2, "SOURCE_RUNS", specs)
    monkeypatch.setattr(m2, "AIME_QUESTIONS", 2)
    data = {}
    for mode, path, evaluation in specs:
        (path / evaluation).mkdir(parents=True)
        config = pilot_config(mode)
        manifest = {"run_id": path.name, "config": config, "config_id": f"source-{mode}",
                    "subset": {"questions_sha256": f"subset-{mode}"}}
        write_json(path / "manifest.json", manifest)
        all_ids = ["a4", "a3", "a2", "a1"] if mode == AIME_LATE_MODE else ["o2", "o1"]
        benchmark = "aime" if mode == AIME_LATE_MODE else OLYMMATH_MODE
        questions, candidates, attempts, grades = [], [], [], []
        for qid in all_ids:
            question = {"question_id": qid, "benchmark": benchmark, "question_text": f"Problem {qid} only.",
                        "reference_answer": "7" if benchmark == "aime" else r"\frac{7}{3}"}
            content = {
                "a1": "D1 a1 unfinished reasoning", "a4": "D1 a4\nFINAL_ANSWER: 6",
                "o1": r"FINAL_ANSWER: $\boxed{\frac{7}{3}}$", "o2": "D1 o2 no marker",
            }.get(qid, "Other initial\nFINAL_ANSWER: 7")
            finish = "length" if qid == "a1" else "stop"
            candidate = {"question_id": qid, "benchmark": benchmark, "candidate_index": 1,
                         "candidate_id": f"{path.name}/{qid}/1", "request_id": f"source-{qid}",
                         "execution_status": "completed", "content": content, "finish_reason": finish,
                         "logical_latency_seconds": 1.5, "attempt_count": 1, "error": None}
            attempt = {
                "request": {"request_id": f"source-{qid}", "question_id": qid,
                            "messages": [asdict(_message(PromptQuestion(qid, benchmark, question["question_text"]), config))]},
                "attempt_id": f"attempt-source-{qid}", "attempt_number": 1, "parameters": config["request_parameters"],
                "response": {"model": "deepseek-flash", "provider_response_id": f"response-{qid}",
                             "usage": {"prompt_cache_hit_tokens": 2, "prompt_cache_miss_tokens": 3, "completion_tokens": 4}},
                "attempt_duration_seconds": 1.5,
            }
            grades.extend({"question_id": qid, "n": n, "selected_correct": qid == "o1",
                           "selected_candidate_id": candidate["candidate_id"]} for n in (1, 2, 4))
            questions.append(question)
            candidates.append(candidate)
            attempts.append(attempt)
        write_rows(path / evaluation / "question-results.jsonl", grades)
        data[path] = (manifest, questions, candidates, attempts)
    monkeypatch.setattr(m2, "load_run", lambda path: (data[path][0], [], data[path][1]))
    original = m2.read_candidates
    monkeypatch.setattr(m2, "read_candidates", lambda path, manifest, plan:
                        (data[path][2], data[path][3]) if path in data else original(path, manifest, plan))
    return data


def test_sample_provenance_and_offline_cli(sources, monkeypatch, tmp_path, capsys):
    config = m2.configuration()
    provenance, _, _ = m2.source_inputs(config)
    expected = sorted(Random(42).sample(["a1", "a2", "a3", "a4"], 2)) + ["o1", "o2"]
    assert [r["question_id"] for r in provenance] == expected
    assert provenance == m2.source_inputs(config)[0]
    assert all(r["candidate_id"].endswith("/1") and r["initial_parameters"] == config["request_parameters"]
               and r["response_id"].startswith("response-") for r in provenance)
    assert "reference_answer" not in json.dumps(provenance)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(run_m2, "REPO_ROOT", tmp_path)
    guard = Mock(side_effect=AssertionError)
    monkeypatch.setattr(run_m2, "refine_run", guard)
    monkeypatch.setattr(run_m2, "create_m2", guard)
    assert run_m2.main([]) == 0
    output = capsys.readouterr().out
    assert "4 reused initial solutions | 0 new initial requests" in output
    assert "up to 12 additional logical refinement requests" in output
    assert "response-a1" in output
    guard.assert_not_called()


@pytest.mark.parametrize("drift", ["prompt", "temperature", "model"])
def test_incompatible_initial_sources_fail_closed(sources, drift):
    _, _, _, attempts = next(iter(sources.values()))
    record = next(a for a in attempts if a["request"]["question_id"] == "a1")
    if drift == "prompt":
        record["request"]["messages"][0]["content"] = "different prompt"
    elif drift == "temperature":
        record["parameters"] = {**record["parameters"], "temperature": 0.6}
    else:
        record["response"]["model"] = "different model"
    with pytest.raises(ValueError, match="Initial model, settings, or logged prompt mismatch"):
        m2.source_inputs(m2.configuration())


def _create(tmp_path):
    config = m2.configuration()
    provenance, _, _ = m2.source_inputs(config)
    return m2.create_m2(tmp_path / "runs", config, provenance)


def _reply(content, finish="stop"):
    return {"model": "deepseek-flash", "choices": [{"message": {"content": content}, "finish_reason": finish}],
            "usage": {"prompt_cache_hit_tokens": 1, "prompt_cache_miss_tokens": 2, "completion_tokens": 3}}


def _error(code):
    data = {"error": {"message": "synthetic terminal error"}}
    raw = Mock(status_code=code, headers={}, request=Mock(headers={}), history=(), next_request=None)
    raw.json.return_value = data
    return APIStatusError("synthetic terminal error", response=raw, body=data)


def test_fixed_trajectories_and_offline_accounting(sources, tmp_path):
    path = _create(tmp_path)
    calls = Counter()
    active = set()
    concurrency = 0
    actual_parent = {}
    responses = {
        "a1": ["D2 a1\nFINAL_ANSWER: 7", "D3 a1 malformed", "D4 a1 unfinished"],
        "a4": ["D2 a4\nFINAL_ANSWER: 8", "D3 a4 unchanged\nFINAL_ANSWER: 8", "D4 a4\nFINAL_ANSWER: 7"],
        "o2": ["D2 o2 malformed", "  "],
    }
    completed = Counter()

    async def send(**wire):
        nonlocal concurrency
        prompt = wire["messages"][0]["content"]
        qid = next(q for q in ("a1", "a4", "o1", "o2") if f"Problem:\nProblem {q} only." in prompt)
        assert qid not in active
        active.add(qid)
        concurrency = max(concurrency, len(active))
        try:
            await asyncio.sleep(0.01)
            calls[qid] += 1
            assert "adopt an entirely different solution approach" in prompt
            assert "preserve its valid reasoning and answer" in prompt
            assert "reference_answer" not in prompt and "correctness" not in prompt
            if qid == "o1":
                raise _error(400)
            if qid == "a4" and calls[qid] == 1:
                raise APIConnectionError(request=Mock(headers={}))
            i = completed[qid]
            actual_parent[qid, i + 2] = prompt.split("Previous solution:\n", 1)[1].rsplit("\n\nEnd with", 1)[0]
            completed[qid] += 1
            return _reply(responses[qid][i], "length" if (qid, i) == ("a1", 2) else "stop")
        finally:
            active.remove(qid)

    factory = Mock(side_effect=lambda writer, **kw: DeepSeekClient(writer, **kw, send=send, sleep=lambda delay: asyncio.sleep(0)))
    chain = asyncio.run(m2.refine_run(path, client_factory=factory, progress=Mock()))
    assert calls == {"a1": 3, "a4": 4, "o1": 1, "o2": 2}
    assert 1 < concurrency <= 5
    assert factory.call_args.kwargs["max_concurrency"] == 5
    for qid in ("a1", "a4", "o2"):
        for depth in range(2, 2 + completed[qid]):
            assert actual_parent[qid, depth] == chain[qid][depth - 2]["content"]
            assert chain[qid][depth - 1]["parent_solution_id"] == chain[qid][depth - 2]["candidate_id"]
    assert [r["execution_status"] for r in chain["o1"]][1:] == [
        "terminal_failure", "blocked_api_failure", "blocked_api_failure",
    ]
    assert chain["o2"][-1]["execution_status"] == "blocked_empty_parent"

    before = (path / "requests.jsonl").read_bytes()
    assert asyncio.run(m2.refine_run(path, client_factory=factory, progress=Mock())) == chain
    assert factory.call_count == 1 and (path / "requests.jsonl").read_bytes() == before
    output = evaluate_m2(path)
    summary = json.loads((output / "summary.json").read_bytes())
    assert summary["d1_matches_saved_b1"]
    all_rows = next(r for r in summary["by_benchmark"] if r["benchmark"] == "all")
    final = all_rows["depths"][-1]
    assert final["raw_latest"]["correct"] == 1 and final["fallback_adjusted"]["correct"] == 3
    assert final["fallback_adjusted"]["resolved"] == 4
    assert final["fallback_depth_counts"] == {"1": 1, "2": 1}
    assert final["prefix_terminal_api_failures"] == 1 and final["prefix_truncations"] == 2
    assert final["prefix_extraction_failures"] == 4 and final["attempted_trajectories"] == 2
    assert final["cumulative_standalone_usage"]["recorded_attempts"] == 14
    assert final["cumulative_standalone_usage"]["output_tokens_known_total"] == 40
    assert all_rows["actual_additional_research_usage"]["recorded_attempts"] == 10
    assert all_rows["actual_additional_research_usage"]["recorded_retry_attempts"] == 1
    assert all_rows["depths"][0]["cumulative_additional_research_usage"]["recorded_attempts"] == 0
    assert len(all_rows["adjacent_transitions"]) == 3
    assert next(r for r in iter_jsonl(output / "depth-outcomes.jsonl")
                if r["question_id"] == "o2" and r["depth"] == 4)["selection_status"] == "no_valid_solution"


def test_ambiguous_dispatch_and_balance_stop_preserve_dependencies(sources, tmp_path):
    path = _create(tmp_path)
    _, plan, _, _ = m2.load_m2(path)
    first = plan[0]
    JSONLWriter(path / "dispatch.jsonl", append=True).write(
        {key: first[key] for key in ("request_id", "candidate_id", "parent_solution_id")}
    )
    active = Mock()

    async def send(**wire):
        prompt = wire["messages"][0]["content"]
        assert "Problem a1 only." not in prompt
        active()
        raise _error(402)

    factory = lambda writer, **kw: DeepSeekClient(writer, **kw, send=send)
    chains = asyncio.run(m2.refine_run(path, client_factory=factory, progress=Mock()))
    assert [r["execution_status"] for r in chains["a1"]][1:] == [
        "ambiguous", "blocked_pending_parent", "blocked_pending_parent",
    ]
    active.assert_called_once()
    untouched = {q for q, chain in chains.items() if chain[1]["execution_status"] == "unfinished"}
    assert len(untouched) == 2

    async def resume(**wire):
        assert any(f"Problem {qid} only." in wire["messages"][0]["content"] for qid in untouched)
        return _reply("usable continued revision")

    resumed = asyncio.run(m2.refine_run(path, client_factory=lambda writer, **kw: DeepSeekClient(writer, **kw, send=resume),
                                       progress=Mock()))
    assert all(resumed[qid][-1]["execution_status"] == "completed" for qid in untouched)
    assert len({r["request_id"] for r in iter_jsonl(path / "dispatch.jsonl")}) == 8


def test_corrupt_saved_parent_and_plan_are_rejected(sources, tmp_path):
    path = _create(tmp_path)
    manifest, plan, questions, initial = m2.load_m2(path)
    journal = JSONLWriter(path / "dispatch.jsonl", append=True)
    journal.write({"request_id": plan[1]["request_id"], "candidate_id": plan[1]["candidate_id"],
                   "parent_solution_id": plan[1]["parent_solution_id"]})
    with pytest.raises(ValueError, match="conflicts with the recorded parent"):
        m2.trajectory_rows(path, manifest, plan, questions, initial)
    plan[0]["parent_solution_id"] = "changed"
    write_json(path / "plan.json", plan)
    with pytest.raises(ValueError, match="plan changed"):
        m2.load_m2(path)


def test_unsupported_reference_and_uncertain_latest_stay_unresolved(monkeypatch):
    question = {"question_text": "Synthetic", "question_id": "q", "benchmark": "aime", "reference_answer": "bad"}
    step = {"benchmark": "aime", "question_id": "q", "candidate_id": "initial", "candidate_index": 1,
            "content": "FINAL_ANSWER: 7", "execution_status": "completed", "finish_reason": "stop"}
    _, outcomes = assess_chain(question, [step])
    assert outcomes[0]["method_correct"] is None and outcomes[0]["reference_status"] == "invalid"
    from tts import pilot_evaluation
    from tts.answer_evaluation import ParsedAnswer
    parse = pilot_evaluation.parse_pilot_answer
    monkeypatch.setattr(pilot_evaluation, "parse_pilot_answer", lambda s, b, **kw:
                        ParsedAnswer(b, "timeout", s, reason="synthetic timeout") if s == "8" else parse(s, b, **kw))
    _, outcomes = assess_chain({**question, "reference_answer": "7"}, [
        step, {**step, "candidate_id": "revision", "candidate_index": 2, "content": "FINAL_ANSWER: 8"},
    ])
    assert outcomes[-1]["selection_status"] == "timeout" and outcomes[-1]["method_correct"] is None


def test_saved_b1_recovers_transient_grade_and_still_rejects_unresolved(sources, tmp_path, monkeypatch):
    path = _create(tmp_path)
    compare_timeouts = []

    def worker(*args, **kwargs):
        if len(json.loads(kwargs["input"])["answers"]) == 1:
            return subprocess.CompletedProcess(args, 0, '{"status":"parsed"}', "")
        compare_timeouts.append(kwargs["timeout"])
        if kwargs["timeout"] == 30:
            return subprocess.CompletedProcess(args, 0, '{"status":"equivalent"}', "")
        raise subprocess.TimeoutExpired(args, kwargs["timeout"])

    monkeypatch.setattr(answer_evaluation.subprocess, "run", worker)
    recovered = evaluate_m2(path)
    assert json.loads((recovered / "summary.json").read_bytes())["d1_matches_saved_b1"] is True
    assert compare_timeouts == [15, 30]
    destination = tmp_path / "blocked"
    with pytest.raises(ValueError, match=r"M2 D=1 differs from saved B1.*o1.*recomputed grade=timeout"):
        evaluate_m2(path, output_root=destination, symbolic_timeouts=(1, 2))
    failed, = destination.iterdir()
    assert not (failed / "summary.json").exists()
    diagnostic = json.loads((failed / "evaluation-diagnostics.json").read_bytes())
    assert diagnostic["symbolic_evaluation"]["unresolved_count"] == 1
    assert diagnostic["failure"]["type"] == "ValueError"
    assert compare_timeouts[-2:] == [1, 2]


def test_integer_depth_comparison_and_higher_limit_resume(sources, tmp_path, monkeypatch, capsys):
    original = _create(tmp_path)
    frozen = (original / "manifest.json").read_bytes()
    original_eval = evaluate_m2(original)
    assert (original / "manifest.json").read_bytes() == frozen
    original_manifest = json.loads(frozen)
    config = m2.configuration(variant="olymmath-16384")
    assert config["prompt_template"] == original_manifest["config"]["prompt_template"]
    assert config["answer_formats"] == original_manifest["config"]["answer_formats"]
    assert config["initial_request_parameters"]["max_tokens"] == 8192
    assert config["request_parameters"]["max_tokens"] == 16384
    provenance, _, _ = m2.source_inputs(config)
    assert provenance == [s for s in original_manifest["initial_solutions"] if s["benchmark"] == "olymmath-hard"]
    variant = m2.create_m2(tmp_path / "runs", config, provenance)
    manifest, plan, _, _ = m2.load_m2(variant)
    assert len(plan) == 3 * len(provenance) and {slot["candidate_index"] for slot in plan} == {2, 3, 4}
    assert manifest["config_id"] != original_manifest["config_id"]

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(run_m2, "REPO_ROOT", tmp_path)
    assert run_m2.main(["--olymmath-16384"]) == 0
    assert "initial output cap 8192 | refinement output cap 16384" in capsys.readouterr().out
    assert not (variant / "requests.jsonl").stat().st_size

    async def send(**wire):
        assert wire["max_tokens"] == 16384
        assert "reference_answer" not in wire["messages"][0]["content"]
        result = _reply(r"FINAL_ANSWER: $\boxed{2}$")
        result["usage"]["completion_tokens"] = 9000
        result["system_fingerprint"] = "synthetic-fingerprint"
        return result

    factory = Mock(side_effect=lambda writer, **kw: DeepSeekClient(writer, **kw, send=send))
    asyncio.run(m2.refine_run(variant, client_factory=factory, progress=Mock()))
    asyncio.run(m2.refine_run(variant, client_factory=factory, progress=Mock()))
    assert factory.call_count == 1
    result = compare_m2.comparison(original_eval, evaluate_m2(variant))
    assert len(result["paired_outcomes"]) == 4 * len(provenance)
    assert [row["depth"] for row in result["configurations"][0]["depths"]] == [1, 2, 3, 4]
    depth3 = result["configurations"][1]["depths"][2]
    assert depth3["target_output_tokens"]["over_8192"] == len(provenance)
    assert depth3["cumulative_additional_research_usage"]["recorded_attempts"] == 2 * len(provenance)
    assert depth3["cumulative_standalone_usage"]["recorded_attempts"] == 3 * len(provenance)
    assert depth3["cumulative_additional_research_usage"]["system_fingerprints"] == {
        "synthetic-fingerprint": 2 * len(provenance),
    }
