import json
import subprocess
from fractions import Fraction

import pytest

from tts import answer_evaluation
from tts.answer_evaluation import (
    ParsedAnswer, SymbolicEvaluation, compare_candidates, compare_to_reference, evaluate_answer, extract_final_answer,
    parse_answer, parse_candidate, question_answer_format,
)


@pytest.mark.parametrize(("text", "status"), [
    (None, "missing_marker"),
    ("I found 42 in my reasoning.", "missing_marker"),
    ("FINAL_ANSWER: \t\n", "empty_answer"),
    ("FINAL_ANSWER: 42\nFINAL_ANSWER: 42", "repeated_marker"),
    ("FINAL_ANSWER: 42\nFINAL_ANSWER: 43", "repeated_marker"),
    ("FINAL_ANSWER: 42 FINAL_ANSWER: 43", "repeated_marker"),
    ("**FINAL_ANSWER: 42**\n**FINAL_ANSWER:** 42", "repeated_marker"),
    ("**FINAL_ANSWER:** 42\nFINAL_ANSWER: 43", "repeated_marker"),
    ("**FINAL_ANSWER:** 42\nOrdinary prose.", "malformed_marker"),
    ("**FINAL_ANSWER:**", "empty_answer"),
    ("**Final answer: 42**", "missing_marker"),
    ("**FINAL_ANSWER: 42", "malformed_marker"),
    ("FINAL_ANSWER: 42**", "malformed_marker"),
    ("**FINAL_ANSWER: 42***", "malformed_marker"),
    ("***FINAL_ANSWER: 42***", "malformed_marker"),
    ("**FINAL_ANSWER: 42** or 43", "malformed_marker"),
    ("** FINAL_ANSWER: 42**", "malformed_marker"),
    ("**FINAL_ANSWER: 42 **", "malformed_marker"),
    ("**FINAL_ANSWER: 42**", "extracted"),
    ("**FINAL_ANSWER:** 42", "extracted"),
    ("Final answer: 42", "missing_marker"),
    ("FINAL_ANSWER = 42", "malformed_marker"),
    ("FINAL_ANSWER:: 42", "malformed_marker"),
    ("final_answer: 42", "malformed_marker"),
    ("The result is FINAL_ANSWER: 42", "malformed_marker"),
    ("FINAL_ANSWER: 42\nFurther reasoning", "malformed_marker"),
    ("Reasoning naturally.\n\tFINAL_ANSWER:  42 \t\r\n \n", "extracted"),
    ("Therefore the final answer is 42.\nFINAL_ANSWER: 42", "extracted"),
])
def test_final_marker_protocol(text, status):
    result = extract_final_answer(text, "gsm8k")
    assert result.status == status
    if status == "extracted":
        assert result.answer_text == "42"
    else:
        assert result.reason


def test_latex_box_preserves_nested_source_text():
    body = r"$\boxed{\frac{1}{\sqrt{2}}}$"
    assert extract_final_answer(f"Reasoning.\n FINAL_ANSWER: {body}\n\n", "math").answer_text == body


@pytest.mark.parametrize(("line", "answer", "benchmark"), [
    (r"**FINAL_ANSWER:** \(\boxed{5}\)", r"\(\boxed{5}\)", "math"),
    (r"FINAL_ANSWER: \(\boxed{-\frac{3}{2}}\)", r"\(\boxed{-\frac{3}{2}}\)", "math"),
    (r"**FINAL_ANSWER: $\boxed{48}$**", r"$\boxed{48}$", "math"),
    ("**FINAL_ANSWER: 630**", "630", "gsm-symbolic"),
])
def test_formatting_seen_in_pilot(line, answer, benchmark):
    extracted = extract_final_answer(f"Reasoning.\n  {line}\n\n", benchmark)
    assert extracted.status == "extracted" and extracted.answer_text == answer


def test_ordinary_final_answer_line_before_official_math_marker():
    ordinary = r"Final answer: \(6, 8, 10\)."
    official = r"FINAL_ANSWER: $\boxed{6,8,10}$"
    result = extract_final_answer(f"{ordinary}\n\n{official}\n\n", "math")
    assert result.status == "extracted" and result.answer_text == r"$\boxed{6,8,10}$"
    assert extract_final_answer(ordinary, "math").status == "missing_marker"
    assert extract_final_answer(f"{official}\n{ordinary}", "math").status == "malformed_marker"


@pytest.mark.parametrize(("body", "status"), [
    ("6,8,10", "equivalent"), ("6,8,11", "different"), ("6,8", "different"),
    ("10,8,6", "invalid_candidate"), ("6,6,8,10", "invalid_candidate"),
    ("6,8 or 10", "invalid_candidate"), ("6,8,", "invalid_candidate"),
    (r"6\text{, and }8,10", "invalid_candidate"),
    ("1,200", "invalid_candidate"), ("1,200,3", "invalid_candidate"),
    ("1, 200, 300", "different"),
])
def test_increasing_number_lists(body, status):
    answer_format = question_answer_format("Express your answers separated by commas and in increasing order.", "math")
    assert answer_format == "increasing_numeric_list"
    result = evaluate_answer(r"FINAL_ANSWER: $\boxed{" + body + "}$", r"6, 8\text{, and }10", "math",
                             answer_format=answer_format)
    assert result.status == status


