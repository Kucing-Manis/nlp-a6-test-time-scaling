"""N=10 tables under convention B (strict local-verifier candidates).

Convention B, fixed 2026-12-16:
- V1/V2 are unchanged: only candidates whose final answer parses are scored; the
  judges' own output failures stay missing scores; a missing score is never zero.
- V3/V4: a candidate is selectable only when (i) its final answer parses and
  (ii) its local score row is usable: status == "scored", not truncated, and the
  score/min field is present. Unparseable and truncated candidates stay in the
  vote and in the 80-question denominator, but they are not answer groups the
  local verifier may choose.

Writes to ``artifacts/extension-scores-n10/phase2-b/`` and leaves the original
``phase2/`` outputs untouched.
"""

import argparse
import json
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import phase2_buckets as pb  # noqa: E402
import phase2_n10_extras as pe  # noqa: E402
import v3_combos_symbolic as v3  # noqa: E402

N = 10
BENCHMARKS = pe.BENCHMARKS
PROMPTED = pe.PROMPTED
COLUMNS = pe.COLUMNS
FRACTIONS = pe.FRACTIONS


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def local_score_info(root: Path, meta: dict, suffix: str) -> dict:
    """Usable local score values plus the flags that make a row unusable."""
    path = root / f"{meta['prefix']}-{suffix}" / "scores.jsonl"
    field = "score" if suffix.startswith("orm") else "min"
    usable: dict[str, float] = {}
    truncated: set[str] = set()
    failed: set[str] = set()
    for row in read_jsonl(path):
        cid = row["candidate_id"]
        if row.get("truncated"):
            truncated.add(cid)
        if row.get("status") != "scored" or row.get(field) is None:
            failed.add(cid)
        if (row.get("status") == "scored" and not row.get("truncated")
                and row.get(field) is not None):
            usable[cid] = row[field]
    return {"value": usable, "truncated": truncated, "failed": failed}


def strict_local_records(pool: dict, usable: dict[str, float], n: int) -> list[dict]:
    """One record per question; the local verifier may choose only parsed answers."""
    records = []
    for question_id in sorted(pool):
        sub = [row for row in pool[question_id] if row["index"] <= n]
        if len(sub) < n:
            continue
        groups = v3.group(sub)
        sig = pb.signals(sub, n)
        vote_key = v3.RULES["vote"](groups)
        vote_correct = v3.is_correct(groups[vote_key])

        scored = {}
        for key, group in groups.items():
            if str(key).startswith("bad:"):
                continue
            values = [usable[row["candidate_id"]] for row in group
                      if row["candidate_id"] in usable]
            if values:
                scored[key] = (max(values), -min(row["index"] for row in group))
        pick_key = max(scored, key=scored.get) if scored else None
        available = pick_key is not None
        verifier_correct = v3.is_correct(groups[pick_key]) if available else vote_correct
        usable_slots = sum(1 for row in sub if row["candidate_id"] in usable
                           and not str(row["group"]).startswith("bad:"))
        records.append({
            "question_id": question_id,
            "bucket": pb.bucket_of(sig),
            **sig,
            "oracle": any(row["correct"] for row in sub),
            "vote_correct": vote_correct,
            "verifier_correct": verifier_correct,
            "verifier_available": available,
            "scored_slots": usable_slots,
            "fix": verifier_correct and not vote_correct,
            "break": vote_correct and not verifier_correct,
        })
    return records


