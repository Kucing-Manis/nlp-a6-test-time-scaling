import asyncio
import json
from unittest.mock import AsyncMock, Mock

import pytest
from openai import APIStatusError

from scripts import evaluate_pilot, run_pilot
from tts import pilot_evaluation
from tts.answer_evaluation import ComparisonResult, ParsedAnswer
from tts.deepseek import DeepSeekClient
from tts.jsonl import JSONLWriter, iter_jsonl
from tts.pilot_data import prepare_math_level5
from tts.pilot_metrics import generation_metrics, summarize_pilot
from tts.pilot_run import (
    BENCHMARKS, LEVEL5_MODE, create_run, generate_run, load_run, load_subset, make_plan, pilot_config,
    prompt_questions, read_candidates, write_json, write_rows,
)


@pytest.fixture
def subset(tmp_path):
    path = tmp_path / "subset"
    path.mkdir()
    rows = []
    sources = []
    for benchmark in BENCHMARKS:
        questions = [{
            "question_id": f"{benchmark}-{index}", "benchmark": benchmark,
            "question_text": f"Synthetic question {benchmark}/{index}",
            "reference_answer": r"5\text{ or }6" if benchmark == "math" else "73",
        } for index in range(20)]
        sources.append({"benchmark": benchmark, "selected": [{"question_id": q["question_id"]} for q in questions]})
        rows.extend(questions)
    write_json(path / "manifest.json", {"sources": sources})
    write_rows(path / "questions.jsonl", reversed(rows))
    return path


@pytest.fixture
def level5_subset(subset):
    identity, questions = load_subset(subset)
    dataset = [{
        "problem": f"Synthetic Level 5 problem {index}. Enter all answers separated by commas.",
        "answer": "1,2,3", "unique_id": index, "type": "Algebra", "level": "Level 5",
    } for index in range(21)]
    result = subset.parent / "level5"
    prepare_math_level5(result, Mock(return_value=dataset), datasets_version="mocked",
                        comparative_questions=questions, comparative_identity=identity)
    return result


def _create(subset, mode="mini"):
    identity, rows = load_subset(subset, mode=mode)
    return create_run(subset.parent / "runs", subset, identity, prompt_questions(rows), pilot_config(mode))


def _factory(send):
    return Mock(side_effect=lambda writer, **options: DeepSeekClient(
        writer, **options, send=send, sleep=AsyncMock(),
    ))


def _response(text="FINAL_ANSWER: 73", finish="stop", usage=None):
    return {"choices": [{"message": {"content": text}, "finish_reason": finish}], "usage": usage}


def _http_error(status, usage=None):
    raw = {"error": {"message": "synthetic error"}, "usage": usage}
    http = Mock(status_code=status, headers={}, request=Mock(headers={}), history=(), next_request=None)
    http.json.return_value = raw
    return APIStatusError("synthetic error", response=http, body=raw)


@pytest.mark.parametrize(("flags", "quantity", "max_tokens"), [
    (["--mini"], 6, 2048), ([], 240, 2048), (["--math-level5"], 80, 4096),
])
def test_dry_run_does_not_create_client_or_run(subset, level5_subset, monkeypatch, capsys, flags, quantity, max_tokens):
    monkeypatch.chdir(subset.parent)
    monkeypatch.setattr(run_pilot, "REPO_ROOT", subset.parent.resolve())
    monkeypatch.setattr(run_pilot, "DEFAULT_SUBSET", subset)
    monkeypatch.setattr(run_pilot, "MATH_LEVEL5_SUBSET", level5_subset)
    mocked_run = Mock(side_effect=AssertionError)
    monkeypatch.setattr(run_pilot, "create_run", mocked_run)
    monkeypatch.setattr(run_pilot, "generate_run", mocked_run)
    assert run_pilot.main(flags) == 0
    output = capsys.readouterr().out
    assert f"{quantity} planned logical requests" in output
    assert f"{max_tokens} max output tokens" in output
    mocked_run.assert_not_called()


def test_plan_uses_manifest_order_and_stable_ids(subset):
    _, rows = load_subset(subset)
    questions = prompt_questions(rows)
    mini = make_plan(questions, pilot_config("mini"), "run")
    assert [row["question_id"] for row in mini] == [f"{name}-0" for name in BENCHMARKS for _ in range(2)]
    full = make_plan(questions, pilot_config("full"), "run")
    assert len(full) == len({row["request_id"] for row in full}) == 240
    assert [row["candidate_index"] for row in full[:4]] == [1, 2, 3, 4]
    assert full == make_plan(questions, pilot_config("full"), "run")


