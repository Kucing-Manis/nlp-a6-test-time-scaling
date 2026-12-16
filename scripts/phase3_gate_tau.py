"""G only vs G+tau at N=10 under convention B (the six gate configurations).

The gate is the frozen two-level gate: bucket filter (tie + near) then at most
m = round(f * 80) questions by (p1, question_id). On dev the 17 eligible questions
are all verified at f in {30, 50, 70} percent.

The verifier's answer is the answer group with the highest group score. Two group
aggregations are computed: best member ("best", the pre-declared primary) and score
sum ("sum", secondary). G only takes the verifier's answer unconditionally after the
gate fires. G+tau overrides only when the verifier answer's lead over the vote
answer is greater than tau * sigma, where sigma is the population standard deviation
of that question's usable candidate scores. The lead is the difference of the two
group scores under the same aggregation. Missing scores, unparseable answers and
truncated local inputs are unusable per convention B.

tau is calibrated on dev by leave-one-question-out: for each held-out question the
best tau is chosen on the other 79, then applied to the held-out question. Ties in
training accuracy pick the more conservative (larger) tau; the full grid and plateau
are reported rather than one "best" tau.
"""

import argparse
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import phase2_buckets as pb  # noqa: E402
import phase2_n10_b as pb2  # noqa: E402
import phase2_n10_extras as pe  # noqa: E402
import v3_combos_symbolic as v3  # noqa: E402

N = 10
BENCHMARKS = pe.BENCHMARKS
PROMPTED = pe.PROMPTED
COLUMNS = pe.COLUMNS
FRACTIONS = (30, 50, 70)
TAU_GRID = (0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 5.0, 10.0, 100.0)
ALL_TAUS = (*TAU_GRID, "inf")


def stdev(values):
    return statistics.pstdev(values) if len(values) >= 2 else None


def build_questions(pools: dict) -> list[dict]:
    questions = []
    for bench in BENCHMARKS:
        pool = pools[bench, "orm_0.6b"]
        for question_id in sorted(pool):
            sub = [row for row in pool[question_id] if row["index"] <= N]
            if len(sub) < N:
                continue
            groups = v3.group(sub)
            parsed = {key: group for key, group in groups.items()
                      if not str(key).startswith("bad:")}
            signals = pb.signals(sub, N)
            vote_key = v3.RULES["vote"](groups)
            questions.append({
                "benchmark": bench,
                "question_id": question_id,
                "sub": sub,
                "parsed": parsed,
                "parsed_ids": {row["candidate_id"] for group in parsed.values() for row in group},
                "signals": signals,
                "bucket": pb.bucket_of(signals),
                "vote_key": vote_key,
                "vote_correct": v3.is_correct(groups[vote_key]),
            })
    return questions


def question_scores(key: str, question: dict, local_info: dict, prompted: dict) -> dict:
    if key in prompted:
        rows = prompted[key].get(question["question_id"], [])
        return {row["candidate_id"]: row["raw"] for row in rows
                if row["index"] <= N and row["usable"]
                and row["candidate_id"] in question["parsed_ids"]}
    usable = local_info[question["benchmark"], key]["value"]
    return {row["candidate_id"]: usable[row["candidate_id"]]
            for group in question["parsed"].values() for row in group
            if row["candidate_id"] in usable}


def group_scores(question: dict, score_map: dict, aggregation: str) -> dict:
    out = {}
    for key, group in question["parsed"].items():
        values = [score_map[row["candidate_id"]] for row in group
                  if row["candidate_id"] in score_map]
        if not values:
            continue
        out[key] = max(values) if aggregation == "best" else sum(values)
    return out


def pick_group(question: dict, scores: dict):
    if not scores:
        return None
    return max(scores, key=lambda key: (scores[key], -min(row["index"] for row in question["parsed"][key])))


def build_records(key: str, questions: list[dict], local_info: dict, prompted: dict,
                  aggregation: str) -> list[dict]:
    records = []
    for question in questions:
        score_map = question_scores(key, question, local_info, prompted)
        scores = group_scores(question, score_map, aggregation)
        pick = pick_group(question, scores)
        available = pick is not None
        pick_correct = v3.is_correct(question["parsed"][pick]) if available else question["vote_correct"]
        lead = None
        if available and question["vote_key"] in scores:
            lead = scores[pick] - scores[question["vote_key"]]
        sigma = stdev(list(score_map.values()))
        records.append({
            **question,
            "available": available,
            "pick": pick,
            "pick_correct": pick_correct,
            "lead": lead,
            "sigma": sigma,
            "group_scores": scores,
        })
    return records


