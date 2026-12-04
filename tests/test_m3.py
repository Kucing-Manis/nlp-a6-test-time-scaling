import asyncio
from collections import Counter
from dataclasses import asdict
from decimal import Decimal
import json
from unittest.mock import Mock

import pytest
from openai import APIConnectionError, APIStatusError

from scripts import run_m3
from tts import m3, m3_process
from tts.answer_evaluation import ComparisonResult, parse_answer
from tts.deepseek import DeepSeekClient
from tts.jsonl import JSONLWriter, iter_jsonl
from tts.m3_evaluation import assess_question, evaluate_m3, paired_metrics, ranking_metrics, select_scored
from tts.pilot_evaluation import make_subsample_plan
from tts.pilot_run import PromptQuestion, _message, pilot_config, write_json


@pytest.mark.parametrize(("text", "finish", "expected"), [
    ("Explanation\nFINAL_SCORE: 0\n\n", "stop", ("scored", 0)),
    ("FINAL_SCORE: 100", "stop", ("scored", 100)),
    ("FINAL_SCORE: 075", "stop", ("scored", 75)),
    ("FINAL_SCORE: 101", "stop", ("out_of_range", None)),
    ("FINAL_SCORE: " + "9" * 5000, "stop", ("out_of_range", None)),
    ("FINAL_SCORE: -1", "stop", ("out_of_range", None)),
    ("FINAL_SCORE: 50.5", "stop", ("malformed_score", None)),
    ("FINAL_SCORE: 10 and 12", "stop", ("malformed_score", None)),
    ("**FINAL_SCORE: 90**", "stop", ("malformed_score", None)),
    ("FINAL_SCORE: 50\nExtra explanation", "stop", ("malformed_score", None)),
    ("FINAL_SCORE: 100\nFINAL_SCORE: 0", "stop", ("duplicate_score", None)),
    ("Score: 0", "stop", ("missing_score", None)),
    ("FINAL_SCORE: 100", "length", ("truncated", None)),
])
def test_score_protocol(text, finish, expected):
    assert m3.score_response(text, finish) == expected


@pytest.mark.parametrize(("content", "status", "value", "reason"), [
    ("FINAL_SCORE: 000", "scored", 0, None),
    ("FINAL_SCORE: 100", "scored", 100, None),
    ("**FINAL_SCORE: 20**", "scored", 20, "markdown"),
    ("**FINAL_SCORE:** 20", "scored", 20, "markdown"),
    ("FINAL_SCORE: 0\nFINAL_SCORE: -0", "scored", 0, "duplicate_identical"),
    ("**FINAL_SCORE: 20**\nFINAL_SCORE: 20", "scored", 20, "duplicate_markdown"),
    ("FINAL_SCORE: 95\nFINAL_ANSWER: $\\boxed{10}$", "scored", 95, "final_answer_suffix"),
    ("FINAL_SCORE: 0\nFINAL_ANSWER: 42\nFINAL_SCORE: 0", "scored", 0, "duplicate_identical"),
    ("FINAL_SCORE: 0\n**FINAL_SCORE: 1**", "conflicting_scores", None, None),
    ("FINAL_SCORE: 20\nFINAL_SCORE: 20\nFINAL_ANSWER: 42", "unexpected_trailing_output", None, None),
    ("FINAL_SCORE: 20\nFINAL_ANSWER: 42\nFINAL_ANSWER: 43", "unexpected_trailing_output", None, None),
    ("FINAL_ANSWER: 42\nFINAL_SCORE: 20\nFINAL_ANSWER: 43", "unexpected_trailing_output", None, None),
    ("FINAL_SCORE: 20\nFINAL_ANSWER:", "unexpected_trailing_output", None, None),
    ("FINAL_SCORE: 20\n**FINAL_ANSWER: 42**", "unexpected_trailing_output", None, None),
    ("FINAL_SCORE: 20\nFINAL_ANSWER: 42\nExtra prose", "unexpected_trailing_output", None, None),
    ("FINAL_SCORE: 20\nExtra prose", "unexpected_trailing_output", None, None),
    ("Thus FINAL_SCORE: 20.\nFINAL_SCORE: 20", "malformed_score", None, None),
    ("FINAL_SCORE: 20/100", "malformed_score", None, None),
    ("** FINAL_SCORE: 20 **", "malformed_score", None, None),
    ("FINAL_SCORE: 101", "out_of_range", None, None),
    ("FINAL_SCORE: -1", "out_of_range", None, None),
    ("It is worth 95.", "missing_score", None, None),
])
def test_corrected_score_protocol(content, status, value, reason):
    row = m3.score_extraction(content, "stop", m3.CORRECTED_SCORE_POLICY)
    assert (row["score_status"], row["score"], row["recovery_reason"]) == (status, value, reason)
    assert row["corrected_score_recoverable"] is (value is not None)
    original = m3.score_response(content, "stop")
    strict = m3.score_extraction(content, "stop", m3.STRICT_SCORE_POLICY)
    assert (strict["score_status"], strict["score"]) == original
    assert row["strict_protocol_compliant"] is (original[1] is not None)
    if original[1] is not None:
        assert row["score"] == original[1]
    truncated = m3.score_extraction(content, "length", m3.CORRECTED_SCORE_POLICY)
    assert (truncated["score_status"], truncated["score"]) == ("truncated", None)


