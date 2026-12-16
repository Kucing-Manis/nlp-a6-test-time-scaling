"""Per-benchmark G-only gate at N=10 under convention B (owner gate definition, 2026-12-16).

The gate is the frozen two-level gate with the bucket filter ``tie`` + ``near``, but the cost
cap is applied **per benchmark**: for benchmark b with Q_b questions, at most
``m_b = ceil(f * Q_b / 100)`` of that benchmark's eligible questions are verified, ordered
ascending by ``(p1, question_id)``. The fraction ``f`` is shared (5, 10, 30, 50 percent);
only the cap and the ordering are separated by benchmark. After the gate fires, G only
adopts the verifier's answer group unconditionally: the parsed answer group with the highest
group score under the aggregation (``best`` is primary, ``sum`` secondary), exact ties broken
to the group containing the earliest candidate index. A verified question with no usable
verifier pick falls back to the vote; non-verified questions use the vote.

Owner decisions 2026-12-16 reflected here:
- V4 (PRM) primary aggregation is frozen as ``min`` (step minimum); the V4 single-value score
  is read from the new offline-derived V4-min exports (``--v4-root``), whose ``score`` equals
  the existing ``min`` field and whose config ``primary`` is ``min``. Old mean exports are
  left untouched.
- V1/V2 use the documented **candidate-level** selection rule (via
  ``phase3_gate_tau_v1v2_candidate.corrected_records`` / ``phase3_gate_confidence.build_judge_data``)
  for the per-benchmark G-only table. G-only candidate-level selection is independent of the
  group aggregation, so the V1/V2 secondary ``sum`` cells now use the candidate-level rule too.

The candidate/answer/group/bucket logic is imported from the existing convention-B modules so
this table is guaranteed to use the same pipeline as the pooled gate. Offline; reads saved
candidates, saved scores and labels only. Labels are a scorecard only.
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
import phase3_gate_tau_v1v2_candidate as pgr  # noqa: E402

N = 10
BENCHMARKS = pe.BENCHMARKS
PROMPTED = pe.PROMPTED
COLUMNS = pe.COLUMNS
JUDGES = pgc.JUDGES
ALLOWED_BUCKETS = ("tie", "near")
FRACTIONS = (5, 10, 30, 50)
AGGREGATIONS = ("best", "sum")
NEW_JSON_NAME = "gate-gonly-per-benchmark-b-v4min-v1v2candidate.json"
NEW_MD_NAME = "gate-gonly-per-benchmark-b-v4min-v1v2candidate.md"
REFERENCE_JSON_NAME = "gate-gonly-per-benchmark-b.json"

# Section 3.3 acceptance constants (counts and pooled accuracies that must hold).
EXPECTED_QUESTIONS = {"aime": 50, "olymmath": 30, "total": 80}
EXPECTED_ELIGIBLE = {"aime": 8, "olymmath": 9, "total": 17}
# fraction -> benchmark -> (m_b, verified_b); "total" is the pooled verified count.
EXPECTED_COUNTS = {
    "5": {"aime": (3, 3), "olymmath": (2, 2), "total": 5},
    "10": {"aime": (5, 5), "olymmath": (3, 3), "total": 8},
    "30": {"aime": (15, 8), "olymmath": (9, 9), "total": 17},
    "50": {"aime": (25, 8), "olymmath": (15, 9), "total": 17},
}
EXPECTED_POOLED_BEST = {"orm_0.6b": 51, "orm_1.7b": 53, "prm": 48, "v1": 56, "v2": 56}
# V1/V2 secondary sum now uses the candidate-level rule (same as best); old group-level sum
# was 58/58 at 30/50%.
EXPECTED_POOLED_SUM = {"orm_0.6b": 55, "orm_1.7b": 54, "prm": 54, "v1": 56, "v2": 56}
EXPECTED_PICK_DIFF = {"best": {"v1": 1, "v2": 1}, "sum": {"v1": 8, "v2": 4}}
EXPECTED_V1V2_BEST_MATCHES = 24
EXPECTED_V4_MATCHES = 12
EXPECTED_V4_MIN_ROWS = 800


def cap(fraction: int, questions: int) -> int:
    """Integer ceiling of f * Q_b / 100; no float rounding."""
    return (fraction * questions + 99) // 100


def build_gate(questions: list[dict]) -> dict:
    """Per-benchmark eligible lists, caps and verified question ids for every fraction."""
    per_benchmark = {}
    for bench in BENCHMARKS:
        bench_questions = [q for q in questions if q["benchmark"] == bench]
        eligible = sorted((q for q in bench_questions if q["bucket"] in ALLOWED_BUCKETS),
                          key=lambda q: (q["signals"]["p1"], q["question_id"]))
        fractions = {}
        for f in FRACTIONS:
            m_b = cap(f, len(bench_questions))
            k = min(m_b, len(eligible))
            fractions[str(f)] = {
                "m_b": m_b,
                "verified_b": k,
                "verified_ids": [q["question_id"] for q in eligible[:k]],
            }
        per_benchmark[bench] = {
            "Q_b": len(bench_questions),
            "eligible_b": len(eligible),
            "eligible_ids": [q["question_id"] for q in eligible],
            "fractions": fractions,
        }
    pooled = {}
    for f in FRACTIONS:
        ids = sorted({qid for bench in BENCHMARKS
                      for qid in per_benchmark[bench]["fractions"][str(f)]["verified_ids"]})
        pooled[str(f)] = {"verified": len(ids), "verified_ids": ids}
    return {
        "family": "g_only",
        "allowed_buckets": list(ALLOWED_BUCKETS),
        "fractions": list(FRACTIONS),
        "cap_rule": "m_b = ceil(f * Q_b / 100) per benchmark (integer)",
        "ordering": ["p1", "question_id"],
        "per_benchmark": per_benchmark,
        "pooled": pooled,
    }


def v4_min_local_info(v4_root: Path, meta: dict) -> dict:
    """Read the V4-min single-value exports (score == min) for one benchmark."""
    path = v4_root / f"{meta['prefix']}-prm" / "scores.jsonl"
    usable: dict[str, float] = {}
    truncated: set[str] = set()
    failed: set[str] = set()
    rows = scored = score_eq_min = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        rows += 1
        cid = row["candidate_id"]
        if row.get("truncated"):
            truncated.add(cid)
        if row.get("status") == "scored":
            scored += 1
            if row.get("min") is None or row.get("score") != row.get("min"):
                raise SystemExit(f"V4-min export score != min for {cid}: "
                                 f"score={row.get('score')!r}, min={row.get('min')!r}")
            score_eq_min += 1
        if row.get("status") != "scored" or row.get("score") is None:
            failed.add(cid)
        if row.get("status") == "scored" and not row.get("truncated") and row.get("score") is not None:
            usable[cid] = row["score"]
    return {"value": usable, "truncated": truncated, "failed": failed,
            "rows": rows, "scored": scored, "score_eq_min": score_eq_min}


def summarize_verifier(records: list[dict], gate: dict) -> dict:
    """G-only summaries per benchmark (own verified set) and pooled (union of both)."""
    per_benchmark = {}
    for bench in BENCHMARKS:
        bench_records = [r for r in records if r["benchmark"] == bench]
        per_benchmark[bench] = {
            str(f): pg.summarize(
                bench_records,
                set(gate["per_benchmark"][bench]["fractions"][str(f)]["verified_ids"]),
                "g_only", None)
            for f in FRACTIONS
        }
    pooled = {
        str(f): pg.summarize(records, set(gate["pooled"][str(f)]["verified_ids"]),
                             "g_only", None)
        for f in FRACTIONS
    }
    return {"per_benchmark": per_benchmark, "pooled": pooled}


def cell(summary: dict) -> str:
    return (f"{summary['correct']}/{summary['questions']} "
            f"({summary['fixes']}+/{summary['breaks']}-)")


def stat_summary(block: dict) -> dict:
    return {key: block[key] for key in ("correct", "questions", "fixes", "breaks", "changed")}


def compare_cells(reference: dict, result: dict, name: str, aggregation: str) -> list[dict]:
    rows = []
    for bench in (*BENCHMARKS, "pooled"):
        for f in FRACTIONS:
            if bench == "pooled":
                old = reference["verifiers"][name][aggregation]["pooled"][str(f)]
                new = result["verifiers"][name][aggregation]["pooled"][str(f)]
            else:
                old = reference["verifiers"][name][aggregation]["per_benchmark"][bench][str(f)]
                new = result["verifiers"][name][aggregation]["per_benchmark"][bench][str(f)]
            old_s = stat_summary(old)
            new_s = stat_summary(new)
            rows.append({"verifier": name, "aggregation": aggregation, "benchmark": bench,
                         "fraction": f, "old": old_s, "new": new_s,
                         "match": old_s == new_s})
    return rows


def markdown_lines(result: dict) -> list[str]:
    """Markdown tables for the printed output and the saved log (ASCII only, deterministic)."""
    gate = result["gate"]
    lines = []
    lines.append(f"## Per-benchmark G-only gate at N={N} (convention B; V4 min, V1/V2 candidate-level)")
    lines.append("")
    lines.append("Gate: buckets tie + near only; per benchmark, eligible questions sorted ascending by "
                 "(p1, question_id), at most m_b = ceil(f * Q_b / 100) verified; "
                 "f in 5, 10, 30, 50 percent. G only adopts the verifier answer group "
                 "(highest group score, earliest candidate index on ties); no usable pick falls back "
                 "to the vote. Denominators are 50 / 30 / 80. V4 (PRM) primary aggregation is min "
                 "(single-value score read from the V4-min exports, score == min). V1/V2 use the "
                 "candidate-level selection rule for both best and sum (G-only candidate-level "
                 "selection is aggregation-independent).")
    lines.append("")
    lines.append("### Gate counts")
    lines.append("")
    header = "| benchmark | Q_b | eligible_b |"
    divider = "|---|---:|---:|"
    for f in FRACTIONS:
        header += f" {f}% m_b | {f}% verified |"
        divider += "---:|---:|"
    lines.append(header)
    lines.append(divider)
    for bench in BENCHMARKS:
        info = gate["per_benchmark"][bench]
        row = f"| {BENCHMARKS[bench]['label']} | {info['Q_b']} | {info['eligible_b']} |"
        for f in FRACTIONS:
            frac = info["fractions"][str(f)]
            row += f" {frac['m_b']} | {frac['verified_b']} |"
        lines.append(row)
    total_row = f"| pooled | {result['questions']} | {gate['eligible']} |"
    for f in FRACTIONS:
        total_row += f" n/a | {gate['pooled'][str(f)]['verified']} |"
    lines.append(total_row)
    lines.append("")

    for aggregation, title in (("best", "Primary aggregation: best"),
                               ("sum", "Secondary aggregation: sum (appendix)")):
        lines.append(f"## {title}")
        lines.append("")
        for f in FRACTIONS:
            parts = []
            for bench in BENCHMARKS:
                frac = gate["per_benchmark"][bench]["fractions"][str(f)]
                parts.append(f"{BENCHMARKS[bench]['label']} m_b = {frac['m_b']}, "
                             f"verified {frac['verified_b']}")
            parts.append(f"pooled verified {gate['pooled'][str(f)]['verified']}")
            lines.append(f"### f = {f}% ({'; '.join(parts)})")
            lines.append("")
            lines.append("| verifier | AIME (50) | OlymMATH (30) | Total (80) |")
            lines.append("|---|---:|---:|---:|")
            for key, label in COLUMNS:
                block = result["verifiers"][key][aggregation]
                aime = block["per_benchmark"]["aime"][str(f)]
                olym = block["per_benchmark"]["olymmath"][str(f)]
                total = block["pooled"][str(f)]
                lines.append(f"| {label} | {cell(aime)} | {cell(olym)} | {cell(total)} |")
            lines.append("")

    comp = result["reference_comparisons"]
    lines.append("## Reference comparisons (old gate-gonly table vs new table)")
    lines.append("")
    lines.append(f"V4 best cells old vs new (min): {comp['v4_best']['matches']}/"
                 f"{comp['v4_best']['cells']} identical.")
    lines.append("")
    lines.append(f"V1/V2 best cells old vs new (candidate-level): {comp['v1v2_best']['matches']}/"
                 f"{comp['v1v2_best']['cells']} identical.")
    lines.append("")
    changed_sum = comp["v1v2_sum"]["changed"]
    lines.append(f"V1/V2 sum cells old (group-level) vs new (candidate-level): "
                 f"{comp['v1v2_sum']['matches']}/{comp['v1v2_sum']['cells']} identical; "
                 f"{len(changed_sum)} changed:")
    lines.append("")
    if changed_sum:
        lines.append("| verifier | benchmark | fraction | old | new |")
        lines.append("|---|---|---:|---|---|")
        for row in changed_sum:
            lines.append(f"| {row['verifier'].upper()} | {row['benchmark']} | {row['fraction']}% | "
                         f"{row['old']['correct']}/{row['old']['questions']} "
                         f"({row['old']['fixes']}+/{row['old']['breaks']}-, ch {row['old']['changed']}) | "
                         f"{row['new']['correct']}/{row['new']['questions']} "
                         f"({row['new']['fixes']}+/{row['new']['breaks']}-, ch {row['new']['changed']}) |")
        lines.append("")

    lines.append("## Pick differences (candidate-level vs old group-level)")
    lines.append("")
    lines.append("| judge | aggregation | pick differs | correctness differs | questions differing |")
    lines.append("|---|---|---:|---:|---:|")
    for name in JUDGES:
        for aggregation in ("best", "sum"):
            info = result["pick_differences"][aggregation][name]
            lines.append(f"| {name.upper()} | {aggregation} | {info['pick_group_differs']} | "
                         f"{info['correctness_differs']} | {info['questions_differing']} |")
    lines.append("")
    lines.append("| judge | aggregation | question_id | group pick | group pick_correct | "
                 "candidate pick | candidate pick_correct |")
    lines.append("|---|---|---|---|---|---|---|")
    for name in JUDGES:
        for aggregation in ("best", "sum"):
            for row in result["pick_differences"][aggregation][name]["questions"]:
                lines.append(f"| {name.upper()} | {aggregation} | {row['question_id']} | "
                             f"{row['group_pick']} | {row['group_pick_correct']} | "
                             f"{row['candidate_pick_group']} | {row['candidate_pick_correct']} |")
    lines.append("")

    lines.append("## Appendix: verified question IDs")
    lines.append("")
    lines.append("| fraction | benchmark | verified IDs |")
    lines.append("|---|---|---|")
    for f in FRACTIONS:
        for bench in BENCHMARKS:
            ids = gate["per_benchmark"][bench]["fractions"][str(f)]["verified_ids"]
            lines.append(f"| {f}% | {BENCHMARKS[bench]['label']} | {', '.join(ids) or 'none'} |")
    lines.append("")
    return lines


def acceptance(result: dict) -> list[tuple[str, object, object]]:
    """Acceptance checks as (name, expected, actual) triples."""
    gate = result["gate"]
    checks: list[tuple[str, object, object]] = []
    questions = {bench: gate["per_benchmark"][bench]["Q_b"] for bench in BENCHMARKS}
    questions["total"] = result["questions"]
    for name, expected in EXPECTED_QUESTIONS.items():
        checks.append((f"questions {name}", expected, questions[name]))
    eligible = {bench: gate["per_benchmark"][bench]["eligible_b"] for bench in BENCHMARKS}
    eligible["total"] = sum(eligible[bench] for bench in BENCHMARKS)
    for name, expected in EXPECTED_ELIGIBLE.items():
        checks.append((f"eligible {name}", expected, eligible[name]))
    for f in FRACTIONS:
        for bench in BENCHMARKS:
            frac = gate["per_benchmark"][bench]["fractions"][str(f)]
            exp_m, exp_v = EXPECTED_COUNTS[str(f)][bench]
            checks.append((f"f={f}% m_b {bench}", exp_m, frac["m_b"]))
            checks.append((f"f={f}% verified {bench}", exp_v, frac["verified_b"]))
        checks.append((f"f={f}% verified total", EXPECTED_COUNTS[str(f)]["total"],
                       gate["pooled"][str(f)]["verified"]))
    for f in (30, 50):
        for key, expected in EXPECTED_POOLED_BEST.items():
            got = result["verifiers"][key]["best"]["pooled"][str(f)]["correct"]
            checks.append((f"f={f}% pooled best {key}", f"{expected}/80", f"{got}/80"))
        for key, expected in EXPECTED_POOLED_SUM.items():
            got = result["verifiers"][key]["sum"]["pooled"][str(f)]["correct"]
            checks.append((f"f={f}% pooled sum {key}", f"{expected}/80", f"{got}/80"))
    v4_rows = sum(result["v4_min_exports"]["stats"][bench]["rows"] for bench in BENCHMARKS)
    v4_eq = sum(result["v4_min_exports"]["stats"][bench]["score_eq_min"] for bench in BENCHMARKS)
    checks.append(("V4-min export rows", EXPECTED_V4_MIN_ROWS, v4_rows))
    checks.append(("V4-min export rows score == min", EXPECTED_V4_MIN_ROWS, v4_eq))
    comp = result["reference_comparisons"]
    checks.append(("V4 best cells match reference", EXPECTED_V4_MATCHES, comp["v4_best"]["matches"]))
    checks.append(("V1/V2 best cells match reference", EXPECTED_V1V2_BEST_MATCHES,
                   comp["v1v2_best"]["matches"]))
    for name in JUDGES:
        for aggregation in ("best", "sum"):
            info = result["pick_differences"][aggregation][name]
            checks.append((f"pick differences {name} {aggregation}",
                           EXPECTED_PICK_DIFF[aggregation][name], info["questions_differing"]))
    return checks


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=Path("artifacts/extension-scores-n10"))
    parser.add_argument("--out", type=Path, default=Path("artifacts/extension-scores-n10/phase2-b"))
    parser.add_argument("--v4-root", type=Path, default=Path("artifacts/extension-scores-n10-v4min"))
    parser.add_argument("--reference-json", type=Path,
                        default=Path("artifacts/extension-scores-n10/phase2-b/"
                                     "gate-gonly-per-benchmark-b.json"))
    parser.add_argument("--timeout", type=float, default=8.0)
    parser.add_argument("--markdown", type=Path,
                        default=Path("artifacts/extension-scores-n10/logs/" + NEW_MD_NAME))
    args = parser.parse_args(argv)

    pools = pe.build_pools(args.root, args.timeout)
    prompted = {name: pb.load_prompted(Path(path)) for name, path in PROMPTED.items()}
    local_info = {}
    v4_stats = {}
    for bench, meta in BENCHMARKS.items():
        for key, _kind, suffix, _label in pb.VERIFIERS:
            if key == "prm":
                info = v4_min_local_info(args.v4_root, meta)
                v4_stats[bench] = {"rows": info["rows"], "scored": info["scored"],
                                   "score_eq_min": info["score_eq_min"]}
                local_info[bench, key] = {"value": info["value"],
                                          "truncated": info["truncated"],
                                          "failed": info["failed"]}
            else:
                local_info[bench, key] = pb2.local_score_info(args.root, meta, suffix)
    questions = pg.build_questions(pools)
    questions_by_id = {q["question_id"]: q for q in questions}
    gate = build_gate(questions)
    gate["eligible"] = sum(gate["per_benchmark"][bench]["eligible_b"] for bench in BENCHMARKS)
    judge_data = pgc.build_judge_data(questions, pools, prompted)
    candidate_records = {
        name: pgr.corrected_records(name, questions, local_info, prompted, judge_data)
        for name in JUDGES
    }

    result = {
        "convention": "B",
        "n": N,
        "questions": len(questions),
        "definitions": {
            "gate": "per-benchmark G-only gate (owner 2026-12-16): G only; buckets tie + near; "
                    "m_b = ceil(f * Q_b / 100); order (p1, question_id) within each benchmark; "
                    "fallback vote; per-benchmark denominators; combined appendix only",
            "v4_primary": "min (frozen 2026-12-16; docs/extension-plan.md section 4 pre-declared min)",
            "v4_single_value_source": "V4-min offline-derived exports (--v4-root): score == min; "
                                      "old mean exports left untouched",
            "v1v2_rule": "candidate-level: largest usable raw_score among parsed candidates, "
                         "earliest candidate_index on ties",
            "v1v2_aggregation_note": "G-only candidate-level selection is aggregation-independent; "
                                     "both best and sum use the candidate-level rule",
            "primary_aggregation": "best",
            "secondary_aggregation": "sum",
        },
        "gate": gate,
        "v4_min_exports": {"root": "artifacts/extension-scores-n10-v4min", "stats": v4_stats},
        "verifiers": {},
        "pick_differences": {},
    }
    for key, _label in COLUMNS:
        result["verifiers"][key] = {}
        for aggregation in AGGREGATIONS:
            if key in JUDGES:
                records = candidate_records[key]
            else:
                records = pg.build_records(key, questions, local_info, prompted, aggregation)
            result["verifiers"][key][aggregation] = summarize_verifier(records, gate)

    pick_diffs = {"best": {}, "sum": {}}
    for name in JUDGES:
        for aggregation in ("best", "sum"):
            group_records = pg.build_records(name, questions, local_info, prompted, aggregation)
            info = pgr.pick_differences(name, group_records, candidate_records[name],
                                        judge_data, questions_by_id)
            pick_diffs[aggregation][name] = {
                "pick_group_differs": info["pick_group_differs"],
                "correctness_differs": info["correctness_differs"],
                "questions_differing": info["questions_differing"],
                "questions": info["questions"],
            }
    result["pick_differences"] = pick_diffs

    reference = json.loads(args.reference_json.read_text(encoding="utf-8"))
    v4_rows = compare_cells(reference, result, "prm", "best")
    v1v2_best_rows = [row for name in JUDGES
                      for row in compare_cells(reference, result, name, "best")]
    v1v2_sum_rows = [row for name in JUDGES
                     for row in compare_cells(reference, result, name, "sum")]
    result["reference_comparisons"] = {
        "reference_source": REFERENCE_JSON_NAME,
        "v4_best": {"cells": len(v4_rows), "matches": sum(1 for r in v4_rows if r["match"]),
                    "rows": v4_rows},
        "v1v2_best": {"cells": len(v1v2_best_rows),
                      "matches": sum(1 for r in v1v2_best_rows if r["match"]),
                      "rows": v1v2_best_rows},
        "v1v2_sum": {"cells": len(v1v2_sum_rows),
                     "matches": sum(1 for r in v1v2_sum_rows if r["match"]),
                     "changed": [r for r in v1v2_sum_rows if not r["match"]],
                     "rows": v1v2_sum_rows},
    }

    lines = markdown_lines(result)
    print("\n".join(lines))

    args.out.mkdir(parents=True, exist_ok=True)
    json_path = args.out / NEW_JSON_NAME
    json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                         encoding="utf-8", newline="\n")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {json_path.as_posix()}")
    print(f"wrote {args.markdown.as_posix()}")

    checks = acceptance(result)
    print("")
    print("## Acceptance (section 3.3)")
    failed = 0
    for name, expected, actual in checks:
        ok = expected == actual
        failed += int(not ok)
        print(f"{'PASS' if ok else 'FAIL'} | {name} | expected {expected} | got {actual}")
    print(f"acceptance: {len(checks) - failed}/{len(checks)} PASS, {failed} FAIL")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
