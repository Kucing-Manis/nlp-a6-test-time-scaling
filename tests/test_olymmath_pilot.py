import asyncio
import json
from hashlib import sha256
from random import Random
from unittest.mock import AsyncMock, Mock

import pytest
from openai import APIStatusError

from scripts import evaluate_pilot, run_pilot
from scripts.export_pilot_agreement import agreement_rows
from tts import pilot_data
from tts.answer_evaluation import compare_candidates, parse_answer
from tts.deepseek import DeepSeekClient
from tts.jsonl import iter_jsonl
from tts.pilot_evaluation import parse_pilot_answer
from tts.pilot_run import create_run, generate_run, load_run, load_subset, pilot_config, prompt_questions, write_json, write_rows


MODE = "olymmath-hard"


@pytest.fixture
def audited_source(tmp_path, monkeypatch):
    audit = tmp_path / "audit"
    audit.mkdir()
    subjects = sorted(pilot_data.OLYMMATH_SUBJECTS)
    rows = [{
        "problem": f"Synthetic problem {i}.", "answer": r"\frac{3}{2}", "subject": subjects[i % 4],
        "unique_id": f"OlymMATH-HARD-{i}-EN",
    } for i in range(100)]
    source = pilot_data.OLYMMATH_SOURCE
    snapshot = audit / pilot_data.OLYMMATH_FILENAME
    write_rows(snapshot, rows)
    digest = sha256(snapshot.read_bytes()).hexdigest()
    counts = dict(zip(subjects, (3, 3, 2, 2), strict=True))
    rng = Random(42)
    selected = sorted(i for offset, key in enumerate(subjects) for i in rng.sample(range(offset, 90, 4), counts[key]))
    write_json(audit / "source-metadata.json", {
        "repository": source.dataset, "configuration": source.config, "split": source.split,
        "revision": source.revision, "source_file": f"data/{snapshot.name}", "sha256": digest,
    })
    write_json(audit / "audit-summary.json", {
        "source_sha256": digest, "source_revision": source.revision,
        "eligible_ids": [r["unique_id"] for r in rows[:90]], "excluded_ids": [r["unique_id"] for r in rows[90:]],
    })
    write_json(audit / "proposed-development.json", {
        "source_sha256": digest, "source_revision": source.revision, "seed": 42, "sampling": "synthetic",
        "sample_counts": counts, "eligible_counts": dict(zip(subjects, (23, 23, 22, 22), strict=True)),
        "selected": [{"id": rows[i]["unique_id"], "subject": rows[i]["subject"], "source_row": i} for i in selected],
    })
    write_json(audit / "answer-compatibility.json", {
        "source_sha256": digest,
        "answers": [{"id": row["unique_id"], "subject": row["subject"], "answer": row["answer"],
                     "parse_status": "parsed", "self_equivalence": "equivalent", "answer_format": "expression",
                     "representation": "rational"} for row in rows],
    })
    hashes = {name: sha256((audit / name).read_bytes()).hexdigest() for name in pilot_data.OLYMMATH_AUDIT_HASHES}
    monkeypatch.setattr(pilot_data, "OLYMMATH_SHA256", digest)
    monkeypatch.setattr(pilot_data, "OLYMMATH_AUDIT_HASHES", hashes)
    monkeypatch.setattr(pilot_data, "OLYMMATH_APPROVED_ROWS", tuple(selected))
    return audit, rows, selected


def test_approved_real_rows_are_fixed():
    assert pilot_data.OLYMMATH_APPROVED_ROWS == (0, 12, 17, 18, 33, 34, 44, 80, 95, 97)


