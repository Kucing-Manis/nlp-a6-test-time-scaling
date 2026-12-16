"""Selection accuracy for the PRM (V4) on the development pools.

Reuses the symbolic answer grouping cached by ``v3_combos_symbolic.py`` so no answer is
re-parsed and no correctness label enters the grouping.

The rule table and the scoring loop live at module level (``PRM_RULES``, ``build_pool``,
``evaluate``) so ``scripts/check_dev_scores.py`` can recompute the same numbers from exported
scores instead of re-deriving them.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

CACHE_DIR = Path("artifacts/v3-orm/parsed")


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_parsed(tag: str) -> dict:
    return json.loads((CACHE_DIR / f"{tag}.json").read_text(encoding="utf8"))


def build_pool(eval_dir: Path, prm_path: Path, tag: str) -> dict[str, list[dict]]:
    """One row per completed candidate with its PRM aggregations and symbolic group key.

    ``group`` comes from the parse cache (content only); ``correct`` is the evaluation label and
    is used solely to score a selection after it has been made.
    """
    parsed = load_parsed(tag)
    prm = {r["candidate_id"]: r for r in read_jsonl(Path(prm_path))}

    pool: dict[str, list[dict]] = defaultdict(list)
    for c in read_jsonl(Path(eval_dir) / "candidate-evaluations.jsonl"):
        if c.get("execution_status") != "completed":
            continue
        p = parsed.get(c["candidate_id"]) or {}
        key = p.get("key") if p.get("status") == "parsed" else f"bad:{c['candidate_id']}"
        s = prm.get(c["candidate_id"]) or {}
        pool[c["question_id"]].append({
            "index": int(c["candidate_index"]),
            "candidate_id": c["candidate_id"],
            "correct": bool(c["correct"]),
            "group": key,
            "min": s.get("min"), "mean": s.get("mean"), "last": s.get("last"),
        })
    for rows in pool.values():
        rows.sort(key=lambda r: r["index"])
    return dict(pool)


PRM_RULES = {
    "prm_min": lambda g: max((r for r in g if r["min"] is not None),
                             key=lambda r: r["min"], default=None),
    "prm_mean": lambda g: max((r for r in g if r["mean"] is not None),
                              key=lambda r: r["mean"], default=None),
    "prm_last": lambda g: max((r for r in g if r["last"] is not None),
                              key=lambda r: r["last"], default=None),
}


def evaluate(pool: dict[str, list[dict]], n: int, rules=PRM_RULES) -> dict:
    acc = dict.fromkeys(rules, 0)
    oracle = 0
    used = 0
    for _, rows in sorted(pool.items()):
        sub = [r for r in rows if r["index"] <= n]
        if not sub:
            continue
        used += 1
        oracle += int(any(r["correct"] for r in sub))
        for name, fn in rules.items():
            pick = fn(sub)
            if pick is not None and any(r["index"] == pick["index"] and r["correct"] for r in sub):
                acc[name] += 1
    return {"questions": used, "oracle": oracle, **acc}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval", required=True)
    ap.add_argument("--prm", required=True)
    ap.add_argument("--budgets", default="2,4,8")
    ap.add_argument("--tag", default="olym")
    args = ap.parse_args()

    pool = build_pool(Path(args.eval), Path(args.prm), args.tag)

    print(f"{'N':>3} {'oracle':>7} " + " ".join(f"{k:>10}" for k in PRM_RULES))
    for n in [int(x) for x in args.budgets.split(",")]:
        r = evaluate(pool, n)
        print(f"{n:>3} {r['oracle']:>7} " + " ".join(f"{r[k]:>10}" for k in PRM_RULES)
              + f"   (q={r['questions']})")

    # per-question agreement between PRM-min pick and vote pick
    print("\nper-question: correct candidate exists / prm_min picked correct / vote picked correct")
    for qid, rows in sorted(pool.items()):
        gs: dict[str, list[dict]] = defaultdict(list)
        for r in rows:
            gs[r["group"]].append(r)
        vote = max(gs, key=lambda k: (len(gs[k]), -min(r["index"] for r in gs[k])))
        v_ok = any(r["correct"] for r in gs[vote])
        cand = [r for r in rows if r["min"] is not None]
        pick = max(cand, key=lambda r: r["min"]) if cand else None
        p_ok = bool(pick and pick["correct"])
        has = any(r["correct"] for r in rows)
        print(f"  {qid:38s} has={int(has)} prm={int(p_ok)} vote={int(v_ok)}")


if __name__ == "__main__":
    main()
