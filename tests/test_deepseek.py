import asyncio
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from json import JSONDecodeError
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from openai import APIConnectionError, APIStatusError, APITimeoutError

from tts import deepseek
from tts.deepseek import DeepSeekClient, RetryPolicy
from tts.jsonl import JSONLError, JSONLWriter, iter_jsonl
from tts.request_schema import CompletionRequest, Message


SYNTHETIC_SECRET = "synthetic-test-credential"


@pytest.fixture
def mocked_sdk(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DEEPSEEK_API_KEY", SYNTHETIC_SECRET)
    monkeypatch.setattr(deepseek, "load_dotenv", Mock(side_effect=AssertionError))
    create = AsyncMock(return_value=SimpleNamespace(http_response=Mock(json=response)))
    sdk = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(with_raw_response=SimpleNamespace(create=create))),
        close=AsyncMock(),
    )
    factory = Mock(return_value=sdk)
    http_factory = Mock()
    monkeypatch.setattr(deepseek, "AsyncOpenAI", factory)
    monkeypatch.setattr(deepseek, "DefaultAsyncHttpxClient", http_factory)
    return factory, http_factory, sdk, create


def request():
    return CompletionRequest(
        (Message("user", "Synthetic question"),), "run-1", "q-1", "config-1", "generation",
        candidate_id="candidate-1",
    )


def response(content="4", reason="stop", **fields):
    return {
        "id": "provider-1", "model": "flash-version",
        "choices": [{"message": {"content": content}, "finish_reason": reason}],
        **fields,
    }


def http_failure(status, body=None, retry_after=None):
    headers = {"Retry-After": retry_after} if retry_after is not None else {}
    http = Mock(
        status_code=status, headers=headers, request=SimpleNamespace(headers={}),
        history=(), next_request=None,
    )
    http.json.return_value = body
    return APIStatusError("untrusted error text", response=http, body=body)


