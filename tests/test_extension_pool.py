"""End-to-end test of the extension pipeline with a synthetic pool and a mocked provider.

Everything runs offline: the three generation runs are synthetic, the provider is a fake ``send``, and
no real artifact directory is read or written. The test exists because stage 2 spends money, so the
220-slot generation, the 180 refinements and the 640-slot scoring plan all have to be exercised before
the first paid request is made.
"""

import asyncio
import hashlib
import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from unittest.mock import Mock

import pytest

from tts import extension_m2, extension_pool, extension_scores, m2
from tts.deepseek import DeepSeekClient
from tts.jsonl import JSONLWriter
from tts.pilot_run import (
    AIME_LATE_MODE, OLYMMATH_MODE, PromptQuestion, _digest, _json_bytes, _message, pilot_config, write_json,
)

BOXED = "Work.\nFINAL_ANSWER: $\\boxed{7}$"
PLAIN = "Work.\nFINAL_ANSWER: 7"


def _reply(content, finish="stop"):
    return {"model": "deepseek-flash", "choices": [{"message": {"content": content}, "finish_reason": finish}],
            "usage": {"prompt_cache_hit_tokens": 1, "prompt_cache_miss_tokens": 2, "completion_tokens": 3}}


def _question(question_id, benchmark, index):
    return {"question_id": question_id, "benchmark": benchmark, "question_text": f"Problem {question_id}.",
            "reference_answer": "7", "source_row_index": index}


def _write_run(path, config, questions, slots, content):
    """Write a synthetic generation run that pilot_run.read_candidates accepts unchanged."""
    path.mkdir(parents=True)
    plan = []
    for question_id, index in slots:
        candidate_id = f"{path.name}/{question_id}/{index}"
        plan.append({"question_id": question_id, "benchmark": questions[question_id]["benchmark"],
                     "candidate_index": index, "candidate_id": candidate_id,
                     "request_id": _digest(candidate_id.encode())})
    write_json(path / "plan.json", plan)
    manifest = {"schema_version": 1, "run_id": path.name, "config": config,
                "config_id": f"pilot-{_digest(_json_bytes(config))}", "plan_sha256": _digest(_json_bytes(plan)),
                "planned_requests": len(plan), "subset": {"questions_sha256": "synthetic"}}
    write_json(path / "manifest.json", manifest)
    journal = JSONLWriter(path / "dispatch.jsonl")
    journal.prepare()
    writer = JSONLWriter(path / "requests.jsonl")
    writer.prepare()
    for row in plan:
        journal.write({"request_id": row["request_id"], "candidate_id": row["candidate_id"]})
        prompt = _message(PromptQuestion(row["question_id"], row["benchmark"],
                                         questions[row["question_id"]]["question_text"]), config)
        writer.write({
            "request": {"messages": [asdict(prompt)], "run_id": path.name, "question_id": row["question_id"],
                        "config_id": manifest["config_id"], "purpose": "synthetic",
                        "candidate_id": row["candidate_id"], "request_id": row["request_id"]},
            "parameters": config["request_parameters"], "attempt_id": f"attempt-{row['request_id'][:10]}",
            "attempt_number": 1, "status": "success",
            "response": {"content": content, "model": config["request_parameters"]["model"],
                         "provider_response_id": f"response-{row['request_id'][:10]}",
                         "finish_reason": "stop", "usage": {"prompt_tokens": 1}},
            "error": None, "retry_delay_seconds": None, "logical_latency_seconds": 0.5,
        })
    return plan


def _factory(send):
    return Mock(side_effect=lambda writer, **kw: DeepSeekClient(
        writer, **kw, send=send, sleep=lambda delay: asyncio.sleep(0)))


