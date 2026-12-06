"""Extract and compare pilot answers, independently of generation and selection."""

import json
import math
import re
import subprocess
import sys
from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from threading import Lock
from time import perf_counter
from typing import Literal


Benchmark = Literal["gsm8k", "gsm-symbolic", "math", "aime"]
AnswerFormat = Literal["expression", "numeric_list", "increasing_numeric_list"]
DEFAULT_TIMEOUT_SECONDS = 15.0
OFFLINE_SYMBOLIC_TIMEOUTS = (DEFAULT_TIMEOUT_SECONDS, 30.0, 60.0)
_SYMBOLIC_SCOPE = ContextVar("symbolic_scope", default=None)
_MARKER = re.compile(r"\bFINAL_ANSWER\b", re.IGNORECASE)
_FINAL_LINE = re.compile(r"[ \t]*FINAL_ANSWER[ \t]*:(.*)")
_BOLD_LABEL = re.compile(r"\*\*FINAL_ANSWER[ \t]*:\*\*(.*)")
_DECIMAL = r"[+-]?(?:(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?|\.[0-9]+)"
_RATIONAL = re.compile(rf"({_DECIMAL})(?:\s*/\s*({_DECIMAL}))?")
_LATEX_FRACTION = re.compile(rf"([+-]?)\s*\\(?:dfrac|tfrac|frac)\s*{{\s*({_DECIMAL})\s*}}\s*{{\s*({_DECIMAL})\s*}}")
_LIST_NUMBER = r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)"
_NUMBER_LIST = re.compile(rf"{_LIST_NUMBER}(?:\s*,\s*{_LIST_NUMBER})+")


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
    value: Fraction | tuple[Fraction, ...] | str | None = None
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
    elif text.startswith(r"\(") and text.endswith(r"\)"):
        text = text[2:-2].strip()
    if not text or any(token in text for token in ("$", r"\(", r"\)", "\n", "\r")):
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
    last_line = text.rstrip().splitlines()[-1].strip(" \t")
    match = _BOLD_LABEL.fullmatch(last_line)
    if match is None:
        if last_line.startswith("**FINAL_ANSWER") and last_line.endswith("**") and not last_line[-3].isspace():
            last_line = last_line[2:-2]
        match = _FINAL_LINE.fullmatch(last_line)
    if match is None or match[1].lstrip().startswith((":", "：", "=")):
        return ExtractionResult("malformed_marker", reason="expected FINAL_ANSWER: at the start of the last nonblank line")
    answer = match[1].strip()
    if "**" in answer or answer.startswith("*") or answer.endswith("*"):
        return ExtractionResult("malformed_marker", reason="expected a matched Markdown bold label or full line")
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


def question_answer_format(question_text: str, benchmark: Benchmark) -> AnswerFormat:
    """Recognize explicit comma-list instructions using model-visible text only."""
    if benchmark == "math" and re.search(r"\b(?:separated\s+by\s+commas|comma[-\s]separated)\b", question_text, re.I):
        if re.search(r"\bin\s+increasing\s+order\b", question_text, re.I):
            return "increasing_numeric_list"
        return "numeric_list"
    return "expression"


def _parse_numeric_list(text: str, answer_format: AnswerFormat) -> tuple[Fraction, ...]:
    # Allow the final LaTeX separator used by the source, with no general prose normalization.
    text = re.sub(rf"\\text\{{\s*,\s*and\s*\}}\s*(?={_LIST_NUMBER}$)", ", ", text)
    if not _NUMBER_LIST.fullmatch(text):
        raise ValueError("expected comma-separated signed integers or finite decimals")
    if re.search(r"(?<![0-9.])[0-9]{1,3},[0-9]{3}(?![0-9])", text):
        raise ValueError("ambiguous thousands separator; put a space after each list comma")
    values = tuple(Fraction(item.strip()) for item in text.split(","))
    if answer_format == "increasing_numeric_list":
        if any(left >= right for left, right in zip(values, values[1:])):
            raise ValueError("expected a strictly increasing list")
        return values
    return tuple(sorted(values))


