"""Verification rate and verifier call counts for the frozen per-benchmark G-only gate.

Offline report over the saved N=10 development artifacts: reads the frozen gate JSON, the saved
candidate pool, the saved local V3/V4 scores and the saved V1/V2 prompted score rows; no API, GPU,
generation, re-scoring or held-out access. Labels are never read here (the gate JSON already
contains the verified question ids and the frozen table).

Definitions used in the report:

- Verification rate: verified questions / Q_b for each benchmark and shared fraction f.
- Local verifier call (ORM 0.6B, ORM 1.7B, PRM min): one candidate-slot scoring call per candidate
  slot in the packet (10 per question at N=10) on a verified question; the development exports hold
  a scored row for every candidate slot, including unparseable and input-truncated rows.
- Prompted judge call (V1, V2): one judge call per parseable candidate slot on a verified question
  (``len(parsed_ids)``), the documented cost rule; unparseable candidates are ineligible and incur
  no judge call.
- Fallback verified question: a verified question where the verifier has no usable pick and the
  frozen rule outputs the vote instead (missing-score fallback); reported separately from calls.
- Usable candidate slots: candidate slots on verified questions that survive convention B
  (parseable and, for local verifiers, a scored, non-truncated score; for V1/V2 a usable prompted
  score row), reported for transparency because they can be smaller than the call counts.

The development table is a saved-score replay: the call counts are simulated gated inference
consumption, not new spend; this report makes zero verifier calls.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import phase2_buckets as pb  # noqa: E402
import phase2_n10_b as pb2  # noqa: E402
import phase2_n10_extras as pe  # noqa: E402
import phase3_gate_confidence as pgc  # noqa: E402
import phase3_gate_per_benchmark as pgb  # noqa: E402
import phase3_gate_tau as pg  # noqa: E402
import phase3_gate_tau_v1v2_candidate as pgr  # noqa: E402

BENCHMARKS = pe.BENCHMARKS
FRACTIONS = (5, 10, 30, 50)
VERIFIERS = ("orm_0.6b", "orm_1.7b", "prm", "v1", "v2")
LABELS = {"orm_0.6b": "ORM 0.6B", "orm_1.7b": "ORM 1.7B", "prm": "PRM min",
          "v1": "V1", "v2": "V2"}


def load_inputs(root: Path, v4_root: Path, timeout: float):
    pools = pe.build_pools(root, timeout)
    prompted = {name: pb.load_prompted(Path(path)) for name, path in pe.PROMPTED.items()}
    local_info = {}
    for bench, meta in BENCHMARKS.items():
        for key, _kind, suffix, _label in pb.VERIFIERS:
            if key == "prm":
                info = pgb.v4_min_local_info(v4_root, meta)
                local_info[bench, key] = {"value": info["value"],
                                          "truncated": info["truncated"],
                                          "failed": info["failed"]}
            else:
                local_info[bench, key] = pb2.local_score_info(root, meta, suffix)
    questions = pg.build_questions(pools)
    judge_data = pgc.build_judge_data(questions, pools, prompted)
    records = {}
    for key, _kind, _suffix, _label in pb.VERIFIERS:
        records[key] = pg.build_records(key, questions, local_info, prompted, "best")
    for name in ("v1", "v2"):
        records[name] = pgr.corrected_records(name, questions, local_info, prompted, judge_data)
    return pools, prompted, local_info, questions, records


def compute(gate: dict, questions: list[dict], local_info: dict, prompted: dict,
            records: dict) -> dict:
    by_id = {q["question_id"]: q for q in questions}
    rec_by = {key: {r["question_id"]: r for r in rows} for key, rows in records.items()}
    out = {}
    for bench in BENCHMARKS:
        gate_block = gate["per_benchmark"][bench]
        Q_b = gate_block["Q_b"]
        for f in FRACTIONS:
            frac = gate_block["fractions"][str(f)]
            ids = frac["verified_ids"]
            qs = [by_id[qid] for qid in ids]
            row = {
                "Q_b": Q_b,
                "eligible": gate_block["eligible_b"],
                "m_b": frac["m_b"],
                "verified": frac["verified_b"],
                "verification_rate": frac["verified_b"] / Q_b,
                "verifiers": {},
            }
            for key in VERIFIERS:
                if key in ("v1", "v2"):
                    calls = sum(len(q["parsed_ids"]) for q in qs)
                    usable = sum(
                        1 for q in qs for row in prompted[key].get(q["question_id"], [])
                        if row["index"] <= 10 and row["usable"]
                        and row["candidate_id"] in q["parsed_ids"])
                else:
                    calls = sum(len(q["sub"]) for q in qs)
                    usable = sum(
                        1 for q in qs for row in q["sub"]
                        if row["candidate_id"] in local_info[bench, key]["value"]
                        and not str(row["group"]).startswith("bad:"))
                fallback = [qid for qid in ids if not rec_by[key][qid]["available"]]
                row["verifiers"][key] = {
                    "calls": calls,
                    "usable_slots": usable,
                    "fallback_verified_questions": len(fallback),
                    "fallback_ids": fallback,
                }
            out[f"{bench}:{f}"] = row
    # Pooled appendix: union of the two benchmark verified sets.
    for f in FRACTIONS:
        ids = sorted({qid for bench in BENCHMARKS
                      for qid in gate["per_benchmark"][bench]["fractions"][str(f)]["verified_ids"]})
        qs = [by_id[qid] for qid in ids]
        row = {"Q_b": len(questions), "verified": len(ids),
               "verification_rate": len(ids) / len(questions), "verifiers": {}}
        for key in VERIFIERS:
            calls = sum(len(q["parsed_ids"]) if key in ("v1", "v2") else len(q["sub"])
                        for q in qs)
            fallback = [qid for qid in ids if not rec_by[key][qid]["available"]]
            row["verifiers"][key] = {"calls": calls,
                                     "fallback_verified_questions": len(fallback),
                                     "fallback_ids": fallback}
        out[f"pooled:{f}"] = row
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=Path("artifacts/extension-scores-n10"))
    parser.add_argument("--v4-root", type=Path, default=Path("artifacts/extension-scores-n10-v4min"))
    parser.add_argument("--gate-json", type=Path,
                        default=Path("artifacts/extension-scores-n10/phase2-b/"
                                     "gate-gonly-per-benchmark-b-v4min-v1v2candidate.json"))
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--timeout", type=float, default=8.0)
    args = parser.parse_args(argv)

    gate = json.loads(args.gate_json.read_text(encoding="utf-8"))["gate"]
    pools, prompted, local_info, questions, records = load_inputs(
        args.root, args.v4_root, args.timeout)
    summary = compute(gate, questions, local_info, prompted, records)

    print("## Verification rate and verifier call counts (development, N=10, saved-score replay)")
    print()
    print("| benchmark | f | Q_b | eligible | m_b | verified | rate | "
          + " | ".join(f"{LABELS[k]} calls" for k in VERIFIERS) + " | fallback (all) |")
    print("|---|---:|---:|---:|---:|---:|---:|" + "---:|" * len(VERIFIERS) + "---:|")
    for bench in ("aime", "olymmath"):
        for f in FRACTIONS:
            row = summary[f"{bench}:{f}"]
            calls = " | ".join(str(row["verifiers"][k]["calls"]) for k in VERIFIERS)
            fallback = sum(row["verifiers"][k]["fallback_verified_questions"] for k in VERIFIERS)
            print(f"| {bench} | {f}% | {row['Q_b']} | {row['eligible']} | {row['m_b']} | "
                  f"{row['verified']} | {row['verification_rate']:.1%} | {calls} | {fallback} |")
    for f in FRACTIONS:
        row = summary[f"pooled:{f}"]
        calls = " | ".join(str(row["verifiers"][k]["calls"]) for k in VERIFIERS)
        fallback = sum(row["verifiers"][k]["fallback_verified_questions"] for k in VERIFIERS)
        print(f"| pooled | {f}% | {row['Q_b']} | n/a | n/a | {row['verified']} | "
              f"{row['verification_rate']:.1%} | {calls} | {fallback} |")
    print()
    print("Fallback verified questions (no usable verifier pick -> vote) by verifier: "
          + ", ".join(
              f"{LABELS[k]} {sum(summary[f'{b}:{f}']['verifiers'][k]['fallback_verified_questions'] for b in ('aime', 'olymmath') for f in FRACTIONS)}"
              for k in VERIFIERS) + " (sum over the 8 benchmark x fraction cells).")
    print()
    print("Usable candidate slots on verified questions (convention B):")
    print()
    print("| verifier | AIME 5/10/30/50 | OlymMATH 5/10/30/50 |")
    print("|---|---|---|")
    for key in VERIFIERS:
        aime = "/".join(str(summary[f"aime:{f}"]["verifiers"][key]["usable_slots"]) for f in FRACTIONS)
        olym = "/".join(str(summary[f"olymmath:{f}"]["verifiers"][key]["usable_slots"]) for f in FRACTIONS)
        print(f"| {LABELS[key]} | {aime} | {olym} |")
    print()
    print("Note: dev table is a saved-score replay; call counts are simulated gated inference "
          "consumption, not new API spend; new verifier calls in this report = 0.")

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
                                 encoding="utf-8", newline="\n")
        print(f"wrote {args.json_out.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
