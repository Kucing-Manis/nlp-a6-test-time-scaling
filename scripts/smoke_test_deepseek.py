"""Run one paid DeepSeek Chat Completions request when explicitly enabled."""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from uuid import uuid4

from tts.deepseek import DeepSeekClient, RetryPolicy
from tts.jsonl import JSONLWriter
from tts.request_schema import CompletionRequest, CompletionResult, Message


REPO_ROOT = Path(__file__).resolve().parents[1]
MODEL = "deepseek-flash"
PROMPT = "What is 17 + 25? Return your final answer in the format FINAL_ANSWER: followed by the number."


async def _complete(writer: JSONLWriter, run_id: str) -> CompletionResult:
    request = CompletionRequest(
        messages=(Message("user", PROMPT),),
        run_id=run_id,
        question_id="smoke-add-17-25",
        config_id="smoke-deepseek-flash-v1",
        purpose="smoke-test",
    )
    async with DeepSeekClient(
        writer,
        model=MODEL,
        temperature=0.0,
        max_tokens=128,
        timeout_seconds=60,
        max_concurrency=1,
        retry=RetryPolicy(max_retries=0),
        load_env_file=True,
    ) as client:
        return await client.complete(request)


def _display(value: str | int | None) -> str:
    if value is None:
        return "unknown"
    return json.dumps(value)  # Escape control characters in terminal output.


def _print_summary(result: CompletionResult, log_path: Path) -> None:
    attempt = result.final_attempt
    response = attempt.response
    usage = response.usage if response else None
    print(f"Request status: {attempt.status}")
    print(f"Requested model: {attempt.parameters.model}")
    print(f"Returned model: {_display(response.model if response else None)}")
    print(f"Provider response ID: {_display(response.provider_response_id if response else None)}")
    print(f"Generated response: {_display(response.content if response else None)}")
    print(f"Finish reason: {_display(response.finish_reason if response else None)}")
    for label, field in (
        ("Prompt tokens", "prompt_tokens"),
        ("Cache-hit input tokens", "prompt_cache_hit_tokens"),
        ("Cache-miss input tokens", "prompt_cache_miss_tokens"),
        ("Completion tokens", "completion_tokens"),
        ("Total tokens", "total_tokens"),
    ):
        print(f"{label}: {_display(getattr(usage, field, None))}")
    warnings = "unknown" if usage is None else ", ".join(usage.issues) or "none"
    print(f"Usage warnings: {warnings}")
    print(f"API attempt duration: {attempt.attempt_duration_seconds:.3f} s")
    print(f"Logical request latency: {result.logical_latency_seconds:.3f} s")
    print(f"Request log: {log_path}")
    if attempt.error is not None:
        print(f"Error kind: {attempt.error.kind}")
        if attempt.error.http_status is not None:
            print(f"HTTP status: {attempt.error.http_status}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--live", action="store_true", help="Send one paid DeepSeek API request.")
    if not parser.parse_args(argv).live:
        parser.print_help()
        print("Run from the repository root with --live to send the paid request.")
        return 0
    if Path.cwd() != REPO_ROOT:
        print("Run the smoke test from the repository root.", file=sys.stderr)
        return 1

    run_id = f"deepseek-smoke-{uuid4().hex}"
    log_path = Path("artifacts") / "smoke-tests" / run_id / "requests.jsonl"
    try:
        log_path.parent.mkdir(parents=True, exist_ok=False)
        result = asyncio.run(_complete(JSONLWriter(log_path), run_id))
    except Exception:
        # Unexpected exceptions may carry unsanitized SDK or environment details.
        print("Request status: error", file=sys.stderr)
        print("Error kind: local_failure", file=sys.stderr)
        print("Check the API key configuration and log directory permissions.", file=sys.stderr)
        print(f"Intended request log: {log_path}", file=sys.stderr)
        return 1

    _print_summary(result, log_path)
    return 0 if result.final_attempt.status == "success" else 1


if __name__ == "__main__":
    raise SystemExit(main())
