"""Per-benchmark low-confidence gate from local ORM 1.7B scores at N=10 (convention B).

Same confidence statistic and judge rules as the previous (global-order) confidence gate;
the gate grouping and budget are per benchmark (owner decision 2026-12-16):

- For each benchmark b independently: sort that benchmark's questions ascending by
  ``(c_q, question_id)`` and gate only questions of that benchmark. No bucket filter and
  no cross-benchmark ranking.
- Shared fractions f in 5, 10, 30, 50 percent (plus 0 and 100 references):
  ``m_b = (f * Q_b + 99) // 100``; gate the first ``min(m_b, Q_b)`` questions.
- Full granular curve: sweep ``k_b = 0..Q_b`` for each benchmark.
- Non-gated questions output the vote; gated questions take the judge answer (V1 primary,
  V2 secondary, existing candidate-level rules; no usable pick falls back to the vote).
- Cost: one judge call per parseable candidate slot of a gated question.
- Combined appendix: per-benchmark independent gates summed at the same shared fraction.

Offline: reads saved candidates, saved scores, labels and the existing per-benchmark gate
JSON only. Labels are a scorecard only. The held-out archive is never opened.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import phase2_buckets as pb  # noqa: E402
import phase2_n10_b as pb2  # noqa: E402
import phase2_n10_extras as pe  # noqa: E402
import phase3_gate_confidence as pgc  # noqa: E402
import phase3_gate_tau as pg  # noqa: E402

N = 10
BENCHMARKS = pgc.BENCHMARKS
PROMPTED = pgc.PROMPTED
JUDGES = pgc.JUDGES
SENSOR = pgc.SENSOR
AGGREGATION = pgc.AGGREGATION
EXISTING_GATE_NAME = pgc.EXISTING_GATE_NAME
FRACTIONS = (0, 5, 10, 30, 50, 100)
REFERENCE_FRACTIONS = (5, 10, 30, 50)

# Section 3.3 acceptance constants.
EXPECTED_QUESTIONS = {"aime": 50, "olymmath": 30, "total": 80}
EXPECTED_CANDIDATES = {"aime": 500, "olymmath": 300, "total": 800}
EXPECTED_PARSEABLE = {"aime": 485, "olymmath": 287, "total": 772}
EXPECTED_CONFIDENCE = {
    "aime": {"finite": 29, "infinite": 21},
    "olymmath": {"finite": 29, "infinite": 1},
}
EXPECTED_K0 = {"aime": 45, "olymmath": 8}
EXPECTED_ALL = {
    "aime": {"v1": 45, "v2": 45, "calls": 485},
    "olymmath": {"v1": 13, "v2": 13, "calls": 287},
}
# (max correct, first k_b, first calls)
EXPECTED_MILESTONES = {
    "aime": {"v1": (47, 5, 49), "v2": (46, 2, 20)},
    "olymmath": {"v1": (13, 25, 238), "v2": (13, 23, 219)},
}
# f -> (verified k_b, calls, V1 correct, V2 correct)
EXPECTED_FRACTIONS = {
    "aime": {5: (3, 30, 46, 46), 10: (5, 49, 47, 46), 30: (15, 145, 46, 45),
             50: (25, 240, 45, 45), 100: (50, 485, 45, 45)},
    "olymmath": {5: (2, 18, 8, 8), 10: (3, 27, 8, 8), 30: (9, 85, 8, 9),
                 50: (15, 144, 9, 10), 100: (30, 287, 13, 13)},
}
EXPECTED_REFERENCE = {
    "aime": {5: (3, 26, 46, 46), 10: (5, 46, 47, 47), 30: (8, 75, 46, 46), 50: (8, 75, 46, 46)},
    "olymmath": {5: (2, 18, 8, 9), 10: (3, 27, 9, 10), 30: (9, 87, 10, 10), 50: (9, 87, 10, 10)},
}
EXPECTED_COMBINED = {
    0: (53, 53, 0),
    5: (54, 54, 48),
    10: (55, 54, 76),
    30: (54, 54, 230),
    50: (54, 55, 384),
    100: (58, 58, 772),
}


def order_for_json(items: list[dict]) -> list[dict]:
    """Per-benchmark confidence components, ranked within the benchmark."""
    out = []
    for rank, item in enumerate(items, 1):
        out.append({
            "rank": rank,
            "question_id": item["question_id"],
            "benchmark": item["benchmark"],
            "bucket": item["bucket"],
            "s_v": item["s_v"],
            "max_other": item["max_other"],
            "sigma": item["sigma"],
            "c": "inf" if item["c_infinite"] else item["c"],
            "c_infinite": item["c_infinite"],
            "parsed_groups": item["parsed_groups"],
            "parseable_slots": item["parseable_slots"],
        })
    return out


def sweep_benchmark(bench_questions: list[dict], bench_order: list[dict],
                    judge_data: dict) -> list[dict]:
    """k_b = 0..Q_b within one benchmark; gated set is that benchmark's first k_b."""
    points = []
    gated: set[str] = set()
    calls = 0
    for k in range(len(bench_order) + 1):
        if k > 0:
            item = bench_order[k - 1]
            gated.add(item["question_id"])
            calls += item["parseable_slots"]
        if k == 0:
            last_id = None
            last_c = None
        else:
            last_id = bench_order[k - 1]["question_id"]
            last_c = "inf" if bench_order[k - 1]["c_infinite"] else bench_order[k - 1]["c"]
        points.append({
            "k_b": k,
            "calls": calls,
            "last_gated_question_id": last_id,
            "last_gated_c": last_c,
            "v1": pgc.stats_for(bench_questions, gated, "v1", judge_data),
            "v2": pgc.stats_for(bench_questions, gated, "v2", judge_data),
        })
    return points


