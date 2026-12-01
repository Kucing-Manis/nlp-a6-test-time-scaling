import subprocess
from fractions import Fraction

import pytest

from tts import answer_evaluation
from tts.answer_evaluation import compare_candidates, evaluate_answer, extract_final_answer, parse_answer, parse_candidate


@pytest.mark.parametrize(("text", "status"), [
    (None, "missing_marker"),
    ("I found 42 in my reasoning.", "missing_marker"),
    ("FINAL_ANSWER: \t\n", "empty_answer"),
    ("FINAL_ANSWER: 42\nFINAL_ANSWER: 42", "repeated_marker"),
    ("FINAL_ANSWER: 42\nFINAL_ANSWER: 43", "repeated_marker"),
    ("FINAL_ANSWER: 42 FINAL_ANSWER: 43", "repeated_marker"),
    ("FINAL ANSWER: 42", "malformed_marker"),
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


@pytest.mark.parametrize("body", [r"$\boxed{\frac{1}{2}$", r"$\boxed{1}\boxed{2}$", r"\boxed{}", r"\frac{1}{2}"])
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


def test_backend_execution_error_is_distinct_from_incorrect(monkeypatch):
    def fail(*args, **kwargs):
        return subprocess.CompletedProcess(args, 1, "", "synthetic worker failure")

    monkeypatch.setattr(answer_evaluation.subprocess, "run", fail)
    result = evaluate_answer(r"FINAL_ANSWER: $\boxed{42}$", "42", "math")
    assert result.status == "evaluator_error"
    assert result.stage == "reference"
    assert "synthetic worker failure" in result.reason
