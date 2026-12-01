import asyncio
import hashlib
import json
from collections import Counter
from dataclasses import asdict
from unittest.mock import AsyncMock, Mock

import pytest
from openai import APIStatusError

from scripts import evaluate_pilot, run_pilot
from tts import pilot_evaluation
from tts.answer_evaluation import compare_candidates, evaluate_answer, parse_answer, parse_candidate
from tts.deepseek import DeepSeekClient
from tts.pilot_data import AIME_ALLOCATION, AIME_ELIGIBLE, AIME_SOURCE, aime_position_band, prepare_aime
from tts.pilot_run import (
    AIME_MODE, create_run, generate_run, load_run, load_subset, pilot_config, prompt_questions, write_json, write_rows,
)


@pytest.fixture
def audited_snapshot(tmp_path):
    audit = tmp_path / "audit"
    (audit / "source").mkdir(parents=True)
    arrow = audit / "source/data.arrow"
    arrow.write_bytes(b"mocked snapshot")
    rows = [
        {"year": year, "part": part, "index": number, "problem": f"Synthetic question {year} {part} {number}",
         "answer": 731, "all_answers": [731], "solutions": ["SYNTHETIC SOLUTION"]}
        for year in range(1983, 2026)
        for part in (("AIME",) if year < 2000 else ("AIME I", "AIME II"))
        for number in range(1, 16)
    ]
    development = tmp_path / "development"
    overlap_indices = (0, 5)
    development_inputs = {}
    for name, index in zip(("seed-42", "math-level5-seed-42"), overlap_indices, strict=True):
        directory = development / name
        directory.mkdir(parents=True)
        path = directory / "questions.jsonl"
        write_rows(path, [{"question_text": rows[index]["problem"].replace(" ", "  \t")}])
        development_inputs[name] = {"row_count": 1, "questions_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    raw_counts = Counter(aime_position_band(row["index"]) for row in rows)
    flags = []
    for index, row in enumerate(rows):
        band = aime_position_band(row["index"])
        if raw_counts[band] <= AIME_ELIGIBLE[band]:
            continue
        raw_counts[band] -= 1
        reasons = ["no_normalized_development_overlap"] if index in overlap_indices else ["any_visual_flag"]
        flags.append({
            "row_index": index,
            "competition_id": f"{row['year']} {row['part']} #{row['index']}",
            "flags": [] if index in overlap_indices else ["asymptote"],
            "conservative_text_only": {"eligible": False, "excluded_by": reasons},
        })
    write_rows(audit / "flagged-rows.jsonl", flags)
    write_json(audit / "summary.json", {
        "source": {"repository": AIME_SOURCE.dataset, "configuration": AIME_SOURCE.config, "split": AIME_SOURCE.split,
                   "revision": AIME_SOURCE.revision, "rows": len(rows), "software": {"datasets": "audit-version"}},
        "source_provenance": {"local_arrow_sha256": {arrow.name: hashlib.sha256(arrow.read_bytes()).hexdigest()},
                              "license": None},
        "development_inputs": development_inputs,
        "distributions": {"conservative_text_only": {"band": AIME_ELIGIBLE}},
        "eligibility_profiles": {"conservative_text_only": {"eligible_rows": 932}},
    })
    return audit, development, rows, flags


def _prepare(path, fixture):
    audit, development, rows, _ = fixture
    prepare_aime(path, audit, Mock(return_value=rows), development_root=development, datasets_version="mocked")
    return load_subset(path, mode=AIME_MODE)


def test_stratified_selection_and_manifest_are_deterministic(audited_snapshot, tmp_path):
    first, questions = _prepare(tmp_path / "first", audited_snapshot)
    second, repeated = _prepare(tmp_path / "second", audited_snapshot)
    assert first == second and questions == repeated
    assert Counter(q["metadata"]["difficulty_band"] for q in questions) == AIME_ALLOCATION
    indices = [q["source_row_index"] for q in questions]
    assert indices == sorted(set(indices)) and len(indices) == 20
    assert not set(indices).intersection(flag["row_index"] for flag in audited_snapshot[3])

    meta = first["metadata"]
    assert meta["eligible_question_count"] == 932 and meta["eligible_band_counts"] == AIME_ELIGIBLE
    assert len(meta["excluded_question_ids"]) == 103
    assert meta["excluded_question_ids"]["aime:1983:aime:01"] == ["no_normalized_development_overlap"]
    assert meta["excluded_question_ids"]["aime:1983:aime:06"] == ["no_normalized_development_overlap"]
    assert meta["audit"]["summary_sha256"] == hashlib.sha256((audited_snapshot[0] / "summary.json").read_bytes()).hexdigest()
    assert meta["audit"]["flagged_rows_sha256"] == hashlib.sha256(
        (audited_snapshot[0] / "flagged-rows.jsonl").read_bytes()
    ).hexdigest()
    assert meta["datasets_version"] == "mocked"
    assert all(meta["sources"][0][field] == value for field, value in asdict(AIME_SOURCE).items())
    for q, index in zip(questions, indices, strict=True):
        row = audited_snapshot[2][index]
        variant = row["part"].lower().replace(" ", "-")
        assert q["question_id"] == f"aime:{row['year']}:{variant}:{row['index']:02d}"
        assert q["question_text"] == row["problem"] and q["reference_answer"] == "731"
        assert "SYNTHETIC SOLUTION" not in json.dumps(q)

    for row in audited_snapshot[2]:
        row.update(answer=37, all_answers=[37])
    audited_snapshot[2][indices[0]]["all_answers"] = [37, 38]
    changed, new_questions = _prepare(tmp_path / "changed", audited_snapshot)
    assert [q["question_id"] for q in new_questions] == [q["question_id"] for q in questions]
    assert all(q["reference_answer"] == "37" for q in new_questions)
    assert list(changed["metadata"]["selected_validation_issues"]) == [questions[0]["question_id"]]


@pytest.mark.parametrize(("failure", "message"), [
    ("counts", "eligible pool did not reproduce"), ("overlap", "overlap with prior development differs"),
    ("snapshot", "snapshot hashes differ"),
])
def test_preparation_fails_on_audit_disagreement(audited_snapshot, tmp_path, failure, message):
    audit, _, rows, flags = audited_snapshot
    if failure == "counts":
        flags_path = audit / "flagged-rows.jsonl"
        flags_path.unlink()
        write_rows(flags_path, flags[:-1])
    elif failure == "overlap":
        rows[0]["problem"] = "different synthetic statement"
    else:
        (audit / "source/data.arrow").write_bytes(b"other snapshot")
    path = tmp_path / "aime"
    with pytest.raises(ValueError, match=message):
        _prepare(path, audited_snapshot)
    assert not path.exists()


@pytest.mark.parametrize("answer", ["007", "7", "+7", "7.000", "14/2", r"$\boxed{\frac{14}{2}}$", r"\(007\)"])
def test_aime_exact_representations(answer):
    parsed = parse_candidate(f"**FINAL_ANSWER: {answer}**", "aime")
    assert parsed.status == "parsed"
    assert compare_candidates(parsed, parse_answer("7", "aime")).status == "equivalent"
    assert evaluate_answer(f"FINAL_ANSWER: {answer}", "007", "aime").status == "equivalent"


@pytest.mark.parametrize("answer", ["0", "000", "-0", "999", "1998/2"])
def test_aime_includes_both_bounds(answer):
    assert parse_answer(answer, "aime").status == "parsed"


@pytest.mark.parametrize("answer", ["1/2", "7.01", "-1", "1000", "0,007", "7,8", "7 or 8", "3+4", "7/0"])
def test_aime_rejects_unsupported_or_out_of_range_values(answer):
    assert evaluate_answer(f"FINAL_ANSWER: {answer}", "7", "aime").status == "invalid_candidate"
    assert evaluate_answer("FINAL_ANSWER: 7", answer, "aime").status == "invalid_reference"


@pytest.mark.parametrize("response", ["Final answer: 7", "FINAL_ANSWER: 7\nFINAL_ANSWER: 007", "**FINAL_ANSWER: 7"])
def test_aime_keeps_the_strict_marker_protocol(response):
    assert parse_candidate(response, "aime").status == "invalid"


def test_aime_grouping_does_not_depend_on_reference():
    records = [
        {"question_id": "q", "benchmark": "aime", "candidate_id": str(index), "candidate_index": index,
         "request_id": str(index), "execution_status": "completed", "finish_reason": "stop",
         "content": f"FINAL_ANSWER: {answer}"}
        for index, answer in enumerate(["8", "007", r"\frac{14}{2}", "7,8"], 1)
    ]
    question = {"question_id": "q", "benchmark": "aime", "question_text": "Synthetic question"}
    _, correct, _, _ = pilot_evaluation.evaluate_pool(records, [{**question, "reference_answer": "7"}], [1, 2, 4])
    _, different, _, _ = pilot_evaluation.evaluate_pool(records, [{**question, "reference_answer": "8"}], [1, 2, 4])
    assert correct[-1]["groups"] == different[-1]["groups"] == [["1"], ["2", "3"]]
    assert correct[-1]["selected_candidate_id"] == different[-1]["selected_candidate_id"] == "2"
    assert correct[-1]["selected_correct"] is True and different[-1]["selected_correct"] is False


def test_aime_dry_run_resume_and_offline_evaluation(audited_snapshot, tmp_path, monkeypatch, capsys):
    subset = tmp_path / "aime"
    identity, rows = _prepare(subset, audited_snapshot)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(run_pilot, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(run_pilot, "AIME_SUBSET", subset)
    dry_guard = Mock(side_effect=AssertionError)
    monkeypatch.setattr(run_pilot, "create_run", dry_guard)
    monkeypatch.setattr(run_pilot, "generate_run", dry_guard)
    assert run_pilot.main(["--aime"]) == 0
    message = capsys.readouterr().out
    assert "20 questions | 80 planned logical requests | prefixes [1, 2, 4]" in message
    assert "4096 max output tokens" in message and "Add --live" in message
    dry_guard.assert_not_called()

    path = create_run(tmp_path / "runs", subset, identity, prompt_questions(rows), pilot_config(AIME_MODE))
    manifest, plan, _ = load_run(path)
    assert len(plan) == len({item["request_id"] for item in plan}) == 80
    assert all(item["benchmark"] == "aime" for item in plan)
    assert [item["candidate_index"] for item in plan[:4]] == [1, 2, 3, 4]
    reply = {"choices": [{"message": {"content": "FINAL_ANSWER: 731"}, "finish_reason": "stop"}],
             "usage": {"completion_tokens": 3}}
    error_data = {"error": {"message": "synthetic error"}}
    http = Mock(status_code=402, headers={}, request=Mock(headers={}), history=(), next_request=None)
    http.json.return_value = error_data
    sender = AsyncMock(side_effect=[reply, APIStatusError("synthetic error", response=http, body=error_data)])
    client_factory = Mock(side_effect=lambda writer, **options: DeepSeekClient(
        writer, **options, send=sender, sleep=AsyncMock(),
    ))

    first = asyncio.run(generate_run(path, client_factory=client_factory, progress=Mock()))
    assert sender.await_count == 2
    assert [record["execution_status"] for record in first[:3]] == ["completed", "terminal_failure", "unfinished"]
    assert client_factory.call_args.kwargs["timeout_seconds"] == 60.0
    assert client_factory.call_args.kwargs["max_concurrency"] == 5
    assert client_factory.call_args.kwargs["retry"].max_retries == 2
    wire = sender.await_args.kwargs
    assert (wire["model"], wire["temperature"], wire["max_tokens"]) == ("deepseek-flash", 0.7, 4096)
    assert wire["extra_body"] == {"thinking": {"type": "disabled"}}
    prompt = wire["messages"][0]["content"]
    assert "FINAL_ANSWER: 007" in prompt and "one integer from 0 to 999" in prompt
    assert "731" not in prompt and "SYNTHETIC SOLUTION" not in prompt
    assert prompt.endswith(rows[0]["question_text"])

    sender.reset_mock()
    sender.side_effect = None
    sender.return_value = reply
    resumed = asyncio.run(generate_run(path, client_factory=client_factory, progress=Mock()))
    assert sender.await_count == 78 and resumed[:2] == first[:2]
    offline = evaluate_pilot.evaluate_run(path)
    assert sender.await_count == 78
    summary = json.loads((offline / "summary.json").read_bytes())
    assert summary["generation_complete"] and summary["automatic_evaluation_complete"]
    assert set(summary["actual_generation"]["by_benchmark"]) == {"aime"}
    assert summary["actual_generation"]["total"]["output_tokens_known_total"] == 237
    assert [(item["n"], item["accuracy_denominator"], item["oracle_numerator"])
            for item in summary["prefix_attribution"]] == [(1, 20, 20), (2, 20, 20), (4, 20, 20)]

    manifest["config"]["request_parameters"]["max_tokens"] = 2048
    write_json(path / "manifest.json", manifest)
    with pytest.raises(ValueError, match="configuration differs"):
        asyncio.run(generate_run(path, client_factory=client_factory, progress=Mock()))
    assert sender.await_count == 78