def _process_reply_text(*scores, completeness=100):
    return json.dumps({"steps": [{"step": i, "description": "Checks a mathematical operation", "score": s}
                                 for i, s in enumerate(scores, 1)], "completeness_score": completeness})


def test_valid_process_protocol_and_fences():
    raw = _process_reply_text(0, 100, completeness=50)
    for content, normalized in ((raw, False), (f"```json\n{raw}\n```", True), (f"```\n{raw}\n```", True)):
        result = m3_process.parse_process(content, "stop")
        assert result["score_status"] == "scored" and result["score"] == 0
        assert result["strict_protocol_compliant"] is (not normalized) and result["markdown_fence"] is normalized
        assert [s["score"] for s in result["steps"]] == [0, 100] and result["completeness_score"] == 50
        assert m3_process.parse_process(content, "length")["score_status"] == "truncated"


@pytest.mark.parametrize(("content", "expected"), [
    ('{"steps":[],"completeness_score":100}', "invalid_steps"),
    ('{"steps":[]}', "invalid_schema"),
    (_process_reply_text(50, completeness=True), "invalid_completeness"),
    (_process_reply_text(50, completeness=101), "invalid_completeness"),
    (_process_reply_text(False), "invalid_step_score"),
    (_process_reply_text(50.0), "invalid_step_score"),
    (_process_reply_text(101), "invalid_step_score"),
    (_process_reply_text(-1), "invalid_step_score"),
    (_process_reply_text(50).replace('"step": 1', '"step": true'), "invalid_step_index"),
    (_process_reply_text(50, 60).replace('"step": 2', '"step": 1'), "invalid_step_index"),
    (_process_reply_text(50).replace('"step": 1', '"step": 2'), "invalid_step_index"),
    (_process_reply_text(50).replace('"score": 50', '"score": 50, "score": 50'), "duplicate_json_key"),
    (_process_reply_text(50).replace('"score": 50', '"step_score": 50'), "invalid_step_schema"),
    (_process_reply_text(50).replace('"score": 50', '"score": NaN'), "invalid_json"),
    (_process_reply_text(50).replace("Checks a mathematical operation", ""), "invalid_description"),
    (_process_reply_text(50).replace("Checks a mathematical operation", "x" * 241), "invalid_description"),
    (_process_reply_text(50) + " extra", "invalid_json"),
    ("text " + _process_reply_text(50), "invalid_json"),
    (_process_reply_text(50) * 2, "invalid_json"),
    ("```json\n" + _process_reply_text(50), "invalid_json"),
    (" ", "empty_response"),
])
def test_invalid_process_protocol(content, expected):
    result = m3_process.parse_process(content, "stop")
    assert result["score_status"] == expected and result["score"] is None and result["steps"] is None


