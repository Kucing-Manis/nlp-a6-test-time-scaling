"""Reference-free scoring entrypoint for blind execution by the core owner.

Input packet (no reference answers, no correctness labels):

    questions.jsonl   {"question_id": ..., "question_text": ...}
    candidates.jsonl  {"candidate_id": ..., "question_id": ..., "candidate_index": ..., "content": ...}

Output:

    scores.jsonl      one record per attempted candidate
                      (schema: docs/extension-phase1-scoring-task.md section 5)
    manifest.json     config identity, counts, timing, hardware, config hash

The packet reader refuses any input record that carries a reference or correctness field, so
this entrypoint cannot silently depend on labels. See docs/EXTENSION_WORKFLOW.md section 3.

Two verifiers are supported: ``orm`` (V3, :mod:`tts.v3_orm`) and ``prm`` (V4, :mod:`tts.v4_prm`).
``orm`` is the default so earlier commands keep their behaviour.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time
from dataclasses import fields
from pathlib import Path

from tts import v3_orm, v4_prm

FORBIDDEN = {
    "correct",
    "correctness_status",
    "reference_answer",
    "reference",
    "score",
    "label",
    "answer",
    "final_answer",
    "gold",
    "is_correct",
}

SEGMENTATION_POLICY = {
    "orm": (
        "chat template, user turn = question_text, assistant turn = candidate content, no system "
        "prompt; one input per candidate, truncated at the token limit"
    ),
    "prm": (
        "markdown headers matching ^#{1,6}\\s*Step\\b (>= 2 headers) -> blank-line paragraphs -> "
        "numbered markers -> single block; each step capped at 600/400/250/150 characters, the "
        "first cap whose prompt fits the position limit wins; trailing steps are dropped only "
        "when no cap fits"
    ),
}


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf8") as f:
        return [json.loads(line) for line in f if line.strip()]


def reject_labels(rows: list[dict], name: str) -> None:
    for row in rows:
        leaked = FORBIDDEN & set(row)
        if leaked:
            raise SystemExit(
                f"{name} carries label fields {sorted(leaked)}; sanitize the packet first"
            )


def infer_benchmark(packet: Path) -> str | None:
    name = packet.name.lower()
    for bench in ("aime", "olymmath"):
        if bench in name:
            return bench
    return None


class TimedScorer:
    """Records wall-clock seconds for every scorer call, in call order."""

    def __init__(self, fn):
        self._fn = fn
        self.calls: list[float] = []

    def __call__(self, *args, **kwargs):
        t0 = time.perf_counter()
        out = self._fn(*args, **kwargs)
        self.calls.append(time.perf_counter() - t0)
        return out


def attach_latencies(rows: list[dict], calls: list[float]) -> list[float | None]:
    """Line up per-call timings with adapter rows.

    ``score_run`` calls the scorer once per completed candidate, in row order, except for a
    candidate whose ``question_id`` is missing from the packet; that row is failed without a
    call. The counts are asserted so a shape change cannot silently misalign timings.
    """
    attempted = [r for r in rows if r.get("error") != "unknown question_id"]
    if len(attempted) != len(calls):
        raise SystemExit(
            f"timing mismatch: {len(calls)} scorer calls for {len(attempted)} attempted rows"
        )
    it = iter(calls)
    return [None if r.get("error") == "unknown question_id" else next(it) for r in rows]


def packet_skipped(packet: Path) -> int | None:
    """Rows the packet deliberately left out (e.g. ``future_stage`` slots)."""
    manifest = packet / "manifest.json"
    if not manifest.exists():
        return None
    try:
        payload = json.loads(manifest.read_text(encoding="utf8"))
    except json.JSONDecodeError:
        return None
    counts = payload.get("counts") or {}
    skipped = counts.get("skipped")
    return int(skipped) if skipped is not None else None


def to_record(
    row: dict,
    *,
    cohort: str,
    benchmark: str,
    verifier: str,
    model_id: str,
    model_revision: str | None,
    latency_s: float | None,
) -> dict:
    """Reshape an adapter row into the frozen export schema (task document section 5)."""
    is_prm = verifier == "prm"
    return {
        "cohort": cohort,
        "benchmark": benchmark,
        "method": row["method"],
        "verifier": verifier,
        "model_id": model_id,
        "model_revision": model_revision,
        "question_id": row["question_id"],
        "candidate_id": row["candidate_id"],
        "candidate_index": int(row["candidate_index"]),
        "score": row["score"],
        "step_scores": row.get("step_scores") if is_prm else None,
        "min": row.get("min") if is_prm else None,
        "mean": row.get("mean") if is_prm else None,
        "last": row.get("last") if is_prm else None,
        "n_steps_scored": row.get("n_steps_scored") if is_prm else None,
        "n_steps_total": row.get("n_steps_total") if is_prm else None,
        "steps_dropped": int(row.get("steps_dropped") or 0) if is_prm else 0,
        "chars_capped": int(row.get("chars_capped") or 0) if is_prm else 0,
        "truncated": bool(row.get("truncated", False)),
        "segmentation": row.get("segmentation") if is_prm else None,
        "input_tokens": row.get("input_tokens"),
        "latency_s": None if latency_s is None else round(latency_s, 3),
        "status": row["status"],
        "error": row["error"],
    }


def hardware(device: str) -> dict:
    payload: dict = {"gpu": None, "memory_gb": None}
    if device.startswith("cuda"):
        import torch

        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            payload["gpu"] = props.name
            payload["memory_gb"] = round(props.total_memory / 1024**3, 1)
    return payload


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--packet", required=True, help="directory with questions.jsonl and candidates.jsonl")
    ap.add_argument("--out", required=True)
    ap.add_argument("--config", required=True, help="JSON file with the verifier's config fields")
    ap.add_argument("--verifier", choices=("orm", "prm"), default="orm")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--cohort", default="dev")
    ap.add_argument("--benchmark", default=None, help="defaults to the packet directory name")
    args = ap.parse_args()

    packet = Path(args.packet)
    config_path = Path(args.config)
    raw_config = config_path.read_bytes()
    payload = json.loads(raw_config)

    if args.verifier == "orm":
        allowed = {f.name for f in fields(v3_orm.OrmConfig)}
        config = v3_orm.OrmConfig(**{k: v for k, v in payload.items() if k in allowed})
        score_run, load_scorer = v3_orm.score_run, v3_orm.load_scorer
    else:
        allowed = {f.name for f in fields(v4_prm.PrmConfig)}
        config = v4_prm.PrmConfig(**{k: v for k, v in payload.items() if k in allowed})
        score_run, load_scorer = v4_prm.score_run, v4_prm.load_scorer

    benchmark = args.benchmark or infer_benchmark(packet)
    if not benchmark:
        raise SystemExit("cannot infer benchmark from the packet name; pass --benchmark")

    questions = read_jsonl(packet / "questions.jsonl")
    candidates = read_jsonl(packet / "candidates.jsonl")
    reject_labels(questions, "questions.jsonl")
    reject_labels(candidates, "candidates.jsonl")

    index = {q["question_id"]: q for q in questions}
    print(
        f"packet: {len(questions)} questions, {len(candidates)} candidates  "
        f"verifier={args.verifier}  model={config.model_id}",
        flush=True,
    )

    t0 = time.time()
    if args.verifier == "orm":
        scorer, render = load_scorer(config, device=args.device)
    else:
        scorer, render = load_scorer(config, device=args.device), None
    load_seconds = round(time.time() - t0, 1)

    timed = TimedScorer(scorer)
    t1 = time.time()
    if args.verifier == "orm":
        rows = score_run(
            candidates=candidates,
            questions=index,
            scorer=timed,
            config=config,
            render=render,
        )
    else:
        rows = score_run(candidates=candidates, questions=index, scorer=timed, config=config)
    score_seconds = round(time.time() - t1, 1)

    latencies = attach_latencies(rows, timed.calls)
    records = [
        to_record(
            row,
            cohort=args.cohort,
            benchmark=benchmark,
            verifier=args.verifier,
            model_id=config.model_id,
            model_revision=config.revision,
            latency_s=latency,
        )
        for row, latency in zip(rows, latencies)
    ]

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "scores.jsonl").open("w", encoding="utf8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    scored = sum(1 for r in records if r["status"] == "scored")
    failed = sum(1 for r in records if r["status"] == "failed")
    skipped = packet_skipped(packet)
    attempted = scored + failed
    total_considered = attempted + (skipped or 0)

    config_fields = config.to_dict()
    manifest = {
        "method": records[0]["method"] if records else None,
        "verifier": args.verifier,
        "cohort": args.cohort,
        "benchmark": benchmark,
        "packet": str(packet),
        "model_id": config.model_id,
        "model_revision": config.revision,
        "model_path": str(payload.get("model_id")) if payload.get("weights_sha256") else None,
        "weights_sha256": payload.get("weights_sha256"),
        "config": config_fields,
        "config_sha256": hashlib.sha256(raw_config).hexdigest(),
        "dtype": config_fields.get("dtype"),
        "device": args.device,
        "batch_size": 1,
        "max_tokens": config_fields.get("max_tokens"),
        "max_positions": config_fields.get("max_positions"),
        "segmentation_policy": SEGMENTATION_POLICY[args.verifier],
        "primary_aggregation": config_fields.get("primary") if args.verifier == "prm" else "score",
        "questions": len(questions),
        "candidates": len(candidates),
        "counts": {
            "scored": scored,
            "failed": failed,
            "skipped": skipped,
            "attempted": attempted,
            "total_considered": total_considered,
            "coverage": round(scored / attempted, 4) if attempted else None,
            "pool_coverage": round(scored / total_considered, 4) if total_considered else None,
        },
        "truncated": sum(1 for r in records if r["truncated"]),
        "steps_dropped": sum(1 for r in records if r["steps_dropped"]),
        "chars_capped": sum(1 for r in records if r["chars_capped"]),
        "load_seconds": load_seconds,
        "score_seconds": score_seconds,
        "seconds_per_candidate": round(score_seconds / max(1, len(records)), 3),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "hardware": hardware(args.device),
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
