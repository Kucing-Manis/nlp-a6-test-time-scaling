import asyncio
import hashlib
import json
from collections import Counter
from dataclasses import asdict
from random import Random
from unittest.mock import AsyncMock, Mock

import pytest
from openai import APIStatusError, APITimeoutError

from scripts import evaluate_pilot, run_pilot
from tts import pilot_evaluation
from tts.answer_evaluation import compare_candidates, evaluate_answer, parse_answer, parse_candidate
from tts.deepseek import DeepSeekClient
from tts.jsonl import JSONLWriter, iter_jsonl
from tts.pilot_data import AIME_ALLOCATION, AIME_AMENDMENT, AIME_ELIGIBLE, AIME_SOURCE, aime_position_band, prepare_aime
from tts.pilot_run import (
    AIME_LATE_MODE, AIME_MODE, create_run, generate_run, load_run, load_subset, pilot_config, prompt_questions,
    read_candidates, untouched_slots, write_json, write_rows,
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


def _prepare(path, fixture, *, previous_aime=None, proposal=None):
    audit, development, rows, _ = fixture
    prepare_aime(path, audit, Mock(return_value=rows), development_root=development, datasets_version="mocked",
                 previous_aime=previous_aime, proposal=proposal)
    return load_subset(path, mode=AIME_LATE_MODE if previous_aime else AIME_MODE)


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


def test_late_subset_samples_the_remaining_eligible_late_rows(audited_snapshot, tmp_path):
    original = tmp_path / "original"
    old_identity, old_questions = _prepare(original, audited_snapshot)
    late, rows = _prepare(tmp_path / "late", audited_snapshot, previous_aime=original)
    assert _prepare(tmp_path / "repeat", audited_snapshot, previous_aime=original) == (late, rows)
    retained = {q["source_row_index"]: q for q in old_questions if q["metadata"]["difficulty_band"] == "11-15"}
    excluded = {row["row_index"] for row in audited_snapshot[3]} | retained.keys()
    sampling_pool = [i for i, row in enumerate(audited_snapshot[2]) if row["index"] >= 11 and i not in excluded]
    expected = set(Random(42).sample(sampling_pool, 40)) | retained.keys()
    assert [q["source_row_index"] for q in rows] == sorted(expected)
    assert all(q["metadata"]["difficulty_band"] == "11-15" and q["reference_answer"] == "731" for q in rows)
    assert [q for q in rows if q["source_row_index"] in retained] == list(retained.values())
    metadata = late["metadata"]
    assert metadata["previous_aime"]["questions_sha256"] == old_identity["questions_sha256"]
    assert metadata["previous_aime"]["manifest_sha256"] == old_identity["manifest_sha256"]
    assert metadata["additional_sampling_pool_size"] == len(sampling_pool) == 298
    assert len(metadata["new_question_ids"]) == 40
    assert len(metadata["previous_aime"]["retained_question_ids"]) == 10
    assert not metadata["selected_validation_issues"]

    index = next(q["source_row_index"] for q in rows if q["source_row_index"] not in retained)
    audited_snapshot[2][index]["problem"] = "Find the set of integers that satisfy\nIf more is needed, say so."
    checked, repeated = _prepare(tmp_path / "with-issue", audited_snapshot, previous_aime=original)
    assert [q["question_id"] for q in repeated] == [q["question_id"] for q in rows]
    assert list(checked["metadata"]["selected_validation_issues"]) == [
        q["question_id"] for q in rows if q["source_row_index"] == index
    ]


def test_amendment_replaces_one_row_and_requires_matching_external_verification(audited_snapshot, tmp_path):
    original, proposal = tmp_path / "original", tmp_path / "proposal"
    _prepare(original, audited_snapshot)
    _, proposed = _prepare(proposal, audited_snapshot, previous_aime=original)
    audit, _, source, flags = audited_snapshot
    new_ids = set(json.loads((proposal / "manifest.json").read_bytes())["new_question_ids"])
    removed = next(q for q in proposed if q["question_id"] in new_ids)
    used = {q["source_row_index"] for q in proposed} | {row["row_index"] for row in flags}
    available = [i for i, row in enumerate(source) if row["index"] >= 11 and i not in used]
    replacement, = Random(42).sample(available, 1)
    row = source[replacement]
    replacement_id = f"aime:{row['year']}:{row['part'].lower().replace(' ', '-')}:{row['index']:02d}"
    write_json(proposal / "validation.json", {"synthetic": True})

    def hashes(path, files):
        return {key: hashlib.sha256((path / filename).read_bytes()).hexdigest() for key, filename in files.items()}

    amendment = {
        "schema_version": 2, "source_revision": AIME_SOURCE.revision,
        "frozen_audit": hashes(audit, {"summary_sha256": "summary.json", "flagged_rows_sha256": "flagged-rows.jsonl"}),
        "proposal": hashes(proposal, {"manifest_sha256": "manifest.json", "questions_sha256": "questions.jsonl",
                                      "validation_sha256": "validation.json"}),
        "exclusion": {"question_id": removed["question_id"], "source_row_index": removed["source_row_index"]},
        "replacement_verification": {"question_id": replacement_id, "source_row_index": replacement,
                                     "statement_sha256": hashlib.sha256(row["problem"].encode()).hexdigest(),
                                     "published_answer": row["answer"]},
    }
    write_json(audit / AIME_AMENDMENT, amendment)
    identity, corrected = _prepare(tmp_path / "corrected", audited_snapshot, previous_aime=original, proposal=proposal)
    assert [q for q in corrected if q["question_id"] != replacement_id] == [q for q in proposed if q != removed]
    assert identity["metadata"]["eligible_question_count"] == 931
    assert identity["metadata"]["eligible_band_counts"]["11-15"] == 307
    assert identity["metadata"]["replacement_sampling_pool_size"] == 258
    assert identity["metadata"]["replacement_question_id"] == replacement_id
    assert identity["questions_sha256"] == identity["metadata"]["corrected_questions_sha256"]

    amendment["replacement_verification"]["published_answer"] += 1
    write_json(audit / AIME_AMENDMENT, amendment)
    with pytest.raises(ValueError, match="lacks matching source verification"):
        _prepare(tmp_path / "unverified", audited_snapshot, previous_aime=original, proposal=proposal)
    assert not (tmp_path / "unverified").exists()


def test_late_stages_preserve_the_plan_and_evaluate_the_available_pool(audited_snapshot, tmp_path, monkeypatch, capsys):
    original, subset = tmp_path / "original", tmp_path / "late"
    _prepare(original, audited_snapshot)
    identity, questions = _prepare(subset, audited_snapshot, previous_aime=original)
    root = tmp_path / "runs"
    config = pilot_config(AIME_LATE_MODE)
    assert config["prompt_rule"] == pilot_config(AIME_MODE)["prompt_rule"]
    assert config["format_examples"] == pilot_config(AIME_MODE)["format_examples"]
    path = create_run(root, subset, identity, prompt_questions(questions), config)
    manifest, plan, _ = load_run(path)
    assert len(plan) == len({row["request_id"] for row in plan}) == 1600
    frozen_plan = (path / "plan.json").read_bytes()
    frozen_manifest = (path / "manifest.json").read_bytes()

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(run_pilot, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(run_pilot, "AIME_LATE_SUBSET", subset)
    monkeypatch.setattr(run_pilot, "RUN_ROOT", root)
    dry_guard = Mock(side_effect=AssertionError)
    monkeypatch.setattr(run_pilot, "create_run", dry_guard)
    monkeypatch.setattr(run_pilot, "generate_run", dry_guard)

    def preview(flags, stage, total, additional):
        assert run_pilot.main([*flags, "--stage", str(stage)]) == 0
        output = capsys.readouterr().out
        assert "1600 planned logical requests" in output
        assert "8192 max output tokens" in output
        assert f"Stage {stage} | {total} cumulative slots | {additional} additional logical requests" in output

    preview(["--aime-late"], 8, 400, 400)
    with pytest.raises(SystemExit) as denied:
        run_pilot.main(["--aime-late", "--stage", "16"])
    assert denied.value.code == 2
    assert not (path / "stages.jsonl").read_bytes()
    dry_guard.assert_not_called()

    reply = {"model": "provider-test-model", "choices": [{"message": {"content": "FINAL_ANSWER: 731"},
             "finish_reason": "stop"}], "usage": {"completion_tokens": 3}}
    error_data = {"error": {"message": "synthetic balance error"}}
    http = Mock(status_code=402, headers={}, request=Mock(headers={}), history=(), next_request=None)
    http.json.return_value = error_data
    timeout = APITimeoutError(request=Mock(headers={}))
    sender = AsyncMock(side_effect=[timeout, reply, APIStatusError("synthetic error", response=http, body=error_data)])
    factory = Mock(side_effect=lambda writer, **options: DeepSeekClient(
        writer, **options, send=sender, sleep=AsyncMock(),
    ))

    def generate(stage):
        return asyncio.run(generate_run(path, client_factory=factory, progress=Mock(), stage=stage))

    with pytest.raises(ValueError, match="Choose --stage 8"):
        generate(None)
    factory.assert_not_called()
    stopped = generate(8)
    assert sender.await_count == 3
    assert [row["execution_status"] for row in stopped[:3]] == ["completed", "terminal_failure", "unfinished"]
    assert stopped[0]["returned_model"] == "provider-test-model" and stopped[0]["attempt_count"] == 2
    assert stopped[1]["error"]["http_status"] == 402
    assert stopped[8]["execution_status"] == "future_stage"
    wire = sender.await_args.kwargs
    assert (wire["model"], wire["temperature"], wire["max_tokens"]) == ("deepseek-flash", 0.7, 8192)
    assert "731" not in wire["messages"][0]["content"]

    incomplete = evaluate_pilot.evaluate_run(path)
    summary = json.loads((incomplete / "summary.json").read_bytes())
    assert not summary["generation_complete"]
    assert summary["staging"] == {"authorized_candidate_limit": 8, "authorized_slots": 400,
                                  "completed_pool_size": 0, "full_pool_complete": False, "future_stage_slots": 1200}
    assert [row["n"] for row in summary["prefix_attribution"]] == [1, 2, 4, 8]
    assert summary["prefix_attribution"][-1]["unfinished_candidates"] == 398
    assert not summary["subsample_estimates"]
    assert summary["actual_generation"]["total"]["recorded_retry_attempts"] == 1
    assert sender.await_count == 3

    sender.reset_mock()
    sender.side_effect = None
    sender.return_value = reply
    first = generate(8)
    assert sender.await_count == 398 and first[:2] == stopped[:2]
    assert generate(8) == first and sender.await_count == 398
    finished = evaluate_pilot.evaluate_run(path)
    summary = json.loads((finished / "summary.json").read_bytes())
    assert summary["generation_complete"] and not summary["staging"]["full_pool_complete"]
    assert summary["staging"]["completed_pool_size"] == 8
    assert all(row["accuracy_denominator"] == 50 for row in summary["prefix_attribution"])
    assert [(row["n"], row["questions"], row["draws"]) for row in summary["subsample_estimates"]] == [
        (1, 50, 5000), (2, 50, 5000), (4, 50, 5000)
    ]
    draws = json.loads((finished / "subsample-plan.json").read_bytes())
    assert draws["pool_size"] == 8 and draws["seed"] == 42 and draws["rounds"] == 100

    preview(["--resume", str(path)], 16, 800, 400)
    generate(16)
    assert sender.await_count == 798
    preview(["--resume", str(path)], 32, 1600, 800)
    final = generate(32)
    assert sender.await_count == 1598
    assert final[:8] == first[:8]
    assert (path / "manifest.json").read_bytes() == frozen_manifest
    assert (path / "plan.json").read_bytes() == frozen_plan
    assert [row["candidate_limit"] for row in iter_jsonl(path / "stages.jsonl")] == [8, 16, 32]
    assert len({event["request_id"] for event in iter_jsonl(path / "dispatch.jsonl")}) == 1600
    assert len(list(iter_jsonl(path / "requests.jsonl"))) == 1601
    dry_guard.assert_not_called()


def test_late_stage_retains_ambiguous_dispatch(audited_snapshot, tmp_path):
    original, subset = tmp_path / "original", tmp_path / "late"
    _prepare(original, audited_snapshot)
    identity, rows = _prepare(subset, audited_snapshot, previous_aime=original)
    config = pilot_config(AIME_LATE_MODE)
    path = create_run(tmp_path / "runs", subset, identity, prompt_questions(rows), config)
    manifest, plan, _ = load_run(path)
    first = plan[0]
    JSONLWriter(path / "stages.jsonl", append=True).write({"candidate_limit": 8})
    JSONLWriter(path / "dispatch.jsonl", append=True).write(
        {"request_id": first["request_id"], "candidate_id": first["candidate_id"]}
    )
    candidates, _ = read_candidates(path, manifest, plan)
    assert candidates[0]["execution_status"] == "ambiguous"
    assert len(untouched_slots(candidates, 8)) == 399
    assert len(untouched_slots(candidates, 16)) == 799


def test_subsamples_share_indices_and_select_without_the_reference():
    budgets = [1, 2, 4, 8]
    plan = pilot_evaluation.make_subsample_plan(8, budgets, seed=42, rounds=100)
    assert plan == pilot_evaluation.make_subsample_plan(8, budgets, seed=42, rounds=100)
    assert plan != pilot_evaluation.make_subsample_plan(8, budgets, seed=43, rounds=100)
    assert list(plan) == [1, 2, 4]
    for n, draws in plan.items():
        assert len(draws) == 100 and all(draw == sorted(set(draw)) and len(draw) == n for draw in draws)
    records = [
        {"question_id": "q", "benchmark": "aime", "candidate_id": str(index), "candidate_index": index,
         "request_id": str(index), "execution_status": "completed", "finish_reason": "stop",
         "content": f"FINAL_ANSWER: {answer}"}
        for index, answer in enumerate(["8", "007", "7", "8", "7", "7,8", "7", "8"], 1)
    ]
    question = {"question_id": "q", "benchmark": "aime", "question_text": "Synthetic question"}
    outputs = []
    for reference in ("7", "8"):
        _, results, _, _ = pilot_evaluation.evaluate_pool(
            records, [{**question, "reference_answer": reference}], budgets, subsamples=plan,
        )
        outputs.append([row for row in results if "subsample_round" in row])
    assert len(outputs[0]) == 300
    for left, right in zip(*outputs, strict=True):
        indices = plan[left["n"]][left["subsample_round"] - 1]
        assert left["selected_candidate_id"] == right["selected_candidate_id"]
        if left["selected_candidate_id"] is not None:
            assert int(left["selected_candidate_id"]) in indices
        if left["n"] == 1:
            assert left["selected_candidate_id"] == str(indices[0])