@pytest.mark.parametrize(("mode", "expected", "reasons"), [
    ("original", "scored", []),
    ("omitted", "scored", ["missing_step_indices"]),
    ("long", "scored", ["description_length"]),
    ("both", "scored", ["missing_step_indices", "description_length"]),
    ("mixed", "invalid_step_schema", []),
    ("duplicate_index", "invalid_step_index", []),
    ("missing_score", "invalid_step_schema", []),
    ("boolean_score", "invalid_step_score", []),
    ("blank", "invalid_description", []),
    ("wrong_index", "invalid_step_index", []),
    ("missing_completeness", "invalid_schema", []),
    ("duplicate_key", "duplicate_json_key", []),
    ("malformed", "invalid_json", []),
])
def test_process_json_v2_narrow_recovery(mode, expected, reasons):
    obj = json.loads(_process_reply_text(100, 0, completeness=90))
    steps = obj["steps"]
    if mode in ("omitted", "both"):
        for step in steps:
            del step["step"]
    if mode in ("long", "both"):
        steps[0]["description"] = "x" * 249
    if mode == "mixed":
        del steps[0]["step"]
    if mode == "duplicate_index":
        steps[1]["step"] = 1
    if mode == "missing_score":
        del steps[0]["score"]
    if mode == "boolean_score":
        steps[1]["score"] = True
    if mode == "blank":
        steps[1]["description"] = "  "
    if mode == "wrong_index":
        steps[1]["step"] = 3
    if mode == "missing_completeness":
        del obj["completeness_score"]
    text = json.dumps(obj)
    if mode == "duplicate_key":
        text = text.replace('"score": 100', '"score": 100, "score": 100')
    if mode == "malformed":
        text = text[:-1]
    orig = m3_process.parse_process(text, "stop")
    result = m3_process.parse_process(text, "stop", policy=m3_process.CORRECTED_POLICY)
    assert result["original_process_status"] == orig["score_status"]
    assert result["score_status"] == result["corrected_process_status"] == expected
    assert result["recovery_reasons"] == reasons and result["score_recoverable"] is (expected == "scored")
    if expected == "scored":
        assert result["completeness_score"] == 90 and result["score"] == 0
        assert result["strict_protocol_compliant"] is (mode == "original")
        assert result["steps"] == [{"step": i, **s} for i, s in enumerate(steps, 1)]
        if mode == "original":
            assert m3_process.display_scores(m3_process.aggregate_process(result["steps"], 90)) == (
                m3_process.display_scores(m3_process.aggregate_process(orig["steps"], 90))
            )
    assert m3_process.parse_process(text, "length", policy=m3_process.CORRECTED_POLICY)["score_status"] == "truncated"


def test_process_aggregation_is_exact_for_ordering_and_preserves_tiny_products():
    def aggregate(values, completeness=100):
        return m3_process.aggregate_process([{"score": score} for score in values], completeness)

    result = aggregate([25, 100], 10)
    shown = {key: Decimal(value) for key, value in m3_process.display_scores(result).items()}
    assert shown == {"min": Decimal(".25"), "mean": Decimal(".625"), "gmean": Decimal(".5"),
                     "product": Decimal(".25"), "last": Decimal(1), "min_c": Decimal(".10")}
    assert result["gmean"] == aggregate([50])["gmean"]
    tiny = aggregate([1] * 1100)
    zero = aggregate([100, 0, 100])
    assert tiny["product"] > zero["product"] == 0 and tiny["gmean"] > zero["gmean"]
    assert Decimal(m3_process.display_scores(tiny)["product"]) == Decimal("1E-2200")


