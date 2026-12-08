"""Selection accuracy for the PRM (V4) on the OlymMATH development pool.

Reuses the symbolic answer grouping cached by ``v3_combos_symbolic.py`` so no answer is
re-parsed and no correctness label enters the grouping.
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval", required=True)
    ap.add_argument("--prm", required=True)
    ap.add_argument("--budgets", default="2,4,8")
    ap.add_argument("--tag", default="olym")
    args = ap.parse_args()

    parsed = json.loads((CACHE_DIR / f"{args.tag}.json").read_text(encoding="utf8"))
    prm = {r["candidate_id"]: r for r in read_jsonl(Path(args.prm))}

    pool: dict[str, list[dict]] = defaultdict(list)
    for c in read_jsonl(Path(args.eval) / "candidate-evaluations.jsonl"):
        if c.get("execution_status") != "completed":
            continue
        p = parsed.get(c["candidate_id"]) or {}
        key = p.get("key") if p.get("status") == "parsed" else f"bad:{c['candidate_id']}"
        s = prm.get(c["candidate_id"]) or {}
        pool[c["question_id"]].append({
            "index": int(c["candidate_index"]),
            "correct": bool(c["correct"]),
            "group": key,
            "min": s.get("min"), "mean": s.get("mean"), "last": s.get("last"),
        })
    for rows in pool.values():
        rows.sort(key=lambda r: r["index"])

    rules = {
        "prm_min": lambda g: max((r for r in g if r["min"] is not None),
                                 key=lambda r: r["min"], default=None),
        "prm_mean": lambda g: max((r for r in g if r["mean"] is not None),
                                  key=lambda r: r["mean"], default=None),
        "prm_last": lambda g: max((r for r in g if r["last"] is not None),
                                  key=lambda r: r["last"], default=None),
    }

    print(f"{'N':>3} {'oracle':>7} " + " ".join(f"{k:>10}" for k in rules))
    for n in [int(x) for x in args.budgets.split(",")]:
        acc = dict.fromkeys(rules, 0)
        oracle = 0
        used = 0
        for _, rows in sorted(pool.items()):
            sub = [r for r in rows if r["index"] <= n]
            if not sub:
                continue
            used += 1
            oracle += int(any(r["correct"] for r in sub))
            gs: dict[str, list[dict]] = defaultdict(list)
            for r in sub:
                gs[r["group"]].append(r)
            for name, fn in rules.items():
                pick = fn(sub)
                if pick is not None and any(r["index"] == pick["index"] and r["correct"] for r in sub):
                    acc[name] += 1
        print(f"{n:>3} {oracle:>7} " + " ".join(f"{acc[k]:>10}" for k in rules)
              + f"   (q={used})")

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

