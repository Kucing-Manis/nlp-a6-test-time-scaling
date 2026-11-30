"""Data recorded for independent Chat Completions requests."""

from dataclasses import dataclass, field
from typing import Any, Literal
from uuid import uuid4


@dataclass(frozen=True)
class Message:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class CompletionRequest:
    messages: tuple[Message, ...]
    run_id: str
    question_id: str
    config_id: str
    purpose: str
    candidate_id: str | None = None
    request_id: str = field(default_factory=lambda: uuid4().hex)


@dataclass(frozen=True)
class RequestParameters:
    model: str
    temperature: float | None
    max_tokens: int | None
    timeout_seconds: float
    max_concurrency: int
    max_retries: int
    initial_backoff_seconds: float
    max_backoff_seconds: float
    base_url: str = "https://api.deepseek.com"
    thinking_enabled: bool = False
    stream: bool = False
    completions: int = 1


@dataclass(frozen=True)
class TokenUsage:
    prompt_tokens: int | None
    prompt_cache_hit_tokens: int | None
    prompt_cache_miss_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    completion_tokens_details: dict[str, Any] | None
    raw: Any
    issues: tuple[str, ...]

    @classmethod
    def from_provider(cls, raw: Any) -> "TokenUsage | None":
        if raw is None:
            return None
        if not isinstance(raw, dict):
            return cls(None, None, None, None, None, None, raw, ("usage is not an object",))

        issues = []

        def count(name: str) -> int | None:
            value = raw.get(name)
            if value is None or (type(value) is int and value >= 0):
                return value
            issues.append(f"{name} is not a nonnegative integer")
            return None

        prompt = count("prompt_tokens")
        hit = count("prompt_cache_hit_tokens")
        miss = count("prompt_cache_miss_tokens")
        completion = count("completion_tokens")
        total = count("total_tokens")
        if None not in (prompt, hit, miss) and hit + miss != prompt:
            issues.append("cache hit plus miss differs from prompt_tokens")
        if None not in (prompt, completion, total) and prompt + completion != total:
            issues.append("prompt plus completion differs from total_tokens")
        prompt_details = raw.get("prompt_tokens_details")
        if isinstance(prompt_details, dict):
            cached = prompt_details.get("cached_tokens")
            if cached is not None and (type(cached) is not int or cached < 0):
                issues.append("cached_tokens is not a nonnegative integer")
            elif cached is not None and hit is not None and cached != hit:
                issues.append("cached_tokens differs from prompt_cache_hit_tokens")
        details = raw.get("completion_tokens_details")
        if details is not None and not isinstance(details, dict):
            issues.append("completion_tokens_details is not an object")
            details = None
        if details is not None:
            for name in ("reasoning_tokens", "safety_tokens"):
                value = details.get(name)
                if value is None:
                    continue
                if type(value) is not int or value < 0:
                    issues.append(f"{name} is not a nonnegative integer")
                elif completion is not None and value > completion:
                    issues.append(f"{name} exceeds completion_tokens")
        return cls(prompt, hit, miss, completion, total, details, raw, tuple(issues))


@dataclass(frozen=True)
class ProviderResponse:
    raw: Any
    content: str | None
    model: str | None
    provider_response_id: str | None
    finish_reason: str | None
    usage: TokenUsage | None

    @classmethod
    def from_provider(cls, raw: Any) -> "ProviderResponse":
        body = raw if isinstance(raw, dict) else {}
        choices = body.get("choices")
        first = choices[0] if isinstance(choices, list) and choices else None
        choice = first if isinstance(first, dict) else {}
        message = choice.get("message")

        def string(value: Any) -> str | None:
            return value if isinstance(value, str) else None

        # Error responses can report usage at the top level or inside the error.
        usage = body.get("usage")
        if usage is None and isinstance(body.get("error"), dict):
            usage = body["error"].get("usage")
        return cls(
            raw, string(message.get("content")) if isinstance(message, dict) else None,
            string(body.get("model")), string(body.get("id")),
            string(choice.get("finish_reason")), TokenUsage.from_provider(usage),
        )


@dataclass(frozen=True)
class AttemptError:
    kind: Literal["timeout", "connection", "http", "sdk", "invalid_response", "provider", "cancelled"]
    http_status: int | None = None
    retryable: bool = False
    retry_after_seconds: float | None = None


@dataclass(frozen=True)
class RequestAttempt:
    request: CompletionRequest
    parameters: RequestParameters
    attempt_id: str
    attempt_number: int
    request_started_at_utc: str
    attempt_started_at_utc: str
    attempt_finished_at_utc: str
    queue_wait_seconds: float
    attempt_duration_seconds: float
    status: Literal["success", "error", "cancelled"]
    response: ProviderResponse | None
    error: AttemptError | None
    retry_delay_seconds: float | None
    logical_latency_seconds: float | None


@dataclass(frozen=True)
class CompletionResult:
    attempts: tuple[RequestAttempt, ...]

    @property
    def final_attempt(self) -> RequestAttempt:
        return self.attempts[-1]

    @property
    def request_id(self) -> str:
        return self.final_attempt.request.request_id

    @property
    def logical_latency_seconds(self) -> float:
        duration = self.final_attempt.logical_latency_seconds
        assert duration is not None
        return duration