def verified_sets(questions: list[dict]) -> dict[int, set[str]]:
    eligible = sorted((q for q in questions if q["bucket"] in ("tie", "near")),
                      key=lambda q: (q["signals"]["p1"], q["question_id"]))
    out = {}
    for pct in FRACTIONS:
        m = round(Fraction(pct, 100) * len(questions))
        out[pct] = {q["question_id"] for q in eligible[:min(m, len(eligible))]}
    return out


def outcome(record: dict, verified: set[str], family: str, tau) -> tuple[bool, bool]:
    """Return (correct, answer_changed)."""
    if record["question_id"] not in verified or not record["available"]:
        return bool(record["vote_correct"]), False
    if family == "g_only":
        changed = record["pick"] != record["vote_key"]
        return bool(record["pick_correct"]), changed
    if tau == "inf":
        return bool(record["vote_correct"]), False
    sigma = record["sigma"]
    lead = record["lead"]
    if lead is None or sigma is None or sigma <= 0:
        return bool(record["vote_correct"]), False
    if lead > float(tau) * sigma and record["pick"] != record["vote_key"]:
        return bool(record["pick_correct"]), True
    return bool(record["vote_correct"]), False


def summarize(records: list[dict], verified: set[str], family: str, tau) -> dict:
    correct = fixes = breaks = changed = 0
    for record in records:
        got, switched = outcome(record, verified, family, tau)
        correct += int(got)
        changed += int(switched)
        fixes += int(got and not record["vote_correct"])
        breaks += int(record["vote_correct"] and not got)
    return {"correct": correct, "questions": len(records), "fixes": fixes,
            "breaks": breaks, "changed": changed, "verified": len(verified)}


def sign_test_p(better: int, worse: int) -> float:
    """One-sided exact sign-test tail P(X >= better) under p = 1/2."""
    n = better + worse
    if n == 0:
        return 1.0
    return sum(math.comb(n, k) for k in range(better, n + 1)) / (2 ** n)


def cv_for(records: list[dict], verified: set[str]) -> dict:
    """Leave-one-question-out selection of tau over the full grid."""
    # For each grid value, store its correctness vector.
    vectors = {}
    for candidate_tau in ALL_TAUS:
        vectors[candidate_tau] = [outcome(record, verified, "g_tau", candidate_tau)[0]
                                  for record in records]
    totals = {tau: sum(vector) for tau, vector in vectors.items()}
    selected = Counter()
    held_out_correct = 0
    for i, record in enumerate(records):
        best = None
        best_total = -1
        for candidate_tau in ALL_TAUS:
            train = totals[candidate_tau] - int(vectors[candidate_tau][i])
            if train > best_total or (train == best_total and ALL_TAUS.index(candidate_tau) > ALL_TAUS.index(best)):
                best_total = train
                best = candidate_tau
        selected[best] += 1
        held_out_correct += int(vectors[best][i])
    return {
        "held_out_correct": held_out_correct,
        "questions": len(records),
        "accuracy": held_out_correct / len(records),
        "selected_tau": {str(tau): count for tau, count in sorted(selected.items(), key=lambda x: str(x[0]))},
    }


