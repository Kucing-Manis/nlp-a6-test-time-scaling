"""Extract and compare pilot answers, independently of generation and selection."""

import json
import math
import re
import subprocess
import sys
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal


Benchmark = Literal["gsm8k", "gsm-symbolic", "math"]
DEFAULT_TIMEOUT_SECONDS = 15.0
_MARKER = re.compile(r"\bFINAL_ANSWER\b|^[ \t]*FINAL[ \t-]+ANSWER[ \t]*(?=[:=：])", re.IGNORECASE | re.MULTILINE)
_FINAL_LINE = re.compile(r"[ \t]*FINAL_ANSWER[ \t]*:(.*)")
_DECIMAL = r"[+-]?(?:(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?|\.[0-9]+)"
_RATIONAL = re.compile(rf"({_DECIMAL})(?:\s*/\s*({_DECIMAL}))?")
_LATEX_FRACTION = re.compile(rf"([+-]?)\s*\\(?:dfrac|tfrac|frac)\s*{{\s*({_DECIMAL})\s*}}\s*{{\s*({_DECIMAL})\s*}}")


@dataclass(frozen=True)
class ExtractionResult:
    status: Literal["extracted", "missing_marker", "empty_answer", "repeated_marker", "malformed_marker", "invalid_box"]
    answer_text: str | None = None
    reason: str | None = None


@dataclass(frozen=True)
class ParsedAnswer:
    benchmark: Benchmark
    status: Literal["parsed", "invalid", "evaluator_error", "timeout"]
    answer_text: str | None
    value: Fraction | str | None = None
    reason: str | None = None


@dataclass(frozen=True)
class ComparisonResult:
    status: Literal["equivalent", "different", "invalid_candidate", "invalid_reference", "evaluator_error", "timeout"]
    stage: Literal["candidate", "reference", "comparison"] = "comparison"
    reason: str | None = None


def _unwrap_latex(text: str, *, require_box: bool = False) -> str:
    text = text.strip()
    if text.startswith("$") and text.endswith("$"):
        delimiter = "$$" if text.startswith("$$") and text.endswith("$$") else "$"
        text = text[len(delimiter):-len(delimiter)].strip()
    if not text or "$" in text or "\n" in text or "\r" in text:
        raise ValueError("expected a single math expression with matched delimiters")

    box = re.match(r"\\boxed\s*\{", text)
    if require_box and box is None:
        raise ValueError(r"expected one \boxed{...} answer")
    start = box.end() - 1 if box else 0
    depth = 0
    for token in re.finditer(r"\\[^a-zA-Z]|[{}]", text[start:]):
        if token[0] == "{":
            depth += 1
        elif token[0] == "}":
            depth -= 1
            if depth < 0 or (box and depth == 0 and start + token.end() != len(text)):
                raise ValueError("unbalanced braces or text after the answer box")
    if depth:
        raise ValueError("unbalanced braces")
    body = text[start + 1:-1].strip() if box else text
    if not body or re.search(r"\\boxed\b", body):
        raise ValueError("expected a single nonempty answer")
    return body


def extract_final_answer(response_text: str | None, benchmark: Benchmark) -> ExtractionResult:
    """Read one explicit marker on the last nonblank line without consulting a reference."""
    text = response_text or ""
    markers = list(_MARKER.finditer(text))
    if not markers:
        return ExtractionResult("missing_marker", reason="expected FINAL_ANSWER: on the last nonblank line")
    if len(markers) != 1:
        return ExtractionResult("repeated_marker", reason="found more than one final-answer marker")
    last_line = text.rstrip().splitlines()[-1]
    match = _FINAL_LINE.fullmatch(last_line)
    if match is None or match[1].lstrip().startswith((":", "：", "=")):
        return ExtractionResult("malformed_marker", reason="expected FINAL_ANSWER: at the start of the last nonblank line")
    answer = match[1].strip()
    if not answer:
        return ExtractionResult("empty_answer", reason="the final-answer marker has no answer")
    if benchmark == "math":
        try:
            _unwrap_latex(answer, require_box=True)
        except ValueError as error:
            return ExtractionResult("invalid_box", answer, str(error))
    return ExtractionResult("extracted", answer)


def _parse_rational(text: str) -> Fraction:
    fraction = _LATEX_FRACTION.fullmatch(text)
    if fraction:
        sign, numerator, denominator = fraction.groups()
    else:
        match = _RATIONAL.fullmatch(text)
        if match is None:
            raise ValueError("expected a signed number or simple fraction")
        numerator, denominator = match.groups()
        sign = ""
    value = Fraction(numerator.replace(",", "")) / Fraction((denominator or "1").replace(",", ""))
    return -value if sign == "-" else value


