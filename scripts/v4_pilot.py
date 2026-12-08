r"""Pilot: step-level scoring of saved OlymMATH candidates with a pretrained PRM (V4).

Model: ZaandaTeika/Qwen2.5-Math-1.5B-SHARP-Step (Qwen2ForProcessRewardModel, trust_remote_code).
Reference-free: the PRM sees only the question and the solution text.

Deliberate choices, recorded per candidate so the run is auditable:
* Segmentation: blank-line paragraphs; if that yields one block, fall back to numbered
  step markers ("1.", "2.", ...); otherwise the whole solution is one step.
* Context limit: the checkpoint has 4096 positions. Whole trailing steps are dropped until
  the prompt fits, and ``steps_dropped`` / ``truncated`` are recorded. A low score caused by
  truncation must stay distinguishable from a low score caused by bad reasoning.
* Aggregation: ``min`` is primary (matches the V2 primary rule); ``mean`` and the last-step
  score are secondary and computed from the same call.
"""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer

RUN = Path("artifacts/pilot-runs/pilot-8498fa5f49ee4ff4b10a20151254a292")
EVAL = RUN / "evaluation-df4c13ac303843baa99c98bf44757232"
QUESTIONS = Path("artifacts/pilot-data/olymmath-hard-seed-42/questions.jsonl")
MODEL = "ZaandaTeika/Qwen2.5-Math-1.5B-SHARP-Step"
STEP_TOKEN = "<extra_0>"
MAX_POSITIONS = 4096


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _clean(block: str) -> str:
    return re.sub(r"(?m)^\s*-{3,}\s*$", "", block).strip()


def split_steps(solution: str) -> tuple[list[str], str]:
    """Deterministic segmentation, preferring explicit markdown step headers.

    DeepSeek solutions in these pools usually carry "### Step N" headings; splitting on those
    matches how the PRM was trained far better than splitting on blank lines, which shreds
    each paragraph into its own "step".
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


def build_prompt(question: str, steps: list[str]) -> str:
    body = "\n\n".join(f"{s}{STEP_TOKEN}" for s in steps)
    return f"Question: {question}\n\nSolution:\n{body}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--limit", type=int, default=0, help="only score the first N candidates")
    ap.add_argument("--run", default=str(RUN))
    ap.add_argument("--eval", default="evaluation-df4c13ac303843baa99c98bf44757232")
    ap.add_argument("--questions", default=str(QUESTIONS))
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    eval_dir = Path(args.run) / args.eval
    questions = {q["question_id"]: q for q in read_jsonl(Path(args.questions))}
    cands = [c for c in read_jsonl(eval_dir / "candidate-evaluations.jsonl")
             if c.get("execution_status") == "completed"]
    cands.sort(key=lambda c: (c["question_id"], int(c["candidate_index"])))
    if args.limit:
        cands = cands[: args.limit]

    print(f"model={args.model} candidates={len(cands)} device={args.device}", flush=True)
    tok = AutoTokenizer.from_pretrained(args.model, trust_remote_code=True)
    model = AutoModel.from_pretrained(
        args.model, trust_remote_code=True, dtype=torch.bfloat16
    ).to(args.device).eval()
    sep_id = tok.encode(STEP_TOKEN, add_special_tokens=False)[0]
    print(f"loaded; step token id={sep_id}", flush=True)

    rows: list[dict] = []
    t0 = time.time()
    for i, c in enumerate(cands, 1):
        q = questions[c["question_id"]]
        steps, seg = split_steps(c["content"])
        n_total = len(steps)
        dropped = 0
        capped = 0
        truncated = False
        # Prefer keeping every step over keeping full step text: the final step carries the
        # answer, so dropping it would bias the score more than shortening the middle.
        ids = None
        for cap in (0, 600, 400, 250, 150):
            trial = steps if cap == 0 else [s[:cap] for s in steps]
            enc = tok.encode(build_prompt(q["question_text"], trial), return_tensors="pt")
            if enc.shape[1] <= MAX_POSITIONS:
                ids, capped = enc, cap
                break
        if ids is None:
            trial = [s[:150] for s in steps]
            while len(trial) > 1 and tok.encode(
                build_prompt(q["question_text"], trial), return_tensors="pt"
            ).shape[1] > MAX_POSITIONS:
                trial = trial[:-1]
                dropped += 1
            ids = tok.encode(build_prompt(q["question_text"], trial), return_tensors="pt")
            capped = 150
            truncated = True
        ids = ids.to(args.device)
        with torch.no_grad():
            logits = model(input_ids=ids)[0]
        probs = F.softmax(logits.float(), dim=-1)
        mask = (ids == sep_id).unsqueeze(-1)
        pos = probs[mask.expand_as(probs)].view(-1, 2)[:, 1]
        scored = pos.tolist()
        rows.append({
            "candidate_id": c["candidate_id"],
            "candidate_index": int(c["candidate_index"]),
            "question_id": c["question_id"],
            "step_scores": [round(s, 6) for s in scored],
            "n_steps_scored": len(scored),
            "n_steps_total": n_total,
            "steps_dropped": dropped,
            "chars_capped": capped,
            "truncated": truncated,
            "segmentation": seg,
            "input_tokens": int(ids.shape[1]),
            "min": min(scored) if scored else None,
            "mean": sum(scored) / len(scored) if scored else None,
            "last": scored[-1] if scored else None,
            "correct": bool(c["correct"]),
        })
        if i % 10 == 0 or i == len(cands):
            el = time.time() - t0
            print(f"  {i}/{len(cands)} {el:6.1f}s {el/i*1000:6.0f} ms/cand", flush=True)

    with (out / "scores.jsonl").open("w", encoding="utf8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    ok = [r for r in rows if r["min"] is not None]
    summary = {
        "model": args.model,
        "candidates": len(rows),
        "scored": len(ok),
        "truncated": sum(1 for r in rows if r["truncated"]),
        "steps_dropped": sum(1 for r in rows if r["steps_dropped"]),
        "chars_capped": sum(1 for r in rows if r["chars_capped"]),
        "median_steps": sorted(len(r["step_scores"]) for r in rows)[len(rows) // 2] if rows else 0,
        "seconds": round(time.time() - t0, 1),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()