def test_reproduce_sample_and_validate_frozen_payload(audited_source, tmp_path):
    audit, raw, selected = audited_source
    outputs = [tmp_path / name for name in ("subset", "again")]
    for output in outputs:
        pilot_data.prepare_olymmath(output, audit)
    for name in ("manifest.json", "questions.jsonl"):
        assert (outputs[0] / name).read_bytes() == (outputs[1] / name).read_bytes()
    identity, questions = load_subset(outputs[0], mode=MODE)
    assert identity["metadata"]["eligible_question_count"] == 90
    assert identity["metadata"]["known_template_groups"][0]["source_rows"] == [38, 54]
    assert identity["metadata"]["held_out_policy"]["allocated"] is False
    for question, i in zip(questions, selected, strict=True):
        assert question["question_id"] == f"{MODE}:{raw[i]['unique_id']}"
        assert question["source_row_index"] == i
        assert question["source_revision"] == pilot_data.OLYMMATH_SOURCE.revision
        assert question["question_text"] == raw[i]["problem"] and question["reference_answer"] == raw[i]["answer"]
        assert question["metadata"] == {"subject": raw[i]["subject"], "evaluation_representation": "rational"}
    path = outputs[0] / "questions.jsonl"
    path.write_bytes(path.read_bytes().replace(b"Synthetic", b"Amended", 1))
    with pytest.raises(ValueError, match="differs from the approved"):
        load_subset(outputs[0], mode=MODE)


@pytest.mark.parametrize(("filename", "field", "message"), [
    (pilot_data.OLYMMATH_FILENAME, None, "source hash differs"),
    ("source-metadata.json", "revision", "pinned revision"),
    ("audit-summary.json", "eligible_ids", "approved eligible rows"),
    ("proposed-development.json", "selected", "approved eligible rows"),
    ("answer-compatibility.json", "parse_status", "compatible scalar reference"),
])
def test_prepare_rejects_source_audit_or_eligibility_drift(audited_source, tmp_path, filename, field, message):
    audit, rows, selected = audited_source
    path = audit / filename
    if field is None:
        path.write_bytes(path.read_bytes() + b"\n")
    else:
        data = json.loads(path.read_bytes())
        if field == "eligible_ids":
            replacement = rows[99]["unique_id"]
            old = rows[selected[0]]["unique_id"]
            data["eligible_ids"].remove(old)
            data["eligible_ids"].append(replacement)
            data["excluded_ids"].remove(replacement)
            data["excluded_ids"].append(old)
        elif field == "parse_status":
            data["answers"][selected[0]][field] = "invalid"
        else:
            data[field] = "changed"
        write_json(path, data)
        with pytest.raises(ValueError, match="audit hash differs"):
            pilot_data.prepare_olymmath(tmp_path / "changed-hash", audit)
        pilot_data.OLYMMATH_AUDIT_HASHES[filename] = sha256(path.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match=message):
        pilot_data.prepare_olymmath(tmp_path / "changed", audit)
    assert not (tmp_path / "changed").exists()


def test_math_compatibility_and_scalar_interval_boundary():
    left = parse_pilot_answer(r"\frac{3}{2}", MODE)
    right = parse_pilot_answer("1.5", MODE)
    assert compare_candidates(left, right).status == "equivalent"
    assert compare_candidates(left, parse_pilot_answer("2", MODE)).status == "different"
    for interval in (r"(-1,1)", r"\left[-1,1\right)"):
        assert parse_pilot_answer(interval, MODE).status == "invalid"
    assert parse_pilot_answer("1,234", MODE).status == "parsed"
    assert compare_candidates(parse_answer(r"[-1,1)", "math"), parse_answer(r"[-1,2)", "math")).status == "different"