def fraction_point(sweep: list[dict], fraction: int, q_b: int) -> dict:
    m_b = (fraction * q_b + 99) // 100
    verified = min(m_b, q_b)
    point = sweep[verified]
    return {
        "fraction": fraction,
        "m_b": m_b,
        "verified": verified,
        "k_b": point["k_b"],
        "calls": point["calls"],
        "last_gated_question_id": point["last_gated_question_id"],
        "last_gated_c": point["last_gated_c"],
        "v1": point["v1"],
        "v2": point["v2"],
    }


def milestones_for(sweep: list[dict], q_b: int) -> dict:
    out = {}
    for name in JUDGES:
        max_correct = max(point[name]["correct"] for point in sweep)
        at_max = [point for point in sweep if point[name]["correct"] == max_correct]
        first = at_max[0]
        out[name] = {
            "max_correct": max_correct,
            "questions": q_b,
            "first_k_b": first["k_b"],
            "first_calls": first["calls"],
            "first_last_gated_question_id": first["last_gated_question_id"],
            "first_last_gated_c": first["last_gated_c"],
            "k_b_at_max": [point["k_b"] for point in at_max],
        }
    return out


def reference_rows(gate: dict, bench: str, parseable_by_id: dict[str, int]) -> dict:
    out = {}
    for f in REFERENCE_FRACTIONS:
        frac = gate["gate"]["per_benchmark"][bench]["fractions"][str(f)]
        ids = frac["verified_ids"]
        row = {
            "fraction": f,
            "m_b": frac["m_b"],
            "verified": frac["verified_b"],
            "calls": sum(parseable_by_id[qid] for qid in ids),
        }
        for name in JUDGES:
            src = gate["verifiers"][name]["best"]["per_benchmark"][bench][str(f)]
            row[name] = {key: src[key] for key in
                         ("correct", "questions", "fixes", "breaks", "changed")}
        out[str(f)] = row
    return out