@pytest.mark.parametrize(("mode", "count", "prefixes"), [("mini", 6, [1, 2]), ("full", 240, [1, 2, 4])])
def test_comparative_run_manifest_keeps_historical_settings(subset, mode, count, prefixes):
    manifest, plan, _ = load_run(_create(subset, mode))
    assert manifest["config"]["request_parameters"]["max_tokens"] == 2048
    assert manifest["config"]["prefixes"] == prefixes
    assert len(plan) == count and {item["benchmark"] for item in plan} == set(BENCHMARKS)


def test_level5_generation_resume_and_offline_summaries(level5_subset):
    path = _create(level5_subset, LEVEL5_MODE)
    manifest, plan, _ = load_run(path)
    assert len(plan) == len({row["request_id"] for row in plan}) == 80
    assert {row["benchmark"] for row in plan} == {"math"}
    assert len({row["question_id"] for row in plan}) == 20
    assert [row["candidate_index"] for row in plan[:4]] == [1, 2, 3, 4]
    config = manifest["config"]
    assert config["prefixes"] == [1, 2, 4]
    original = pilot_config("full")
    assert config["prompt_rule"] == original["prompt_rule"] and config["format_examples"] == original["format_examples"]
    assert config["request_parameters"] == {**original["request_parameters"], "max_tokens": 4096}

    usage = {"prompt_cache_hit_tokens": 1, "prompt_cache_miss_tokens": 2, "completion_tokens": 3}
    response = _response(r"FINAL_ANSWER: $\boxed{1,2,3}$", usage=usage)
    sender = AsyncMock(side_effect=[response, _http_error(402)])
    factory = _factory(sender)
    before_resume = asyncio.run(generate_run(path, client_factory=factory, progress=Mock()))
    assert sender.await_count == 2
    assert [row["execution_status"] for row in before_resume[:3]] == ["completed", "terminal_failure", "unfinished"]
    assert factory.call_args.kwargs["timeout_seconds"] == 60.0
    assert factory.call_args.kwargs["max_concurrency"] == 5
    assert factory.call_args.kwargs["retry"].max_retries == 2
    wire = sender.await_args.kwargs
    assert wire["model"] == "deepseek-flash" and wire["temperature"] == 0.7 and wire["max_tokens"] == 4096
    assert wire["extra_body"] == {"thinking": {"type": "disabled"}}
    assert "1,2,3" not in wire["messages"][0]["content"]

    sender = AsyncMock(return_value=response)
    resumed = asyncio.run(generate_run(path, client_factory=_factory(sender), progress=Mock()))
    assert sender.await_count == 78 and resumed[:2] == before_resume[:2]
    summary_path = evaluate_pilot.evaluate_run(path)
    summary = json.loads((summary_path / "summary.json").read_bytes())
    assert sender.await_count == 78
    assert summary["generation_complete"] and summary["automatic_evaluation_complete"]
    assert set(summary["actual_generation"]["by_benchmark"]) == {"math"}
    assert summary["actual_generation"]["total"]["output_tokens_known_total"] == 237
    assert summary["actual_generation"]["total"]["output_tokens_unknown_attempts"] == 1
    assert [(row["benchmark"], row["n"], row["recorded_attempts"]) for row in summary["prefix_attribution"]] == [
        ("math", 1, 20), ("math", 2, 40), ("math", 4, 80),
    ]


def test_level5_rejects_changed_configuration_and_mismatched_subset(level5_subset, subset):
    with pytest.raises(ValueError, match="benchmarks do not match"):
        load_subset(subset, mode=LEVEL5_MODE)
    with pytest.raises(ValueError, match="benchmarks do not match"):
        load_subset(level5_subset, mode="full")
    path = _create(level5_subset, LEVEL5_MODE)
    manifest_path = path / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["config"]["request_parameters"]["max_tokens"] = 2048
    write_json(manifest_path, manifest)
    factory = Mock(side_effect=AssertionError)
    with pytest.raises(ValueError, match="configuration differs"):
        asyncio.run(generate_run(path, client_factory=factory, progress=Mock()))
    factory.assert_not_called()

    subset_manifest_path = level5_subset / "manifest.json"
    subset_manifest = json.loads(subset_manifest_path.read_bytes())
    subset_manifest["sources"][0]["selected"][0]["source_row_index"] += 1
    write_json(subset_manifest_path, subset_manifest)
    with pytest.raises(ValueError, match="source provenance disagrees"):
        load_subset(level5_subset, mode=LEVEL5_MODE)