class SymbolicEvaluation:
    """One offline snapshot's worker policy, definitive cache, and attempt diagnostics."""

    def __init__(self, timeouts=OFFLINE_SYMBOLIC_TIMEOUTS):
        self.timeouts = tuple(timeouts)
        if (not 1 <= len(self.timeouts) <= 3 or any(not math.isfinite(t) or t <= 0 for t in self.timeouts)
                or any(a >= b for a, b in zip(self.timeouts, self.timeouts[1:]))):
            raise ValueError("Supply one to three positive finite, strictly increasing symbolic timeouts")
        self.attempts = []
        self._resolved = {}
        self._requests = Counter()
        self._final = Counter()
        self._lock = Lock()

    @contextmanager
    def activate(self, question_id=None):
        token = _SYMBOLIC_SCOPE.set((self, question_id))
        try:
            yield
        finally:
            _SYMBOLIC_SCOPE.reset(token)

    def run(self, payload, operation, timeouts, question_id):
        # Payload contains the ordered normalized inputs and comparison direction.
        # The worker and all mathematical settings are fixed within a snapshot.
        with self._lock:
            self._requests[operation] += 1
            if payload in self._resolved:
                self._requests["cache_hits"] += 1
                return self._resolved[payload]
        fingerprint = sha256(payload.encode()).hexdigest()
        for number, timeout in enumerate(timeouts, 1):
            started = perf_counter()
            result = _math_attempt(payload, timeout)
            elapsed = perf_counter() - started
            status = result["status"]
            retryable = status == "timeout" or result.get("failure_kind") == "worker_temporarily_unavailable"
            last = not retryable or number == len(timeouts)
            attempt = {
                "operation": operation, "question_id": question_id, "input_sha256": fingerprint,
                "attempt": number, "timeout_seconds": timeout, "elapsed_seconds": elapsed,
                "worker_compute_seconds": result.get("compute_seconds"), "status": status,
                "failure_kind": result.get("failure_kind"),
                "timeout_reason": result["reason"] if status == "timeout" else None,
                "final": last, "unresolved": last and status in ("timeout", "evaluator_error"),
            }
            with self._lock:
                self.attempts.append(attempt)
                if last:
                    self._final[status] += 1
                    if status in ("parsed", "invalid", "equivalent", "different"):
                        self._resolved[payload] = result
            if last:
                return result

    def provenance(self):
        return {
            "policy": "bounded-symbolic-v1", "timeouts_seconds": self.timeouts,
            "retryable": ["timeout", "worker_temporarily_unavailable"],
            "cache": "evaluation-local definitive outcomes keyed by ordered normalized worker input and direction",
            "requests": dict(self._requests), "final_worker_calls_by_status": dict(self._final),
            "attempt_count": len(self.attempts), "retry_count": sum(a["attempt"] > 1 for a in self.attempts),
            "unresolved_count": sum(a["unresolved"] for a in self.attempts),
        }


def _math_attempt(payload: str, timeout_seconds: float) -> dict:
    try:
        # run() kills and waits for the direct child after a communicate timeout.
        # The symbolic worker starts no subprocesses of its own.
        process = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "tts._math_worker"],
            input=payload,
            capture_output=True, encoding="utf-8", errors="replace", timeout=timeout_seconds,
            check=False,
        )
        if process.returncode != 0:
            return {"status": "evaluator_error", "failure_kind": "worker_exit",
                    "reason": f"Math worker exited with code {process.returncode}: {process.stderr.strip()[-500:]}"}
        result = json.loads(process.stdout)
        if not isinstance(result, dict) or result.get("status") not in (
            "parsed", "invalid", "equivalent", "different", "evaluator_error",
        ):
            raise ValueError("invalid symbolic worker response")
        if result["status"] == "evaluator_error":
            result["failure_kind"] = "worker_evaluation"
        return result
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "failure_kind": "timeout", "reason": f"Math worker exceeded {timeout_seconds:g} seconds"}
    except BlockingIOError as error:
        return {"status": "evaluator_error", "failure_kind": "worker_temporarily_unavailable", "reason": str(error)}
    except (OSError, ValueError) as error:
        return {"status": "evaluator_error", "failure_kind": "worker_transport", "reason": f"{type(error).__name__}: {error}"}


def _run_math(timeout_seconds: float | None, *answers: str, bidirectional: bool = False) -> dict:
    if timeout_seconds is not None and (not math.isfinite(timeout_seconds) or timeout_seconds <= 0):
        raise ValueError("timeout_seconds must be finite and positive")
    payload = json.dumps({"answers": answers, "bidirectional": bidirectional})
    scope = _SYMBOLIC_SCOPE.get()
    if scope is None:
        if timeout_seconds is not None:
            return _math_attempt(payload, timeout_seconds)
        session, question_id = SymbolicEvaluation(), None
    else:
        session, question_id = scope
    operation = "parse" if len(answers) == 1 else "group" if bidirectional else "grade"
    timeouts = session.timeouts if timeout_seconds is None else (timeout_seconds,)
    return session.run(payload, operation, timeouts, question_id)