def test_unordered_number_list_candidate_comparison_and_format_scope():
    answer_format = question_answer_format("Enter all the integer roots, separated by commas.", "math")
    assert answer_format == "numeric_list"
    a = parse_candidate(r"FINAL_ANSWER: $\boxed{-3,1,5}$", "math", answer_format=answer_format)
    b = parse_candidate(r"FINAL_ANSWER: $\boxed{5.0,-3,+1}$", "math", answer_format=answer_format)
    c = parse_candidate(r"FINAL_ANSWER: $\boxed{-3,1,5,5}$", "math", answer_format=answer_format)
    assert compare_candidates(a, b).status == "equivalent"
    assert compare_candidates(a, c).status == "different"
    assert question_answer_format("Compute the sum in increasing order.", "math") == "expression"
    assert parse_answer("-3,1,5", "math").status == "invalid"
    assert parse_answer("1,200", "math").status == "parsed"


@pytest.mark.parametrize("body", [
    r"$\boxed{\frac{1}{2}$", r"$\boxed{1}\boxed{2}$", r"\boxed{}", r"\frac{1}{2}",
    r"\(\boxed{48}", r"\boxed{48}\)", r"$\boxed{48}\)", r"\(\boxed{48}$",
    r"\(\boxed{48}\) tail", r"\(\boxed{48} tail\)", r"\(\boxed{\boxed{48}}\)",
    r"\(\boxed{\frac{1}{2}\)", r"\(\(\boxed{48}\)\)", r"\(\boxed{48}\)\(\boxed{49}\)",
])
def test_invalid_boxes(body):
    result = extract_final_answer(f"FINAL_ANSWER: {body}", "math")
    assert result.status == "invalid_box"
    assert result.answer_text == body


@pytest.mark.parametrize(("candidate", "reference"), [
    ("1200", "1,200"), ("0.5", "1/2"), ("-0.5", "-1/2"), ("1/2", "2/4"),
    (r"$\frac{1}{2}$", "+.50"), ("+1,200.0", "1200"),
])
def test_exact_gsm_equivalence(candidate, reference):
    for benchmark in ("gsm8k", "gsm-symbolic"):
        assert evaluate_answer(f"FINAL_ANSWER: {candidate}", reference, benchmark).status == "equivalent"
    assert parse_answer("-1/2", "gsm8k").value == Fraction(-1, 2)


@pytest.mark.parametrize("answer", ["1/", "1/0", "1,20", "0.5 or 1/3", "2 and 3"])
def test_invalid_gsm_numbers(answer):
    assert parse_answer(answer, "gsm8k").status == "invalid"


@pytest.mark.parametrize(("candidate", "reference", "status"), [
    (r"\frac{1}{2}", "0.5", "equivalent"),
    (r"\sqrt{8}", r"2\cdot\sqrt{2}", "equivalent"),
    ("x^2+2x+1", "(x+1)^2", "equivalent"),
    ("(1,2)", "(2,1)", "different"),
    ("(3,1,2)", "(3,2,1)", "different"),
    ("(3,1/2)", "(3,0.5)", "equivalent"),
    ("x+1", "y+1", "different"),
    ("41", "42", "different"),
])
def test_real_symbolic_comparison(candidate, reference, status):
    result = evaluate_answer(r"FINAL_ANSWER: $\boxed{" + candidate + "}$", reference, "math")
    assert result.status == status, result


def test_inline_delimiters_preserve_symbolic_and_list_evaluation():
    symbolic = evaluate_answer(r"**FINAL_ANSWER:** \(\boxed{-\frac{3}{2}}\)", "-1.5", "math")
    assert symbolic.status == "equivalent", symbolic
    numeric_list = evaluate_answer(r"**FINAL_ANSWER: \(\boxed{6,8,10}\)**", r"6, 8\text{, and }10", "math",
                                   answer_format="increasing_numeric_list")
    assert numeric_list.status == "equivalent", numeric_list


@pytest.mark.parametrize("answer", [r"\frac{1}{}", r"\frac{1}{2} or 7", "42, 17", "9=42", "1/0"])
def test_math_rejects_malformed_or_ambiguous_candidate(answer):
    result = evaluate_answer(r"FINAL_ANSWER: $\boxed{" + answer + "}$", "42", "math")
    assert result.status == "invalid_candidate", result
    assert result.stage == "candidate"


def test_unsupported_reference_has_own_status():
    result = evaluate_answer(r"FINAL_ANSWER: $\boxed{42}$", r"42\text{ or }43", "math")
    assert result.status == "invalid_reference"
    assert result.stage == "reference"


def test_candidate_equivalence_without_reference():
    a = parse_candidate(r"FINAL_ANSWER: $\boxed{\sqrt{8}}$", "math")
    b = parse_candidate(r"FINAL_ANSWER: $\boxed{2\sqrt{2}}$", "math")
    assert a.status == b.status == "parsed"
    assert compare_candidates(a, b).status == "equivalent"
    assert compare_candidates(b, a).status == "equivalent"


