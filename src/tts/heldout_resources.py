"""Held-out resource controls, standardized costs, and deterministic latency simulation."""

import math
from collections import defaultdict
from decimal import Decimal
from heapq import heappop, heappush
from statistics import mean, median

from .jsonl import iter_jsonl
from .pilot_metrics import generation_metrics

TARIFF = {"version": "reference-off-peak-v1", "currency": "USD", "unit_tokens": 1_000_000,
          "cached_input": "0.003", "uncached_input": "0.15", "output": "0.60",
          "provider_verified": False}
TOKEN_FIELDS = {"cached_input": "prompt_cache_hit_tokens", "uncached_input": "prompt_cache_miss_tokens",
                "output": "completion_tokens"}


def known_cost(attempt):
    usage = (attempt.get("response") or {}).get("usage") or {}
    return sum((Decimal(TARIFF[label]) * (usage.get(field) or 0) for label, field in TOKEN_FIELDS.items()),
               Decimal(0)) / TARIFF["unit_tokens"]


class MeteredWriter:
    def __init__(self, writer, budget):
        self.writer, self.budget, self.path = writer, budget, writer.path

    def prepare(self):
        self.writer.prepare()

    def write(self, attempt):
        self.writer.write(attempt)
        self.budget.cost += known_cost(attempt)


class Budget:
    """Gate logical reservations before dispatch using the shared experiment journals."""

    def __init__(self, journals, attempts_per_request, logical_limit, attempt_limit, usd_limit):
        if any(v is not None and (type(v) is not int or v < 0) for v in (logical_limit, attempt_limit)):
            raise ValueError("Request and attempt reservation limits must be nonnegative integers")
        self.usd_limit = None if usd_limit is None else Decimal(str(usd_limit))
        if self.usd_limit is not None and (not self.usd_limit.is_finite() or self.usd_limit < 0):
            raise ValueError("Standardized cost stop must be finite and nonnegative")
        self.attempts_per_request = attempts_per_request
        self.logical_limit, self.attempt_limit = logical_limit, attempt_limit
        self.request_count = self.attempt_reservations = self.admitted = 0
        self.cost = Decimal(0)
        self.stop_reason = None
        for _, _, path in journals:
            count = sum(1 for _ in iter_jsonl(path / "dispatch.jsonl"))
            self.request_count += count
            self.attempt_reservations += count * attempts_per_request
            self.cost += sum((known_cost(a) for a in iter_jsonl(path / "requests.jsonl")), Decimal(0))

    def admit(self):
        if self.logical_limit is not None and self.request_count >= self.logical_limit:
            self.stop_reason = "logical_request_cap"
        elif self.attempt_limit is not None and self.attempt_reservations + self.attempts_per_request > self.attempt_limit:
            self.stop_reason = "worst_case_attempt_reservation_cap"
        elif self.usd_limit is not None and self.cost >= self.usd_limit:
            self.stop_reason = "known_standardized_cost_stop"
        if self.stop_reason is not None:
            return False
        self.admitted += 1
        self.request_count += 1
        self.attempt_reservations += self.attempts_per_request
        return True

    def factory(self, client_factory):
        def create(writer, **options):
            return client_factory(MeteredWriter(writer, self), **options)

        return create

    def status(self):
        return {"admitted_this_invocation": self.admitted, "total_logical_reservations": self.request_count,
                "total_worst_case_attempt_reservations": self.attempt_reservations,
                "known_standardized_usd": str(self.cost), "budget_stop_reason": self.stop_reason,
                "logical_limit": self.logical_limit, "attempt_reservation_limit": self.attempt_limit,
                "known_cost_limit_usd": None if self.usd_limit is None else str(self.usd_limit)}


def summarize_resources(rows, attempts, *, dispatched):
    metrics = generation_metrics(rows, attempts)
    ids_with_attempt = {a["request"]["request_id"] for a in attempts}
    metrics.update(dispatched_logical_requests=len(dispatched), logical_requests_with_attempt=len(ids_with_attempt),
                   reserved_requests_without_known_attempt=len(dispatched - ids_with_attempt),
                   known_standardized_usd=float(sum((known_cost(a) for a in attempts), Decimal(0))))
    return metrics


def schedule(jobs, concurrency=5):
    """List-schedule a DAG. On equal readiness, take the lowest declared job index."""
    if type(concurrency) is not int or concurrency < 1:
        raise ValueError("Concurrency must be positive")
    children = defaultdict(list)
    ready = []
    for index, (duration, parent) in enumerate(jobs):
        if parent is None:
            heappush(ready, (0.0, index))
        elif not 0 <= parent < index:
            raise ValueError("Parent must precede its dependent job")
        else:
            children[parent].append(index)
        if duration is None:
            return None
        if not math.isfinite(duration) or duration < 0:
            raise ValueError("Recorded request duration is invalid")
    workers = [0.0] * concurrency
    while ready:
        released, index = heappop(ready)
        finished = max(released, heappop(workers)) + jobs[index][0]
        heappush(workers, finished)
        for child in children[index]:
            heappush(ready, (finished, child))
    return max(workers)


def latency_summary(values):
    known = sorted(value for value in values if value is not None)
    return {"questions": len(values), "known_questions": len(known),
            "mean_seconds": mean(known) if known else None, "median_seconds": median(known) if known else None,
            "p95_seconds": known[math.ceil(len(known) * .95) - 1] if known else None}
