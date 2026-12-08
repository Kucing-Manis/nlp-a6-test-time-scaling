"""Reference-free scoring entrypoint for blind execution by the core owner.

Input packet (no reference answers, no correctness labels):

    questions.jsonl   {"question_id": ..., "question_text": ...}
    candidates.jsonl  {"candidate_id": ..., "question_id": ..., "candidate_index": ..., "content": ...}

Output:

    scores.jsonl      one record per attempted candidate
    manifest.json     config identity, counts, timing, hardware, config hash

The packet reader refuses any input record that carries a reference or correctness field, so
this entrypoint cannot silently depend on labels. See docs/EXTENSION_WORKFLOW.md §3.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

from dataclasses import fields

from tts.v3_orm import OrmConfig, coverage, load_scorer, score_run

FORBIDDEN = {"correct", "correctness_status", "reference_answer", "reference", "score", "label"}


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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--packet", required=True, help="directory with questions.jsonl and candidates.jsonl")
    ap.add_argument("--out", required=True)
    ap.add_argument("--config", required=True, help="JSON file with OrmConfig fields")
    ap.add_argument("--device", default="cuda")
    args = ap.parse_args()

    packet = Path(args.packet)
    config_path = Path(args.config)
    raw_config = config_path.read_bytes()
    payload = json.loads(raw_config)
    allowed = {f.name for f in fields(OrmConfig)}
    config = OrmConfig(**{k: v for k, v in payload.items() if k in allowed})

    questions = read_jsonl(packet / "questions.jsonl")
    candidates = read_jsonl(packet / "candidates.jsonl")
    reject_labels(questions, "questions.jsonl")
    reject_labels(candidates, "candidates.jsonl")

    index = {q["question_id"]: q for q in questions}
    print(f"packet: {len(questions)} questions, {len(candidates)} candidates  model={config.model_id}",
          flush=True)

    t0 = time.time()
    scorer, render = load_scorer(config, device=args.device)
    load_seconds = round(time.time() - t0, 1)

    t1 = time.time()
    rows = score_run(
        candidates=candidates, questions=index, scorer=scorer, config=config, render=render
    )
    score_seconds = round(time.time() - t1, 1)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "scores.jsonl").open("w", encoding="utf8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    manifest = {
        "method": "v3-orm",
        "model_id": config.model_id,
        "model_revision": config.revision,
        "config": config.to_dict(),
        "config_sha256": hashlib.sha256(raw_config).hexdigest(),
        "packet": str(packet),
        "questions": len(questions),
        "candidates": len(candidates),
        "coverage": coverage(rows),
        "load_seconds": load_seconds,
        "score_seconds": score_seconds,
        "seconds_per_candidate": round(score_seconds / max(1, len(rows)), 3),
        "device": args.device,
        "python": platform.python_version(),
        "platform": platform.platform(),
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()