@pytest.fixture
def source(monkeypatch, tmp_path):
    path = tmp_path / "source-generation"
    cohort = tmp_path / "source-m2"
    path.mkdir()
    cohort.mkdir()
    config = pilot_config("aime-late")
    question = {
        "question_id": "aime:test", "benchmark": "aime", "question_text": "Original problem only.",
        "reference_answer": "7",
    }
    manifest = {"run_id": path.name, "config": config, "config_id": "synthetic-source",
                "subset": {"questions_sha256": "test"}}
    write_json(path / "manifest.json", manifest)
    write_json(cohort / "manifest.json", {"test": True})
    rows, attempts = [], []
    expected = [asdict(_message(PromptQuestion(question["question_id"], "aime", question["question_text"]), config))]
    for index, integer in enumerate((8, 7, 8, 7, None, 8, 7, 8), start=1):
        content = f"Candidate text sentinel {index}!\nFINAL_ANSWER: {integer}" if integer else "Invalid source text"
        row = {
            "question_id": question["question_id"], "benchmark": "aime", "candidate_id": f"source-{index}",
            "candidate_index": index, "content": content, "finish_reason": "stop", "attempt_count": 1,
            "execution_status": "completed", "logical_latency_seconds": 1.25, "request_id": f"generation-{index}",
        }
        rows.append(row)
        attempts.append({
            "request": {"request_id": row["request_id"], "messages": expected}, "attempt_id": f"attempt-{index}",
            "parameters": config["request_parameters"], "attempt_number": 1, "attempt_duration_seconds": 1.25,
            "response": {"provider_response_id": f"generation-response-{index}", "model": "deepseek-flash", "content": content,
                         "usage": {"completion_tokens": 6, "prompt_cache_hit_tokens": 2,
                                   "prompt_cache_miss_tokens": 3, "total_tokens": 11}},
        })
    m2 = {"run_id": cohort.name, "initial_solutions": [
        {"source_run": path.as_posix(), "question_id": question["question_id"], "candidate_id": rows[0]["candidate_id"]},
    ]}
    monkeypatch.setattr(m3, "M2_SOURCE", cohort)
    monkeypatch.setattr(m3, "M3_ROOT", tmp_path / "runs")
    monkeypatch.setattr(m3, "load_m2", lambda _: (m2, [], {question["question_id"]: question}, {}))
    monkeypatch.setattr(m3, "load_run", lambda _: (manifest, [], [question]))
    reconstruct = m3.read_candidates
    monkeypatch.setattr(m3, "read_candidates", lambda p, m, plan: (rows, attempts) if p == path else reconstruct(p, m, plan))
    return question, rows, attempts


def _create():
    config = m3.configuration()
    sources, questions, slots, originals = m3.source_inputs(config)
    return m3.create_m3(m3.M3_ROOT, config, sources, slots, m3.assess_eligibility(questions, originals))


def test_source_provenance_reference_independence_and_dry_run(source, monkeypatch, tmp_path, capsys):
    question, _, attempts = source
    config = m3.configuration()
    sources, questions, slots, originals = m3.source_inputs(config)
    expected = m3.assess_eligibility(questions, originals)
    question["reference_answer"] = "synthetic held-back truth sentinel"
    assert m3.assess_eligibility(questions, originals) == expected
    assert m3.source_inputs(config)[:3] == (sources, questions, slots)
    assert [slot["candidate_index"] for slot in slots] == list(range(1, 9))
    assert slots[0]["generation_response_id"] == "generation-response-1"
    assert slots[0]["generation_attempt_ids"] == [attempts[0]["attempt_id"]]
    assert slots[0]["source_run"] in sources["generation_runs"]
    assert "reference_answer" not in json.dumps(slots)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(run_m3, "REPO_ROOT", tmp_path)
    never = Mock(side_effect=AssertionError)
    monkeypatch.setattr(m3, "verify_run", never)
    assert run_m3.main([]) == 0
    output = capsys.readouterr().out
    assert "7/8 eligible | 1 excluded" in output and "7 planned verifier requests" in output
    assert not m3.M3_ROOT.exists()
    never.assert_not_called()
    with pytest.raises(SystemExit):
        run_m3.main(["--live"])
    never.assert_not_called()


def test_plan_and_original_journal_changes_fail_closed(source):
    path = _create()
    _, plan, _, _, eligibility = m3.load_m3(path)
    assert not plan[4]["eligible"] and plan[4]["request_id"] is None
    assert eligibility[4]["parse_status"] == "extraction_failure"
    assert len({r["request_id"] for r in plan if r["eligible"]}) == 7
    source[2][0]["attempt_duration_seconds"] = 99
    with pytest.raises(ValueError, match="Original generation"):
        m3.load_m3(path)


def _score(value, status=None):
    return {"score": value, "score_status": status or ("scored" if value is not None else "missing_score")}


