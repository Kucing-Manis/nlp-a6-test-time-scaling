"""N=10 extras the bucket script does not cover.

Three things the per-benchmark N=8 tables cannot answer at N=10:

1. **Pooled tables.** AIME and OlymMATH are reported together over all 80 questions, so the
   equal-frequency bins are 16 questions each and the frontier verifies 0 / 24 / 40 / 56 / 80.
2. **The prompted judges in the bucket table.** V1 and V2 get the same fix/break columns as V3/V4,
   because the only defensible prompted-versus-pretrained comparison lives in `tie` and `near`.
3. **V1/V2 on a common support.** V1 scores 651 of 800 candidates and V2 771; comparing their totals
   would compare coverage, not skill. The table below restricts every decision to the question x
   candidate pairs that both verifiers scored, and states how many questions that leaves.

It also recomputes `p1` and the gate at N=10. No N=8 threshold is carried over.

Offline: reads saved candidates, saved scores and labels only.
"""

import argparse
import json
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import phase2_buckets as pb  # noqa: E402
import v3_combos_symbolic as v3  # noqa: E402

N = 10
BENCHMARKS = {
    "aime": {"eval": "artifacts/extension-scores-n10/labels/aime", "tag": "aime-n10",
             "prefix": "n10-aime", "label": "AIME"},
    "olymmath": {"eval": "artifacts/extension-scores-n10/labels/olymmath", "tag": "olym-n10",
                 "prefix": "n10-olymmath", "label": "OlymMATH"},
}
PROMPTED = {"v1": "artifacts/extension-scores-n10/prompted/v1.jsonl",
            "v2": "artifacts/extension-scores-n10/prompted/v2.jsonl"}
LABELS = {"v1": "V1 outcome", "v2": "V2 process"}
COLUMNS = [("orm_0.6b", "ORM 0.6B"), ("orm_1.7b", "ORM 1.7B"), ("prm", "PRM min"),
           ("v1", "V1"), ("v2", "V2")]
FRACTIONS = (0, 30, 50, 70, 100)


def build_pools(root: Path, timeout: float) -> dict:
    pools = {}
    for bench, meta in BENCHMARKS.items():
        for key, kind, suffix, _label in pb.VERIFIERS:
            scores = root / f"{meta['prefix']}-{suffix}" / "scores.jsonl"
            if kind == "orm":
                pools[bench, key] = pb.build_orm_pool(meta["eval"], meta["tag"], scores, timeout)
            else:
                pools[bench, key] = pb.build_prm_pool(meta["eval"], meta["tag"], scores)
    return pools


def prompted_records(pool: dict, prompted: dict, n: int) -> list[dict]:
    """The same record shape ``pb.analyse`` produces, with a prompted judge as the verifier."""
    records = []
    for question_id in sorted(pool):
        sub = [row for row in pool[question_id] if row["index"] <= n]
        if len(sub) < n:
            continue
        groups = v3.group(sub)
        vote_correct = v3.is_correct(groups[v3.RULES["vote"](groups)])
        rows = prompted.get(question_id, [])
        pick = pb.prompted_pick(rows, n)
        labels = {row["candidate_id"]: row["correct"] for row in sub}
        available = pick is not None
        verifier_correct = labels[pick] if available else vote_correct
        records.append({
            "question_id": question_id, "bucket": pb.bucket_of(pb.signals(sub, n)),
            **pb.signals(sub, n), "oracle": any(row["correct"] for row in sub),
            "vote_correct": vote_correct, "verifier_correct": verifier_correct,
            "verifier_available": available,
            "scored_slots": sum(1 for row in rows if row["index"] <= n and row["usable"]),
            "fix": verifier_correct and not vote_correct,
            "break": vote_correct and not verifier_correct,
        })
    return records


def common_support(pool: dict, v1: dict, v2: dict, n: int, benchmark: str) -> list[dict]:
    """Per question, restrict to the slots both prompted judges actually scored."""
    rows = []
    for question_id in sorted(pool):
        sub = [row for row in pool[question_id] if row["index"] <= n]
        if len(sub) < n:
            continue
        usable = {}
        for name, prompted in (("v1", v1), ("v2", v2)):
            usable[name] = {row["index"]: row for row in prompted.get(question_id, [])
                            if row["usable"] and row["index"] <= n}
        shared = sorted(set(usable["v1"]) & set(usable["v2"]))
        if not shared:
            continue
        common = [row for row in sub if row["index"] in set(shared)]
        groups = v3.group(common)
        labels = {row["candidate_id"]: row["correct"] for row in common}
        picks = {}
        for name in ("v1", "v2"):
            best = max((usable[name][index] for index in shared), key=lambda row: (row["raw"], -row["index"]))
            picks[name] = best["candidate_id"]
        rows.append({
            "question_id": question_id, "benchmark": benchmark, "slots": len(shared),
            "vote_correct": v3.is_correct(groups[v3.RULES["vote"](groups)]),
            "v1_correct": labels[picks["v1"]], "v2_correct": labels[picks["v2"]],
        })
    return rows


