"""Asynchronous, attempt-logged DeepSeek Chat Completions."""

import asyncio
import math
import os
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass, fields, is_dataclass, replace
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from json import JSONDecodeError
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import uuid4

from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APIError,
    APIStatusError,
    APITimeoutError,
    AsyncOpenAI,
    DefaultAsyncHttpxClient,
)

from .jsonl import JSONLWriter
from .request_schema import (
    AttemptError,
    CompletionRequest,
    CompletionResult,
    ProviderResponse,
    RequestAttempt,
    RequestParameters,
)


_DEEPSEEK_BASE_URL = "https://api.deepseek.com"
_OFFICIAL_BASE_URLS = (
    _DEEPSEEK_BASE_URL, f"{_DEEPSEEK_BASE_URL}/", f"{_DEEPSEEK_BASE_URL}/v1", f"{_DEEPSEEK_BASE_URL}/v1/",
)
_NO_RESPONSE = object()


@dataclass(frozen=True)
class RetryPolicy:
    max_retries: int = 2
    initial_backoff_seconds: float = 0.5
    max_backoff_seconds: float = 8.0

    def __post_init__(self) -> None:
        if type(self.max_retries) is not int or self.max_retries < 0:
            raise ValueError("max_retries must be a nonnegative integer")
        if not (
            0 <= self.initial_backoff_seconds <= self.max_backoff_seconds
            and math.isfinite(self.max_backoff_seconds)
        ):
            raise ValueError("backoff requires finite 0 <= initial <= maximum")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _retry_after(value: str | None, now: datetime) -> float | None:
    if value is None:
        return None
    try:
        seconds = float(value)
    except ValueError:
        try:
            when = parsedate_to_datetime(value)
            seconds = (when.replace(tzinfo=when.tzinfo or timezone.utc) - now).total_seconds()
        except (ValueError, TypeError, OverflowError):
            return None
    return max(0.0, seconds) if math.isfinite(seconds) else None


def _response_body(response: Any) -> Any:
    try:
        return response.json()
    except ValueError:
        return response.text


def _http_failure(error: APIStatusError, now: datetime) -> tuple[Any, AttemptError]:
    raw = _response_body(error.response)
    envelope = raw if isinstance(raw, dict) else {}
    inner = envelope.get("error")
    details = inner if isinstance(inner, dict) else envelope
    permanent_codes = {
        "insufficient_balance", "insufficient_quota", "billing_hard_limit_reached",
        "invalid_api_key", "invalid_request_error", "invalid_parameter",
    }
    permanent = any(
        isinstance(details.get(key), str) and details[key] in permanent_codes
        for key in ("code", "type")
    )
    status = error.status_code
    retryable = not permanent and status in (408, 429, 500, 502, 503, 504)
    hint = _retry_after(error.response.headers.get("Retry-After"), now) if retryable else None
    return raw, AttemptError("http", status, retryable, hint)