def test_end_to_end_offline_keeps_order_prompts_and_invalid_responses(subset):
    path = _create(subset)
    manifest, plan, _ = load_run(path)
    entered = []
    release = asyncio.Event()
    inflight = maximum = 0

    async def send(**options):
        nonlocal inflight, maximum
        prompt = options["messages"][0]["content"]
        assert len(options["messages"]) == 1
        assert "formatting example" in prompt
        assert "73" not in prompt and r"5\text" not in prompt
        assert (path / "manifest.json").exists() and (path / "plan.json").exists()
        assert len(list(iter_jsonl(path / "dispatch.jsonl"))) > len(entered)
        assert options["temperature"] == 0.7 and options["max_tokens"] == 2048
        index = len(entered)
        entered.append(index)
        inflight += 1
        maximum = max(maximum, inflight)
        try:
            if index < 4:
                await release.wait()
            if index == 4:
                release.set()
            if index == 0:
                return _response(text="no marker")
            if index == 1:
                return _response(finish="length")
            if "question math/" in prompt:
                return _response(r"FINAL_ANSWER: $\boxed{5}$")
            return _response()
        finally:
            inflight -= 1

    sender = AsyncMock(side_effect=send)
    factory = _factory(sender)
    records = asyncio.run(asyncio.wait_for(generate_run(path, client_factory=factory, progress=Mock()), timeout=10))
    assert maximum == 5 and sender.await_count == 6
    assert [row["candidate_id"] for row in records] == [item["candidate_id"] for item in plan]
    assert records[0]["content"] == "no marker" and records[0]["execution_status"] == "completed"
    assert records[1]["finish_reason"] == "length" and records[1]["execution_status"] == "completed"
    logs = list(iter_jsonl(path / "requests.jsonl"))
    assert logs[0]["request"]["request_id"] != plan[0]["request_id"]
    assert all(row["request"]["config_id"] == manifest["config_id"] for row in logs)

    offline = evaluate_pilot.evaluate_run(path)
    assert sender.await_count == 6
    assert len(list(iter_jsonl(offline / "candidate-evaluations.jsonl"))) == 6
    summary = json.loads((offline / "summary.json").read_bytes())
    assert len(summary["prefix_attribution"]) == 6
    assert summary["actual_generation"]["total"]["recorded_attempts"] == 6
    groups, = iter_jsonl(offline / "manual-candidates.jsonl")
    reference, = iter_jsonl(offline / "manual-references.jsonl")
    assert groups["question_id"] == reference["question_id"] == "math-0"
    assert "reference_answer" not in groups and "correct" not in groups["candidates"][0]
    assert reference["reference_status"] == "invalid"
    assert len(groups["candidates"]) == 2 and groups["candidates"][0]["content"]
    assert (offline / "summary.csv").exists()
    asyncio.run(generate_run(path, client_factory=factory, progress=Mock()))
    assert sender.await_count == 6
    factory.assert_called_once()


def test_balance_stops_new_dispatch_and_drains_active_requests(subset):
    path = _create(subset)
    entered = 0
    ready = asyncio.Event()
    paused = asyncio.Event()

    async def send(**kwargs):
        nonlocal entered
        index = entered
        entered += 1
        if entered == 5:
            ready.set()
        await ready.wait()
        if index == 0:
            raise _http_error(402)
        await paused.wait()
        return _response()

    def progress(message):
        if "HTTP 402" in message:
            paused.set()

    records = asyncio.run(asyncio.wait_for(generate_run(path, client_factory=_factory(send), progress=progress), timeout=10))
    assert entered == 5
    assert [row["execution_status"] for row in records] == ["terminal_failure"] + ["completed"] * 4 + ["unfinished"]
    assert records[0]["error"]["http_status"] == 402
    sender = AsyncMock(return_value=_response())
    resumed = asyncio.run(generate_run(path, client_factory=_factory(sender), progress=Mock()))
    sender.assert_awaited_once()
    assert resumed[0] == records[0] and resumed[-1]["execution_status"] == "completed"


def test_resume_preserves_ambiguous_slots_and_checks_dataset_hash(subset):
    path = _create(subset)
    manifest, plan, _ = load_run(path)
    first = plan[0]
    JSONLWriter(path / "dispatch.jsonl", append=True).write({
        "request_id": first["request_id"], "candidate_id": first["candidate_id"],
    })
    records, _ = read_candidates(path, manifest, plan)
    assert records[0]["execution_status"] == "ambiguous"
    sender = AsyncMock(return_value=_response())
    factory = _factory(sender)
    records = asyncio.run(generate_run(path, client_factory=factory, progress=Mock()))
    assert sender.await_count == 5 and records[0]["execution_status"] == "ambiguous"
    with (subset / "manifest.json").open("ab") as stream:
        stream.write(b"\n")
    with pytest.raises(ValueError, match="subset identity changed"):
        asyncio.run(generate_run(path, client_factory=factory, progress=Mock()))
    factory.assert_called_once()


