"""Offline tests for the V3 ORM adapter. No model download, no network, no paid calls."""

from __future__ import annotations

import math

import pytest

from tts.v3_orm import (
    OrmConfig,
    auroc,
    build_conversation,
    coverage,
    score_run,
    select_by_score,
)

CONFIG = OrmConfig(model_id="test/model", revision="abc123")


def _cand(qid: str, idx: int, body: str, status: str = "completed") -> dict:
    return {
        "candidate_id": f"run/{qid}/{idx}",
        "question_id": qid,
        "candidate_index": str(idx),
        "content": body,
        "execution_status": status,
    }


QUESTIONS = {
    "q1": {"question_text": "What is 2+2?"},
    "q2": {"question_text": "What is 3+3?"},
}


def test_conversation_has_no_system_prompt():
    conv = build_conversation("Q", "A")
    assert [m["role"] for m in conv] == ["user", "assistant"]
    assert all(m["role"] != "system" for m in conv)


def test_rows_are_ordered_and_deterministic():
    cands = [_cand("q2", 2, "b"), _cand("q1", 3, "c"), _cand("q1", 1, "a")]
    rows = score_run(
        candidates=cands, questions=QUESTIONS, scorer=lambda t: float(len(t)), config=CONFIG
    )
    assert [(r["question_id"], r["candidate_index"]) for r in rows] == [
        ("q1", 1),
        ("q1", 3),
        ("q2", 2),
    ]


def test_incomplete_candidates_are_skipped():
    cands = [_cand("q1", 1, "a"), _cand("q1", 2, "b", status="failed")]
    rows = score_run(candidates=cands, questions=QUESTIONS, scorer=lambda t: 1.0, config=CONFIG)
    assert len(rows) == 1


def test_scorer_exception_becomes_failed_row_not_zero():
    def boom(_text: str) -> float:
        raise RuntimeError("oom")

    rows = score_run(candidates=[_cand("q1", 1, "a")], questions=QUESTIONS, scorer=boom, config=CONFIG)
    assert rows[0]["status"] == "failed"
    assert rows[0]["score"] is None
    assert "oom" in rows[0]["error"]


def test_nan_score_is_a_failure():
    rows = score_run(
        candidates=[_cand("q1", 1, "a")],
        questions=QUESTIONS,
        scorer=lambda t: float("nan"),
        config=CONFIG,
    )
    assert rows[0]["status"] == "failed"
    assert rows[0]["error"] == "nan score"


def test_unknown_question_is_a_failure():
    rows = score_run(candidates=[_cand("qX", 1, "a")], questions=QUESTIONS, scorer=lambda t: 1.0, config=CONFIG)
    assert rows[0]["status"] == "failed"
    assert "unknown question_id" in rows[0]["error"]


def test_config_is_recorded_with_every_row():
    rows = score_run(candidates=[_cand("q1", 1, "a")], questions=QUESTIONS, scorer=lambda t: 2.0, config=CONFIG)
    assert rows[0]["config"]["model_id"] == "test/model"
    assert rows[0]["config"]["revision"] == "abc123"


def test_select_takes_highest_score_and_breaks_ties_by_earliest_index():
    rows = [
        {"question_id": "q1", "candidate_index": 1, "candidate_id": "run/q1/1", "status": "scored", "score": 5.0},
        {"question_id": "q1", "candidate_index": 2, "candidate_id": "run/q1/2", "status": "scored", "score": 5.0},
        {"question_id": "q1", "candidate_index": 3, "candidate_id": "run/q1/3", "status": "failed", "score": None},
    ]
    assert select_by_score(rows) == {"q1": "run/q1/1"}


def test_unscored_candidates_never_win():
    rows = [
        {"question_id": "q1", "candidate_index": 1, "candidate_id": "run/q1/1", "status": "scored", "score": 1.0},
        {"question_id": "q1", "candidate_index": 2, "candidate_id": "run/q1/2", "status": "failed", "score": None},
    ]
    assert select_by_score(rows) == {"q1": "run/q1/1"}


def test_auroc_perfect_and_inverted():
    assert auroc([0.1, 0.2, 0.8, 0.9], [False, False, True, True]) == pytest.approx(1.0)
    assert auroc([0.1, 0.2, 0.8, 0.9], [True, True, False, False]) == pytest.approx(0.0)


def test_auroc_handles_ties_and_single_class():
    assert auroc([0.5, 0.5], [True, False]) == pytest.approx(0.5)
    assert math.isnan(auroc([0.1, 0.2], [True, True]))


def test_coverage_counts():
    rows = [{"status": "scored"}, {"status": "failed"}, {"status": "scored"}]
    assert coverage(rows) == {"total": 3, "scored": 2, "failed": 1}

def test_missing_execution_status_counts_as_completed():
    """Sanitized packets omit execution_status; those candidates must still be scored."""
    cand = {"candidate_id": "run/q1/1", "question_id": "q1", "candidate_index": "1", "content": "a"}
    rows = score_run(candidates=[cand], questions=QUESTIONS, scorer=lambda t: 1.0, config=CONFIG)
    assert len(rows) == 1
    assert rows[0]["status"] == "scored"

