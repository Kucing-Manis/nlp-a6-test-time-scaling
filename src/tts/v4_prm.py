"""V4: pretrained process reward model (PRM) as an external verifier.

Design notes
------------
* Reference-free. The PRM sees only the question and the candidate solution; reference answers
  and correctness labels never enter this module.
* Selection is out of scope. This module emits per-step scores plus three aggregations
  (``min``, ``mean``, ``last``) so any rule can be evaluated offline from the same file.
* Segmentation and truncation policy are copied verbatim from ``scripts/v4_pilot.py``: markdown
  ``Step`` headers first, then blank lines, then numbered markers, else one block; each step is
  capped at 600/400/250/150 characters, taking the first cap whose prompt fits 4096 positions,
  and trailing steps are dropped only when no cap fits.
* A missing score is not a zero. A failed candidate, a NaN score or a prompt with no step marker
  is recorded with ``status="failed"`` and an ``error`` string.
* Ordering is deterministic: rows are emitted in (question_id, candidate_index) order so ties can
  be broken by the earliest candidate index, matching the M3 policy.

The scorer signature differs from :mod:`tts.v3_orm`: the PRM needs the question and the solution
separately because segmentation happens before tokenisation, so ``scorer(question_text, solution)``
returns a mapping instead of a single float.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

METHOD = "v4-prm"
STEP_TOKEN = "<extra_0>"
MAX_POSITIONS = 4096
CHAR_CAPS = (600, 400, 250, 150)


@dataclass(frozen=True)
class PrmConfig:
    """Frozen verifier configuration. Recorded with every score so a run is auditable."""

    model_id: str
    revision: str | None = None
    max_positions: int = MAX_POSITIONS
    dtype: str = "bfloat16"
    step_token: str = STEP_TOKEN
    char_caps: tuple[int, ...] = CHAR_CAPS
    primary: str = "min"  # frozen 2026-12-16: V4 primary is step minimum (plan section 4)

    def to_dict(self) -> dict:
        return asdict(self)


def _clean(block: str) -> str:
    return re.sub(r"(?m)^\s*-{3,}\s*$", "", block).strip()


def split_steps(solution: str) -> tuple[list[str], str]:
    """Deterministic segmentation, preferring explicit markdown step headers.

    Copied from ``scripts/v4_pilot.py`` unchanged: DeepSeek solutions in these pools usually
    carry "### Step N" headings, and splitting on those matches how the PRM was trained far
    better than splitting on blank lines, which shreds each paragraph into its own "step".
    """
    text = solution.strip()
    heads = [m.start() for m in re.finditer(r"(?m)^#{1,6}\s*Step\b", text)]
    if len(heads) >= 2:
        blocks = []
        pre = _clean(text[: heads[0]])
        if pre:
            blocks.append(pre)
        for i, start in enumerate(heads):
            end = heads[i + 1] if i + 1 < len(heads) else len(text)
            block = _clean(text[start:end])
            if block:
                blocks.append(block)
        return blocks, "markdown_step_header"
    paragraphs = [_clean(p) for p in re.split(r"\n\s*\n", text)]
    paragraphs = [p for p in paragraphs if p]
    if len(paragraphs) > 1:
        return paragraphs, "blank_line"
    numbered = [p.strip() for p in re.split(r"\n(?=\s*\d+[.)]\s)", text) if p.strip()]
    if len(numbered) > 1:
        return numbered, "numbered"
    return [text], "single_block"


def build_prompt(question: str, steps: list[str], step_token: str = STEP_TOKEN) -> str:
    body = "\n\n".join(f"{s}{step_token}" for s in steps)
    return f"Question: {question}\n\nSolution:\n{body}"


def load_scorer(config: PrmConfig, device: str = "cuda"):
    """Load the process reward model and return a ``scorer(question_text, solution)`` callable.

    Kept lazy so importing this module needs neither torch nor a checkpoint; the offline tests
    exercise :func:`score_run` with a fake scorer instead.
    """
    import torch
    import torch.nn.functional as F
    from transformers import AutoModel, AutoTokenizer

    dtype = {
        "float32": torch.float32,
        "bfloat16": torch.bfloat16,
        "float16": torch.float16,
    }[config.dtype]
    tokenizer = AutoTokenizer.from_pretrained(
        config.model_id, revision=config.revision, trust_remote_code=True
    )
    try:
        model = AutoModel.from_pretrained(
            config.model_id,
            revision=config.revision,
            trust_remote_code=True,
            dtype=dtype,
        )
    except TypeError:  # older transformers spell the argument torch_dtype
        model = AutoModel.from_pretrained(
            config.model_id,
            revision=config.revision,
            trust_remote_code=True,
            torch_dtype=dtype,
        )
    model = model.to(device).eval()
    sep_id = tokenizer.encode(config.step_token, add_special_tokens=False)[0]
    caps = tuple(config.char_caps)
    max_positions = config.max_positions

    def _encode(question: str, steps: list[str]):
        return tokenizer.encode(
            build_prompt(question, steps, config.step_token), return_tensors="pt"
        )

    def scorer(question_text: str, solution: str) -> dict:
        steps, segmentation = split_steps(solution)
        n_total = len(steps)
        dropped = 0
        capped = 0
        truncated = False
        # Prefer keeping every step over keeping full step text: the final step carries the
        # answer, so dropping it would bias the score more than shortening the middle.
        ids = None
        for cap in (0, *caps):
            trial = steps if cap == 0 else [s[:cap] for s in steps]
            enc = _encode(question_text, trial)
            if enc.shape[1] <= max_positions:
                ids, capped = enc, cap
                break
        if ids is None:
            trial = [s[: caps[-1]] for s in steps]
            while len(trial) > 1 and _encode(question_text, trial).shape[1] > max_positions:
                trial = trial[:-1]
                dropped += 1
            ids = _encode(question_text, trial)
            capped = caps[-1]
            truncated = True
        ids = ids.to(device)
        with torch.no_grad():
            logits = model(input_ids=ids)[0]
        probs = F.softmax(logits.float(), dim=-1)
        mask = (ids == sep_id).unsqueeze(-1)
        pos = probs[mask.expand_as(probs)].view(-1, 2)[:, 1]
        scored = pos.tolist()
        return {
            "step_scores": [round(s, 6) for s in scored],
            "n_steps_scored": len(scored),
            "n_steps_total": n_total,
            "steps_dropped": dropped,
            "chars_capped": capped,
            "truncated": truncated,
            "segmentation": segmentation,
            "input_tokens": int(ids.shape[1]),
            "min": min(scored) if scored else None,
            "mean": sum(scored) / len(scored) if scored else None,
            "last": scored[-1] if scored else None,
        }

    return scorer


def _ordered(candidates: Iterable[Mapping]) -> list[Mapping]:
    rows = [c for c in candidates if c.get("execution_status", "completed") == "completed"]
    return sorted(rows, key=lambda c: (c["question_id"], int(c["candidate_index"])))


STEP_FIELDS = (
    "step_scores",
    "n_steps_scored",
    "n_steps_total",
    "steps_dropped",
    "chars_capped",
    "truncated",
    "segmentation",
    "input_tokens",
    "min",
    "mean",
    "last",
)


def score_run(
    *,
    candidates: Sequence[Mapping],
    questions: Mapping[str, Mapping],
    scorer: Callable[[str, str], Mapping],
    config: PrmConfig,
) -> list[dict]:
    """Score completed candidates and return one record per attempted candidate.

    ``scorer`` takes ``(question_text, solution)`` and returns a mapping with the keys in
    :data:`STEP_FIELDS`; :func:`load_scorer` provides the production implementation.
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
        try:
            raw = scorer(q["question_text"], cand["content"])
            meta = {k: raw.get(k) for k in STEP_FIELDS}
            meta["step_scores"] = meta["step_scores"] or []
            primary = raw.get(config.primary)
            if primary is None:
                raise ValueError(f"no {config.primary!r} aggregation: no step markers scored")
            score = float(primary)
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


def coverage(rows: Sequence[dict]) -> dict:
    scored = sum(1 for r in rows if r.get("status") == "scored")
    failed = sum(1 for r in rows if r.get("status") == "failed")
    return {"total": len(rows), "scored": scored, "failed": failed}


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