def test_selection_ties_partial_coverage_and_group_aggregation():
    rows = [{"candidate_id": str(i), "candidate_index": i, "parse_status": "parsed", "execution_status": "completed"}
            for i in range(1, 6)]
    m1 = {"selected_candidate_id": "1", "tie": False, "selection_status": "selected",
          "groups": [["1", "3", "5"], ["2", "4"]]}
    scores = dict(zip("12345", map(_score, (40, 95, 70, 0, None)), strict=True))
    def compare(left, right):
        return ComparisonResult("equivalent" if int(left) % 2 == int(right) % 2 else "different")

    selection = select_scored(rows, m1, scores, compare)
    assert selection["m3"]["selected_candidate_id"] == "2"
    assert selection["group_sum"]["selected_candidate_id"] == "1"
    assert selection["group_mean"]["selected_candidate_id"] == "1"  # Zero enters the mean.
    assert selection["scored_count"] == 4 and selection["eligible_count"] == 5
    assert selection["scored_grouping"]["groups"] == [["1", "3"], ["2", "4"]]
    scores["4"] = _score(None, "ambiguous")
    assert select_scored(rows, m1, scores, compare)["group_mean"]["selected_candidate_id"] == "2"
    scores["1"] = _score(95)
    result = select_scored(rows, m1, scores, compare)["m3"]
    assert result["tie"] and result["selected_candidate_id"] == "1"
    fallback = select_scored(rows, m1, {cid: _score(None) for cid in scores}, compare)["m3"]
    assert fallback["fallback"] and fallback["selected_candidate_id"] == "1"


def _reply(score, finish="stop"):
    return {
        "id": "verifier-response", "model": "deepseek-flash", "system_fingerprint": "synthetic-fp",
        "choices": [{"message": {"content": f"Verifier explanation\nFINAL_SCORE: {score}"}, "finish_reason": finish}],
        "usage": {"prompt_tokens": 9, "prompt_cache_hit_tokens": 3, "prompt_cache_miss_tokens": 6,
                  "completion_tokens": 10, "total_tokens": 19},
    }


def _factory(send):
    return Mock(side_effect=lambda writer, **kw: DeepSeekClient(writer, **kw, send=send,
                                                               sleep=lambda _delay: asyncio.sleep(0)))


def _error(code):
    raw = Mock(status_code=code, headers={}, request=Mock(headers={}), history=(), next_request=None)
    raw.json.return_value = {"error": {"message": "synthetic request failure"}}
    return APIStatusError("synthetic error", response=raw, body=raw.json.return_value)


