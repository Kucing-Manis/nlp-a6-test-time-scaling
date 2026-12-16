"""Offline tests for the V4 PRM adapter. No model download, no network, no paid calls."""

from __future__ import annotations

import math

import pytest

from tts.v4_prm import (
    PrmConfig,
    build_prompt,
    coverage,
    score_run,
    select_by_score,
    split_steps,
)

CONFIG = PrmConfig(model_id="test/prm", revision="abc123")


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


def _steps(values, *, n_total=None, segmentation="markdown_step_header"):
    return {
        "step_scores": list(values),
        "n_steps_scored": len(values),
        "n_steps_total": len(values) if n_total is None else n_total,
        "steps_dropped": 0,
        "chars_capped": 600,
        "truncated": False,
        "segmentation": segmentation,
        "input_tokens": 100,
        "min": min(values) if values else None,
        "mean": sum(values) / len(values) if values else None,
        "last": values[-1] if values else None,
    }


# --- segmentation policy (copied from scripts/v4_pilot.py) -------------------------------------


def test_markdown_step_headers_win_over_blank_lines():
    solution = "Preamble.\n\n### Step 1\nDo a.\n\n### Step 2\nDo b."
    steps, rule = split_steps(solution)
    assert rule == "markdown_step_header"
    assert len(steps) == 3
    assert steps[0] == "Preamble."


def test_single_header_falls_back_to_blank_lines():
    solution = "### Step 1\nDo a.\n\nThen do b."
    steps, rule = split_steps(solution)
    assert rule == "blank_line"
    assert len(steps) == 2


def test_numbered_markers_are_the_third_rule():
    solution = "First compute 2+2\n1. then add 1\n2. then stop"
    steps, rule = split_steps(solution)
    assert rule == "numbered"
    assert len(steps) == 3


def test_single_block_is_the_last_resort():
    steps, rule = split_steps("Only one paragraph here.")
    assert rule == "single_block"
    assert steps == ["Only one paragraph here."]


def test_horizontal_rules_are_stripped_from_blocks():
    steps, _ = split_steps("### Step 1\nDo a.\n---\n\n### Step 2\nDo b.")
    assert "---" not in steps[0]


def test_prompt_appends_the_step_token_after_every_step():
    prompt = build_prompt("Q?", ["a", "b"])
    assert prompt == "Question: Q?\n\nSolution:\na<extra_0>\n\nb<extra_0>"


# --- scoring loop ------------------------------------------------------------------------------


def test_rows_are_ordered_and_deterministic():
    cands = [_cand("q2", 2, "b"), _cand("q1", 3, "c"), _cand("q1", 1, "a")]
    rows = score_run(
        candidates=cands,
        questions=QUESTIONS,
        scorer=lambda q, s: _steps([0.5, 0.5]),
        config=CONFIG,
    )
    assert [(r["question_id"], r["candidate_index"]) for r in rows] == [
        ("q1", 1),
        ("q1", 3),
        ("q2", 2),
    ]


def test_incomplete_candidates_are_skipped():
    cands = [_cand("q1", 1, "a"), _cand("q1", 2, "b", status="future_stage")]
    rows = score_run(
        candidates=cands, questions=QUESTIONS, scorer=lambda q, s: _steps([1.0]), config=CONFIG
    )
    assert len(rows) == 1


def test_scorer_exception_becomes_failed_row_not_zero():
    def boom(_q: str, _s: str):
        raise RuntimeError("cuda oom")

    rows = score_run(candidates=[_cand("q1", 1, "a")], questions=QUESTIONS, scorer=boom, config=CONFIG)
    assert rows[0]["status"] == "failed"
    assert rows[0]["score"] is None
    assert "cuda oom" in rows[0]["error"]


def test_nan_mean_is_a_failure():
    rows = score_run(
        candidates=[_cand("q1", 1, "a")],
        questions=QUESTIONS,
        scorer=lambda q, s: _steps([float("nan")]),
        config=CONFIG,
    )
    assert rows[0]["status"] == "failed"
    assert rows[0]["score"] is None
    assert rows[0]["error"] == "nan score"