def combined_appendix(per_benchmark: dict) -> dict:
    out = {}
    for f in FRACTIONS:
        aime = per_benchmark["aime"]["fractions"][str(f)]
        olym = per_benchmark["olymmath"]["fractions"][str(f)]
        entry = {
            "fraction": f,
            "aime_k_b": aime["k_b"],
            "olymmath_k_b": olym["k_b"],
            "aime_calls": aime["calls"],
            "olymmath_calls": olym["calls"],
            "calls": aime["calls"] + olym["calls"],
        }
        for name in JUDGES:
            sa, so = aime[name], olym[name]
            entry[name] = {
                "correct": sa["correct"] + so["correct"],
                "questions": sa["questions"] + so["questions"],
                "fixes": sa["fixes"] + so["fixes"],
                "breaks": sa["breaks"] + so["breaks"],
                "changed": sa["changed"] + so["changed"],
            }
        out[str(f)] = entry
    return out


def markdown_lines(result: dict) -> list[str]:
    lines = []
    lines.append(f"## Per-benchmark low-confidence gate from local {SENSOR} scores at N={N} "
                 "(convention B)")
    lines.append("")
    lines.append("Confidence per question (unchanged): c_q = (s(v) - max{s(g): g != v}) / sigma_q, "
                 "s(g) = max usable candidate score in parsed answer group g under ORM 1.7B "
                 "(`best`), v = vote answer group, sigma_q = population stdev of usable candidate "
                 "scores; c_q = +inf when no other parsed group has a score. Per benchmark "
                 "independently: questions sorted ascending by (c_q, question_id), first m_b = "
                 "(f * Q_b + 99) // 100 (or first k_b) gated; no bucket filter; no cross-benchmark "
                 "ranking. Non-gated questions output the vote; gated questions take the judge "
                 "answer (V1 primary, V2 secondary, candidate-level rules; no usable pick falls "
                 "back to the vote). Cost: one judge call per parseable candidate slot of a gated "
                 "question.")
    lines.append("")

    for bench in BENCHMARKS:
        block = result["per_benchmark"][bench]
        label = BENCHMARKS[bench]["label"]
        summary = block["confidence_summary"]
        lines.append(f"## {label} (Q_b = {block['Q_b']}, candidates {block['candidates']}, "
                     f"parseable slots {block['parseable_slots']})")
        lines.append("")
        lines.append("### Confidence summary")
        lines.append("")
        lines.append("| group | questions |")
        lines.append("|---|---:|")
        lines.append(f"| c < 0 | {summary['negative']} |")
        lines.append(f"| c == 0 | {summary['zero']} |")
        lines.append(f"| c > 0 | {summary['positive']} |")
        lines.append(f"| c = +inf (one parsed group) | {summary['infinite']} |")
        lines.append(f"| finite | {summary['finite']} |")
        lines.append(f"| total | {block['Q_b']} |")
        lines.append("")

        lines.append("### Shared fractions")
        lines.append("")
        lines.append("| f | m_b | verified k_b | calls | V1 | V2 |")
        lines.append("|---:|---:|---:|---:|---|---|")
        for f in FRACTIONS:
            frac = block["fractions"][str(f)]
            lines.append(f"| {f}% | {frac['m_b']} | {frac['verified']} | {frac['calls']} | "
                         f"{pgc.stat_cell(frac['v1'])} | {pgc.stat_cell(frac['v2'])} |")
        lines.append("")

        lines.append("### Milestones (maximum accuracy within the benchmark, first reach)")
        lines.append("")
        lines.append("| judge | max | first k_b | first calls | c last | k_b at max |")
        lines.append("|---|---:|---:|---:|---:|---|")
        for name in JUDGES:
            ms = block["milestones"][name]
            lines.append(f"| {name.upper()} | {ms['max_correct']}/{ms['questions']} | "
                         f"{ms['first_k_b']} | {ms['first_calls']} | "
                         f"{pgc.fmt_c(ms['first_last_gated_c'])} | "
                         f"{', '.join(str(k) for k in ms['k_b_at_max'])} |")
        lines.append("")

        lines.append("### Reference: existing per-benchmark bucket+p1 G-only gate (`best`)")
        lines.append("")
        lines.append("| f | existing verified | existing calls | existing V1 | existing V2 | "
                     "confidence k_b | confidence calls | confidence V1 | confidence V2 |")
        lines.append("|---:|---:|---:|---|---|---:|---:|---|---|")
        for f in REFERENCE_FRACTIONS:
            ref = block["reference_existing_gate"][str(f)]
            frac = block["fractions"][str(f)]
            lines.append(f"| {f}% | {ref['verified']} | {ref['calls']} | "
                         f"{pgc.stat_cell(ref['v1'])} | {pgc.stat_cell(ref['v2'])} | "
                         f"{frac['verified']} | {frac['calls']} | "
                         f"{pgc.stat_cell(frac['v1'])} | {pgc.stat_cell(frac['v2'])} |")
        lines.append("")

        lines.append("### Full sweep")
        lines.append("")
        lines.append("| k_b | calls | c last | V1 total | V1 fixes | V1 breaks | V1 changed | "
                     "V2 total | V2 fixes | V2 breaks | V2 changed |")
        lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for point in block["sweep"]:
            v1 = point["v1"]
            v2 = point["v2"]
            lines.append(
                f"| {point['k_b']} | {point['calls']} | {pgc.fmt_c(point['last_gated_c'])} | "
                f"{v1['correct']}/{v1['questions']} | {v1['fixes']} | {v1['breaks']} | "
                f"{v1['changed']} | {v2['correct']}/{v2['questions']} | {v2['fixes']} | "
                f"{v2['breaks']} | {v2['changed']} |")
        lines.append("")

        lines.append("### Confidence order")
        lines.append("")
        lines.append("| rank | question_id | bucket | s(v) | max other | sigma | c | "
                     "parsed groups | parseable slots |")
        lines.append("|---:|---|---|---:|---:|---:|---:|---:|---:|")
        for item in block["confidence_order"]:
            c_text = "inf" if item["c_infinite"] else f"{item['c']:.4f}"
            lines.append(
                f"| {item['rank']} | {item['question_id']} | {item['bucket']} | "
                f"{pgc.fmt_num(item['s_v'])} | {pgc.fmt_num(item['max_other'])} | "
                f"{pgc.fmt_num(item['sigma'])} | {c_text} | "
                f"{item['parsed_groups']} | {item['parseable_slots']} |")
        lines.append("")

    lines.append("## Combined appendix (per-benchmark independent gates summed at the same fraction)")
    lines.append("")
    lines.append("| f | AIME k_b | AIME calls | OlymMATH k_b | OlymMATH calls | total calls | "
                 "V1 total | V1 AIME | V1 OlymMATH | V2 total | V2 AIME | V2 OlymMATH |")
    lines.append("|---:|---:|---:|---:|---:|---:|---|---|---|---|---|---|")
    for f in FRACTIONS:
        comb = result["combined_appendix"][str(f)]
        aime = result["per_benchmark"]["aime"]["fractions"][str(f)]
        olym = result["per_benchmark"]["olymmath"]["fractions"][str(f)]
        lines.append(
            f"| {f}% | {comb['aime_k_b']} | {comb['aime_calls']} | {comb['olymmath_k_b']} | "
            f"{comb['olymmath_calls']} | {comb['calls']} | "
            f"{comb['v1']['correct']}/80 | {aime['v1']['correct']}/50 | "
            f"{olym['v1']['correct']}/30 | {comb['v2']['correct']}/80 | "
            f"{aime['v2']['correct']}/50 | {olym['v2']['correct']}/30 |")
    lines.append("")
    return lines


