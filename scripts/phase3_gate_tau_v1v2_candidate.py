"""V1/V2 G+tau recheck under the documented candidate-level rule (convention B, primary best).

The 2026-12-16 G/G+tau table built V1/V2 through ``phase3_gate_tau.build_records`` /
``pick_group``, which groups candidates first and breaks ties by the earliest candidate index
*in the group*. The documented V1/V2 rule is candidate-level: among parsed candidates with a
usable prompted score row, largest ``raw_score``, earliest ``candidate_index`` on ties. This
script rebuilds the V1/V2 records with the candidate-level pick group (from
``phase3_gate_confidence.build_judge_data``), keeps the same gate, tau grid, CV and sign test,
and compares the result with the existing table. It also runs the per-benchmark G-only
control and lists every question where the two pick rules differ.

Offline: reads saved candidates, saved scores, labels and existing JSONs only. Labels are a
scorecard only. The held-out archive is never opened.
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
FRACTIONS = pg.FRACTIONS  # (30, 50, 70)
REFERENCE_FRACTIONS = (5, 10, 30, 50)
OLD_GATE_NAME = "gate-tau-b.json"
CONTROL_GATE_NAME = pgc.EXISTING_GATE_NAME

EXPECTED_QUESTIONS = {"aime": 50, "olymmath": 30, "total": 80}
EXPECTED_CANDIDATES = 800
EXPECTED_PARSEABLE_SLOTS = 772
EXPECTED_VOTE = 53
EXPECTED_NO_GATE = {"v1": 58, "v2": 58}
EXPECTED_G_ONLY = {"v1": 56, "v2": 56}
EXPECTED_PICK_DIFF = {"v1": 8, "v2": 1}  # from the handoff; checked and reported honestly
OLD_REFERENCE = {
    "v1": {"g_only": 56, "tau": "1.25", "dev": 58, "cv": 57, "p": 0.3125},
    "v2": {"g_only": 56, "tau": "1.5", "dev": 57, "cv": 57, "p": 0.5},
}
EXPECTED_CONTROL_CELLS = 24


def corrected_records(name: str, questions: list[dict], local_info: dict,
                      prompted: dict, judge_data: dict) -> list[dict]:
    """V1/V2 records with the documented candidate-level pick group."""
    records = []
    for question in questions:
        question_id = question["question_id"]
        jd = judge_data[name][question_id]
        score_map = pg.question_scores(name, question, local_info, prompted)
        scores = pg.group_scores(question, score_map, "best")
        sigma = pg.stdev(list(score_map.values()))
        pick_group = jd["pick_group"]
        available = jd["available"]
        lead = None
        if available and pick_group in scores and question["vote_key"] in scores:
            lead = scores[pick_group] - scores[question["vote_key"]]
        record = dict(question)
        record.update({
            "available": available,
            "pick": pick_group,
            "pick_correct": jd["verifier_correct"],
            "lead": lead,
            "sigma": sigma,
            "group_scores": scores,
            "pick_candidate_id": jd["pick"],
            "pick_group": pick_group,
            "changed": bool(available and pick_group is not None
                            and pick_group != question["vote_key"]),
        })
        records.append(record)
    return records


def gate_block(records: list[dict], verified: set[str]) -> dict:
    """G only and the full G+tau grid at one verified set, mirroring phase3_gate_tau."""
    g_only = pg.summarize(records, verified, "g_only", None)
    grid = {str(tau): pg.summarize(records, verified, "g_tau", tau) for tau in pg.ALL_TAUS}
    dev_best = max(pg.ALL_TAUS,
                   key=lambda tau: (grid[str(tau)]["correct"], pg.ALL_TAUS.index(tau)))
    plateau = [tau for tau in pg.ALL_TAUS
               if grid[str(tau)]["correct"] == grid[str(dev_best)]["correct"]]
    cv = pg.cv_for(records, verified)
    better = worse = 0
    for record in records:
        go, _ = pg.outcome(record, verified, "g_only", None)
        gt, _ = pg.outcome(record, verified, "g_tau", dev_best)
        if not go and gt:
            better += 1
        elif go and not gt:
            worse += 1
    return {
        "g_only": g_only,
        "g_tau": {
            "grid": grid,
            "dev_best_tau": str(dev_best),
            "dev_best": grid[str(dev_best)],
            "plateau": [str(tau) for tau in plateau],
            "cv": cv,
            "vs_g_only": {
                "better": better,
                "worse": worse,
                "discordant": better + worse,
                "one_sided_p": pg.sign_test_p(better, worse),
            },
        },
    }


def compare_blocks(old: dict, new: dict, name: str, pct: int) -> list[dict]:
    diffs = []
    if old["g_only"] != new["g_only"]:
        diffs.append({"judge": name, "fraction": pct, "field": "g_only",
                      "old": old["g_only"], "new": new["g_only"]})
    for tau in pg.ALL_TAUS:
        key = str(tau)
        if old["g_tau"]["grid"][key] != new["g_tau"]["grid"][key]:
            diffs.append({"judge": name, "fraction": pct, "field": f"g_tau.grid[{key}]",
                          "old": old["g_tau"]["grid"][key], "new": new["g_tau"]["grid"][key]})
    for field in ("dev_best_tau", "dev_best", "plateau", "cv", "vs_g_only"):
        if old["g_tau"][field] != new["g_tau"][field]:
            diffs.append({"judge": name, "fraction": pct, "field": f"g_tau.{field}",
                          "old": old["g_tau"][field], "new": new["g_tau"][field]})
    return diffs


def control_comparison(gate: dict, records_by_name: dict, questions: list[dict]) -> dict:
    """Existing per-benchmark G-only V1/V2 cells recomputed under the candidate-level rule."""
    cells = {}
    matches = total = 0
    fields = ("correct", "questions", "fixes", "breaks", "changed")
    for name in JUDGES:
        cells[name] = {}
        for f in REFERENCE_FRACTIONS:
            fs = str(f)
            entry = {}
            union: set[str] = set()
            for bench in BENCHMARKS:
                ids = set(gate["gate"]["per_benchmark"][bench]["fractions"][fs]["verified_ids"])
                union |= ids
                bench_records = [r for r in records_by_name[name] if r["benchmark"] == bench]
                got = pg.summarize(bench_records, ids, "g_only", None)
                got_sub = {key: got[key] for key in fields}
                exp = gate["verifiers"][name]["best"]["per_benchmark"][bench][fs]
                exp_sub = {key: exp[key] for key in fields}
                match = got_sub == exp_sub
                total += 1
                matches += int(match)
                entry[bench] = {"existing": exp_sub, "candidate_level": got_sub, "match": match}
            got = pg.summarize(records_by_name[name], union, "g_only", None)
            got_sub = {key: got[key] for key in fields}
            exp = gate["verifiers"][name]["best"]["pooled"][fs]
            exp_sub = {key: exp[key] for key in fields}
            match = got_sub == exp_sub
            total += 1
            matches += int(match)
            entry["pooled"] = {"existing": exp_sub, "candidate_level": got_sub, "match": match}
            cells[name][fs] = entry
    return {
        "source": CONTROL_GATE_NAME,
        "aggregation": "best",
        "family": "g_only",
        "cells": cells,
        "matches": matches,
        "total": total,
    }


def pick_differences(name: str, group_records: list[dict], new_records: list[dict],
                     judge_data: dict, questions_by_id: dict) -> dict:
    rows = []
    pick_differs = 0
    correctness_differs = 0
    for g_rec, c_rec in zip(group_records, new_records):
        question_id = g_rec["question_id"]
        jd = judge_data[name][question_id]
        g_pick = g_rec["pick"]
        g_correct = bool(g_rec["pick_correct"])
        g_available = bool(g_rec["available"])
        c_pick_group = jd["pick_group"]
        c_pick_correct = bool(jd["verifier_correct"])
        c_available = bool(jd["available"])
        pick_diff = (g_pick != c_pick_group) or (g_available != c_available)
        corr_diff = g_correct != c_pick_correct
        if pick_diff:
            pick_differs += 1
        if corr_diff:
            correctness_differs += 1
        if pick_diff or corr_diff:
            representative = None
            if g_available and g_pick in questions_by_id[question_id]["parsed"]:
                group = questions_by_id[question_id]["parsed"][g_pick]
                representative = min(group, key=lambda r: r["index"])["candidate_id"]
            rows.append({
                "judge": name,
                "question_id": question_id,
                "benchmark": g_rec["benchmark"],
                "vote_key": g_rec["vote_key"],
                "vote_correct": bool(g_rec["vote_correct"]),
                "group_pick": g_pick,
                "group_pick_correct": g_correct,
                "group_representative_candidate_id": representative,
                "candidate_pick_group": c_pick_group,
                "candidate_pick_candidate_id": jd["pick"],
                "candidate_pick_correct": c_pick_correct,
                "pick_differs": pick_diff,
                "correctness_differs": corr_diff,
            })
    return {
        "pick_group_differs": pick_differs,
        "correctness_differs": correctness_differs,
        "questions_differing": len(rows),
        "questions": rows,
    }


def sum_diagnostic(name: str, questions: list[dict], local_info: dict, prompted: dict,
                   judge_data: dict) -> dict:
    """Secondary aggregation diagnostic only; does not change any sum result."""
    records = pg.build_records(name, questions, local_info, prompted, "sum")
    pick_differs = correctness_differs = 0
    for record in records:
        jd = judge_data[name][record["question_id"]]
        if record["pick"] != jd["pick_group"]:
            pick_differs += 1
        if bool(record["pick_correct"]) != bool(jd["verifier_correct"]):
            correctness_differs += 1
    return {"pick_group_differs": pick_differs, "correctness_differs": correctness_differs}


def record_for_json(record: dict) -> dict:
    return {
        "question_id": record["question_id"],
        "benchmark": record["benchmark"],
        "bucket": record["bucket"],
        "vote_key": record["vote_key"],
        "vote_correct": bool(record["vote_correct"]),
        "available": bool(record["available"]),
        "pick": record["pick"],
        "pick_candidate_id": record["pick_candidate_id"],
        "pick_correct": bool(record["pick_correct"]),
        "lead": record["lead"],
        "sigma": record["sigma"],
        "changed": bool(record["changed"]),
        "group_scores": record["group_scores"],
    }


def fmt_p(value: float) -> str:
    return f"{value:.4f}"


def markdown_lines(result: dict) -> list[str]:
    lines = []
    lines.append(f"## V1/V2 G+tau recheck under the candidate-level rule at N={N} (convention B, `best`)")
    lines.append("")
    lines.append("Documented V1/V2 rule: candidate-level (largest usable raw_score among parsed "
                 "candidates, earliest candidate_index on ties; V2 raw_score is the minimum step "
                 "score). The existing `phase3_gate_tau` records use a group-level pick tie-break. "
                 "Same gate (pooled, buckets tie + near, 17 eligible, 30/50/70% all verify the same "
                 "17 questions), same tau grid, leave-one-question-out CV and one-sided sign test. "
                 "Primary aggregation `best`; the secondary `sum` result is not changed.")
    lines.append("")

    lines.append("### Corrected V1/V2 primary table (`best`; 30/50/70% are identical on dev)")
    lines.append("")
    lines.append("| verifier | G only | G+tau tau | G+tau dev | CV | one-sided p vs G only | plateau |")
    lines.append("|---|---:|---:|---:|---:|---:|---|")
    for name in JUDGES:
        block = result["verifiers"][name]["per_fraction"]["30"]
        g_only = block["g_only"]
        gt = block["g_tau"]
        lines.append(
            f"| {name.upper()} | {g_only['correct']}/{g_only['questions']} | "
            f"{gt['dev_best_tau']} | {gt['dev_best']['correct']}/{gt['dev_best']['questions']} | "
            f"{gt['cv']['held_out_correct']}/{gt['cv']['questions']} | "
            f"{fmt_p(gt['vs_g_only']['one_sided_p'])} | {', '.join(gt['plateau'])} |")
    lines.append("")

    lines.append("### Corrected per-verifier tables (G only and G+tau at the dev-best tau)")
    lines.append("")
    for name in JUDGES:
        lines.append(f"#### {name.upper()}")
        lines.append("")
        lines.append("| aggregation | fraction | family | tau | correct | fixes | breaks | changed |")
        lines.append("|---|---:|---|---:|---:|---:|---:|---:|")
        for pct in FRACTIONS:
            block = result["verifiers"][name]["per_fraction"][str(pct)]
            g_only = block["g_only"]
            lines.append(
                f"| best | {pct}% | G only | - | {g_only['correct']}/{g_only['questions']} | "
                f"{g_only['fixes']} | {g_only['breaks']} | {g_only['changed']} |")
            gt = block["g_tau"]
            row = gt["grid"][gt["dev_best_tau"]]
            lines.append(
                f"| best | {pct}% | G+tau | {gt['dev_best_tau']} | {row['correct']}/{row['questions']} | "
                f"{row['fixes']} | {row['breaks']} | {row['changed']} |")
        lines.append("")

    lines.append("### Old vs corrected (primary `best`)")
    lines.append("")
    lines.append("| verifier | cell | old | corrected | changed |")
    lines.append("|---|---|---|---|---|")
    for name in JUDGES:
        block = result["verifiers"][name]["per_fraction"]["30"]
        gt = block["g_tau"]
        old = result["old_vs_corrected"]["reference"][name]
        rows = [
            ("G only", f"{old['g_only']}/80", f"{block['g_only']['correct']}/80"),
            ("G+tau tau", old["tau"], gt["dev_best_tau"]),
            ("G+tau dev", f"{old['dev']}/80", f"{gt['dev_best']['correct']}/80"),
            ("CV", f"{old['cv']}/80", f"{gt['cv']['held_out_correct']}/80"),
            ("one-sided p", fmt_p(old["p"]), fmt_p(gt["vs_g_only"]["one_sided_p"])),
        ]
        for cell, old_value, new_value in rows:
            lines.append(f"| {name.upper()} | {cell} | {old_value} | {new_value} | "
                         f"{'yes' if old_value != new_value else 'no'} |")
    lines.append("")
    diffs = result["old_vs_corrected"]["diffs"]
    lines.append(f"Changed cells in the 30/50/70% G-only / G+tau grid: **{len(diffs)}**.")
    lines.append("")

    lines.append("### tau grid old vs corrected (G+tau correct/80 at 30%)")
    lines.append("")
    lines.append("| tau | old V1 | corrected V1 | old V2 | corrected V2 |")
    lines.append("|---:|---:|---:|---:|---:|")
    old_block = result["old_vs_corrected"]["old_blocks"]
    for tau in pg.ALL_TAUS:
        key = str(tau)
        cells = []
        for name in JUDGES:
            old_c = old_block[name]["30"]["g_tau"]["grid"][key]["correct"]
            new_c = result["verifiers"][name]["per_fraction"]["30"]["g_tau"]["grid"][key]["correct"]
            cells.append((old_c, new_c))
        lines.append(f"| {key} | {cells[0][0]}/80 | {cells[0][1]}/80 | "
                     f"{cells[1][0]}/80 | {cells[1][1]}/80 |")
    lines.append("")

    lines.append("### All-gate comparison (not part of the gate table)")
    lines.append("")
    lines.append("| verifier | variant | correct | fixes | breaks | changed |")
    lines.append("|---|---|---:|---:|---:|---:|")
    for name in JUDGES:
        for variant, stat in (("group-level", result["old_vs_corrected"]["all_gate"][name]["group_level"]),
                              ("candidate-level", result["old_vs_corrected"]["all_gate"][name]["candidate_level"])):
            lines.append(f"| {name.upper()} | {variant} | {stat['correct']}/80 | {stat['fixes']} | "
                         f"{stat['breaks']} | {stat['changed']} |")
    lines.append("")

    lines.append("### Control: existing per-benchmark G-only table under the candidate-level rule")
    lines.append("")
    lines.append("| verifier | fraction | cell | existing | candidate-level | result |")
    lines.append("|---|---:|---|---|---|---|")
    control = result["control"]
    for name in JUDGES:
        for f in REFERENCE_FRACTIONS:
            entry = control["cells"][name][str(f)]
            for cell in ("aime", "olymmath", "pooled"):
                exp = entry[cell]["existing"]
                got = entry[cell]["candidate_level"]
                lines.append(
                    f"| {name.upper()} | {f}% | {cell} | {exp['correct']}/{exp['questions']} "
                    f"({exp['fixes']}+/{exp['breaks']}-, ch {exp['changed']}) | "
                    f"{got['correct']}/{got['questions']} "
                    f"({got['fixes']}+/{got['breaks']}-, ch {got['changed']}) | "
                    f"{'PASS' if entry[cell]['match'] else 'FAIL'} |")
    lines.append("")

    lines.append("### Pick differences (candidate-level vs group-level, `best`)")
    lines.append("")
    lines.append("| judge | question_id | group pick | group pick_correct | candidate pick | "
                 "candidate pick_correct | pick differs | correctness differs |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for name in JUDGES:
        for row in result["pick_differences"]["best"][name]["questions"]:
            lines.append(
                f"| {name.upper()} | {row['question_id']} | {row['group_pick']} | "
                f"{row['group_pick_correct']} | {row['candidate_pick_group']} | "
                f"{row['candidate_pick_correct']} | {row['pick_differs']} | "
                f"{row['correctness_differs']} |")
    lines.append("")
    lines.append("Counts: " + "; ".join(
        f"{name.upper()} pick differs {result['pick_differences']['best'][name]['pick_group_differs']}, "
        f"correctness differs {result['pick_differences']['best'][name]['correctness_differs']}"
        for name in JUDGES) + ".")
    lines.append("")
    return lines


def run_acceptance(result: dict, old: dict, gate: dict, questions: list[dict],
                   judge_data: dict) -> list[dict]:
    checks: list[dict] = []

    def check(name: str, expected, actual) -> None:
        checks.append({"name": name, "expected": expected, "actual": actual,
                       "pass": expected == actual})

    check("questions total", EXPECTED_QUESTIONS["total"], len(questions))
    check("questions aime", EXPECTED_QUESTIONS["aime"],
          sum(1 for q in questions if q["benchmark"] == "aime"))
    check("questions olymmath", EXPECTED_QUESTIONS["olymmath"],
          sum(1 for q in questions if q["benchmark"] == "olymmath"))
    check("candidates", EXPECTED_CANDIDATES, result["candidates"])
    check("parseable candidate slots", EXPECTED_PARSEABLE_SLOTS, result["parseable_slots"])
    check("vote total", EXPECTED_VOTE, result["vote_only"]["correct"])

    for name in JUDGES:
        check(f"candidate-level no-gate {name}", EXPECTED_NO_GATE[name],
              result["verifiers"][name]["all_gate"]["correct"])
        for pct in FRACTIONS:
            block = result["verifiers"][name]["per_fraction"][str(pct)]
            check(f"candidate-level G only {name} {pct}%", EXPECTED_G_ONLY[name],
                  block["g_only"]["correct"])
            check(f"verified set size {name} {pct}%", 17, block["g_only"]["verified"])

    picks = sum(1 for name in JUDGES for row in judge_data[name].values() if row["pick_parseable"])
    check("candidate-level picks parseable", 160, picks)

    # Pick-difference counts: the handoff expects 8 V1 and 1 V2; report actual honestly.
    for name in JUDGES:
        info = result["pick_differences"]["best"][name]
        check(f"pick-correctness differences {name}", EXPECTED_PICK_DIFF[name],
              info["questions_differing"])

    # Old table reference values (for comparison, not corrected expectations).
    for name in JUDGES:
        old_block = old["verifiers"][name]["best"]["30"]
        ref = OLD_REFERENCE[name]
        check(f"old reference G only {name}", ref["g_only"], old_block["g_only"]["correct"])
        check(f"old reference tau {name}", ref["tau"], old_block["g_tau"]["dev_best_tau"])
        check(f"old reference dev {name}", ref["dev"], old_block["g_tau"]["dev_best"]["correct"])
        check(f"old reference CV {name}", ref["cv"], old_block["g_tau"]["cv"]["held_out_correct"])
        check(f"old reference p {name}", ref["p"], old_block["g_tau"]["vs_g_only"]["one_sided_p"])

    check("old-vs-corrected changed cells", 0, len(result["old_vs_corrected"]["diffs"]))

    # Control cells: one PASS/FAIL row per cell.
    control = result["control"]
    for name in JUDGES:
        for f in REFERENCE_FRACTIONS:
            for cell in ("aime", "olymmath", "pooled"):
                entry = control["cells"][name][str(f)][cell]
                check(f"control {name} {f}% {cell}", True, entry["match"])
    check("control cells matched", EXPECTED_CONTROL_CELLS, control["matches"])

    return checks


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=Path("artifacts/extension-scores-n10"))
    parser.add_argument("--out", type=Path, default=Path("artifacts/extension-scores-n10/phase2-b"))
    parser.add_argument("--timeout", type=float, default=8.0)
    parser.add_argument("--markdown", type=Path,
                        default=Path("artifacts/extension-scores-n10/logs/"
                                     "gate-tau-v1v2-candidate-b.md"))
    args = parser.parse_args(argv)

    pools = pe.build_pools(args.root, args.timeout)
    prompted = {name: pb.load_prompted(Path(path)) for name, path in PROMPTED.items()}
    local_info = {
        (bench, key): pb2.local_score_info(args.root, meta, suffix)
        for bench, meta in BENCHMARKS.items()
        for key, _kind, suffix, _label in pb.VERIFIERS
    }
    questions = pg.build_questions(pools)
    questions_by_id = {q["question_id"]: q for q in questions}
    judge_data = pgc.build_judge_data(questions, pools, prompted)
    verified_sets = pg.verified_sets(questions)
    all_ids = set(questions_by_id)

    old = json.loads((args.out / OLD_GATE_NAME).read_text(encoding="utf-8"))
    gate = json.loads((args.out / CONTROL_GATE_NAME).read_text(encoding="utf-8"))

    per_verifier = {}
    records_by_name = {}
    old_blocks = {}
    diffs = []
    all_gate_comparison = {}
    pick_diffs = {}
    sum_diag = {}
    for name in JUDGES:
        records = corrected_records(name, questions, local_info, prompted, judge_data)
        records_by_name[name] = records
        group_records = pg.build_records(name, questions, local_info, prompted, "best")
        per_fraction = {}
        old_blocks[name] = {}
        for pct in FRACTIONS:
            block = gate_block(records, verified_sets[pct])
            per_fraction[str(pct)] = block
            old_block = old["verifiers"][name]["best"][str(pct)]
            old_blocks[name][str(pct)] = old_block
            diffs.extend(compare_blocks(old_block, block, name, pct))
        all_gate = pg.summarize(records, all_ids, "g_only", None)
        vote_only = pg.summarize(records, set(), "g_only", None)
        group_all_gate = pg.summarize(group_records, all_ids, "g_only", None)
        all_gate_comparison[name] = {
            "group_level": {key: group_all_gate[key] for key in
                            ("correct", "questions", "fixes", "breaks", "changed")},
            "candidate_level": {key: all_gate[key] for key in
                                ("correct", "questions", "fixes", "breaks", "changed")},
        }
        per_verifier[name] = {
            "per_fraction": per_fraction,
            "all_gate": all_gate,
            "vote_only": vote_only,
            "records": [record_for_json(record) for record in records],
        }
        pick_diffs[name] = pick_differences(name, group_records, records, judge_data,
                                            questions_by_id)
        sum_diag[name] = sum_diagnostic(name, questions, local_info, prompted, judge_data)

    control = control_comparison(gate, records_by_name, questions)
    result = {
        "convention": "B",
        "n": N,
        "questions": len(questions),
        "candidates": sum(len(q["sub"]) for q in questions),
        "parseable_slots": sum(len(q["parsed_ids"]) for q in questions),
        "definitions": {
            "recheck": "V1/V2 rows of the 2026-12-16 G/G+tau table under the documented "
                       "candidate-level rule",
            "documented_v1v2_rule": "among parsed candidates with a usable prompted score row, "
                                    "largest raw_score, earliest candidate_index on ties; V2 "
                                    "raw_score is already the minimum step score",
            "discrepancy": "phase3_gate_tau.build_records/pick_group uses a group-level tie-break",
            "gate": "pooled two-level gate, allowed buckets tie + near (17 eligible), fractions "
                    "30/50/70% with m = round(f * 80) = 24/40/56, all verify the same 17 questions",
            "aggregation": "best (primary)",
            "corrected_record": "score_map = question_scores(name, ...); scores = group_scores("
                                "question, score_map, best); sigma = stdev(score_map values); "
                                "pick = candidate-level pick group; pick_correct = candidate-level "
                                "verifier_correct; lead = scores[pick] - scores[vote] when both "
                                "have a score else None",
            "tau_grid": list(pg.ALL_TAUS),
            "cv": "leave-one-question-out over the tau grid, ties pick the larger tau",
            "sign_test": "one-sided exact sign test vs G only at the dev-best tau",
            "secondary_sum": "not changed; stays the existing secondary result",
        },
        "vote_only": {"correct": sum(1 for q in questions if q["vote_correct"]),
                      "questions": len(questions)},
        "verifiers": per_verifier,
        "old_vs_corrected": {
            "old_source": OLD_GATE_NAME,
            "reference": OLD_REFERENCE,
            "old_blocks": old_blocks,
            "diffs": diffs,
            "all_gate": all_gate_comparison,
        },
        "control": control,
        "pick_differences": {
            "best": pick_diffs,
            "diagnosis_secondary_sum": {
                "note": "secondary aggregation `sum` is out of scope and its results are not "
                        "changed; counts shown only to diagnose the handoff's 8 V1 figure",
                **sum_diag,
            },
        },
    }
    checks = run_acceptance(result, old, gate, questions, judge_data)
    result["acceptance"] = checks

    lines = markdown_lines(result)
    print("\n".join(lines))

    args.out.mkdir(parents=True, exist_ok=True)
    json_path = args.out / "gate-tau-v1v2-candidate-b.json"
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
    print("")
    print("## Diagnosis")
    for name in JUDGES:
        info = result["pick_differences"]["best"][name]
        diag = result["pick_differences"]["diagnosis_secondary_sum"][name]
        print(f"{name}: best pick-group differs {info['pick_group_differs']}, correctness differs "
              f"{info['correctness_differs']}; sum (out of scope) pick-group differs "
              f"{diag['pick_group_differs']}, correctness differs {diag['correctness_differs']}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