def test_no_step_marker_is_a_failure_not_zero():
    empty = _steps([])
    rows = score_run(
        candidates=[_cand("q1", 1, "a")], questions=QUESTIONS, scorer=lambda q, s: empty, config=CONFIG
    )
    assert rows[0]["status"] == "failed"
    assert rows[0]["score"] is None
    assert "no step markers scored" in rows[0]["error"]


def test_unknown_question_is_a_failure():
    rows = score_run(
        candidates=[_cand("qX", 1, "a")], questions=QUESTIONS, scorer=lambda q, s: _steps([1.0]),
        config=CONFIG,
    )
    assert rows[0]["status"] == "failed"
    assert "unknown question_id" in rows[0]["error"]


def test_primary_score_is_the_configured_aggregation():
    steps = _steps([0.9, 0.1, 0.5])
    rows = score_run(
        candidates=[_cand("q1", 1, "a")], questions=QUESTIONS, scorer=lambda q, s: steps, config=CONFIG
    )
    assert rows[0]["score"] == pytest.approx(0.1)  # default primary is min (frozen 2026-12-16)
    assert rows[0]["min"] == pytest.approx(0.1)
    assert rows[0]["mean"] == pytest.approx(0.5)
    assert rows[0]["last"] == pytest.approx(0.5)

    mean_config = PrmConfig(model_id="test/prm", primary="mean")
    rows = score_run(
        candidates=[_cand("q1", 1, "a")],
        questions=QUESTIONS,
        scorer=lambda q, s: steps,
        config=mean_config,
    )
    assert rows[0]["score"] == pytest.approx(0.5)


def test_config_is_recorded_with_every_row():
    rows = score_run(
        candidates=[_cand("q1", 1, "a")], questions=QUESTIONS, scorer=lambda q, s: _steps([1.0]),
        config=CONFIG,
    )
    assert rows[0]["config"]["model_id"] == "test/prm"
    assert rows[0]["config"]["revision"] == "abc123"
    assert rows[0]["config"]["max_positions"] == 4096


def test_truncation_flags_survive_into_the_row():
    payload = {**_steps([0.4, 0.6], n_total=4), "truncated": True, "steps_dropped": 2,
               "chars_capped": 150}
    rows = score_run(
        candidates=[_cand("q1", 1, "a")], questions=QUESTIONS, scorer=lambda q, s: payload,
        config=CONFIG,
    )
    assert rows[0]["truncated"] is True
    assert rows[0]["steps_dropped"] == 2
    assert rows[0]["chars_capped"] == 150
    assert rows[0]["n_steps_total"] == 4
    assert rows[0]["n_steps_scored"] == 2


# --- selection and coverage --------------------------------------------------------------------


def test_select_takes_highest_score_and_breaks_ties_by_earliest_index():
    rows = [
        {"question_id": "q1", "candidate_index": 1, "candidate_id": "run/q1/1", "status": "scored", "score": 0.5},
        {"question_id": "q1", "candidate_index": 2, "candidate_id": "run/q1/2", "status": "scored", "score": 0.5},
        {"question_id": "q1", "candidate_index": 3, "candidate_id": "run/q1/3", "status": "failed", "score": None},
    ]
    assert select_by_score(rows) == {"q1": "run/q1/1"}


def test_unscored_candidates_never_win():
    rows = [
        {"question_id": "q1", "candidate_index": 1, "candidate_id": "run/q1/1", "status": "scored", "score": 0.2},
        {"question_id": "q1", "candidate_index": 2, "candidate_id": "run/q1/2", "status": "failed", "score": None},
    ]
    assert select_by_score(rows) == {"q1": "run/q1/1"}


def test_coverage_counts():
    rows = [{"status": "scored"}, {"status": "failed"}, {"status": "scored"}]
    assert coverage(rows) == {"total": 3, "scored": 2, "failed": 1}


def test_missing_execution_status_counts_as_completed():
    """Sanitized packets omit execution_status; those candidates must still be scored."""
    cand = {"candidate_id": "run/q1/1", "question_id": "q1", "candidate_index": "1", "content": "a"}
    rows = score_run(
        candidates=[cand], questions=QUESTIONS, scorer=lambda q, s: _steps([1.0]), config=CONFIG
    )
    assert len(rows) == 1
    assert rows[0]["status"] == "scored"
    assert not math.isnan(rows[0]["score"])