def run_acceptance(result: dict, gate: dict, order_global: list[dict]) -> list[dict]:
    checks: list[dict] = []

    def check(name: str, expected, actual) -> None:
        checks.append({"name": name, "expected": expected, "actual": actual,
                       "pass": expected == actual})

    per = result["per_benchmark"]

    # Counts.
    for bench in BENCHMARKS:
        block = per[bench]
        check(f"questions {bench}", EXPECTED_QUESTIONS[bench], block["Q_b"])
        check(f"candidates {bench}", EXPECTED_CANDIDATES[bench], block["candidates"])
        check(f"parseable slots {bench}", EXPECTED_PARSEABLE[bench], block["parseable_slots"])
        summary = block["confidence_summary"]
        check(f"confidence finite {bench}", EXPECTED_CONFIDENCE[bench]["finite"], summary["finite"])
        check(f"confidence +inf {bench}", EXPECTED_CONFIDENCE[bench]["infinite"],
              summary["infinite"])
        check(f"s(v) defined {bench}", block["Q_b"], summary["s_v_defined"])
        check(f"sigma_q > 0 {bench}", block["Q_b"], summary["sigma_positive"])
    check("questions total", EXPECTED_QUESTIONS["total"],
          sum(per[bench]["Q_b"] for bench in BENCHMARKS))
    check("candidates total", EXPECTED_CANDIDATES["total"],
          sum(per[bench]["candidates"] for bench in BENCHMARKS))
    check("parseable slots total", EXPECTED_PARSEABLE["total"],
          sum(per[bench]["parseable_slots"] for bench in BENCHMARKS))

    # Baselines and all-gated points.
    for bench in BENCHMARKS:
        block = per[bench]
        k0 = block["sweep"][0]
        expected_vote = EXPECTED_K0[bench]
        check(f"k_b=0 vote {bench}", expected_vote, k0["v1"]["correct"])
        for name in JUDGES:
            check(f"k_b=0 {name} {bench} equals vote", expected_vote, k0[name]["correct"])
        check(f"k_b=0 calls {bench}", 0, k0["calls"])
        last = block["sweep"][-1]
        exp = EXPECTED_ALL[bench]
        for name in JUDGES:
            check(f"k_b=Q_b {name} {bench}", exp[name], last[name]["correct"])
        check(f"k_b=Q_b calls {bench}", exp["calls"], last["calls"])
        check(f"k_b=Q_b length {bench}", block["Q_b"], last["k_b"])

    # Per-benchmark maxima (first reach).
    for bench in BENCHMARKS:
        for name in JUDGES:
            exp_max, exp_k, exp_calls = EXPECTED_MILESTONES[bench][name]
            ms = per[bench]["milestones"][name]
            check(f"milestone max {bench} {name}", exp_max, ms["max_correct"])
            check(f"milestone first k_b {bench} {name}", exp_k, ms["first_k_b"])
            check(f"milestone first calls {bench} {name}", exp_calls, ms["first_calls"])

    # Shared-fraction per-benchmark points.
    for bench in BENCHMARKS:
        for f, (exp_k, exp_calls, exp_v1, exp_v2) in EXPECTED_FRACTIONS[bench].items():
            frac = per[bench]["fractions"][str(f)]
            check(f"f={f}% k_b {bench}", exp_k, frac["verified"])
            check(f"f={f}% calls {bench}", exp_calls, frac["calls"])
            check(f"f={f}% V1 {bench}", exp_v1, frac["v1"]["correct"])
            check(f"f={f}% V2 {bench}", exp_v2, frac["v2"]["correct"])
        check(f"f=0% k_b {bench}", 0, per[bench]["fractions"]["0"]["verified"])
        check(f"f=0% calls {bench}", 0, per[bench]["fractions"]["0"]["calls"])
        check(f"f=100% k_b {bench}", per[bench]["Q_b"],
              per[bench]["fractions"]["100"]["verified"])

    # Existing-gate reference rows: match gate JSON and expected values.
    matches = 0
    total_cells = 0
    for bench in BENCHMARKS:
        for f in REFERENCE_FRACTIONS:
            ref = per[bench]["reference_existing_gate"][str(f)]
            exp_k, exp_calls, exp_v1, exp_v2 = EXPECTED_REFERENCE[bench][f]
            check(f"reference k {bench} {f}%", exp_k, ref["verified"])
            check(f"reference calls {bench} {f}%", exp_calls, ref["calls"])
            check(f"reference V1 {bench} {f}%", exp_v1, ref["v1"]["correct"])
            check(f"reference V2 {bench} {f}%", exp_v2, ref["v2"]["correct"])
            for name in JUDGES:
                src = gate["verifiers"][name]["best"]["per_benchmark"][bench][str(f)]
                got = ref[name]
                total_cells += 1
                matches += int(all(src[key] == got[key] for key in
                                   ("correct", "questions", "fixes", "breaks", "changed")))
    check("reference cells match existing gate JSON", total_cells, matches)

    # Per-benchmark order is the global order restricted to the benchmark.
    for bench in BENCHMARKS:
        expected_ids = [item["question_id"] for item in order_global
                        if item["benchmark"] == bench]
        got_ids = [item["question_id"] for item in per[bench]["confidence_order"]]
        check(f"order is global order restricted to {bench}", expected_ids, got_ids)
        keys = [(item["c"] if not item["c_infinite"] else float("inf"), item["question_id"])
                for item in per[bench]["confidence_order"]]
        check(f"order sorted by (c, question_id) {bench}", sorted(keys), keys)

    # Combined appendix.
    combined = result["combined_appendix"]
    for f, (exp_v1, exp_v2, exp_calls) in EXPECTED_COMBINED.items():
        comb = combined[str(f)]
        check(f"combined f={f}% V1", exp_v1, comb["v1"]["correct"])
        check(f"combined f={f}% V2", exp_v2, comb["v2"]["correct"])
        check(f"combined f={f}% calls", exp_calls, comb["calls"])
        check(f"combined f={f}% denominator", 80, comb["v1"]["questions"])
        aime = per["aime"]["fractions"][str(f)]
        olym = per["olymmath"]["fractions"][str(f)]
        check(f"combined f={f}% V1 = AIME + OlymMATH",
              aime["v1"]["correct"] + olym["v1"]["correct"], comb["v1"]["correct"])
        check(f"combined f={f}% V2 = AIME + OlymMATH",
              aime["v2"]["correct"] + olym["v2"]["correct"], comb["v2"]["correct"])
        check(f"combined f={f}% calls = AIME + OlymMATH",
              aime["calls"] + olym["calls"], comb["calls"])
    return checks


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=Path("artifacts/extension-scores-n10"))
    parser.add_argument("--out", type=Path, default=Path("artifacts/extension-scores-n10/phase2-b"))
    parser.add_argument("--timeout", type=float, default=8.0)
    parser.add_argument("--markdown", type=Path,
                        default=Path("artifacts/extension-scores-n10/logs/"
                                     "gate-confidence-per-benchmark-b.md"))
    args = parser.parse_args(argv)

    pools = pe.build_pools(args.root, args.timeout)
    prompted = {name: pb.load_prompted(Path(path)) for name, path in PROMPTED.items()}
    local_info = {
        (bench, key): pb2.local_score_info(args.root, meta, suffix)
        for bench, meta in BENCHMARKS.items()
        for key, _kind, suffix, _label in pb.VERIFIERS
    }
    questions = pg.build_questions(pools)
    records = pg.build_records(SENSOR, questions, local_info, prompted, AGGREGATION)
    order_global = pgc.build_confidence(records)
    judge_data = pgc.build_judge_data(questions, pools, prompted)
    gate = json.loads((args.out / EXISTING_GATE_NAME).read_text(encoding="utf-8"))

    parseable_by_id = {item["question_id"]: item["parseable_slots"] for item in order_global}
    per_benchmark = {}
    for bench in BENCHMARKS:
        bench_questions = [q for q in questions if q["benchmark"] == bench]
        q_b = len(bench_questions)
        bench_order = sorted((item for item in order_global if item["benchmark"] == bench),
                             key=lambda item: (item["c"], item["question_id"]))
        sweep = sweep_benchmark(bench_questions, bench_order, judge_data)
        fractions = {str(f): fraction_point(sweep, f, q_b) for f in FRACTIONS}
        finite = [item for item in bench_order if not item["c_infinite"]]
        summary = {
            "s_v_defined": sum(1 for item in bench_order if item["s_v"] is not None),
            "sigma_positive": sum(1 for item in bench_order
                                  if item["sigma"] is not None and item["sigma"] > 0),
            "negative": sum(1 for item in finite if item["c"] < 0),
            "zero": sum(1 for item in finite if item["c"] == 0),
            "positive": sum(1 for item in finite if item["c"] > 0),
            "infinite": sum(1 for item in bench_order if item["c_infinite"]),
            "finite": len(finite),
        }
        per_benchmark[bench] = {
            "Q_b": q_b,
            "candidates": sum(len(q["sub"]) for q in bench_questions),
            "parseable_slots": sum(len(q["parsed_ids"]) for q in bench_questions),
            "confidence_summary": summary,
            "confidence_order": order_for_json(bench_order),
            "sweep": sweep,
            "fractions": fractions,
            "milestones": milestones_for(sweep, q_b),
            "reference_existing_gate": reference_rows(gate, bench, parseable_by_id),
        }

    result = {
        "convention": "B",
        "n": N,
        "questions": len(questions),
        "candidates": sum(len(q["sub"]) for q in questions),
        "parseable_slots": sum(len(q["parsed_ids"]) for q in questions),
        "definitions": {
            "gate": "per-benchmark low-confidence gate from local ORM 1.7B scores",
            "sensor": SENSOR,
            "aggregation": AGGREGATION,
            "confidence": "c_q = (s(v) - max{s(g): g != v}) / sigma_q; s(g) = max usable "
                          "candidate score in parsed answer group g; sigma_q = population stdev "
                          "of usable candidate scores; +inf when no other parsed group has a score",
            "per_benchmark_gate": "for each benchmark independently: sort its questions ascending "
                                  "by (c_q, question_id); gate the first min(m_b, Q_b) questions; "
                                  "no bucket filter; no cross-benchmark ranking",
            "fractions": list(FRACTIONS),
            "cap_rule": "m_b = (f * Q_b + 99) // 100; verified = min(m_b, Q_b)",
            "full_curve": "k_b = 0..Q_b within each benchmark",
            "direction": "low confidence -> spend",
            "cost_rule": "one judge call per parseable candidate slot of a gated question; "
                         "non-gated questions cost 0",
            "judge_rules": "existing candidate-level V1/V2 rules: largest usable raw_score among "
                           "parsed candidates, earliest candidate_index on ties; no usable pick "
                           "falls back to the vote",
            "primary_judge": "v1",
            "secondary_judge": "v2",
            "combined_appendix": "per-benchmark independent gates summed at the same shared "
                                 "fraction; no pooling or re-ranking",
        },
        "per_benchmark": per_benchmark,
        "combined_appendix": combined_appendix(per_benchmark),
    }
    checks = run_acceptance(result, gate, order_global)
    result["acceptance"] = checks

    lines = markdown_lines(result)
    print("\n".join(lines))

    args.out.mkdir(parents=True, exist_ok=True)
    json_path = args.out / "gate-confidence-per-benchmark-b.json"
    json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                         encoding="utf-8", newline="\n")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {json_path.as_posix()}")
    print(f"wrote {args.markdown.as_posix()}")

    print("")
    print("## Acceptance (section 3.3)")
    failed = 0
    for item in checks:
        failed += int(not item["pass"])
        print(f"{'PASS' if item['pass'] else 'FAIL'} | {item['name']} | "
              f"expected {item['expected']} | got {item['actual']}")
    print(f"acceptance: {len(checks) - failed}/{len(checks)} PASS, {failed} FAIL")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