@pytest.fixture
def pool(tmp_path, monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    aime = [_question(f"aime:{2020 + i}:aime:{i % 15 + 1}", "aime", i) for i in range(50)]
    olymmath = [_question(f"olymmath-hard:O{i}", "olymmath-hard", i) for i in range(30)]
    existing = [row["question_id"] for row in olymmath[:10]]
    new = [row["question_id"] for row in olymmath[10:]]

    pool_dir = tmp_path / "pool"
    pool_dir.mkdir()
    lines = [json.dumps(row, ensure_ascii=False) for row in olymmath]
    (pool_dir / "questions.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    write_json(pool_dir / "manifest.json", {
        "schema_version": 1, "questions": 30,
        "questions_sha256": hashlib.sha256((pool_dir / "questions.jsonl").read_bytes()).hexdigest(),
        "question_ids": [row["question_id"] for row in olymmath],
        "existing_development_question_ids": existing, "new_question_ids": new,
    })
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    (legacy / "questions.jsonl").write_text("\n".join(lines[:10]) + "\n", encoding="utf-8")
    aime_dir = tmp_path / "aime"
    aime_dir.mkdir()
    (aime_dir / "questions.jsonl").write_text(
        "\n".join(json.dumps(row) for row in aime) + "\n", encoding="utf-8")

    covered = [row["question_id"] for row in aime[:10]] + existing
    rows = [{"candidate_id": f"covered/{question_id}/1", "question_id": question_id, "candidate_index": 1,
             "benchmark": "aime" if question_id.startswith("aime") else "olymmath-hard"}
            for question_id in covered]
    for name in ("v1", "v2"):
        (tmp_path / f"{name}.jsonl").write_text("\n".join(json.dumps(row) for row in rows) + "\n",
                                                encoding="utf-8")
    m2_source = tmp_path / "m2-source"
    m2_source.mkdir()
    write_json(m2_source / "manifest.json", {"initial_solutions": [{"question_id": q} for q in covered]})

    aime_config = {key: value for key, value in pilot_config(AIME_LATE_MODE).items()
                   if key not in ("stage_limits", "subsampling")}
    olymmath_config = {key: value for key, value in pilot_config(OLYMMATH_MODE).items() if key != "subsampling"}
    aime_run = tmp_path / "runs" / "pilot-aime"
    _write_run(aime_run, aime_config, {row["question_id"]: row for row in aime},
               [(row["question_id"], index) for row in aime for index in range(1, 17)], PLAIN)
    legacy_run = tmp_path / "runs" / "pilot-legacy"
    _write_run(legacy_run, olymmath_config, {row["question_id"]: row for row in olymmath},
               [(row["question_id"], index) for row in olymmath[:10] for index in range(1, 9)], BOXED)

    monkeypatch.setattr(extension_pool, "POOL_DIR", pool_dir)
    monkeypatch.setattr(extension_pool, "LEGACY_POOL_DIR", legacy)
    monkeypatch.setattr(extension_pool, "AIME_POOL_DIR", aime_dir)
    monkeypatch.setattr(extension_pool, "AIME_RUN", aime_run)
    monkeypatch.setattr(extension_pool, "LEGACY_RUN", legacy_run)
    monkeypatch.setattr(extension_pool, "GENERATION_ROOT", tmp_path / "extension-runs")
    monkeypatch.setattr(extension_pool, "V1_EXPORT", tmp_path / "v1.jsonl")
    monkeypatch.setattr(extension_pool, "V2_EXPORT", tmp_path / "v2.jsonl")
    monkeypatch.setattr(extension_pool, "M2_SOURCE_RUN", m2_source)
    monkeypatch.setattr(extension_scores, "SCORES_ROOT", tmp_path / "verifier-runs")
    monkeypatch.setattr(m2, "M2_ROOT", tmp_path / "refinement-runs")
    return {"pool": pool_dir, "aime_run": aime_run, "legacy_run": legacy_run, "existing": existing,
            "new": new, "tmp": tmp_path}


def test_generation_plan_covers_only_new_slots(pool):
    run = extension_pool.create_generation_run(extension_pool.GENERATION_ROOT)
    manifest, plan, rows = extension_pool.load_generation_run(run)
    assert len(plan) == 220 and len(rows) == 30
    existing = set(manifest["pool"]["existing_question_ids"])
    assert {(row["question_id"], row["candidate_index"]) for row in plan if row["question_id"] in existing} \
        == {(question_id, index) for question_id in existing for index in (9, 10)}
    assert {row["candidate_index"] for row in plan if row["question_id"] not in existing} == set(range(1, 11))
    assert len({row["candidate_id"] for row in plan}) == 220