def prompted_coverage(path: Path) -> dict:
    rows = read_jsonl(path)
    counts = Counter(row.get("score_status") for row in rows)
    scored = counts.get("scored", 0)
    ineligible = counts.get("ineligible", 0)
    return {"usable": scored, "ineligible": ineligible, "other_failures": len(rows) - scored - ineligible}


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
        cells = " | ".join(pe.cell(rows[key]) for key, _label in COLUMNS)
        print(f"| {name} | {n} | {vote_correct}/{n} | {cells} |")
    print()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=Path("artifacts/extension-scores-n10"))
    parser.add_argument("--out", type=Path, default=Path("artifacts/extension-scores-n10/phase2-b"))
    parser.add_argument("--timeout", type=float, default=8.0)
    args = parser.parse_args(argv)

    pools = pe.build_pools(args.root, args.timeout)
    prompted = {name: pb.load_prompted(Path(path)) for name, path in PROMPTED.items()}
    local_info = {
        (bench, key): local_score_info(args.root, meta, suffix)
        for bench, meta in BENCHMARKS.items()
        for key, _kind, suffix, _label in pb.VERIFIERS
    }

    records: dict[tuple[str, str], list[dict]] = {}
    for bench, _meta in BENCHMARKS.items():
        for key, _kind, _suffix, _label in pb.VERIFIERS:
            records[bench, key] = strict_local_records(
                pools[bench, key], local_info[bench, key]["value"], N)
        for name in PROMPTED:
            records[bench, name] = pe.prompted_records(
                pools[bench, "orm_0.6b"], prompted[name], N)

    pooled = {key: [r for bench in BENCHMARKS for r in records[bench, key]]
              for key, _label in COLUMNS}
    vote_rows = pooled["orm_0.6b"]
    q = len(vote_rows)
    print(f"## Convention B — {q} questions at N={N}")
    print()
    print(f"oracle {sum(1 for r in vote_rows if r['oracle'])}/{q} | "
          f"buckets {dict(Counter(r['bucket'] for r in vote_rows))}")
    print()

    print("### Coverage under B")
    print()
    print("| verifier | usable slots / 800 | ineligible | truncated | other failures |")
    print("|---|---:|---:|---:|---:|")
    bad = {
        bench: {row["candidate_id"] for rows in pools[bench, "orm_0.6b"].values()
                for row in rows if str(row["group"]).startswith("bad:")}
        for bench in BENCHMARKS
    }
    coverage = {}
    for name, path in PROMPTED.items():
        cov = prompted_coverage(Path(path))
        coverage[name] = cov
        print(f"| {name.upper()} | {cov['usable']}/800 | {cov['ineligible']} | — | {cov['other_failures']} |")
    for key, _kind, _suffix, label in pb.VERIFIERS:
        info = local_info
        usable = sum(1 for bench in BENCHMARKS
                     for cid in info[bench, key]["value"]
                     if cid not in bad[bench])
        trunc = set().union(*(info[bench, key]["truncated"] for bench in BENCHMARKS))
        failed = set().union(*(info[bench, key]["failed"] for bench in BENCHMARKS))
        unparsed = set().union(*(bad[bench] for bench in BENCHMARKS))
        cover = {"usable": usable, "ineligible": len(unparsed),
                 "truncated": len(trunc), "other_failures": len(failed - unparsed - trunc)}
        coverage[key] = cover
        print(f"| {label} | {usable}/800 | {cover['ineligible']} | {cover['truncated']} | {cover['other_failures']} |")
    print()

    wide_table("A. Structural buckets (pooled, 80 questions)",
               [(name, {r["question_id"] for r in vote_rows if r["bucket"] == name})
                for name, _rule in pb.BUCKETS], pooled)

    print("### A2. Structural buckets by benchmark (all five verifiers)")
    print()
    print("| benchmark | bucket | questions | vote | " + " | ".join(label for _key, label in COLUMNS) + " |")
    print("|---|---|---:|---:|" + "---|" * len(COLUMNS))
    for bench in BENCHMARKS:
        for name, _rule in pb.BUCKETS:
            rows = [r for r in records[bench, "orm_0.6b"] if r["bucket"] == name]
            if not rows:
                continue
            cells = " | ".join(pe.cell([r for r in records[bench, key] if r["bucket"] == name])
                               for key, _label in COLUMNS)
            print(f"| {BENCHMARKS[bench]['label']} | {name} | {len(rows)} | "
                  f"{sum(1 for r in rows if r['vote_correct'])}/{len(rows)} | {cells} |")
    print()

    ordered = pb.rank_order(vote_rows)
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

    support = pe.common_support(pools["aime", "orm_0.6b"], prompted["v1"], prompted["v2"], N, "aime") + \
        pe.common_support(pools["olymmath", "orm_0.6b"], prompted["v1"], prompted["v2"], N, "olymmath")
    print("### D. V1/V2 common support (unchanged by B)")
    print()
    print(f"questions {len(support)}/80 | shared slots {sum(r['slots'] for r in support)} | "
          f"vote {sum(1 for r in support if r['vote_correct'])}/{len(support)} | "
          f"V1 {sum(1 for r in support if r['v1_correct'])}/{len(support)} | "
          f"V2 {sum(1 for r in support if r['v2_correct'])}/{len(support)}")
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
        strict_count = sum(1 for r in vote_rows if g is not None and r["p1"] < g)
        print(f"| {pct}% | {m} | {'—' if g is None else f'{g:.2f}'} | {strict_count} |")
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
        "convention": "B",
        "n": N,
        "questions": q,
        "coverage": coverage,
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
        "per_benchmark": {
            bench: {
                key: {
                    "correct": sum(1 for r in records[bench, key] if r["verifier_correct"]),
                    "fixes": sum(1 for r in records[bench, key] if r["fix"]),
                    "breaks": sum(1 for r in records[bench, key] if r["break"]),
                    "available": sum(1 for r in records[bench, key] if r["verifier_available"]),
                    "buckets": pb.bucket_table(records[bench, key]),
                    "bins": pb.bin_table(records[bench, key]),
                    "frontier": pb.frontier_table(records[bench, key]),
                } for key, _label in COLUMNS
            } for bench in BENCHMARKS
        },
        "common_support": {
            "questions": len(support), "slots": sum(r["slots"] for r in support),
            "vote": sum(1 for r in support if r["vote_correct"]),
            "v1": sum(1 for r in support if r["v1_correct"]),
            "v2": sum(1 for r in support if r["v2_correct"]),
            "per_question": support,
        },
        "p1_distribution": {str(k): v for k, v in sorted(values.items())},
        "records": {key: pooled[key] for key, _label in COLUMNS},
    }
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / "phase2-n10-b.json"
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {path.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