def test_mock_generation_resume_and_offline_evaluation(audited_source, tmp_path, monkeypatch, capsys):
    audit, _, _ = audited_source
    subset = tmp_path / "subset"
    pilot_data.prepare_olymmath(subset, audit)
    identity, questions = load_subset(subset, mode=MODE)
    root = tmp_path / "runs"
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(run_pilot, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(run_pilot, "OLYMMATH_SUBSET", subset)
    dry_guard = Mock(side_effect=AssertionError)
    with monkeypatch.context() as dry:
        dry.setattr(run_pilot, "create_run", dry_guard)
        dry.setattr(run_pilot, "generate_run", dry_guard)
        assert run_pilot.main(["--olymmath-hard"]) == 0
    assert "10 questions | 80 planned logical requests | prefixes [1, 2, 4, 8]" in capsys.readouterr().out
    dry_guard.assert_not_called()
    path = create_run(root, subset, identity, prompt_questions(questions), pilot_config(MODE))
    manifest, plan, _ = load_run(path)
    assert len(plan) == len({row["request_id"] for row in plan}) == 80
    assert manifest["config"]["subsampling"] == {"seed": 42, "rounds": 100}
    assert not (path / "stages.jsonl").exists()
    error_data = {"error": {"message": "synthetic balance error"}}
    http = Mock(status_code=402, headers={}, request=Mock(headers={}), history=(), next_request=None)
    http.json.return_value = error_data
    fraction = r"FINAL_ANSWER: $\boxed{\frac{3}{2}}$"
    invalid = r"FINAL_ANSWER: $\boxed{(1,2)}$"

    def reply(text, finish="stop"):
        return {"choices": [{"message": {"content": text}, "finish_reason": finish}],
                "usage": {"completion_tokens": 3, "prompt_cache_hit_tokens": 2, "prompt_cache_miss_tokens": 1}}

    sender = AsyncMock(side_effect=[reply(fraction), APIStatusError("synthetic", response=http, body=error_data)])
    factory = Mock(side_effect=lambda writer, **options: DeepSeekClient(writer, **options, send=sender))
    first = asyncio.run(generate_run(path, client_factory=factory, progress=Mock()))
    assert [row["execution_status"] for row in first[:3]] == ["completed", "terminal_failure", "unfinished"]
    wire = sender.await_args.kwargs
    assert (wire["max_tokens"], wire["temperature"], wire["model"]) == (8192, 0.7, "deepseek-flash")
    assert wire["extra_body"] == {"thinking": {"type": "disabled"}}
    prompt = wire["messages"][0]["content"]
    assert r"FINAL_ANSWER: $\boxed{\frac{1}{2}}$" in prompt
    assert "exactly one FINAL_ANSWER line containing a single boxed LaTeX answer" in prompt
    assert r"\frac{3}{2}" not in prompt and "one integer" not in prompt
    assert prompt.endswith(questions[0]["question_text"])

    sender.reset_mock()
    sender.side_effect = [
        reply(r"FINAL_ANSWER: $\boxed{1.5}$"), reply(invalid), reply(fraction, "length"),
        *(reply("missing marker") for _ in range(75)),
    ]
    resumed = asyncio.run(generate_run(path, client_factory=factory, progress=Mock()))
    assert sender.await_count == 78 and resumed[:2] == first[:2]
    output = evaluate_pilot.evaluate_run(path)
    summary = json.loads((output / "summary.json").read_bytes())
    assert [item["n"] for item in summary["prefix_attribution"]] == [1, 2, 4, 8]
    assert [item["n"] for item in summary["subsample_estimates"]] == [1, 2, 4]
    assert all(item["draws"] == 1000 for item in summary["subsample_estimates"])
    full = summary["prefix_attribution"][-1]
    assert full["recorded_attempts"] == 80 and full["completed_responses"] == 79
    assert full["output_tokens_known_total"] == 237 and full["cached_input_tokens_known_total"] == 158
    assert full["truncated_outputs"] == 1 and full["unsupported_candidate_answers"] == 1
    assert full["accuracy"] == full["oracle_accuracy"] == 0.1
    assert full["oracle_gap"] == 0
    statuses = [row["parse_status"] for row in iter_jsonl(output / "candidate-evaluations.jsonl")]
    assert statuses[:5] == ["parsed", None, "parsed", "invalid", "truncated"]
    first_agreement = next(row for row in agreement_rows(output) if row["n"] == 8)
    assert first_agreement["valid_answers"] == 2 and first_agreement["valid_answer_agreement"] == 1
    assert first_agreement["valid_answers_unanimous"] and first_agreement["unanimous_answer_correct"]
    assert not first_agreement["full_budget_unanimous"]
    assert sender.await_count == 78