def test_v2_frozen_plan_dry_run_resume_and_evaluation(source, monkeypatch, tmp_path, capsys):
    v1 = _create()
    monkeypatch.setattr(m3, "V1_RUN_ID", v1.name)

    async def v1_send(**wire):
        if "Candidate text sentinel 2!" in wire["messages"][0]["content"]:
            return _reply("invalid")
        return _reply(100)

    asyncio.run(m3.verify_run(v1, client_factory=_factory(v1_send), progress=Mock()))
    v1_eval = evaluate_m3(v1)
    monkeypatch.setattr(m3, "V1_EVALUATION_ID", v1_eval.name)
    v1_journal = (v1 / "requests.jsonl").read_bytes()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(run_m3, "REPO_ROOT", tmp_path)
    with monkeypatch.context() as ctx:
        never = Mock(side_effect=AssertionError)
        ctx.setattr(m3, "verify_run", never)
        assert run_m3.main(["--v2"]) == 0
        assert "7 planned verifier requests | 7 untouched" in capsys.readouterr().out
        assert list(m3.M3_ROOT.iterdir()) == [v1]
        assert run_m3.main(["--v2", "--prepare"]) == 0
        never.assert_not_called()
    path, = m3.M3_ROOT.glob("m3-v2-*")
    manifest, plan, _, _, eligibility = m3.load_m3(path)
    original, old_plan, _, _, old_eligibility = m3.load_m3(v1)
    assert manifest["config_id"] != original["config_id"]
    assert manifest["config"]["request_parameters"] == original["config"]["request_parameters"]
    assert manifest["sources"]["frozen_v1_pool"]["plan_sha256"] == original["plan_sha256"]
    assert manifest["config"]["primary_aggregation"] == "min"
    assert eligibility == old_eligibility
    assert [{k: v for k, v in row.items() if k != "request_id"} for row in plan] == [
        {k: v for k, v in row.items() if k != "request_id"} for row in old_plan]
    assert all(a["request_id"] != b["request_id"] for a, b in zip(plan, old_plan, strict=True) if a["eligible"])
    reserved = plan[2]
    JSONLWriter(path / "dispatch.jsonl", append=True).write(
        {key: reserved[key] for key in ("request_id", "candidate_id")}
    )
    calls = Counter()

    async def v2_send(**wire):
        prompt = wire["messages"][0]["content"]
        matches = [i for i, row in enumerate(source[1], 1) if row["content"] in prompt]
        index, = matches
        assert index not in (3, 5)
        assert "response_format" not in wire
        assert prompt == m3.verifier_message(m3.process_configuration(), source[0]["question_text"],
                                             source[1][index - 1]["content"]).content
        assert "reference_answer" not in prompt
        assert "propagation of an earlier error" in prompt and "Do not replace" in prompt
        calls[index] += 1
        if index == 8:
            raise _error(400)
        text = {
            1: "non-JSON", 2: f"```json\n{_process_reply_text(40, 100, completeness=5)}\n```",
            4: _process_reply_text(60, 60), 6: _process_reply_text(0, 100), 7: _process_reply_text(100),
        }[index]
        reply = _reply(0, "length" if index == 7 else "stop")
        reply["choices"][0]["message"]["content"] = text
        return reply

    factory = _factory(v2_send)
    rows = asyncio.run(m3.verify_run(path, client_factory=factory, progress=Mock()))
    assert calls == {1: 1, 2: 1, 4: 1, 6: 1, 7: 1, 8: 1}
    journal = (path / "requests.jsonl").read_bytes()
    assert all(r["request"]["purpose"] == m3.V2_PURPOSE for r in iter_jsonl(path / "requests.jsonl"))
    assert rows["source-3"]["execution_status"] == "ambiguous"
    assert rows["source-2"]["markdown_fence"] and not rows["source-2"]["strict_protocol_compliant"]
    assert rows["source-7"]["score_status"] == "truncated" and rows["source-8"]["score_status"] == "terminal_failure"
    assert asyncio.run(m3.verify_run(path, client_factory=factory, progress=Mock())) == rows
    assert factory.call_count == 1
    assert (path / "requests.jsonl").read_bytes() == journal and (v1 / "requests.jsonl").read_bytes() == v1_journal
    snapshot = evaluate_m3(path)
    summary = json.loads((snapshot / "summary.json").read_bytes())
    assert summary["score_extraction_policy"] == m3_process.CORRECTED_POLICY
    replay = evaluate_m3(path, score_policy=m3_process.POLICY)
    assert json.loads((replay / "summary.json").read_bytes())["score_extraction_policy"] == m3_process.POLICY
    with pytest.raises(ValueError, match="V2 uses"):
        evaluate_m3(path, score_policy=m3.STRICT_SCORE_POLICY)
    assert (snapshot / "subsample-plan.json").read_bytes() == (v1_eval / "subsample-plan.json").read_bytes()
    candidates = {r["candidate_id"]: r for r in iter_jsonl(snapshot / "candidate-results.jsonl")}
    assert candidates["source-2"]["score"] == 40 and candidates["source-2"]["v1_score"] is None
    assert candidates["source-2"]["answer_text"] == "7" and candidates["source-2"]["completeness_score"] == 5
    first, *_, last = list(iter_jsonl(snapshot / "question-results.jsonl"))
    assert first["v2_min"]["fallback"] and first["v2_min"]["selected_candidate_id"] == "source-1"
    for method, index in {"min": 4, "mean": 2, "gmean": 2, "product": 2, "last": 2, "min_c": 4}.items():
        assert last[f"v2_{method}"]["selected_candidate_id"] == f"source-{index}"
        assert last[f"v2_{method}_correct"] is True
    assert last["v2_last"]["tie"] and len(list(iter_jsonl(snapshot / "subsample-results.jsonl"))) == 300
    benchmark = summary["benchmarks"]["aime"]
    n8 = benchmark["fixed_prefix"]["8"]
    assert n8["partial_scoring_questions"] == 1 and n8["verifier_truncation_rate"] == 1 / 5
    assert n8["standalone"]["generation"]["recorded_attempts"] == 8
    assert n8["standalone"]["combined"]["recorded_attempts"] == 14
    assert summary["actual_additional_research_usage"]["recorded_attempts"] == 6
    assert n8["standalone"]["verification"]["output_token_lengths"]["count"] == 5
    assert benchmark["ranking"]["zero_step_scores"] == 1
    assert benchmark["ranking"]["jointly_scored"]["candidates"] == 2
    assert benchmark["ranking"]["all_v2_scored"]["min"]["auroc"] == 1


