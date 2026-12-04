"""Structured response protocol and aggregation for the prompted process verifier."""

from decimal import Decimal, localcontext
from fractions import Fraction
from functools import total_ordering
import json
from math import prod
import re

POLICY = "process-json-v1"
CORRECTED_POLICY = "process-json-v2"
PROMPT = """Evaluate the reasoning process of the following proposed solution to a mathematical problem.

Identify its meaningful mathematical reasoning steps in their original order. Each step should represent a substantive inference, assumption, calculation, or conclusion.

Evaluate the local correctness of each step. Determine whether the operation or inference is mathematically valid given the preceding premises. Distinguish a newly introduced error from the propagation of an earlier error.

Identify unsupported assumptions, missing cases, invalid mathematical operations, and unjustified conclusions. Do not omit erroneous or questionable reasoning steps.

Assign each step an integer correctness score between 0 and 100:

- 0: Clearly incorrect or unjustified.
- 50: Substantial uncertainty about validity.
- 100: Clearly correct and justified.

Also assign a separate completeness score between 0 and 100, assessing whether the reasoning adequately addresses the original problem, covers necessary cases, and supports the proposed final answer.

You may independently check calculations or derive relevant results when necessary. Do not replace the proposed solution or provide a new final answer.

Keep step descriptions concise. Do not provide lengthy explanations or reproduce the complete solution.

Output only a JSON object in the following format:

{{
  "steps": [
    {{"step": 1, "description": "Brief description", "score": 100}},
    {{"step": 2, "description": "Brief description", "score": 50}}
  ],
  "completeness_score": 100
}}

The example values illustrate the output structure only.

Problem:
{question}

Proposed solution:
{candidate_solution}"""

AGGREGATIONS = ("min", "mean", "gmean", "product", "last", "min_c")
_FENCE = re.compile(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n```", re.DOTALL | re.IGNORECASE)
_MAX_DESCRIPTION = 240


class _DuplicateKey(ValueError):
    pass


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise _DuplicateKey(key)
        obj[key] = value
    return obj


def _reject_constant(value):
    raise ValueError(value)


def _score(value):
    return type(value) is int and 0 <= value <= 100


def _parse_process(content: str | None, finish_reason: str | None, *, corrected=False) -> dict:
    """Decode exactly one JSON object and expose fence normalization separately."""
    text = (content or "").strip()
    fence = _FENCE.fullmatch(text)
    result = {"score": None, "strict_protocol_compliant": False,
              "markdown_fence": bool(fence), "steps": None, "completeness_score": None}

    def failure(status):
        return {**result, "score_status": status}

    if finish_reason == "length":
        return failure("truncated")
    if not text:
        return failure("empty_response")
    try:
        obj = json.loads(fence[1] if fence else text, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    except _DuplicateKey:
        return failure("duplicate_json_key")
    except (ValueError, RecursionError):
        return failure("invalid_json")
    if not isinstance(obj, dict) or obj.keys() != {"steps", "completeness_score"}:
        return failure("invalid_schema")
    steps = obj["steps"]
    if not isinstance(steps, list) or not steps:
        return failure("invalid_steps")
    if not _score(obj["completeness_score"]):
        return failure("invalid_completeness")
    inferred = corrected and all(isinstance(step, dict) and "step" not in step for step in steps)
    keys = {"description", "score"} if inferred else {"step", "description", "score"}
    length_violation = False
    for index, step in enumerate(steps, 1):
        if not isinstance(step, dict) or step.keys() != keys:
            return failure("invalid_step_schema")
        if not inferred and (type(step["step"]) is not int or step["step"] != index):
            return failure("invalid_step_index")
        description = step["description"]
        if not isinstance(description, str) or not description.strip():
            return failure("invalid_description")
        if len(description.strip()) > _MAX_DESCRIPTION:
            if not corrected:
                return failure("invalid_description")
            length_violation = True
        if not _score(step["score"]):
            return failure("invalid_step_score")
    if inferred:
        steps = [{"step": index, **step} for index, step in enumerate(steps, 1)]
    return {**result, "score_status": "scored", "score": min(s["score"] for s in steps),
            "strict_protocol_compliant": fence is None and not inferred and not length_violation,
            "steps": steps, "completeness_score": obj["completeness_score"],
            "inferred_step_indices": inferred, "description_length_violation": length_violation}


def parse_process(content: str | None, finish_reason: str | None, *, policy=POLICY) -> dict:
    if policy not in (POLICY, CORRECTED_POLICY):
        raise ValueError(f"Unknown process extraction policy {policy}")
    original = _parse_process(content, finish_reason)
    corrected = _parse_process(content, finish_reason, corrected=True) if policy == CORRECTED_POLICY else original
    recovered = corrected["score_status"] == "scored"
    return {
        **corrected, "original_process_status": original["score_status"],
        "inferred_step_indices": corrected.get("inferred_step_indices", False),
        "description_length_violation": corrected.get("description_length_violation", False),
        **({
            "corrected_process_status": corrected["score_status"], "score_recoverable": recovered,
            "recovery_reasons": [reason for field, reason in (
                ("inferred_step_indices", "missing_step_indices"),
                ("description_length_violation", "description_length"),
            ) if corrected.get(field)],
        } if policy == CORRECTED_POLICY else {}),
    }


@total_ordering
class _Geometric:
    """Compare roots by integer cross-powers, including exact ties between different step counts."""

    def __init__(self, product: Fraction, count: int):
        self.product = product
        self.count = count

    def __eq__(self, other):
        return self.product ** other.count == other.product ** self.count

    def __lt__(self, other):
        return self.product ** other.count < other.product ** self.count

    def decimal(self):
        return _decimal(self.product) ** (Decimal(1) / self.count) if self.product else Decimal(0)


def aggregate_process(steps: list[dict], completeness: int) -> dict:
    values = [Fraction(step["score"], 100) for step in steps]
    product = prod(values)
    return {
        "min": min(values), "mean": sum(values) / len(values), "gmean": _Geometric(product, len(values)),
        "product": product, "last": values[-1], "min_c": min(min(values), Fraction(completeness, 100)),
    }


def _decimal(value):
    return Decimal(value.numerator) / value.denominator


def display_scores(scores):
    """Use JSON-compatible decimal strings so a tiny positive product remains distinct from zero."""
    with localcontext() as ctx:
        ctx.prec = 30
        return {key: str(value.decimal() if isinstance(value, _Geometric) else _decimal(value))
                for key, value in scores.items()}
