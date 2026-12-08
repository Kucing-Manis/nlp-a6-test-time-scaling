"""Offline combination rules: majority vote and ORM scores on the same candidate pool.

No new API calls and no new model runs. Reads saved candidate evaluations (for answer
grouping and correctness) plus saved ORM scores, then compares selection rules at each
candidate budget N.

Grouping shortcut, recorded as a limitation: candidates marked correct form one group;
incorrect candidates are grouped by their extracted answer text. Two differently written
but symbolically equal wrong answers stay separate, which can only understate vote-based
rules, never flatter them.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_pool(eval_dir: Path, scores_path: Path) -> dict[str, list[dict]]:
    scores = {r["candidate_id"]: r for r in read_jsonl(scores_path)}
    pool: dict[str, list[dict]] = defaultdict(list)
    for c in read_jsonl(eval_dir / "candidate-evaluations.jsonl"):
        if c.get("execution_status") != "completed":
            continue
        key = c["candidate_id"]
        pool[c["question_id"]].append(
            {
                "index": int(c["candidate_index"]),
                "correct": bool(c["correct"]),
                "answer": c.get("answer_text") or "",
                "score": (scores.get(key) or {}).get("score"),
            }
        )
    for rows in pool.values():
        rows.sort(key=lambda r: r["index"])
    return dict(pool)


def groups(rows: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        key = "__CORRECT__" if r["correct"] else f'w:{r["answer"]}'
        out[key].append(r)
    return out


def pick_vote(gs: dict[str, list[dict]]) -> str:
    return max(gs, key=lambda k: (len(gs[k]), -min(r["index"] for r in gs[k])))


def pick_orm(gs: dict[str, list[dict]]) -> str | None:
    scored = {k: v for k, v in gs.items() if all(r["score"] is not None for r in v)}
    if not scored:
        return None
    return max(scored, key=lambda k: (max(r["score"] for r in scored[k]), -min(r["index"] for r in scored[k])))


def best_score(g: list[dict]) -> float:
    vals = [r["score"] for r in g if r["score"] is not None]
    return max(vals) if vals else float("-inf")


def mean_score(g: list[dict]) -> float:
    vals = [r["score"] for r in g if r["score"] is not None]
    return sum(vals) / len(vals) if vals else float("-inf")


def pick_vote_then_orm(gs: dict[str, list[dict]]) -> str:
    top = max(len(v) for v in gs.values())
    tied = [k for k, v in gs.items() if len(v) == top]
    return max(tied, key=lambda k: (best_score(gs[k]), -min(r["index"] for r in gs[k])))


def pick_sum(gs: dict[str, list[dict]]) -> str:
    return max(gs, key=lambda k: (sum(r["score"] for r in gs[k] if r["score"] is not None),
                                  -min(r["index"] for r in gs[k])))


def pick_mean(gs: dict[str, list[dict]]) -> str:
    return max(gs, key=lambda k: (mean_score(gs[k]), -min(r["index"] for r in gs[k])))


def pick_count_x_mean(gs: dict[str, list[dict]]) -> str:
    return max(gs, key=lambda k: (len(gs[k]) * mean_score(gs[k]), -min(r["index"] for r in gs[k])))


RULES = {
    "M1_vote": pick_vote,
    "V3_orm": pick_orm,
    "vote_then_orm": pick_vote_then_orm,
    "score_sum": pick_sum,
    "score_mean": pick_mean,
    "count_x_mean": pick_count_x_mean,
}


def evaluate(pool: dict[str, list[dict]], n: int) -> dict:
    acc = {name: 0 for name in RULES}
    oracle = 0
    used = 0
    for _, rows in sorted(pool.items()):
        sub = [r for r in rows if r["index"] <= n]
        if not sub:
            continue
        used += 1
        gs = groups(sub)
        oracle += int(any(r["correct"] for r in sub))
        for name, fn in RULES.items():
            key = fn(gs)
            if key is not None and key == "__CORRECT__":
                acc[name] += 1
    return {"n": n, "questions": used, "oracle": oracle, **acc}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--olym-eval", required=True)
    ap.add_argument("--olym-scores", required=True)
    ap.add_argument("--aime-eval", required=True)
    ap.add_argument("--aime-scores", required=True)
    ap.add_argument("--budgets", default="1,2,4,8,16")
    args = ap.parse_args()

    pools = {
        "OlymMATH": load_pool(Path(args.olym_eval), Path(args.olym_scores)),
        "AIME": load_pool(Path(args.aime_eval), Path(args.aime_scores)),
    }
    budgets = [int(x) for x in args.budgets.split(",")]

    rows = []
    for name, pool in pools.items():
        max_n = max(len(v) for v in pool.values())
        for n in budgets:
            if n > max_n:
                continue
            r = evaluate(pool, n)
            r["pool"] = name
            rows.append(r)
            print(f"{name:9s} N={n:<3d} q={r['questions']:<3d} oracle={r['oracle']:<3d} "
                  + "  ".join(f"{k}={v}" for k, v in r.items()
                              if k not in {"n", "questions", "oracle", "pool"}))

    combined = defaultdict(lambda: defaultdict(int))
    for r in rows:
        for k in ("questions", "oracle", *RULES):
            combined[r["n"]][k] += r[k]
    print("\n--- pooled over both benchmarks ---")
    for n in sorted(combined):
        c = combined[n]
        print(f"N={n:<3d} q={c['questions']:<3d} oracle={c['oracle']:<3d} "
              + "  ".join(f"{k}={c[k]}" for k in RULES))

    Path("artifacts/v3-orm/combos.json").write_text(json.dumps(rows, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