def _completion_error(raw: Any) -> AttemptError | None:
    if not isinstance(raw, dict):
        return AttemptError("invalid_response")
    if raw.get("error") is not None:
        return AttemptError("provider")
    choices = raw.get("choices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        return AttemptError("invalid_response")
    choice = choices[0]
    message = choice.get("message")
    reason = choice.get("finish_reason")
    if not (
        isinstance(message, dict)
        and "content" in message
        and (message["content"] is None or isinstance(message["content"], str))
        and isinstance(reason, str) and reason.strip()
    ):
        return AttemptError("invalid_response")
    return None


def _redact(value: Any, secret: str | None) -> Any:
    if isinstance(value, str):
        return value.replace(secret, "[REDACTED]") if secret else value
    if isinstance(value, tuple):
        return tuple(_redact(item, secret) for item in value)
    if isinstance(value, list):
        return [_redact(item, secret) for item in value]
    if isinstance(value, dict):
        return {
            _redact(key, secret): (
                "[REDACTED]" if key.lower().replace("_", "-") in {
                    "authorization", "proxy-authorization", "api-key", "x-api-key", "deepseek-api-key",
                }
                else _redact(item, secret)
            )
            for key, item in value.items()
        }
    if is_dataclass(value) and not isinstance(value, type):
        return replace(value, **{
            field.name: _redact(getattr(value, field.name), secret) for field in fields(value)
        })
    return value


class DeepSeekClient:
    """Issue one text completion per request and append a record for each attempt.

    Construct the real client from the repository root. An injected async
    `send(**kwargs)` returns decoded provider JSON and bypasses SDK construction
    and credential loading. It may raise the same API errors as the SDK.
    """

    def __init__(
        self,
        writer: JSONLWriter,
        *,
        base_url: str = _DEEPSEEK_BASE_URL,
        model: str = "deepseek-flash",
        temperature: float | None = None,
        max_tokens: int | None = None,
        timeout_seconds: float = 60.0,
        max_concurrency: int = 1,
        retry: RetryPolicy = RetryPolicy(),
        load_env_file: bool = False,
        send: Callable[..., Awaitable[Any]] | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = monotonic,
        utcnow: Callable[[], datetime] = _utcnow,
    ) -> None:
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be finite and positive")
        if type(max_concurrency) is not int or max_concurrency < 1:
            raise ValueError("max_concurrency must be a positive integer")
        if temperature is not None and not math.isfinite(temperature):
            raise ValueError("temperature must be finite")
        if max_tokens is not None and (type(max_tokens) is not int or max_tokens < 1):
            raise ValueError("max_tokens must be a positive integer")
        if send is None and base_url not in _OFFICIAL_BASE_URLS:
            raise ValueError("Real requests require an official DeepSeek HTTPS base URL")

        self.parameters = RequestParameters(
            model, temperature, max_tokens, timeout_seconds, max_concurrency,
            retry.max_retries, retry.initial_backoff_seconds, retry.max_backoff_seconds, base_url,
        )
        self.retry = retry
        self._writer = writer
        self._slots = asyncio.Semaphore(max_concurrency)
        self._sleep = sleep
        self._clock = clock
        self._utcnow = utcnow
        self._sdk: AsyncOpenAI | None = None
        self._secret: str | None = None

        if send is None:
            artifacts = Path.cwd() / "artifacts"
            if not writer.path.is_relative_to(artifacts) or writer.path == artifacts:
                raise ValueError("Real request logs must be under the repository's artifacts directory")
            if load_env_file:
                load_dotenv(dotenv_path=Path.cwd() / ".env", override=False)
            self._secret = os.getenv("DEEPSEEK_API_KEY")
            if not self._secret:
                raise ValueError("Set DEEPSEEK_API_KEY to use the DeepSeek client")
            self._sdk = AsyncOpenAI(
                api_key=self._secret, base_url=base_url, max_retries=0, timeout=timeout_seconds,
                http_client=DefaultAsyncHttpxClient(follow_redirects=False),
            )
            send = self._send_sdk
        self._send = send

    async def __aenter__(self) -> "DeepSeekClient":
        return self

    async def __aexit__(self, *exc_info: Any) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._sdk is not None:
            await self._sdk.close()

    async def _send_sdk(self, **kwargs: Any) -> Any:
        assert self._sdk is not None
        response = await self._sdk.chat.completions.with_raw_response.create(**kwargs)
        return _response_body(response.http_response)

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        """Return every attempt, including terminal provider failures."""
        self._writer.prepare()
        kwargs: dict[str, Any] = {
            "model": self.parameters.model,
            "messages": [asdict(message) for message in request.messages],
            "stream": False,
            "extra_body": {"thinking": {"type": "disabled"}},
        }
        if self.parameters.temperature is not None:
            kwargs["temperature"] = self.parameters.temperature
        if self.parameters.max_tokens is not None:
            kwargs["max_tokens"] = self.parameters.max_tokens

        logged_request = _redact(request, self._secret) if self._secret else request
        logged_parameters = _redact(self.parameters, self._secret) if self._secret else self.parameters
        request_start = self._clock()
        request_started_at = self._utcnow().isoformat()
        attempts = []
        backoff = self.retry.initial_backoff_seconds

        for number in range(1, self.retry.max_retries + 2):
            queued_at = self._clock()
            async with self._slots:
                attempt_id = uuid4().hex
                started_at = self._utcnow().isoformat()
                start = self._clock()
                error = None
                raw = _NO_RESPONSE
                cancellation = None
                try:
                    raw = await self._send(**kwargs)
                except asyncio.CancelledError as exc:
                    cancellation = exc
                    error = AttemptError("cancelled")
                except APITimeoutError:
                    error = AttemptError("timeout", retryable=True)
                except APIConnectionError:
                    error = AttemptError("connection", retryable=True)
                except APIStatusError as exc:
                    error = exc
                except APIError as exc:
                    error = AttemptError("sdk")
                    if exc.body is not None:
                        raw = exc.body
                except (JSONDecodeError, UnicodeDecodeError):
                    error = AttemptError("invalid_response")
                end = self._clock()
                finished_at = self._utcnow()
            if isinstance(error, APIStatusError):
                raw, error = _http_failure(error, finished_at)
            if error is None:
                error = _completion_error(raw)
            response = None
            if raw is not _NO_RESPONSE:
                response = ProviderResponse.from_provider(_redact(raw, self._secret))
            retry_delay = None
            if error is not None and error.retryable and number <= self.retry.max_retries:
                retry_delay = max(backoff, error.retry_after_seconds or 0.0)
            status = "cancelled" if cancellation is not None else "error" if error is not None else "success"
            attempt = RequestAttempt(
                request=logged_request,
                parameters=logged_parameters,
                attempt_id=attempt_id,
                attempt_number=number,
                request_started_at_utc=request_started_at,
                attempt_started_at_utc=started_at,
                attempt_finished_at_utc=finished_at.isoformat(),
                queue_wait_seconds=start - queued_at,
                attempt_duration_seconds=end - start,
                status=status,
                response=response,
                error=error,
                retry_delay_seconds=retry_delay,
                logical_latency_seconds=end - request_start if retry_delay is None else None,
            )
            self._writer.write(asdict(attempt))
            attempts.append(attempt)
            if cancellation is not None:
                raise cancellation
            if retry_delay is None:
                return CompletionResult(tuple(attempts))
            await self._sleep(retry_delay)
            backoff = min(backoff * 2, self.retry.max_backoff_seconds)

        raise AssertionError("retry loop ended without a terminal attempt")