def test_full_pipeline_offline(pool):
    run = extension_pool.create_generation_run(extension_pool.GENERATION_ROOT)

    async def generate(**wire):
        assert "reference_answer" not in wire["messages"][0]["content"]
        return _reply(BOXED if "boxed LaTeX answer" in wire["messages"][0]["content"] else PLAIN)

    candidates = asyncio.run(extension_pool.generate_run(run, client_factory=_factory(generate), progress=Mock()))
    assert Counter(row["execution_status"] for row in candidates) == {"completed": 220}
    assert not (run / "active.lock").exists()

    assembled = extension_pool.candidate_pool(run)
    assert len(assembled["questions"]) == 80
    assert len(assembled["originals"]) == 800
    assert all([row["candidate_index"] for row in rows] == list(range(1, 11))
               for rows in assembled["candidates"].values())

    prepared = extension_m2.prepare(assembled)
    assert len(prepared["provenance"]) == 60
    assert "reference_answer" not in json.dumps(prepared["provenance"])
    m2_run = extension_m2.create_run(prepared)
    _, plan, _, _ = m2.load_m2(m2_run, expected_config=prepared["config"],
                               source=(prepared["provenance"], prepared["questions"], prepared["initial"]))
    assert len(plan) == 180
    assert {row["candidate_index"] for row in plan} == {2, 3, 4}

    async def refine(**wire):
        prompt = wire["messages"][0]["content"]
        assert "Previous solution:" in prompt and "reference_answer" not in prompt
        return _reply(BOXED if "boxed LaTeX answer" in prompt else PLAIN)

    chains = asyncio.run(m2.refine_run(m2_run, client_factory=_factory(refine), progress=Mock(),
                                       loader=extension_m2.loader(prepared)))
    refined = [row for chain in chains.values() for row in chain[1:]]
    assert len(refined) == 180 and all(row["execution_status"] == "completed" for row in refined)

    v1 = extension_scores.prepare(assembled, "M3-V1")
    assert len(v1["slots"]) == 640
    eligible = sum(1 for row in v1["eligibility"] if row["parse_status"] == "parsed")
    assert eligible > 0
    v1_run = extension_scores.create_run(v1)

    async def outcome(**wire):
        assert "FINAL_SCORE" in wire["messages"][0]["content"]
        return _reply("Sound.\nFINAL_SCORE: 90")

    rows = asyncio.run(extension_scores.m3.verify_run(
        v1_run, client_factory=_factory(outcome), loader=extension_scores.loader(v1_run, assembled)))
    assert len(rows) == eligible
    exported = extension_scores.export_scores(v1_run, assembled, pool["tmp"] / "v1-export")
    assert len(exported) == 640
    assert sum(1 for row in exported if row["score_available"]) == eligible
    assert all(row["score_policy"] == "conservative-v2" for row in exported)
    assert all(row["raw_score"] in (90, None) for row in exported)

    v2 = extension_scores.prepare(assembled, "M3-V2", v1_run=v1_run)
    assert v2["eligibility"] == v1["eligibility"], "V2 must reuse V1's frozen eligibility"
    v2_run = extension_scores.create_run(v2)

    async def process(**wire):
        return _reply(json.dumps({"steps": [{"step": 1, "description": "check", "score": 100}],
                                  "completeness_score": 100}))

    asyncio.run(extension_scores.m3.verify_run(
        v2_run, client_factory=_factory(process), loader=extension_scores.loader(v2_run, assembled)))
    v2_rows = extension_scores.export_scores(v2_run, assembled, pool["tmp"] / "v2-export")
    assert len(v2_rows) == 640
    assert all(row["score_policy"] == "process-json-v2" for row in v2_rows)

    for run_path in (pool["aime_run"], pool["legacy_run"]):
        for name in ("plan.json", "manifest.json", "requests.jsonl", "dispatch.jsonl"):
            text = (run_path / name).read_text(encoding="utf-8")
            assert "Better." not in text and "extension-olymmath-hard" not in text
    assert not (pool["legacy_run"] / "candidates.jsonl").exists()


def test_tampered_plan_is_rejected(pool):
    run = extension_pool.create_generation_run(extension_pool.GENERATION_ROOT)
    plan = json.loads((run / "plan.json").read_bytes())
    plan[0]["candidate_index"] = 1
    write_json(run / "plan.json", plan)
    with pytest.raises(ValueError, match="Extension generation plan changed"):
        extension_pool.load_generation_run(run)
