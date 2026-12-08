"""Pilot: score saved OlymMATH candidates with a pretrained ORM (V3).

Reference-free scoring: the verifier sees only the question and the candidate solution.
Ground-truth correctness is read afterwards, for analysis only.

Run from the repository root:
    .\.venv\Scripts\python.exe scripts\v3_pilot.py --out artifacts/v3-orm/pilot-1
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

RUN = Path("artifacts/pilot-runs/pilot-8498fa5f49ee4ff4b10a20151254a292")
EVAL = None  # resolved from --run/--eval
QUESTIONS = None  # resolved from --questions
MODEL = "Skywork/Skywork-Reward-V2-Qwen3-0.6B"
MAX_TOKENS = 8192


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf8") as f:
        return [json.loads(line) for line in f if line.strip()]


def build_text(tokenizer, question: str, solution: str) -> str:
    conv = [
        {"role": "user", "content": question},
        {"role": "assistant", "content": solution},
    ]
    text = tokenizer.apply_chat_template(conv, tokenize=False)
    bos = tokenizer.bos_token
    if bos is not None and text.startswith(bos):
        text = text[len(bos):]
    return text


def auroc(scores: list[float], labels: list[bool]) -> float:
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--dtype", default="float32")
    ap.add_argument("--run", required=True)
    ap.add_argument("--eval", required=True)
    ap.add_argument("--questions", required=True)
    args = ap.parse_args()
    run_dir = Path(args.run)
    eval_dir = run_dir / args.eval
    questions_path = Path(args.questions)
    dtype = {"float32": torch.float32, "bfloat16": torch.bfloat16, "float16": torch.float16}[args.dtype]

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    questions = {q["question_id"]: q for q in read_jsonl(questions_path)}
    cands = read_jsonl(eval_dir / "candidate-evaluations.jsonl")
    cands = [c for c in cands if c.get("execution_status") == "completed"]
    cands.sort(key=lambda c: (c["question_id"], int(c["candidate_index"])))

    print(f"model={args.model}  candidates={len(cands)}  torch={torch.__version__}")
    tok = AutoTokenizer.from_pretrained(args.model)
    kw = {"num_labels": 1}
    try:
        model = AutoModelForSequenceClassification.from_pretrained(
            args.model, dtype=dtype, **kw
        )
    except TypeError:
        model = AutoModelForSequenceClassification.from_pretrained(
            args.model, torch_dtype=dtype, **kw
        )
    model.to(args.device).eval()
    print(f"loaded, params={sum(p.numel() for p in model.parameters())/1e6:.0f}M")

    scored: list[dict] = []
    t0 = time.time()
    with torch.no_grad():
        for idx, c in enumerate(cands, 1):
            q = questions[c["question_id"]]
            text = build_text(tok, q["question_text"], c["content"])
            enc = tok(text, return_tensors="pt", truncation=True, max_length=MAX_TOKENS).to(args.device)
            n_tok = int(enc["input_ids"].shape[1])
            score = float(model(**enc).logits[0][0])
            scored.append(
                {
                    "candidate_id": c["candidate_id"],
                    "candidate_index": int(c["candidate_index"]),
                    "question_id": c["question_id"],
                    "score": score,
                    "input_tokens": n_tok,
                    "truncated": n_tok >= MAX_TOKENS,
                    "correct": bool(c["correct"]),
                }
            )
            if idx % 10 == 0 or idx == len(cands):
                el = time.time() - t0
                print(f"  {idx}/{len(cands)}  {el:6.1f}s  {el/idx*1000:5.0f} ms/cand", flush=True)

    with (out / "scores.jsonl").open("w", encoding="utf8") as f:
        for row in scored:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    labels = [r["correct"] for r in scored]
    scores = [r["score"] for r in scored]
    auc = auroc(scores, labels)
    print(f"\nAUROC (score vs correct) = {auc:.4f}   correct rate = {sum(labels)}/{len(labels)}")

    per_q: dict[str, list[dict]] = {}
    for r in scored:
        per_q.setdefault(r["question_id"], []).append(r)
    top1 = 0
    for qid, rows in per_q.items():
        best = max(rows, key=lambda r: (r["score"], -r["candidate_index"]))
        top1 += int(best["correct"])
    print(f"Selection accuracy @N={max(len(v) for v in per_q.values())}: {top1}/{len(per_q)}")

    summary = {
        "model": args.model,
        "candidates": len(scored),
        "questions": len(per_q),
        "auroc": auc,
        "selection_correct": top1,
        "seconds": round(time.time() - t0, 1),
        "truncated": sum(1 for r in scored if r["truncated"]),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()