def _run_math(timeout_seconds: float, *answers: str, bidirectional: bool = False) -> dict:
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be finite and positive")
    try:
        process = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "tts._math_worker"],
            input=json.dumps({"answers": answers, "bidirectional": bidirectional}),
            capture_output=True, encoding="utf-8", errors="replace", timeout=timeout_seconds,
            check=False,
        )
        if process.returncode != 0:
            return {"status": "evaluator_error", "reason": f"Math worker exited with code {process.returncode}: {process.stderr.strip()[-500:]}"}
        return json.loads(process.stdout)
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "reason": f"Math worker exceeded {timeout_seconds:g} seconds"}
    except (OSError, ValueError) as error:
        return {"status": "evaluator_error", "reason": f"{type(error).__name__}: {error}"}


def parse_answer(text: str, benchmark: Benchmark, *, timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS) -> ParsedAnswer:
    """Parse an isolated answer, including a reference, without extracting from prose."""
    if benchmark not in ("gsm8k", "gsm-symbolic", "math"):
        raise ValueError(f"unsupported benchmark: {benchmark}")
    if len(text) > 4096:
        return ParsedAnswer(benchmark, "invalid", text, reason="answer exceeds 4096 characters")
    try:
        body = _unwrap_latex(text)
        if benchmark != "math":
            return ParsedAnswer(benchmark, "parsed", text, _parse_rational(body))
    except (ValueError, ZeroDivisionError) as error:
        return ParsedAnswer(benchmark, "invalid", text, reason=str(error))

    result = _run_math(timeout_seconds, body)
    status = result["status"]
    return ParsedAnswer(benchmark, status, text, body if status == "parsed" else None, result.get("reason"))


def parse_candidate(response_text: str | None, benchmark: Benchmark, *, timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS) -> ParsedAnswer:
    extracted = extract_final_answer(response_text, benchmark)
    if extracted.answer_text is None or extracted.status != "extracted":
        return ParsedAnswer(benchmark, "invalid", extracted.answer_text, reason=f"{extracted.status}: {extracted.reason}")
    return parse_answer(extracted.answer_text, benchmark, timeout_seconds=timeout_seconds)


def _parse_failure(answer: ParsedAnswer, stage: Literal["candidate", "reference"]) -> ComparisonResult:
    if answer.status == "invalid":
        status = "invalid_reference" if stage == "reference" else "invalid_candidate"
    else:
        status = answer.status
    return ComparisonResult(status, stage, answer.reason)


def _compare_parsed(
    left: ParsedAnswer, right: ParsedAnswer, *, bidirectional: bool, timeout_seconds: float,
) -> ComparisonResult:
    if left.benchmark != right.benchmark:
        raise ValueError("answers must belong to the same benchmark")
    if left.benchmark != "math":
        return ComparisonResult("equivalent" if left.value == right.value else "different")
    # Keep symbolic objects in the isolated process. Reparse the validated LaTeX for comparison.
    assert isinstance(left.value, str) and isinstance(right.value, str)
    result = _run_math(timeout_seconds, left.value, right.value, bidirectional=bidirectional)
    return ComparisonResult(result["status"], reason=result.get("reason"))


def compare_candidates(
    left: ParsedAnswer, right: ParsedAnswer, *, timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> ComparisonResult:
    """Require agreement in both directions for symbolic candidate comparison."""
    for answer in (left, right):
        if answer.status != "parsed":
            return _parse_failure(answer, "candidate")
    return _compare_parsed(left, right, bidirectional=True, timeout_seconds=timeout_seconds)


def evaluate_answer(
    response_text: str | None, reference_answer: str, benchmark: Benchmark,
    *, timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> ComparisonResult:
    """Assess an explicit final answer against a separately parsed reference."""
    reference = parse_answer(reference_answer, benchmark, timeout_seconds=timeout_seconds)
    if reference.status != "parsed":
        return _parse_failure(reference, "reference")
    candidate = parse_candidate(response_text, benchmark, timeout_seconds=timeout_seconds)
    if candidate.status != "parsed":
        return _parse_failure(candidate, "candidate")
    return compare_to_reference(candidate, reference, timeout_seconds=timeout_seconds)


def compare_to_reference(
    candidate: ParsedAnswer, reference: ParsedAnswer, *, timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> ComparisonResult:
    """Grade already-parsed answers with the same policy as evaluate_answer."""
    if reference.status != "parsed":
        return _parse_failure(reference, "reference")
    if candidate.status != "parsed":
        return _parse_failure(candidate, "candidate")
    return _compare_parsed(reference, candidate, bidirectional=False, timeout_seconds=timeout_seconds)