def cell(records: list[dict]) -> str:
    correct = sum(1 for row in records if row["verifier_correct"])
    fixes = sum(1 for row in records if row["fix"])
    breaks = sum(1 for row in records if row["break"])
    return f"{correct}/{len(records)} ({fixes}+/{breaks}-)"


def wide_table(title: str, groups: list[tuple[str, set[str]]], pooled: dict) -> None:
    """One row per group; each verifier column is accuracy (fixes+ / breaks-)."""
    print(f"### {title}")
    print()
    print("| group | questions | vote | " + " | ".join(label for _key, label in COLUMNS) + " |")
    print("|---|---:|---:|" + "---|" * len(COLUMNS))
    for name, ids in groups:
        rows = {key: [r for r in pooled[key] if r["question_id"] in ids] for key, _label in COLUMNS}
        n = len(rows["orm_0.6b"])
        vote_correct = sum(1 for r in rows["orm_0.6b"] if r["vote_correct"])
        cells = " | ".join(cell(rows[key]) for key, _label in COLUMNS)
        print(f"| {name} | {n} | {vote_correct}/{n} | {cells} |")
    print()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=Path("artifacts/extension-scores-n10"))
    parser.add_argument("--out", type=Path, default=Path("artifacts/extension-scores-n10/phase2"))
    parser.add_argument("--timeout", type=float, default=8.0)
    args = parser.parse_args(argv)

    pools = build_pools(args.root, args.timeout)
    prompted = {name: pb.load_prompted(Path(path)) for name, path in PROMPTED.items()}

    records: dict[tuple[str, str], list[dict]] = {}
    for bench, _meta in BENCHMARKS.items():
        for key, kind, _suffix, _label in pb.VERIFIERS:
            records[bench, key] = pb.analyse(pools[bench, key], N, kind)
        for name in PROMPTED:
            records[bench, name] = prompted_records(pools[bench, "orm_0.6b"], prompted[name], N)

    pooled = {key: [r for bench in BENCHMARKS for r in records[bench, key]] for key, _ in COLUMNS}
    vote_rows = pooled["orm_0.6b"]
    print(f"## Pooled — {len(vote_rows)} questions at N={N}")
    print()
    print(f"oracle {sum(1 for r in vote_rows if r['oracle'])}/{len(vote_rows)} | "
          f"buckets {dict(Counter(r['bucket'] for r in vote_rows))}")
    print()

    wide_table("A. Structural buckets (pooled, 80 questions)",
               [(name, {r["question_id"] for r in vote_rows if r["bucket"] == name})
                for name, _rule in pb.BUCKETS], pooled)

    print("### A2. Structural buckets by benchmark — prompted judges only")
    print()
    print("| benchmark | bucket | questions | vote | V1 | V2 |")
    print("|---|---|---:|---:|---:|---:|")
    for bench in BENCHMARKS:
        for name, _rule in pb.BUCKETS:
            rows = [r for r in records[bench, "orm_0.6b"] if r["bucket"] == name]
            if not rows:
                continue
            v1_rows = [r for r in records[bench, "v1"] if r["bucket"] == name]
            v2_rows = [r for r in records[bench, "v2"] if r["bucket"] == name]
            print(f"| {BENCHMARKS[bench]['label']} | {name} | {len(rows)} | "
                  f"{sum(1 for r in rows if r['vote_correct'])}/{len(rows)} | "
                  f"{cell(v1_rows)} | {cell(v2_rows)} |")
    print()

    ordered = pb.rank_order(vote_rows)
    q = len(ordered)
    bin_groups = []
    for i in range(pb.N_BINS):
        chunk_ids = {r["question_id"] for r in ordered[(i * q) // pb.N_BINS:((i + 1) * q) // pb.N_BINS]}
        bin_groups.append((f"bin{i + 1}", chunk_ids))
    wide_table("B. Equal-frequency bins (pooled, 16 questions each)", bin_groups, pooled)

    print("### C. Gate frontier (pooled: verify the m lowest-p1 questions, vote the rest)")
    print()
    tables = {key: pb.frontier_table(pooled[key]) for key, _label in COLUMNS}
    print("| verify m | implied g | " + " | ".join(label for _key, label in COLUMNS) + " |")
    print("|---:|---:|" + "---|" * len(COLUMNS))
    for i, _pct in enumerate(FRACTIONS):
        m = tables["orm_0.6b"][i]["verify"]
        g = tables["orm_0.6b"][i]["implied_g"]
        cells = " | ".join(f"{tables[key][i]['correct']}/{q}" for key, _label in COLUMNS)
        print(f"| {m} | {'—' if g is None else f'{g:.2f}'} | {cells} |")
    print()

    support = common_support(pools["aime", "orm_0.6b"], prompted["v1"], prompted["v2"], N, "aime") + \
        common_support(pools["olymmath", "orm_0.6b"], prompted["v1"], prompted["v2"], N, "olymmath-hard")
    print("### D. V1/V2 common support (only slots both judges scored)")
    print()
    print(f"questions {len(support)}/80 | shared slots {sum(r['slots'] for r in support)} | "
          f"vote {sum(1 for r in support if r['vote_correct'])}/{len(support)} | "
          f"V1 {sum(1 for r in support if r['v1_correct'])}/{len(support)} | "
          f"V2 {sum(1 for r in support if r['v2_correct'])}/{len(support)}")
    print()
    print("| benchmark | questions | slots | vote | V1 | V2 | V1 only | V2 only |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for bench in ("aime", "olymmath-hard"):
        rows = [r for r in support if r["benchmark"] == bench]
        if not rows:
            continue
        print(f"| {bench} | {len(rows)} | {sum(r['slots'] for r in rows)} | "
              f"{sum(1 for r in rows if r['vote_correct'])}/{len(rows)} | "
              f"{sum(1 for r in rows if r['v1_correct'])}/{len(rows)} | "
              f"{sum(1 for r in rows if r['v2_correct'])}/{len(rows)} | "
              f"{sum(1 for r in rows if r['v1_correct'] and not r['v2_correct'])} | "
              f"{sum(1 for r in rows if r['v2_correct'] and not r['v1_correct'])} |")
    print()

    print(f"### E. Gate calibration at N={N} (recomputed, not ported)")
    print()
    values = Counter(r["p1"] for r in vote_rows)
    ordered_p1 = sorted(r["p1"] for r in vote_rows)
    print(f"p1 distribution over {q} questions: distinct {len(values)} | min {ordered_p1[0]:.2f} | "
          f"median {ordered_p1[q // 2]:.2f} | max {ordered_p1[-1]:.2f} | p1 == 1: {values[1.0]}")
    print()
    print("| fraction | m = round(f·80) | implied g | verify (p1 < g) |")
    print("|---:|---:|---:|---:|")
    for pct in FRACTIONS:
        m = round(Fraction(pct, 100) * q)
        g = ordered[m - 1]["p1"] if m else None
        strict = sum(1 for r in vote_rows if g is not None and r["p1"] < g)
        print(f"| {pct}% | {m} | {'—' if g is None else f'{g:.2f}'} | {strict} |")
    print()
    print("| fraction | two-level verify (tie+near, capped) | " +
          " | ".join(label for _key, label in COLUMNS) + " |")
    print("|---:|---:|" + "---|" * len(COLUMNS))
    for pct in FRACTIONS:
        table = {key: pb.two_level_table(pooled[key], ("tie", "near"), (pct,))[0] for key, _ in COLUMNS}
        verify = next(iter(table.values()))["verify"]
        cells = " | ".join(f"{table[key]['correct']}/{q}" for key, _ in COLUMNS)
        print(f"| {pct}% | {verify} | {cells} |")
    print()

    payload = {
        "n": N, "questions": q,
        "buckets": {name: sum(1 for r in vote_rows if r["bucket"] == name) for name, _rule in pb.BUCKETS},
        "pooled": {
            key: {
                "correct": sum(1 for r in pooled[key] if r["verifier_correct"]),
                "fixes": sum(1 for r in pooled[key] if r["fix"]),
                "breaks": sum(1 for r in pooled[key] if r["break"]),
                "available": sum(1 for r in pooled[key] if r["verifier_available"]),
                "buckets": pb.bucket_table(pooled[key]),
                "bins": pb.bin_table(pooled[key]),
                "frontier": pb.frontier_table(pooled[key]),
            } for key, _label in COLUMNS
        },
        "common_support": {
            "questions": len(support), "slots": sum(r["slots"] for r in support),
            "vote": sum(1 for r in support if r["vote_correct"]),
            "v1": sum(1 for r in support if r["v1_correct"]),
            "v2": sum(1 for r in support if r["v2_correct"]),
            "per_question": support,
        },
        "p1_distribution": {str(k): v for k, v in sorted(values.items())},
    }
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / "phase2-n10-extras.json"
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {path.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
