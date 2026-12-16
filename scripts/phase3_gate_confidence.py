"""Low-confidence gate from local ORM 1.7B scores at N=10 (convention B).

Gate statistic, per question q, under the primary aggregation ``best`` of ORM 1.7B:
``s(g)`` is the maximum usable candidate score in the parsed answer group g, ``v`` is the
vote answer group and ``sigma_q`` is the population standard deviation of that question's
usable candidate scores. Then ``c_q = (s(v) - max{s(g) : g != v}) / sigma_q``; when no
other parsed answer group has a score, ``c_q = +inf`` (sorts last).

Gate direction: low confidence -> spend. For k = 0..80, questions are sorted ascending by
``(c_q, question_id)`` and the first k are gated: a gated question calls the judge (V1
primary, V2 secondary) and takes the judge's answer; non-gated questions output the vote.
The judge rules are the existing candidate-level V1/V2 rules (``prompted_records`` /
``prompted_pick``): largest usable ``raw_score`` among parsed candidates, earliest
``candidate_index`` on ties; no usable pick falls back to the vote. One judge call is
charged per parseable candidate slot on a gated question.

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
import phase3_gate_tau as pg  # noqa: E402

N = 10
BENCHMARKS = pe.BENCHMARKS
PROMPTED = pe.PROMPTED
COLUMNS = pe.COLUMNS
JUDGES = ("v1", "v2")
SENSOR = "orm_1.7b"
AGGREGATION = "best"
REFERENCE_FRACTIONS = (5, 10, 30, 50)
EXISTING_GATE_NAME = "gate-gonly-per-benchmark-b.json"

# Section 3.3 acceptance constants.
EXPECTED_QUESTIONS = {"aime": 50, "olymmath": 30, "total": 80}
EXPECTED_CANDIDATES = 800
EXPECTED_PARSEABLE_SLOTS = 772
EXPECTED_CONFIDENCE = {"negative": 23, "zero": 0, "positive": 35, "infinite": 22}
EXPECTED_K0_VOTE = {"total": 53, "aime": 45, "olymmath": 8}
EXPECTED_K80 = {
    "v1": {"total": 58, "aime": 45, "olymmath": 13, "calls": 772},
    "v2": {"total": 58, "aime": 45, "olymmath": 13, "calls": 772},
}
EXPECTED_REFERENCE_30_50_POOLED = {"v1": 56, "v2": 56}


def build_confidence(records: list[dict]) -> list[dict]:
    """Per-question confidence components in ascending (c, question_id) order."""
    items = []
    for record in records:
        question_id = record["question_id"]
        scores = record["group_scores"]
        vote_key = record["vote_key"]
        s_v = scores.get(vote_key)
        sigma = record["sigma"]
        if s_v is None or sigma is None or sigma <= 0:
            raise SystemExit(
                f"Missing s(v) or non-positive sigma for {question_id}: "
                f"s(v)={s_v!r}, sigma={sigma!r}")
        others = [value for key, value in scores.items() if key != vote_key]
        if others:
            max_other = max(others)
            c = (s_v - max_other) / sigma
            c_infinite = False
        else:
            max_other = None
            c = float("inf")
            c_infinite = True
        items.append({
            "question_id": question_id,
            "benchmark": record["benchmark"],
            "bucket": record["bucket"],
            "s_v": s_v,
            "max_other": max_other,
            "sigma": sigma,
            "c": c,
            "c_infinite": c_infinite,
            "parsed_groups": len(record["parsed"]),
            "parseable_slots": len(record["parsed_ids"]),
        })
    items.sort(key=lambda item: (item["c"], item["question_id"]))
    for rank, item in enumerate(items, 1):
        item["rank"] = rank
    return items


def build_judge_data(questions: list[dict], pools: dict, prompted: dict) -> dict:
    """Candidate-level V1/V2 outcomes per question, joined by question_id."""
    by_id = {q["question_id"]: q for q in questions}
    data: dict[str, dict[str, dict]] = {name: {} for name in JUDGES}
    for bench in BENCHMARKS:
        for name in JUDGES:
            records = pe.prompted_records(pools[bench, "orm_0.6b"], prompted[name], N)
            for record in records:
                question_id = record["question_id"]
                question = by_id[question_id]
                if record["vote_correct"] != question["vote_correct"]:
                    raise SystemExit(f"vote mismatch for {question_id} ({name})")
                rows = prompted[name].get(question_id, [])
                pick = pb.prompted_pick(rows, N)
                available = bool(record["verifier_available"])
                if available != (pick is not None):
                    raise SystemExit(f"pick availability mismatch for {question_id} ({name})")
                pick_group = None
                if pick is not None:
                    matches = [row for row in question["sub"] if row["candidate_id"] == pick]
                    if not matches:
                        raise SystemExit(f"pick {pick} not in candidates of {question_id} ({name})")
                    pick_group = matches[0]["group"]
                data[name][question_id] = {
                    "vote_correct": bool(question["vote_correct"]),
                    "verifier_correct": bool(record["verifier_correct"]),
                    "available": available,
                    "pick": pick,
                    "pick_group": pick_group,
                    "pick_parseable": pick is not None and pick in question["parsed_ids"],
                    "changed": bool(available and pick_group is not None
                                    and pick_group != question["vote_key"]),
                }
    for name in JUDGES:
        if len(data[name]) != len(questions):
            raise SystemExit(f"{name} covers {len(data[name])} questions, expected {len(questions)}")
    return data


def stats_for(question_list: list[dict], gated: set[str], name: str,
              judge_data: dict) -> dict:
    correct = fixes = breaks = changed = 0
    for question in question_list:
        question_id = question["question_id"]
        vote = bool(question["vote_correct"])
        row = judge_data[name][question_id]
        if question_id in gated and row["available"]:
            got = row["verifier_correct"]
            switched = row["changed"]
        else:
            got = vote
            switched = False
        correct += int(got)
        changed += int(switched)
        fixes += int(got and not vote)
        breaks += int(vote and not got)
    return {"correct": correct, "questions": len(question_list),
            "fixes": fixes, "breaks": breaks, "changed": changed}


def sweep_judge(name: str, order: list[dict], questions: list[dict],
                judge_data: dict) -> list[dict]:
    """One point per k = 0..len(questions): first k questions in confidence order gated."""
    points = []
    gated: set[str] = set()
    calls = 0
    by_benchmark = {bench: [q for q in questions if q["benchmark"] == bench]
                    for bench in BENCHMARKS}
    for k in range(len(order) + 1):
        if k > 0:
            item = order[k - 1]
            gated.add(item["question_id"])
            calls += item["parseable_slots"]
        if k == 0:
            last_id = None
            last_c = None
        else:
            last_id = order[k - 1]["question_id"]
            last_c = "inf" if order[k - 1]["c_infinite"] else order[k - 1]["c"]
        points.append({
            "k": k,
            "calls": calls,
            "last_gated_question_id": last_id,
            "last_gated_c": last_c,
            "overall": stats_for(questions, gated, name, judge_data),
            "per_benchmark": {bench: stats_for(by_benchmark[bench], gated, name, judge_data)
                              for bench in BENCHMARKS},
        })
    return points


def build_reference(gate: dict, order: list[dict], questions: list[dict],
                    sweep: dict) -> dict:
    """Existing per-benchmark bucket+p1 gate operating points and baselines."""
    parseable = {item["question_id"]: item["parseable_slots"] for item in order}
    fractions = {}
    for f in REFERENCE_FRACTIONS:
        per_benchmark = {}
        pooled_ids: list[str] = []
        for bench in BENCHMARKS:
            frac = gate["gate"]["per_benchmark"][bench]["fractions"][str(f)]
            ids = frac["verified_ids"]
            pooled_ids.extend(ids)
            entry = {
                "m_b": frac["m_b"],
                "verified": frac["verified_b"],
                "calls": sum(parseable[qid] for qid in ids),
            }
            for name in JUDGES:
                src = gate["verifiers"][name]["best"]["per_benchmark"][bench][str(f)]
                entry[name] = {key: src[key] for key in
                               ("correct", "questions", "fixes", "breaks", "changed")}
            per_benchmark[bench] = entry
        pooled = {"verified": len(pooled_ids),
                  "calls": sum(parseable[qid] for qid in pooled_ids)}
        for name in JUDGES:
            src = gate["verifiers"][name]["best"]["pooled"][str(f)]
            pooled[name] = {key: src[key] for key in
                            ("correct", "questions", "fixes", "breaks", "changed")}
        fractions[str(f)] = {"per_benchmark": per_benchmark, "pooled": pooled}

    vote_only = {
        "calls": 0,
        "overall": {"correct": sum(1 for q in questions if q["vote_correct"]),
                    "questions": len(questions)},
        "per_benchmark": {
            bench: {"correct": sum(1 for q in questions
                                   if q["benchmark"] == bench and q["vote_correct"]),
                    "questions": sum(1 for q in questions if q["benchmark"] == bench)}
            for bench in BENCHMARKS
        },
    }
    all_call = {"calls": sweep["v1"][-1]["calls"]}
    for name in JUDGES:
        point = sweep[name][-1]
        all_call[name] = {"overall": point["overall"], "per_benchmark": point["per_benchmark"]}
    return {
        "existing_gate": {"source": EXISTING_GATE_NAME, "aggregation": "best",
                          "family": "g_only", "fractions": fractions},
        "baselines": {"vote_only": vote_only, "all_call": all_call},
    }


def fmt_c(value) -> str:
    if value is None:
        return "-"
    if value == "inf":
        return "inf"
    return f"{value:.4f}"


def fmt_num(value) -> str:
    if value is None:
        return "n/a"
    return f"{value:.6f}".rstrip("0").rstrip(".") if isinstance(value, float) else str(value)


def stat_cell(stat: dict) -> str:
    return (f"{stat['correct']}/{stat['questions']} "
            f"({stat['fixes']}+/{stat['breaks']}-, ch {stat['changed']})")


def markdown_lines(result: dict) -> list[str]:
    lines = []
    lines.append(f"## Low-confidence gate from local {SENSOR} scores at N={N} (convention B)")
    lines.append("")
    lines.append("Confidence per question: c_q = (s(v) - max{s(g): g != v}) / sigma_q, where s(g) "
                 "is the maximum usable candidate score in parsed answer group g under ORM 1.7B "
                 "(`best`), v is the vote answer group and sigma_q is the population standard "
                 "deviation of usable candidate scores; c_q = +inf when no other parsed group has "
                 "a score. Questions are ordered ascending by (c_q, question_id); the first k are "
                 "gated (low confidence -> spend). Gated questions take the judge answer (V1 "
                 "primary, V2 secondary, existing candidate-level rules; no usable pick falls "
                 "back to the vote); non-gated questions output the vote. Cost: one judge call "
                 "per parseable candidate slot on a gated question.")
    lines.append("")
    summary = result["confidence_summary"]
    lines.append("### Confidence summary")
    lines.append("")
    lines.append("| group | questions |")
    lines.append("|---|---:|")
    lines.append(f"| c < 0 | {summary['negative']} |")
    lines.append(f"| c == 0 | {summary['zero']} |")
    lines.append(f"| c > 0 | {summary['positive']} |")
    lines.append(f"| c = +inf (one parsed group) | {summary['infinite']} |")
    lines.append(f"| total | {result['questions']} |")
    lines.append("")
    lines.append(f"Questions {result['questions']} (AIME {EXPECTED_QUESTIONS['aime']}, "
                 f"OlymMATH {EXPECTED_QUESTIONS['olymmath']}); candidates "
                 f"{result['candidates']}; parseable candidate slots {result['parseable_slots']}.")
    lines.append("")

    finite = result["questions"] - summary["infinite"]
    headline_k = sorted({0, 5, 8, 17, finite, result["questions"]})
    lines.append("### Headline points")
    lines.append("")
    lines.append("| k | calls | V1 total | V1 AIME | V1 OlymMATH | V2 total | V2 AIME | V2 OlymMATH |")
    lines.append("|---:|---:|---|---|---|---|---|---|")
    for k in headline_k:
        p1 = result["sweep"]["v1"][k]
        p2 = result["sweep"]["v2"][k]
        lines.append(
            f"| {k} | {p1['calls']} | "
            f"{p1['overall']['correct']}/80 | "
            f"{p1['per_benchmark']['aime']['correct']}/50 | "
            f"{p1['per_benchmark']['olymmath']['correct']}/30 | "
            f"{p2['overall']['correct']}/80 | "
            f"{p2['per_benchmark']['aime']['correct']}/50 | "
            f"{p2['per_benchmark']['olymmath']['correct']}/30 |")
    lines.append("")

    for name in JUDGES:
        title = "V1 (primary judge)" if name == "v1" else "V2 (secondary judge)"
        lines.append(f"### Full sweep: {title}")
        lines.append("")
        lines.append("| k | calls | c last | total | fixes | breaks | changed | AIME | OlymMATH |")
        lines.append("|---:|---:|---:|---|---:|---:|---:|---:|---:|")
        for point in result["sweep"][name]:
            overall = point["overall"]
            lines.append(
                f"| {point['k']} | {point['calls']} | {fmt_c(point['last_gated_c'])} | "
                f"{overall['correct']}/80 | {overall['fixes']} | {overall['breaks']} | "
                f"{overall['changed']} | "
                f"{point['per_benchmark']['aime']['correct']}/50 | "
                f"{point['per_benchmark']['olymmath']['correct']}/30 |")
        lines.append("")

    ref = result["reference"]["existing_gate"]
    lines.append("### Reference: existing per-benchmark bucket+p1 G-only gate (`best`)")
    lines.append("")
    lines.append("| fraction | AIME m_b / verified | OlymMATH m_b / verified | calls | "
                 "V1 total | V1 AIME | V1 OlymMATH | V2 total | V2 AIME | V2 OlymMATH |")
    lines.append("|---:|---|---|---:|---|---|---|---|---|---|")
    for f in REFERENCE_FRACTIONS:
        block = ref["fractions"][str(f)]
        aime = block["per_benchmark"]["aime"]
        olym = block["per_benchmark"]["olymmath"]
        pooled = block["pooled"]
        lines.append(
            f"| {f}% | {aime['m_b']} / {aime['verified']} | {olym['m_b']} / {olym['verified']} | "
            f"{pooled['calls']} | "
            f"{stat_cell(pooled['v1'])} | {stat_cell(aime['v1'])} | {stat_cell(olym['v1'])} | "
            f"{stat_cell(pooled['v2'])} | {stat_cell(aime['v2'])} | {stat_cell(olym['v2'])} |")
    lines.append("")

    base = result["reference"]["baselines"]
    vote = base["vote_only"]
    lines.append("### Baselines")
    lines.append("")
    lines.append("| baseline | calls | V1 | V2 |")
    lines.append("|---|---:|---|---|")
    lines.append(f"| vote only (k = 0) | 0 | {vote['overall']['correct']}/80 "
                 f"(AIME {vote['per_benchmark']['aime']['correct']}/50, "
                 f"OlymMATH {vote['per_benchmark']['olymmath']['correct']}/30) | "
                 f"{vote['overall']['correct']}/80 "
                 f"(AIME {vote['per_benchmark']['aime']['correct']}/50, "
                 f"OlymMATH {vote['per_benchmark']['olymmath']['correct']}/30) |")
    allc = base["all_call"]
    lines.append(f"| all questions gated (k = 80) | {allc['calls']} | "
                 f"{stat_cell(allc['v1']['overall'])} | {stat_cell(allc['v2']['overall'])} |")
    lines.append("")

    lines.append("### Appendix: confidence order")
    lines.append("")
    lines.append("| rank | question_id | benchmark | bucket | s(v) | max other | sigma | c | "
                 "parsed groups | parseable slots |")
    lines.append("|---:|---|---|---|---:|---:|---:|---:|---:|---:|")
    for item in result["order"]:
        c_text = "inf" if item["c_infinite"] else f"{item['c']:.4f}"
        lines.append(
            f"| {item['rank']} | {item['question_id']} | {item['benchmark']} | {item['bucket']} | "
            f"{fmt_num(item['s_v'])} | {fmt_num(item['max_other'])} | {fmt_num(item['sigma'])} | "
            f"{c_text} | {item['parsed_groups']} | {item['parseable_slots']} |")
    lines.append("")
    return lines


def json_order(order: list[dict]) -> list[dict]:
    out = []
    for item in order:
        out.append({
            "rank": item["rank"],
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


def run_acceptance(result: dict, gate: dict, questions: list[dict],
                   judge_data: dict) -> list[dict]:
    checks: list[dict] = []

    def check(name: str, expected, actual) -> None:
        checks.append({"name": name, "expected": expected, "actual": actual,
                       "pass": expected == actual})

    order = result["order"]
    sweep = result["sweep"]
    summary = result["confidence_summary"]

    check("questions total", 80, result["questions"])
    check("questions aime", 50, sum(1 for q in questions if q["benchmark"] == "aime"))
    check("questions olymmath", 30, sum(1 for q in questions if q["benchmark"] == "olymmath"))
    check("candidates", EXPECTED_CANDIDATES, result["candidates"])
    check("parseable candidate slots", EXPECTED_PARSEABLE_SLOTS, result["parseable_slots"])
    check("s(v) defined", 80, summary["s_v_defined"])
    check("sigma_q > 0", 80, summary["sigma_positive"])
    for key in ("negative", "zero", "positive", "infinite"):
        check(f"confidence count {key}", EXPECTED_CONFIDENCE[key], summary[key])

    vote = result["reference"]["baselines"]["vote_only"]
    check("k=0 vote total", 53, vote["overall"]["correct"])
    check("k=0 vote aime", 45, vote["per_benchmark"]["aime"]["correct"])
    check("k=0 vote olymmath", 8, vote["per_benchmark"]["olymmath"]["correct"])
    for name in JUDGES:
        p0 = sweep[name][0]
        check(f"k=0 {name} total equals vote", vote["overall"]["correct"], p0["overall"]["correct"])
        for bench in BENCHMARKS:
            check(f"k=0 {name} {bench} equals vote",
                  vote["per_benchmark"][bench]["correct"],
                  p0["per_benchmark"][bench]["correct"])
        check(f"k=0 {name} calls", 0, p0["calls"])

    for name in JUDGES:
        p = sweep[name][-1]
        exp = EXPECTED_K80[name]
        check(f"k=80 {name} total", exp["total"], p["overall"]["correct"])
        check(f"k=80 {name} aime", exp["aime"], p["per_benchmark"]["aime"]["correct"])
        check(f"k=80 {name} olymmath", exp["olymmath"], p["per_benchmark"]["olymmath"]["correct"])
        check(f"k=80 {name} calls", exp["calls"], p["calls"])

    picks = sum(1 for name in JUDGES for row in judge_data[name].values() if row["pick_parseable"])
    check("candidate-level picks parseable", 160, picks)

    # Reference block matches the existing per-benchmark gate JSON.
    ref = result["reference"]["existing_gate"]
    matches = 0
    total_cells = 0
    for f in REFERENCE_FRACTIONS:
        for name in JUDGES:
            for bench in BENCHMARKS:
                src = gate["verifiers"][name]["best"]["per_benchmark"][bench][str(f)]
                got = ref["fractions"][str(f)]["per_benchmark"][bench][name]
                total_cells += 1
                matches += int(all(src[k] == got[k] for k in
                                   ("correct", "questions", "fixes", "breaks", "changed")))
            src = gate["verifiers"][name]["best"]["pooled"][str(f)]
            got = ref["fractions"][str(f)]["pooled"][name]
            total_cells += 1
            matches += int(all(src[k] == got[k] for k in
                               ("correct", "questions", "fixes", "breaks", "changed")))
    check("reference cells match existing gate JSON", total_cells, matches)
    for f in (30, 50):
        for name in JUDGES:
            pooled = ref["fractions"][str(f)]["pooled"][name]
            check(f"reference {f}% pooled {name}",
                  f"{EXPECTED_REFERENCE_30_50_POOLED[name]}/80",
                  f"{pooled['correct']}/{pooled['questions']}")
    for f in REFERENCE_FRACTIONS:
        block = ref["fractions"][str(f)]
        pooled_calls = block["pooled"]["calls"]
        bench_calls = sum(block["per_benchmark"][bench]["calls"] for bench in BENCHMARKS)
        check(f"reference {f}% calls pooled = sum of benchmarks", pooled_calls, bench_calls)

    # The 22 one-group questions (c = +inf) sit at the end of the order; gating them adds
    # calls without changing accuracy.
    inf_count = summary["infinite"]
    tail = order[len(order) - inf_count:]
    check("c=+inf questions at end of order", inf_count,
          sum(1 for item in tail if item["c_infinite"]))
    check("last finite question before the +inf block", False,
          order[len(order) - inf_count - 1]["c_infinite"] if inf_count < len(order) else None)
    finite_k = len(order) - inf_count
    tail_calls = sum(item["parseable_slots"] for item in tail)
    for name in JUDGES:
        before = sweep[name][finite_k]
        after = sweep[name][-1]
        check(f"{name} accuracy unchanged gating +inf block", before["overall"]["correct"],
              after["overall"]["correct"])
        for bench in BENCHMARKS:
            check(f"{name} {bench} accuracy unchanged gating +inf block",
                  before["per_benchmark"][bench]["correct"],
                  after["per_benchmark"][bench]["correct"])
        check(f"{name} calls added by +inf block", tail_calls,
              after["calls"] - before["calls"])
        check(f"{name} +inf block adds calls", True, after["calls"] > before["calls"])
    return checks


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=Path("artifacts/extension-scores-n10"))
    parser.add_argument("--out", type=Path, default=Path("artifacts/extension-scores-n10/phase2-b"))
    parser.add_argument("--timeout", type=float, default=8.0)
    parser.add_argument("--markdown", type=Path,
                        default=Path("artifacts/extension-scores-n10/logs/gate-confidence-b.md"))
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
    order = build_confidence(records)
    judge_data = build_judge_data(questions, pools, prompted)

    sweep = {name: sweep_judge(name, order, questions, judge_data) for name in JUDGES}
    gate = json.loads((args.out / EXISTING_GATE_NAME).read_text(encoding="utf-8"))
    reference = build_reference(gate, order, questions, sweep)

    candidates = sum(len(q["sub"]) for q in questions)
    parseable_slots = sum(len(q["parsed_ids"]) for q in questions)
    finite = [item for item in order if not item["c_infinite"]]
    summary = {
        "s_v_defined": sum(1 for item in order if item["s_v"] is not None),
        "sigma_positive": sum(1 for item in order if item["sigma"] is not None and item["sigma"] > 0),
        "negative": sum(1 for item in finite if item["c"] < 0),
        "zero": sum(1 for item in finite if item["c"] == 0),
        "positive": sum(1 for item in finite if item["c"] > 0),
        "infinite": sum(1 for item in order if item["c_infinite"]),
    }

    result = {
        "convention": "B",
        "n": N,
        "questions": len(questions),
        "candidates": candidates,
        "parseable_slots": parseable_slots,
        "definitions": {
            "gate": "low-confidence gate from local ORM 1.7B scores",
            "sensor": SENSOR,
            "aggregation": AGGREGATION,
            "confidence": "c_q = (s(v) - max{s(g): g != v}) / sigma_q; s(g) = max usable "
                          "candidate score in parsed answer group g; sigma_q = population stdev "
                          "of usable candidate scores; +inf when no other parsed group has a score",
            "ordering": ["c_q", "question_id"],
            "direction": "low confidence -> spend",
            "budget": "k = 0..80: gate the first k questions in ascending confidence order",
            "cost_rule": "one judge call per parseable candidate slot on a gated question; "
                         "parseable slots = len(parsed_ids); non-gated questions cost 0",
            "judge_rules": "existing candidate-level V1/V2 rules: largest usable raw_score among "
                           "parsed candidates, earliest candidate_index on ties; no usable pick "
                           "falls back to the vote",
            "primary_judge": "v1",
            "secondary_judge": "v2",
            "fractions": "not applicable (full sweep k = 0..80)",
        },
        "confidence_summary": summary,
        "order": json_order(order),
        "sweep": sweep,
        "reference": reference,
    }
    checks = run_acceptance(result, gate, questions, judge_data)
    result["acceptance"] = checks

    lines = markdown_lines(result)
    print("\n".join(lines))

    args.out.mkdir(parents=True, exist_ok=True)
    json_path = args.out / "gate-confidence-b.json"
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