def test_symbolic_deadline_stops_real_subprocess():
    assert parse_answer("42", "math", timeout_seconds=0.001).status == "timeout"
    answer = parse_answer("42", "math")
    result = compare_candidates(answer, answer, timeout_seconds=0.001)
    assert result.status == "timeout"
    assert result.stage == "comparison"


def test_symbolic_timeout_reaps_child_and_closes_its_pipes(monkeypatch):
    launch = subprocess.Popen
    children = []

    def capture(*args, **kwargs):
        child = launch(*args, **kwargs)
        children.append(child)
        return child

    monkeypatch.setattr(subprocess, "Popen", capture)
    assert parse_answer("42", "math", timeout_seconds=0.001).status == "timeout"
    assert len(children) == 1 and children[0].poll() is not None
    assert all(stream.closed for stream in (children[0].stdin, children[0].stdout, children[0].stderr))


@pytest.mark.parametrize("recovers", [True, False])
def test_bounded_symbolic_recovery_and_final_unresolved_state(monkeypatch, recovers):
    calls = []

    def worker(*args, **kwargs):
        calls.append(kwargs["timeout"])
        if recovers and kwargs["timeout"] == 30:
            return subprocess.CompletedProcess(args, 0, '{"status":"equivalent"}', "")
        raise subprocess.TimeoutExpired(args, kwargs["timeout"])

    monkeypatch.setattr(answer_evaluation.subprocess, "run", worker)
    answer = ParsedAnswer("math", "parsed", "42", "42")
    scope = SymbolicEvaluation()
    with scope.activate("synthetic"):
        result = compare_candidates(answer, answer)
        assert result.status == ("equivalent" if recovers else "timeout")
        assert calls == ([15, 30] if recovers else [15, 30, 60])
        assert scope.attempts[0]["timeout_reason"] and not scope.attempts[0]["final"]
        assert scope.attempts[-1]["unresolved"] is not recovers
        compare_candidates(answer, answer)
    assert calls == ([15, 30] if recovers else [15, 30, 60] * 2)


def test_symbolic_cache_separates_direction_and_normalizes_parse_wrappers(monkeypatch):
    calls = []

    def worker(*args, **kwargs):
        payload = json.loads(kwargs["input"])
        calls.append(payload)
        status = "parsed" if len(payload["answers"]) == 1 else "different"
        return subprocess.CompletedProcess(args, 0, json.dumps({"status": status}), "")

    monkeypatch.setattr(answer_evaluation.subprocess, "run", worker)
    scope = SymbolicEvaluation((7,))
    with scope.activate():
        left = parse_answer("x", "math")
        assert parse_answer(r"$\boxed{x}$", "math").value == left.value
        right = parse_answer("y", "math")
        for _ in range(2):
            assert compare_candidates(left, right).status == "different"
            assert compare_to_reference(left, right).status == "different"
            assert compare_to_reference(right, left).status == "different"
    assert calls == [
        {"answers": ["x"], "bidirectional": False}, {"answers": ["y"], "bidirectional": False},
        {"answers": ["x", "y"], "bidirectional": True}, {"answers": ["y", "x"], "bidirectional": False},
        {"answers": ["x", "y"], "bidirectional": False},
    ]
    assert scope.provenance()["requests"]["cache_hits"] == 4
    assert {row["timeout_seconds"] for row in scope.attempts} == {7}


def test_standalone_defers_to_an_explicit_single_timeout(monkeypatch):
    calls = []

    def worker(*args, **kwargs):
        calls.append(kwargs["timeout"])
        if kwargs["timeout"] == 15:
            raise subprocess.TimeoutExpired(args, 15)
        return subprocess.CompletedProcess(args, 0, '{"status":"parsed"}', "")

    monkeypatch.setattr(answer_evaluation.subprocess, "run", worker)
    assert parse_answer("41", "math").status == "parsed"
    assert calls == [15, 30]
    assert parse_answer("41", "math", timeout_seconds=15).status == "timeout"
    assert calls == [15, 30, 15]


@pytest.mark.parametrize("status", ["invalid", "evaluator_error"])
def test_deterministic_symbolic_worker_failures_do_not_retry(monkeypatch, status):
    def worker(*args, **kwargs):
        return subprocess.CompletedProcess(args, 0, json.dumps({"status": status, "reason": "synthetic"}), "")

    monkeypatch.setattr(answer_evaluation.subprocess, "run", worker)
    scope = SymbolicEvaluation()
    with scope.activate():
        assert parse_answer("42", "math").status == status
    assert scope.provenance()["attempt_count"] == 1


def test_backend_execution_error_is_distinct_from_incorrect(monkeypatch):
    def fail(*args, **kwargs):
        return subprocess.CompletedProcess(args, 1, "", "synthetic worker failure")

    monkeypatch.setattr(answer_evaluation.subprocess, "run", fail)
    result = evaluate_answer(r"FINAL_ANSWER: $\boxed{42}$", "42", "math")
    assert result.status == "evaluator_error"
    assert result.stage == "reference"
    assert "synthetic worker failure" in result.reason