def test_mock_end_to_end_prompt_isolation_oracle_and_resources(source):
    path = _create()
    calls = Counter()
    live, peak = 0, 0

    async def send(**wire):
        nonlocal live, peak
        live += 1
        peak = max(peak, live)
        try:
            await asyncio.sleep(0.003)
            prompt = wire["messages"][0]["content"]
            matches = [i for i, row in enumerate(source[1], 1) if row["content"] in prompt]
            assert "Original problem only." in prompt and len(matches) == 1
            i = matches[0]
            assert i != 5
            assert prompt == m3.verifier_message(m3.configuration(), "Original problem only.", source[1][i - 1]["content"]).content
            assert wire["model"] == "deepseek-flash" and wire["temperature"] == 0 and wire["max_tokens"] == 4096
            calls[i] += 1
            if i == 2 and calls[i] == 1:
                raise APIConnectionError(request=Mock(headers={}))
            response = _reply(100 if i in (2, 4) else 0, "length" if i == 7 else "stop")
            if i == 2:
                response["choices"][0]["message"]["content"] += "\nFINAL_ANSWER: 999"
            return response
        finally:
            live -= 1

    factory = _factory(send)
    scored = asyncio.run(m3.verify_run(path, client_factory=factory, progress=Mock()))
    assert len(scored) == 7 and scored["source-7"]["score_status"] == "truncated"
    assert calls[2] == 2 and sum(calls.values()) == 8 and peak == 5
    journal = (path / "requests.jsonl").read_bytes()
    assert b"Verifier explanation" in journal
    assert asyncio.run(m3.verify_run(path, client_factory=factory, progress=Mock())) == scored
    assert factory.call_count == 1

    output = evaluate_m3(path)
    summary = json.loads((output / "summary.json").read_bytes())
    assert (path / "requests.jsonl").read_bytes() == journal
    benchmark = summary["benchmarks"]["aime"]
    assert summary["score_extraction_policy"] == m3.CORRECTED_SCORE_POLICY
    candidate = next(r for r in iter_jsonl(output / "candidate-results.jsonl") if r["candidate_id"] == "source-2")
    assert candidate["correct"] and candidate["answer_text"] == "7"
    assert candidate["score"] == 100 and candidate["strict_score"] is None
    assert candidate["extra_final_answer_suffix"] and candidate["recovery_reason"] == "final_answer_suffix"
    assert "FINAL_ANSWER: 999" not in json.dumps(candidate)
    assert benchmark["fixed_prefix"]["2"]["m3"]["correct"] == 1
    strict_output = evaluate_m3(path, score_policy=m3.STRICT_SCORE_POLICY)
    strict_summary = json.loads((strict_output / "summary.json").read_bytes())
    assert strict_summary["score_extraction_policy"] == m3.STRICT_SCORE_POLICY
    assert strict_summary["benchmarks"]["aime"]["fixed_prefix"]["2"]["m3"]["correct"] == 0
    final = benchmark["fixed_prefix"]["8"]
    assert benchmark["b1"]["correct"] == 0
    assert final["m1"]["correct"] == 0 and final["m3"]["correct"] == final["oracle"]["correct"] == 1
    assert final["paired_m1_m3"]["fraction_oracle_gap_recovered"] == 1
    assert final["partial_scoring_questions"] == 1 and final["ties"]["m3"] == 1
    assert final["standalone"]["generation"]["recorded_attempts"] == 8  # Includes ineligible source.
    assert final["standalone"]["verification"]["known_total_tokens"] == 7 * 19
    assert final["standalone"]["combined"]["known_total_tokens"] == 8 * 11 + 7 * 19
    actual = summary["actual_additional_research_usage"]
    assert actual["recorded_attempts"] == 8 and actual["recorded_retry_attempts"] == 1
    assert actual["total_tokens_unknown_attempts"] == 1
    assert actual["system_fingerprints"] == {"synthetic-fp": 7}
    assert benchmark["ranking"]["auroc"] == benchmark["ranking"]["within_question_pairwise_accuracy"] == 1
    assert len(list(iter_jsonl(output / "question-results.jsonl"))) == 8
    assert len(list(iter_jsonl(output / "subsample-results.jsonl"))) == 300
    draws = json.loads((output / "subsample-plan.json").read_bytes())["draws"]
    assert draws == {str(n): rows for n, rows in make_subsample_plan(8, [1, 2, 4], seed=42, rounds=100).items()}