def _pool(texts, *, question_id="q"):
    return [{
        "question_id": question_id, "benchmark": "gsm8k", "candidate_id": f"{question_id}/{index}",
        "candidate_index": index, "request_id": f"request-{question_id}/{index}",
        "execution_status": "completed" if text is not None else "unfinished", "content": text,
        "finish_reason": "stop" if text is not None else None, "logical_latency_seconds": None,
    } for index, text in enumerate(texts, 1)]


def _question(reference="1/2", question_id="q"):
    return {"question_id": question_id, "benchmark": "gsm8k", "question_text": "Synthetic question", "reference_answer": reference}


def test_baseline_tie_majority_oracle_and_coverage():
    pool = _pool(["FINAL_ANSWER: 20", "FINAL_ANSWER: 0.5", "FINAL_ANSWER: 2/4", "missing"])
    pool += _pool(["invalid", "invalid", "invalid", "invalid"], question_id="invalid")
    pool += _pool(["FINAL_ANSWER: 0.5", None, None, None], question_id="partial")
    assessments, results, _, _ = pilot_evaluation.evaluate_pool(
        pool, [_question(), _question(question_id="invalid"), _question(question_id="partial")], [1, 2, 4],
    )
    one, two, four = results[:3]
    assert one["selected_candidate_id"] == "q/1" and not one["selected_correct"]
    assert two["selected_candidate_id"] == "q/1" and two["tie"] and two["oracle_correct"]
    assert four["selected_candidate_id"] == "q/2" and four["group_sizes"] == [1, 2]
    assert four["selected_correct"] and four["oracle_correct"]
    assert results[5]["selection_status"] == "unsuccessful" and results[5]["selected_correct"] is False
    assert results[8]["selection_status"] == "incomplete" and results[8]["selected_correct"] is None
    metrics = summarize_pilot(assessments, results, [])["prefix_attribution"]
    assert metrics[0]["accuracy_denominator"] == 3
    assert metrics[1]["oracle_gap"] == 0.5 and metrics[1]["paired_denominator"] == 2
    assert metrics[2]["accuracy_numerator"] == 1 and metrics[2]["accuracy_denominator"] == 2
    assert metrics[2]["automatic_evaluation_coverage"] == pytest.approx(2 / 3)


def test_grouping_no_chaining_earliest_ambiguity_and_cached_pairs(monkeypatch):
    def compare(left, right):
        equivalent = left.answer_text == right.answer_text or {left.answer_text, right.answer_text} in ({"1", "2"}, {"2", "3"})
        return ComparisonResult("equivalent" if equivalent else "different")

    comparator = Mock(side_effect=compare)
    monkeypatch.setattr(pilot_evaluation, "compare_candidates", comparator)
    pool = _pool(["FINAL_ANSWER: 1", "FINAL_ANSWER: 3", "FINAL_ANSWER: 2", "FINAL_ANSWER: 3"])
    _, results, _, _ = pilot_evaluation.evaluate_pool(pool, [_question("1")], [1, 2, 4])
    four = results[-1]
    assert four["groups"] == [["q/1", "q/3"], ["q/2", "q/4"]]
    assert four["ambiguities"] == [{"candidate_id": "q/3", "group_indices": [0, 1]}]
    assert four["tie"] and four["selected_candidate_id"] == "q/1"
    assert comparator.call_count == 6


@pytest.mark.parametrize("failure", ["timeout", "evaluator_error"])
def test_grouping_and_parser_failures_are_unresolved(monkeypatch, failure):
    monkeypatch.setattr(pilot_evaluation, "compare_candidates", Mock(return_value=ComparisonResult(failure, reason="synthetic")))
    pool = _pool(["FINAL_ANSWER: 1", "FINAL_ANSWER: 2"])
    _, results, _, _ = pilot_evaluation.evaluate_pool(pool, [_question("2")], [1, 2], subsamples={2: [[1, 2]]})
    for result in results[1:]:
        assert result["selection_status"] == "unresolved"
        assert result["comparison_issues"][0]["status"] == failure
        assert result["selected_correct"] is None and result["oracle_correct"] is True
    parse = pilot_evaluation.parse_answer
    monkeypatch.setattr(pilot_evaluation, "parse_answer", lambda text, benchmark, **kwargs: (
        ParsedAnswer(benchmark, failure, text, reason="synthetic") if text == "1" else parse(text, benchmark, **kwargs)
    ))
    assessments, results, manual, _ = pilot_evaluation.evaluate_pool(pool, [_question("3")], [1, 2])
    assert assessments[0]["correctness_status"] == failure
    assert results[-1]["oracle_correct"] is None and manual