def print_table(key: str, label: str, records: list[dict], weights: dict, result: dict) -> None:
    print(f"### {label}")
    print()
    print("| aggregation | fraction | family | tau | correct | fixes | breaks | changed |")
    print("|---|---:|---|---:|---:|---:|---:|---:|")
    for aggregation in ("best", "sum"):
        block = result["verifiers"][key][aggregation]
        for pct in FRACTIONS:
            g_only = block[str(pct)]["g_only"]
            print(f"| {aggregation} | {pct}% | G only | — | {g_only['correct']}/{g_only['questions']} | "
                  f"{g_only['fixes']} | {g_only['breaks']} | {g_only['changed']} |")
            grid = block[str(pct)]["g_tau"]
            chosen_tau = grid["dev_best_tau"]
            row = grid["grid"][str(chosen_tau)]
            print(f"| {aggregation} | {pct}% | G+τ | {chosen_tau} | {row['correct']}/{row['questions']} | "
                  f"{row['fixes']} | {row['breaks']} | {row['changed']} |")
        print()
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
        (bench, key): pb2.local_score_info(args.root, meta, suffix)
        for bench, meta in BENCHMARKS.items()
        for key, _kind, suffix, _label in pb.VERIFIERS
    }
    questions = build_questions(pools)
    verified = verified_sets(questions)

    result = {
        "convention": "B",
        "n": N,
        "questions": len(questions),
        "gate": {
            "allowed_buckets": ["tie", "near"],
            "eligible": sum(1 for q in questions if q["bucket"] in ("tie", "near")),
            "eligible_by_benchmark": {
                bench: sum(1 for q in questions if q["benchmark"] == bench and q["bucket"] in ("tie", "near"))
                for bench in BENCHMARKS
            },
            "fractions": {
                str(pct): {"m": round(Fraction(pct, 100) * len(questions)),
                           "verified": len(verified[pct])}
                for pct in FRACTIONS
            },
        },
        "tau_grid": list(ALL_TAUS),
        "verifiers": {},
    }

    print(f"## G/G+τ at N={N} (convention B)")
    print()
    print(f"eligible {result['gate']['eligible']} "
          f"({result['gate']['eligible_by_benchmark']}); "
          f"m {result['gate']['fractions']}; verified sets are identical at 30/50/70%.")
    print()

    for key, _label in COLUMNS:
        result["verifiers"][key] = {}
        for aggregation in ("best", "sum"):
            records = build_records(key, questions, local_info, prompted, aggregation)
            block = {}
            for pct in FRACTIONS:
                g_only = summarize(records, verified[pct], "g_only", None)
                grid = {}
                for tau in ALL_TAUS:
                    grid[str(tau)] = summarize(records, verified[pct], "g_tau", tau)
                dev_best = max(ALL_TAUS, key=lambda tau: (grid[str(tau)]["correct"], ALL_TAUS.index(tau)))
                plateau = [tau for tau in ALL_TAUS
                           if grid[str(tau)]["correct"] == grid[str(dev_best)]["correct"]]
                cv = cv_for(records, verified[pct])
                better = worse = 0
                for record in records:
                    go, _ = outcome(record, verified[pct], "g_only", None)
                    gt, _ = outcome(record, verified[pct], "g_tau", dev_best)
                    if not go and gt:
                        better += 1
                    elif go and not gt:
                        worse += 1
                vs_g_only = {
                    "better": better,
                    "worse": worse,
                    "discordant": better + worse,
                    "one_sided_p": sign_test_p(better, worse),
                }
                block[str(pct)] = {
                    "g_only": g_only,
                    "g_tau": {
                        "grid": grid,
                        "dev_best_tau": str(dev_best),
                        "dev_best": grid[str(dev_best)],
                        "plateau": [str(tau) for tau in plateau],
                        "cv": cv,
                        "vs_g_only": vs_g_only,
                    },
                }
            result["verifiers"][key][aggregation] = block

    # Print score summaries.  Only pooled accuracy is needed for the six-row table;
    # per-benchmark is recomputed in the JSON if wanted later.
    print("| verifier | aggregation | G only | G+τ dev best (tau) | plateau | CV |")
    print("|---|---|---:|---|---|---|")
    for key, _label in COLUMNS:
        for aggregation in ("best", "sum"):
            block = result["verifiers"][key][aggregation]
            g = block["30"]["g_only"]
            gt = block["30"]["g_tau"]
            print(f"| {key} | {aggregation} | {g['correct']}/80 | "
                  f"{gt['dev_best']['correct']}/80 ({gt['dev_best_tau']}) | "
                  f"{', '.join(gt['plateau'])} | {gt['cv']['held_out_correct']}/80 |")
    print()

    print("G only is identical at 30/50/70% and G+τ has the same grid at all three fractions.")
    print()
    print("Full per-verifier tables (G only and G+τ at the dev-best tau):")
    for key, _label in COLUMNS:
        print_table(key, key, None, None, result)

    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / "gate-tau-b.json"
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    print(f"wrote {path.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