def parse_answer(text: str, benchmark: Benchmark, *, answer_format: AnswerFormat = "expression",
                 timeout_seconds: float | None = None) -> ParsedAnswer:
    """Parse an isolated answer, including a reference, without extracting from prose."""
    if benchmark not in ("gsm8k", "gsm-symbolic", "math", "aime"):
        raise ValueError(f"unsupported benchmark: {benchmark}")
    if len(text) > 4096:
        return ParsedAnswer(benchmark, "invalid", text, reason="answer exceeds 4096 characters")
    try:
        body = _unwrap_latex(text)
        if benchmark == "math" and answer_format != "expression":
            return ParsedAnswer(benchmark, "parsed", text, _parse_numeric_list(body, answer_format))
        if benchmark != "math":
            if benchmark == "aime" and "," in body:
                raise ValueError("AIME requires one answer without commas")
            value = _parse_rational(body)
            if benchmark == "aime" and (value.denominator != 1 or not 0 <= value <= 999):
                raise ValueError("AIME requires an integer between 0 and 999")
            return ParsedAnswer(benchmark, "parsed", text, value)
    except (ValueError, ZeroDivisionError) as error:
        return ParsedAnswer(benchmark, "invalid", text, reason=str(error))

    result = _run_math(timeout_seconds, body)
    status = result["status"]
    return ParsedAnswer(benchmark, status, text, body if status == "parsed" else None, result.get("reason"))


def parse_candidate(response_text: str | None, benchmark: Benchmark, *, answer_format: AnswerFormat = "expression",
                    timeout_seconds: float | None = None) -> ParsedAnswer:
    extracted = extract_final_answer(response_text, benchmark)
    if extracted.answer_text is None or extracted.status != "extracted":
        return ParsedAnswer(benchmark, "invalid", extracted.answer_text, reason=f"{extracted.status}: {extracted.reason}")
    return parse_answer(extracted.answer_text, benchmark, answer_format=answer_format, timeout_seconds=timeout_seconds)


def _parse_failure(answer: ParsedAnswer, stage: Literal["candidate", "reference"]) -> ComparisonResult:
    if answer.status == "invalid":
        status = "invalid_reference" if stage == "reference" else "invalid_candidate"
    else:
        status = answer.status
    return ComparisonResult(status, stage, answer.reason)


def _compare_parsed(
    left: ParsedAnswer, right: ParsedAnswer, *, bidirectional: bool, timeout_seconds: float | None,
) -> ComparisonResult:
    if left.benchmark != right.benchmark:
        raise ValueError("answers must belong to the same benchmark")
    if left.benchmark != "math" or isinstance(left.value, tuple) or isinstance(right.value, tuple):
        return ComparisonResult("equivalent" if left.value == right.value else "different")
    # Keep symbolic objects in the isolated process. Reparse the validated LaTeX for comparison.
    assert isinstance(left.value, str) and isinstance(right.value, str)
    result = _run_math(timeout_seconds, left.value, right.value, bidirectional=bidirectional)
    return ComparisonResult(result["status"], reason=result.get("reason"))


def compare_candidates(
    left: ParsedAnswer, right: ParsedAnswer, *, timeout_seconds: float | None = None,
) -> ComparisonResult:
    """Require agreement in both directions for symbolic candidate comparison."""
    for answer in (left, right):
        if answer.status != "parsed":
            return _parse_failure(answer, "candidate")
    return _compare_parsed(left, right, bidirectional=True, timeout_seconds=timeout_seconds)


def evaluate_answer(
    response_text: str | None, reference_answer: str, benchmark: Benchmark,
    *, answer_format: AnswerFormat = "expression", timeout_seconds: float | None = None,
) -> ComparisonResult:
    """Assess an explicit final answer against a separately parsed reference."""
    reference = parse_answer(reference_answer, benchmark, answer_format=answer_format, timeout_seconds=timeout_seconds)
    if reference.status != "parsed":
        return _parse_failure(reference, "reference")
    candidate = parse_candidate(response_text, benchmark, answer_format=answer_format, timeout_seconds=timeout_seconds)
    if candidate.status != "parsed":
        return _parse_failure(candidate, "candidate")
    return compare_to_reference(candidate, reference, timeout_seconds=timeout_seconds)


def compare_to_reference(
    candidate: ParsedAnswer, reference: ParsedAnswer, *, timeout_seconds: float | None = None,
) -> ComparisonResult:
    """Grade already-parsed answers with the same policy as evaluate_answer."""
    if reference.status != "parsed":
        return _parse_failure(reference, "reference")
    if candidate.status != "parsed":
        return _parse_failure(candidate, "candidate")
    return _compare_parsed(reference, candidate, bidirectional=False, timeout_seconds=timeout_seconds)