def test_math_list_grouping_uses_question_format_and_never_the_reference():
    pool = _pool(["Final answer: " + r"\(6, 8, 10\)." + "\n\n" + r"FINAL_ANSWER: $\boxed{6,8,10}$",
                  r"FINAL_ANSWER: $\boxed{6.0, 8, 10}$"])
    for row in pool:
        row["benchmark"] = "math"
    question = {**_question(r"6, 8\text{, and }10"), "benchmark": "math",
                "question_text": "Express your answers separated by commas and in increasing order."}
    assessments, results, _, _ = pilot_evaluation.evaluate_pool(pool, [question], [1, 2])
    _, changed_results, _, _ = pilot_evaluation.evaluate_pool(pool, [{**question, "reference_answer": "6,8,11"}], [1, 2])
    assert all(row["parse_status"] == "parsed" and row["correct"] for row in assessments)
    assert results[-1]["groups"] == changed_results[-1]["groups"] == [["q/1", "q/2"]]
    assert results[-1]["selected_candidate_id"] == changed_results[-1]["selected_candidate_id"] == "q/1"
    assert results[-1]["oracle_correct"] is True and changed_results[-1]["oracle_correct"] is False


def test_truncated_response_with_valid_formatted_answer_stays_invalid():
    pool = _pool([r"**FINAL_ANSWER:** \(\boxed{6,8,10}\)", r"FINAL_ANSWER: $\boxed{6,8,11}$"])
    for row in pool:
        row["benchmark"] = "math"
    pool[0]["finish_reason"] = "length"
    question = {**_question("6,8,10"), "benchmark": "math", "question_text": "Express your answers separated by commas."}
    assessments, results, _, _ = pilot_evaluation.evaluate_pool(pool, [question], [1, 2])
    assert assessments[0]["extraction_status"] == "extracted"
    assert assessments[0]["parse_status"] == "truncated" and assessments[0]["correct"] is False
    assert results[0]["selected_correct"] is False
    assert results[1]["groups"] == [["q/2"]] and results[1]["oracle_correct"] is False


def test_retries_and_unknown_tokens_are_counted(subset):
    path = _create(subset)
    sender = AsyncMock(side_effect=[
        _http_error(503, {"prompt_cache_hit_tokens": 2, "prompt_cache_miss_tokens": 3, "completion_tokens": 0}),
        _response(usage={"prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 7, "completion_tokens": 4}),
        *[_response() for _ in range(5)],
    ])
    records = asyncio.run(generate_run(path, client_factory=_factory(sender), progress=Mock()))
    attempts = list(iter_jsonl(path / "requests.jsonl"))
    metrics = generation_metrics(records, attempts)
    assert metrics["recorded_attempts"] == 7 and metrics["recorded_retry_attempts"] == 1
    assert metrics["cached_input_tokens_known_total"] == 2 and metrics["uncached_input_tokens_known_total"] == 10
    assert metrics["output_tokens_known_total"] == 4 and metrics["output_tokens_mean_per_known_attempt"] == 2
    assert metrics["attempts_without_usage"] == metrics["output_tokens_unknown_attempts"] == 5
    assert metrics["http_attempt_duration_count"] == 7 and metrics["terminal_logical_latency_count"] == 6


def test_exhausted_transient_and_cancelled_slots_are_never_reissued(subset):
    path = _create(subset)
    sender = AsyncMock(side_effect=[*[_http_error(503) for _ in range(3)], asyncio.CancelledError(),
                                   *[_response(text=None) for _ in range(4)]])
    factory = _factory(sender)
    rows = asyncio.run(generate_run(path, client_factory=factory, progress=Mock()))
    assert rows[0]["execution_status"] == "transient_failure" and rows[0]["attempt_count"] == 3
    assert rows[1]["execution_status"] == "ambiguous" and rows[1]["error"]["kind"] == "cancelled"
    assert all(row["execution_status"] == "completed" and row["content"] is None for row in rows[2:])
    assert asyncio.run(generate_run(path, client_factory=factory, progress=Mock())) == rows
    assert sender.await_count == 8
