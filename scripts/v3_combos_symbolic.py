"""Selection rules with symbolic equivalence, replacing the correctness-based shortcut.

Grouping uses ``tts.answer_evaluation.parse_candidate`` and groups by the parsed value, so
no correctness label enters selection. Parsed answers are cached per run so repeated
analyses are cheap.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from tts.answer_evaluation import extract_final_answer
from tts.pilot_evaluation import parse_pilot_answer, OLYMMATH_MODE

CACHE = Path("artifacts/v3-orm/parsed")


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf8") as f:
        return [json.loads(line) for line in f if line.strip()]


def parsed_groups(eval_dir: Path, tag: str, timeout: float) -> dict[str, list[dict]]:
    cache_path = CACHE / f"{tag}.json"
    CACHE.mkdir(parents=True, exist_ok=True)
    if cache_path.exists():
        parsed = json.loads(cache_path.read_text(encoding="utf8"))
    else:
        parsed = {}
        rows = [c for c in read_jsonl(eval_dir / "candidate-evaluations.jsonl")
                if c.get("execution_status") == "completed"]
        for i, c in enumerate(rows, 1):
            bench = c["benchmark"]
            extraction = extract_final_answer(
                c["content"], "math" if bench == OLYMMATH_MODE else bench
            )
            if extraction.answer_text is None:
                parsed[c["candidate_id"]] = {"status": "invalid", "key": None}
            else:
                try:
                    p = parse_pilot_answer(extraction.answer_text, bench,
                                           answer_format=c.get("answer_format") or "expression")
                    parsed[c["candidate_id"]] = {
                        "status": p.status,
                        "key": repr(p.value) if p.status == "parsed" else None,
                    }
                except Exception:
                    parsed[c["candidate_id"]] = {"status": "invalid", "key": None}
            if i % 200 == 0:
                print(f"  parsed {i}/{len(rows)}", flush=True)
        cache_path.write_text(json.dumps(parsed), encoding="utf8")

    pool: dict[str, list[dict]] = defaultdict(list)
    for c in read_jsonl(eval_dir / "candidate-evaluations.jsonl"):
        if c.get("execution_status") != "completed":
            continue
        p = parsed.get(c["candidate_id"]) or {}
        key = p.get("key") if p.get("status") == "parsed" else f"bad:{c['candidate_id']}"
        pool[c["question_id"]].append({
            "index": int(c["candidate_index"]),
            "candidate_id": c["candidate_id"],
            "correct": bool(c["correct"]),
            "group": key,
            "score": None,
        })
    return dict(pool)


def attach_scores(pool: dict[str, list[dict]], scores_path: Path) -> None:
    scores = {r["candidate_id"]: r["score"] for r in read_jsonl(scores_path)}
    for _, rows in pool.items():
        for r in rows:
            r["score"] = scores.get(r["candidate_id"])
        rows.sort(key=lambda r: r["index"])


def group(rows: list[dict]) -> dict[str, list[dict]]:
    gs: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        gs[r["group"]].append(r)
    return gs


def is_correct(g: list[dict]) -> bool:
    return any(r["correct"] for r in g)


def first_index(g: list[dict]) -> int:
    return min(r["index"] for r in g)


def best(g: list[dict]) -> float:
    v = [r["score"] for r in g if r["score"] is not None]
    return max(v) if v else float("-inf")


def mean(g: list[dict]) -> float:
    v = [r["score"] for r in g if r["score"] is not None]
    return sum(v) / len(v) if v else float("-inf")


def total(g: list[dict]) -> float:
    v = [r["score"] for r in g if r["score"] is not None]
    return sum(v) if v else float("-inf")


RULES = {
    "vote": lambda gs: max(gs, key=lambda k: (len(gs[k]), -first_index(gs[k]))),
    "orm": lambda gs: max(gs, key=lambda k: (best(gs[k]), -first_index(gs[k]))),
    "vote_then_orm": lambda gs: max(
        [k for k in gs if len(gs[k]) == max(len(v) for v in gs.values())],
        key=lambda k: (best(gs[k]), -first_index(gs[k]))),
    "score_sum": lambda gs: max(gs, key=lambda k: (total(gs[k]), -first_index(gs[k]))),
    "score_mean": lambda gs: max(gs, key=lambda k: (mean(gs[k]), -first_index(gs[k]))),
    "count_x_mean": lambda gs: max(gs, key=lambda k: (len(gs[k]) * mean(gs[k]), -first_index(gs[k]))),
}


def evaluate(pool: dict[str, list[dict]], n: int) -> dict:
    acc = dict.fromkeys(RULES, 0)
    oracle = 0
    used = 0
    for _, rows in sorted(pool.items()):
        sub = [r for r in rows if r["index"] <= n]
        if not sub:
            continue
        used += 1
        oracle += int(any(r["correct"] for r in sub))
        gs = group(sub)
        for name, fn in RULES.items():
            if is_correct(gs[fn(gs)]):
                acc[name] += 1
    return {"questions": used, "oracle": oracle, **acc}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--olym-eval", required=True)
    ap.add_argument("--olym-scores", required=True)
    ap.add_argument("--aime-eval", required=True)
    ap.add_argument("--aime-scores", required=True)
    ap.add_argument("--budgets", default="4,8,16")
    ap.add_argument("--timeout", type=float, default=8.0)
    args = ap.parse_args()

    pools = {}
    for tag, ev, sc in (("olym", args.olym_eval, args.olym_scores),
                        ("aime", args.aime_eval, args.aime_scores)):
        print(f"preparing {tag}", flush=True)
        p = parsed_groups(Path(ev), tag, args.timeout)
        attach_scores(p, Path(sc))
        pools[tag] = p

    rows = []
    for tag, pool in pools.items():
        max_n = max(len(v) for v in pool.values())
        for n in [int(x) for x in args.budgets.split(",")]:
            if n > max_n:
                continue
            r = evaluate(pool, n)
            r.update({"pool": tag, "n": n})
            rows.append(r)
            print(f"{tag:5s} N={n:<3d} q={r['questions']:<3d} oracle={r['oracle']:<3d} "
                  + "  ".join(f"{k}={v}" for k, v in r.items()
                              if k not in {"questions", "oracle", "pool", "n"}), flush=True)

    Path("artifacts/v3-orm/combos-symbolic.json").write_text(json.dumps(rows, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()



