from unittest.mock import AsyncMock, Mock

import pytest
from openai import APIStatusError

from scripts import smoke_test_deepseek as smoke
from tts.deepseek import DeepSeekClient, RetryPolicy
from tts.jsonl import iter_jsonl
from tts.request_schema import Message


@pytest.fixture(autouse=True)
def repo_root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(smoke, "REPO_ROOT", tmp_path.resolve())


def mock_client(monkeypatch, send):
    def create(writer, **settings):
        return DeepSeekClient(writer, send=send, **settings)

    factory = Mock(side_effect=create)
    monkeypatch.setattr(smoke, "DeepSeekClient", factory)
    return factory


def test_without_live_flag_prints_instructions_without_dispatch(tmp_path, monkeypatch, capsys):
    factory = Mock(side_effect=AssertionError("client must not be constructed"))
    monkeypatch.setattr(smoke, "DeepSeekClient", factory)

    assert smoke.main([]) == 0
    assert "--live" in capsys.readouterr().out
    factory.assert_not_called()
    assert not (tmp_path / "artifacts").exists()


def test_live_smoke_requests_and_reports_one_attempt(tmp_path, monkeypatch, capsys):
    send = AsyncMock(return_value={
        "id": "synthetic-response-id",
        "model": "synthetic-returned-model",
        "choices": [{"message": {"content": "FINAL_ANSWER: 42"}, "finish_reason": "stop"}],
        "usage": {
            "prompt_tokens": 12,
            "prompt_cache_hit_tokens": 0,
            "prompt_cache_miss_tokens": 12,
            "completion_tokens": 5,
            "total_tokens": 18,
        },
    })
    factory = mock_client(monkeypatch, send)

    assert smoke.main(["--live"]) == 0
    writer, = factory.call_args.args
    factory.assert_called_once_with(
        writer, model="deepseek-flash", temperature=0.0, max_tokens=128,
        timeout_seconds=60, max_concurrency=1, retry=RetryPolicy(max_retries=0),
        load_env_file=True,
    )
    send.assert_awaited_once_with(
        model="deepseek-flash", messages=[{
            "role": "user",
            "content": "What is 17 + 25? Return your final answer in the format FINAL_ANSWER: followed by the number.",
        }],
        stream=False, extra_body={"thinking": {"type": "disabled"}},
        temperature=0.0, max_tokens=128,
    )
    first_log = writer.path
    assert first_log.name == "requests.jsonl"
    assert first_log.parent.parent == tmp_path.resolve() / "artifacts" / "smoke-tests"
    record, = iter_jsonl(first_log)
    assert record["request"]["run_id"] == first_log.parent.name
    assert record["request"]["question_id"] == "smoke-add-17-25"
    assert record["request"]["config_id"] == "smoke-deepseek-flash-v1"
    assert record["request"]["purpose"] == "smoke-test"
    assert record["attempt_number"] == 1
    assert record["parameters"]["thinking_enabled"] is False

    out, err = capsys.readouterr()
    assert not err
    for line in (
        "Request status: success", "Requested model: deepseek-flash",
        'Returned model: "synthetic-returned-model"', 'Provider response ID: "synthetic-response-id"',
        'Generated response: "FINAL_ANSWER: 42"', 'Finish reason: "stop"',
        "Prompt tokens: 12", "Cache-hit input tokens: 0", "Cache-miss input tokens: 12",
        "Completion tokens: 5", "Total tokens: 18",
        "Usage warnings: prompt plus completion differs from total_tokens",
        f"API attempt duration: {record['attempt_duration_seconds']:.3f} s",
        f"Logical request latency: {record['logical_latency_seconds']:.3f} s",
        f"Request log: {first_log.relative_to(tmp_path.resolve())}",
    ):
        assert line in out.splitlines()

    first_log_bytes = first_log.read_bytes()
    assert smoke.main(["--live"]) == 0
    second_writer, = factory.call_args.args
    assert second_writer.path.parent != first_log.parent
    assert len(list(iter_jsonl(second_writer.path))) == 1
    assert first_log.read_bytes() == first_log_bytes
    assert send.await_count == 2


def test_http_failure_has_nonzero_exit_and_no_retry(monkeypatch, capsys):
    body = {"error": {"message": "synthetic sensitive provider error text"}}
    http = Mock(status_code=503, headers={}, request=Mock(headers={}), history=(), next_request=None)
    http.json.return_value = body
    send = AsyncMock(side_effect=APIStatusError("synthetic untrusted SDK text", response=http, body=body))
    factory = mock_client(monkeypatch, send)

    assert smoke.main(["--live"]) == 1
    send.assert_awaited_once()
    writer, = factory.call_args.args
    record, = iter_jsonl(writer.path)
    assert record["error"]["retryable"] is True
    out, err = capsys.readouterr()
    assert "Request status: error" in out
    assert "Error kind: http" in out
    assert "HTTP status: 503" in out
    assert "Prompt tokens: unknown" in out
    assert "Cache-hit input tokens: unknown" in out
    assert "Usage warnings: unknown" in out
    assert "synthetic sensitive provider error text" not in out + err
    assert "synthetic untrusted SDK text" not in out + err


def test_local_failure_does_not_print_exception_text(monkeypatch, capsys):
    factory = Mock(side_effect=ValueError("synthetic sensitive exception detail"))
    monkeypatch.setattr(smoke, "DeepSeekClient", factory)

    assert smoke.main(["--live"]) == 1
    out, err = capsys.readouterr()
    assert "Error kind: local_failure" in err
    assert "Intended request log:" in err
    assert "synthetic sensitive exception detail" not in out + err