def test_completion_parameters_and_usage(tmp_path, monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setattr(deepseek, "load_dotenv", Mock(side_effect=AssertionError))
    raw = response(usage={
        "prompt_tokens": 12, "prompt_cache_hit_tokens": 7, "prompt_cache_miss_tokens": 5,
        "completion_tokens": 6, "total_tokens": 18,
        "completion_tokens_details": {"reasoning_tokens": 2, "safety_tokens": 1},
        "provider_extension": {"future": 1},
    })
    send = AsyncMock(return_value=raw)
    writer = JSONLWriter(tmp_path / "requests.jsonl")
    client = DeepSeekClient(
        writer, send=send, base_url="http://offline.invalid/custom", load_env_file=True,
        temperature=0.7, max_tokens=100,
    )
    logical = request()
    result = asyncio.run(client.complete(logical))
    attempt = result.final_attempt
    assert result.request_id == logical.request_id
    send.assert_awaited_once_with(
        model="deepseek-flash", messages=[{"role": "user", "content": "Synthetic question"}],
        stream=False, extra_body={"thinking": {"type": "disabled"}},
        temperature=0.7, max_tokens=100,
    )
    assert attempt.status == "success"
    assert attempt.response.raw == raw
    assert attempt.response.content == "4"
    assert attempt.response.model == "flash-version"
    assert attempt.response.provider_response_id == "provider-1"
    assert attempt.response.finish_reason == "stop"
    assert attempt.response.usage.issues == ()
    assert attempt.response.usage.completion_tokens == 6
    assert attempt.response.usage.total_tokens == 18
    record, = iter_jsonl(writer.path)
    assert record["response"]["usage"]["raw"]["provider_extension"] == {"future": 1}
    assert record["response"]["usage"]["completion_tokens_details"]["safety_tokens"] == 1
    assert record["response"]["usage"]["prompt_cache_hit_tokens"] == 7
    assert record["response"]["usage"]["prompt_cache_miss_tokens"] == 5
    assert record["request"]["candidate_id"] == "candidate-1"
    assert record["parameters"]["base_url"] == "http://offline.invalid/custom"


@pytest.mark.parametrize("raw", [
    response(content=None),
    response(content=""),
    response(content="   "),
    response(content="no parseable answer"),
    response(content="partial", reason="length"),
])
def test_returned_invalid_empty_or_truncated_content_is_never_retried(tmp_path, raw):
    raw = {**raw, "usage": {"completion_tokens": 3}}
    send = AsyncMock(return_value=raw)
    writer = JSONLWriter(tmp_path / "attempts.jsonl")
    result = asyncio.run(DeepSeekClient(writer, send=send).complete(request()))
    choice, = raw["choices"]
    assert send.await_count == 1
    assert result.final_attempt.status == "success"
    assert result.final_attempt.error is None
    assert result.final_attempt.response.raw == raw
    assert result.final_attempt.response.content == choice["message"]["content"]
    assert result.final_attempt.response.finish_reason == choice["finish_reason"]
    assert result.final_attempt.response.usage.completion_tokens == 3
    record, = iter_jsonl(writer.path)
    assert record["response"]["raw"] == raw


@pytest.mark.parametrize(("raw", "kind", "usage"), [
    (None, "invalid_response", None),
    ([], "invalid_response", None),
    ({"usage": {"completion_tokens": 2}}, "invalid_response", 2),
    ({"choices": []}, "invalid_response", None),
    ({"choices": {}}, "invalid_response", None),
    ({"choices": [None]}, "invalid_response", None),
    ({"choices": [1, 2]}, "invalid_response", None),
    ({"choices": [{"finish_reason": "stop"}]}, "invalid_response", None),
    ({"choices": [{"message": {}, "finish_reason": "stop"}]}, "invalid_response", None),
    (response(content={"text": "4"}), "invalid_response", None),
    (response(reason=None), "invalid_response", None),
    (response(reason=" "), "invalid_response", None),
    ({"error": {"type": "api_error"}, "usage": {"completion_tokens": 5}}, "provider", 5),
    (response(error={"usage": {"completion_tokens": 6}}), "provider", 6),
])
def test_bad_envelopes_are_terminal_and_preserve_payload(tmp_path, raw, kind, usage):
    send = AsyncMock(return_value=raw)
    writer = JSONLWriter(tmp_path / "attempts.jsonl")
    result = asyncio.run(DeepSeekClient(writer, send=send).complete(request()))
    attempt = result.final_attempt
    send.assert_awaited_once()
    assert attempt.status == "error"
    assert attempt.error.kind == kind
    assert attempt.error.retryable is False
    assert attempt.retry_delay_seconds is None
    assert attempt.response.raw == raw
    if usage is None:
        assert attempt.response.usage is None
    else:
        assert attempt.response.usage.completion_tokens == usage
    record, = iter_jsonl(writer.path)
    assert record["status"] == "error"
    assert record["response"]["raw"] == raw


def test_partial_and_inconsistent_usage(tmp_path):
    raw = response(usage={
        "prompt_tokens": 8, "prompt_cache_hit_tokens": 3, "prompt_cache_miss_tokens": 4,
        "total_tokens": -1, "prompt_tokens_details": {"cached_tokens": 1},
    })
    writer = JSONLWriter(tmp_path / "attempts.jsonl")
    result = asyncio.run(DeepSeekClient(writer, send=AsyncMock(return_value=raw)).complete(request()))
    usage = result.final_attempt.response.usage
    assert usage.completion_tokens is None
    assert usage.total_tokens is None
    assert usage.raw == raw["usage"]
    assert set(usage.issues) == {
        "cache hit plus miss differs from prompt_tokens",
        "total_tokens is not a nonnegative integer",
        "cached_tokens differs from prompt_cache_hit_tokens",
    }


def test_retries_record_attempts_failed_usage_and_elapsed_time(tmp_path):
    writer = JSONLWriter(tmp_path / "attempts.jsonl")
    now = 0.0
    delays = []
    epoch = datetime(2026, 11, 30, tzinfo=timezone.utc)
    failure = http_failure(429, {"error": {"usage": {"prompt_tokens": 8}}}, "3")
    outcomes = iter((failure, APITimeoutError(request=SimpleNamespace(headers={})), response()))

    async def send(**kwargs):
        nonlocal now
        now += 1.0
        outcome = next(outcomes)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    async def sleep(delay):
        nonlocal now
        delays.append(delay)
        assert len(list(iter_jsonl(writer.path))) == len(delays)
        now += delay

    client = DeepSeekClient(writer, send=send, sleep=sleep, clock=lambda: now,
                            utcnow=lambda: epoch + timedelta(seconds=now))
    result = asyncio.run(client.complete(request()))
    records = list(iter_jsonl(writer.path))
    assert delays == [3.0, 1.0]
    assert [record["status"] for record in records] == ["error", "error", "success"]
    assert [record["attempt_number"] for record in records] == [1, 2, 3]
    assert len({record["attempt_id"] for record in records}) == 3
    assert {record["request"]["request_id"] for record in records} == {result.request_id}
    assert [record["attempt_duration_seconds"] for record in records] == [1, 1, 1]
    assert [record["queue_wait_seconds"] for record in records] == [0, 0, 0]
    assert records[0]["response"]["usage"]["prompt_tokens"] == 8
    assert records[0]["response"]["usage"]["prompt_cache_hit_tokens"] is None
    assert records[1]["response"] is None
    assert records[0]["logical_latency_seconds"] is None
    assert records[-1]["logical_latency_seconds"] == result.logical_latency_seconds == 7
    assert records[-1]["attempt_finished_at_utc"] == "2026-11-30T00:00:07+00:00"


@pytest.mark.parametrize("status", [400, 401, 402, 403, 422, 429])
def test_permanent_errors_are_not_retried(tmp_path, status):
    body = {"error": {"code": "insufficient_quota"}} if status == 429 else {}
    send = AsyncMock(side_effect=http_failure(status, body))
    sleep = AsyncMock()
    client = DeepSeekClient(JSONLWriter(tmp_path / "attempts.jsonl"), send=send, sleep=sleep)
    result = asyncio.run(client.complete(request()))
    assert send.await_count == 1
    assert result.final_attempt.error.http_status == status
    assert result.final_attempt.error.retryable is False
    sleep.assert_not_awaited()


@pytest.mark.parametrize("retries", [0, 2, 4])
def test_retry_exhaustion_and_bounded_backoff(tmp_path, retries):
    epoch = datetime(2026, 11, 30, tzinfo=timezone.utc)
    server = http_failure(503, retry_after=format_datetime(epoch + timedelta(seconds=1), usegmt=True))
    connection = APIConnectionError(request=SimpleNamespace(headers={}))
    send = AsyncMock(side_effect=[server] + [connection] * retries)
    sleep = AsyncMock()
    writer = JSONLWriter(tmp_path / "attempts.jsonl")
    client = DeepSeekClient(writer, send=send, sleep=sleep, utcnow=lambda: epoch,
                            retry=RetryPolicy(retries, 0.5, 0.75))
    result = asyncio.run(client.complete(request()))
    assert send.await_count == retries + 1
    assert len(result.attempts) == len(list(iter_jsonl(writer.path))) == retries + 1
    assert [call.args[0] for call in sleep.await_args_list] == ([1.0] + [0.75] * (retries - 1) if retries else [])
    assert result.final_attempt.error.retryable
    assert result.final_attempt.retry_delay_seconds is None


def test_concurrency_applies_to_retries_and_separates_queue_time(tmp_path):
    async def run():
        entered = 0
        active = 0
        maximum = 0
        now = 0.0
        release = asyncio.Event()
        at_limit = asyncio.Event()

        async def send(**kwargs):
            nonlocal active, maximum, entered
            entered += 1
            number = entered
            active += 1
            maximum = max(maximum, active)
            if active == 2:
                at_limit.set()
            try:
                await release.wait()
                assert kwargs["stream"] is False
                if number <= 2:
                    raise http_failure(503)
                return response()
            finally:
                active -= 1

        writer = JSONLWriter(tmp_path / "requests.jsonl")
        client = DeepSeekClient(writer, send=send, max_concurrency=2, sleep=AsyncMock(), clock=lambda: now)
        tasks = [asyncio.create_task(client.complete(request())) for _ in range(5)]
        await asyncio.wait_for(at_limit.wait(), timeout=2)
        assert entered == active == 2
        now = 2.0
        release.set()
        await asyncio.gather(*tasks)
        records = list(iter_jsonl(writer.path))
        assert maximum == 2
        assert len(records) == 7
        assert sum(record["queue_wait_seconds"] == 2.0 for record in records) == 3
        assert sum(record["attempt_duration_seconds"] == 2.0 for record in records) == 2

    asyncio.run(run())


def test_does_not_dispatch_when_log_exists(tmp_path):
    writer = JSONLWriter(tmp_path / "attempts.jsonl")
    writer.write({"existing": True})
    send = AsyncMock(return_value=response())
    client = DeepSeekClient(JSONLWriter(writer.path), send=send)
    with pytest.raises(FileExistsError):
        asyncio.run(client.complete(request()))
    send.assert_not_awaited()
    assert list(iter_jsonl(writer.path)) == [{"existing": True}]


@pytest.mark.parametrize("append", [False, True])
def test_real_sdk_does_not_dispatch_when_log_preparation_fails(mocked_sdk, append):
    _, _, _, create = mocked_sdk
    writer = JSONLWriter(Path("artifacts") / "requests.jsonl", append=append)
    writer.path.parent.mkdir()
    writer.path.write_bytes(b"partial")

    async def run():
        async with DeepSeekClient(writer) as client:
            with pytest.raises(JSONLError if append else FileExistsError):
                await client.complete(request())

    asyncio.run(run())
    create.assert_not_awaited()
    assert writer.path.read_bytes() == b"partial"


def test_does_not_retry_when_attempt_cannot_be_written(tmp_path):
    writer = JSONLWriter(tmp_path / "attempts.jsonl")

    async def fail_after_log_removed(**kwargs):
        writer.path.unlink()
        raise http_failure(503)

    send = AsyncMock(side_effect=fail_after_log_removed)
    sleep = AsyncMock()
    client = DeepSeekClient(writer, send=send, sleep=sleep)
    with pytest.raises(OSError, match="attempts.jsonl"):
        asyncio.run(client.complete(request()))
    send.assert_awaited_once()
    sleep.assert_not_awaited()


def test_cancellation_inside_api_attempt_is_recorded(tmp_path):
    async def run():
        entered = asyncio.Event()

        async def send(**kwargs):
            entered.set()
            await asyncio.Future()

        writer = JSONLWriter(tmp_path / "attempts.jsonl")
        client = DeepSeekClient(writer, send=send)
        task = asyncio.create_task(client.complete(request()))
        await asyncio.wait_for(entered.wait(), timeout=2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        record, = iter_jsonl(writer.path)
        assert record["status"] == "cancelled"
        assert record["error"]["kind"] == "cancelled"
        assert record["logical_latency_seconds"] is not None

    asyncio.run(run())


@pytest.mark.parametrize("base_url", [
    "https://api.deepseek.com", "https://api.deepseek.com/",
    "https://api.deepseek.com/v1", "https://api.deepseek.com/v1/",
])
def test_sdk_accepts_only_official_destination_forms(mocked_sdk, base_url):
    factory, http_factory, sdk, _ = mocked_sdk
    writer = JSONLWriter(Path("artifacts") / "requests.jsonl")
    client = DeepSeekClient(writer, base_url=base_url, timeout_seconds=12)
    asyncio.run(client.aclose())
    assert client.parameters.base_url == base_url
    http_factory.assert_called_once_with(follow_redirects=False)
    factory.assert_called_once_with(
        api_key=SYNTHETIC_SECRET, base_url=base_url, max_retries=0, timeout=12,
        http_client=http_factory.return_value,
    )
    sdk.close.assert_awaited_once()


@pytest.mark.parametrize("base_url", [
    "http://api.deepseek.com", "https://api.deepseek.com.evil.invalid",
    "https://api.deepseek.com@evil.invalid", "https://user@api.deepseek.com",
    "https://api.deepseek.com:8443", "https://api.deepseek.com/v1?", "https://api.deepseek.com/#",
    "https://api.deepseek.com/beta", "https://api.deepseek.com/v1/../v1",
    "https://api.deepseek.com\\@evil.invalid", " https://api.deepseek.com", "//api.deepseek.com",
])
def test_sdk_rejects_unintended_destinations_before_loading_credentials(mocked_sdk, base_url):
    factory, http_factory, _, _ = mocked_sdk
    writer = JSONLWriter(Path("artifacts") / "requests.jsonl")
    with pytest.raises(ValueError, match="official DeepSeek HTTPS"):
        DeepSeekClient(writer, base_url=base_url, load_env_file=True)
    assert not writer.path.exists()
    factory.assert_not_called()
    http_factory.assert_not_called()


def test_sdk_reserves_log_and_redacts_credentials_in_results_and_records(mocked_sdk):
    _, _, sdk, create = mocked_sdk
    writer = JSONLWriter(Path("artifacts") / "requests.jsonl")
    payload = response(
        content=SYNTHETIC_SECRET,
        usage={"completion_tokens_details": {"X-Api-Key": "synthetic-named-field-value"}},
    )
    logical = replace(
        request(), messages=(Message("user", f"echo {SYNTHETIC_SECRET}"),),
        config_id=f"config-{SYNTHETIC_SECRET}",
    )

    async def send(**kwargs):
        assert writer.path.is_file()
        if create.await_count == 1:
            assert writer.path.read_bytes() == b""
            return SimpleNamespace(http_response=Mock(json=lambda: payload))
        raise http_failure(401, {"error": {"message": f"echo {SYNTHETIC_SECRET}"}})

    create.side_effect = send

    async def run():
        async with DeepSeekClient(writer, model=f"model-{SYNTHETIC_SECRET}") as client:
            return await client.complete(logical), await client.complete(request())

    success, failure = asyncio.run(run())
    assert success.request_id == logical.request_id
    assert success.final_attempt.request.messages == (Message("user", "echo [REDACTED]"),)
    assert success.final_attempt.request.config_id == "config-[REDACTED]"
    assert success.final_attempt.parameters.model == "model-[REDACTED]"
    assert success.final_attempt.response.content == "[REDACTED]"
    assert success.final_attempt.response.usage.completion_tokens_details == {"X-Api-Key": "[REDACTED]"}
    assert failure.final_attempt.error.http_status == 401
    assert failure.final_attempt.response.raw["error"]["message"] == "echo [REDACTED]"
    sdk.close.assert_awaited_once()
    assert create.await_count == 2
    assert "temperature" not in create.call_args.kwargs and "max_tokens" not in create.call_args.kwargs
    persisted = writer.path.read_text(encoding="utf-8")
    for text in (persisted, repr(success), repr(failure)):
        assert SYNTHETIC_SECRET not in text
        assert "synthetic-named-field-value" not in text
    assert list(iter_jsonl(writer.path))[0]["request"]["messages"][0]["content"] == "echo [REDACTED]"
    with pytest.raises(ValueError, match="artifacts"):
        DeepSeekClient(JSONLWriter("outside.jsonl"))


def test_sdk_preserves_non_json_response_text(mocked_sdk):
    _, _, _, create = mocked_sdk
    body = f"  invalid response containing {SYNTHETIC_SECRET}\n"
    http = Mock(text=body, json=Mock(side_effect=JSONDecodeError("Expecting value", body, 2)))
    create.return_value = SimpleNamespace(http_response=http)
    writer = JSONLWriter(Path("artifacts") / "requests.jsonl")

    async def run():
        async with DeepSeekClient(writer) as client:
            return await client.complete(request())

    attempt = asyncio.run(run()).final_attempt
    create.assert_awaited_once()
    assert attempt.status == "error"
    assert attempt.error.kind == "invalid_response"
    assert attempt.response.raw == "  invalid response containing [REDACTED]\n"
    record, = iter_jsonl(writer.path)
    assert record["response"]["raw"] == attempt.response.raw
