"""V3: pretrained outcome reward model (ORM) as an external verifier.

Design notes
------------
* Reference-free. The scorer sees only the question and the candidate solution; reference
  answers and correctness labels never enter this module.
* Selection is out of scope here. This module only produces per-candidate scores with
  provenance; selection and grading reuse the existing M3 evaluation path.
* A missing score is not a zero. Failed candidates are recorded with ``status="failed"``
  and an ``error`` string, and callers must keep them out of ranking decisions.
* Ordering is deterministic: rows are emitted in (question_id, candidate_index) order so
  that ties can be broken by the earliest candidate index, matching the M3 policy.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

METHOD = "v3-orm"


@dataclass(frozen=True)
class OrmConfig:
    """Frozen verifier configuration. Recorded with every score so a run is auditable."""

    model_id: str
    revision: str | None = None
    max_tokens: int = 8192
    dtype: str = "float32"

    def to_dict(self) -> dict:
        return asdict(self)


def load_scorer(config: OrmConfig, device: str = "cuda"):
    """Load the reward model and return ``(scorer, render)`` for :func:`score_run`.

    Kept lazy so importing this module needs neither torch nor a checkpoint; the offline
    tests exercise :func:`score_run` with a fake scorer instead.
    """
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    dtype = {
        "float32": torch.float32,
        "bfloat16": torch.bfloat16,
        "float16": torch.float16,
    }[config.dtype]
    tokenizer = AutoTokenizer.from_pretrained(config.model_id, revision=config.revision)
    model = AutoModelForSequenceClassification.from_pretrained(
        config.model_id, revision=config.revision, num_labels=1, dtype=dtype
    ).to(device).eval()

    def render(conversation: list[dict], _question_id: str) -> str:
        text = tokenizer.apply_chat_template(conversation, tokenize=False)
        bos = tokenizer.bos_token
        if bos is not None and text.startswith(bos):
            text = text[len(bos):]
        return text

    def scorer(text: str) -> float:
        enc = tokenizer(text, return_tensors="pt", truncation=True,
                        max_length=config.max_tokens).to(device)
        n_tokens = int(enc["input_ids"].shape[1])
        with torch.no_grad():
            score = float(model(**enc).logits[0][0])
        return {"score": score, "input_tokens": n_tokens,
                "truncated": n_tokens >= config.max_tokens}

    return scorer, render


def build_conversation(question_text: str, solution: str) -> list[dict]:
    """The two-turn conversation the reward model scores.

    No system prompt: the Skywork-Reward-V2 model card explicitly recommends omitting it.
    """
    return [
        {"role": "user", "content": question_text},
        {"role": "assistant", "content": solution},
    ]


def _ordered(candidates: Iterable[Mapping]) -> list[Mapping]:
    rows = [c for c in candidates if c.get("execution_status", "completed") == "completed"]
    return sorted(rows, key=lambda c: (c["question_id"], int(c["candidate_index"])))


def score_run(
    *,
    candidates: Sequence[Mapping],
    questions: Mapping[str, Mapping],
    scorer: Callable[[str], float],
    config: OrmConfig,
    render: Callable[[Mapping, str], str] | None = None,
) -> list[dict]:
    """Score completed candidates and return one record per attempted candidate.

    ``render`` maps a conversation to model input text; it defaults to a plain repr-free
    join so tests can run without a tokenizer. Point ``render`` at the tokenizer chat
    template in production.
    """
    rows: list[dict] = []
    for cand in _ordered(candidates):
        qid = cand["question_id"]
        q = questions.get(qid)
        base = {
            "method": METHOD,
            "candidate_id": cand["candidate_id"],
            "question_id": qid,
            "candidate_index": int(cand["candidate_index"]),
            "config": config.to_dict(),
        }
        if q is None:
            rows.append({**base, "status": "failed", "score": None, "error": "unknown question_id"})
            continue
        conv = build_conversation(q["question_text"], cand["content"])
        text = render(conv, qid) if render else f"{conv[0]['content']}\n{conv[1]['content']}"
        try:
            raw = scorer(text)
            if isinstance(raw, Mapping):
                score = float(raw["score"])
                meta = {"input_tokens": raw.get("input_tokens"),
                        "truncated": bool(raw.get("truncated", False))}
            else:
                score = float(raw)
                meta = {"input_tokens": None, "truncated": False}
        except Exception as exc:  # noqa: BLE001 - one bad candidate must not kill the run
            rows.append(
                {**base, "status": "failed", "score": None, "error": f"{type(exc).__name__}: {exc}"}
            )
            continue
        if score != score:  # NaN guard: a NaN score is unusable, not a low score
            rows.append({**base, "status": "failed", "score": None, "error": "nan score"})
            continue
        rows.append({**base, **meta, "status": "scored", "score": score, "error": None})
    return rows


def write_scores(path: Path, rows: Iterable[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def auroc(scores: Sequence[float], labels: Sequence[bool]) -> float:
    """Rank-based AUROC with average ranks for ties. Returns NaN for a single class."""
    if len(scores) != len(labels):
        raise ValueError("scores and labels must be the same length")
    pairs = sorted(zip(scores, labels), key=lambda p: p[0])
    ranks = [0.0] * len(pairs)
    i = 0
    while i < len(pairs):
        j = i
        while j + 1 < len(pairs) and pairs[j + 1][0] == pairs[i][0]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[k] = avg
        i = j + 1
    pos = sum(1 for _, lab in pairs if lab)
    neg = len(pairs) - pos
    if pos == 0 or neg == 0:
        return float("nan")
    rank_sum = sum(r for r, (_, lab) in zip(ranks, pairs) if lab)
    return (rank_sum - pos * (pos + 1) / 2) / (pos * neg)


def select_by_score(rows: Sequence[dict]) -> dict[str, str | None]:
    """Highest score wins; ties go to the earliest candidate index. Unscored never wins."""
    best: dict[str, str | None] = {}
    best_score: dict[str, float] = {}
    for row in sorted(rows, key=lambda r: (r["question_id"], r["candidate_index"])):
        if row.get("status") != "scored":
            continue
        qid = row["question_id"]
        if qid not in best_score or row["score"] > best_score[qid]:
            best_score[qid] = row["score"]
            best[qid] = row["candidate_id"]
    return best


def coverage(rows: Sequence[dict]) -> dict:
    scored = sum(1 for r in rows if r.get("status") == "scored")
    failed = sum(1 for r in rows if r.get("status") == "failed")
    return {"total": len(rows), "scored": scored, "failed": failed}