def test_ambiguous_resume_balance_and_pending_accuracy(source):
    path = _create()
    _, plan, _, _, _ = m3.load_m3(path)
    JSONLWriter(path / "dispatch.jsonl", append=True).write(
        {key: plan[0][key] for key in ("request_id", "candidate_id")}
    )

    async def pause(**_):
        raise _error(402)

    rows = asyncio.run(m3.verify_run(path, client_factory=_factory(pause), progress=Mock()))
    assert Counter(row["score_status"] for row in rows.values()) == {
        "ambiguous": 1, "terminal_failure": 1, "unfinished": 5,
    }
    prepared = evaluate_m3(path)
    fixed = list(iter_jsonl(prepared / "question-results.jsonl"))
    assert fixed[-1]["pending"] and fixed[-1]["m3_correct"] is None
    assert fixed[-1]["m3"]["fallback"] and fixed[-1]["m3_correct_if_stopped"] is False

    async def resume(**wire):
        assert not any(f"Candidate text sentinel {i}!" in wire["messages"][0]["content"] for i in (1, 2))
        return _reply(0)

    rows = asyncio.run(m3.verify_run(path, client_factory=_factory(resume), progress=Mock()))
    assert Counter(row["score_status"] for row in rows.values()) == {
        "ambiguous": 1, "terminal_failure": 1, "scored": 5,
    }
    assert len(list(iter_jsonl(path / "dispatch.jsonl"))) == 7


def test_ranking_ties_and_undefined_and_oracle_gap():
    rows = [{"question_id": "q", "score": 0, "correct": True}, {"question_id": "q", "score": 0, "correct": False}]
    tied = ranking_metrics(rows)
    assert tied["auroc"] == tied["within_question_pairwise_accuracy"] == 0.5
    assert tied["within_question_count"] == tied["within_question_pairs"] == 1
    assert ranking_metrics(rows[:1])["auroc"] is None
    assert ranking_metrics(rows[:1])["within_question_pairwise_accuracy"] is None
    paired = paired_metrics([{"m1_correct": True, "m3_correct": False, "oracle_correct": True}])
    assert paired["m1_correct_m3_incorrect"] == 1 and paired["fraction_oracle_gap_recovered"] is None


def test_reference_changes_grades_not_selections_and_empty_pool_is_incorrect():
    rows = [{"candidate_id": str(i), "candidate_index": i, "parse_status": "parsed", "execution_status": "completed"}
            for i in (1, 2)]
    answers = {"1": parse_answer("7", "aime"), "2": parse_answer("8", "aime")}
    question = {"question_id": "aime:test", "benchmark": "aime", "question_text": "Synthetic problem"}
    scores = {"1": _score(0), "2": _score(100)}
    results = [assess_question({**question, "reference_answer": ref}, rows, answers, scores, [2], {})[1][0]
               for ref in ("7", "8", "unknown")]
    for method in ("m1", "m3", "group_sum", "group_mean"):
        assert all(row[method] == results[0][method] for row in results)
    assert [row["m3_correct"] for row in results] == [False, True, None]
    invalid = [{**row, "parse_status": "truncated"} for row in rows]
    _, (outcome,) = assess_question({**question, "reference_answer": "7"}, invalid, {"1": None, "2": None}, {}, [2], {})
    assert outcome["m3_correct"] is False and outcome["oracle_correct"] is False
    assert not outcome["m3"]["fallback"] and outcome["m3"]["selected_candidate_id"] is None
