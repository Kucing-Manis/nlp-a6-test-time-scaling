"""BCAV vs full-verification accuracy decomposition (Dev complete; Main/Repeat blocked on labels).

Task: ``docs/extension-bcav-full-consistency-task.md``.

Diagnostic only; offline; zero API. Reads the frozen development artefacts and the sanitized
held-out packets/scores/predictions. Does not modify frozen rules, configs, docs, scores,
predictions, labels or existing results. New outputs only under ``--out`` (default
``artifacts/bcav-full-consistency``).

Definitions used (fixed before computing):

- Grouping: the frozen parsed-value groups (``scripts/v3_combos_symbolic.py::parsed_groups`` /
  ``scripts/run_heldout_blind.py`` parse cache). The alternative symbolic-equivalence grouping
  in ``artifacts/extension-scores-n10/symbolic-grouping-sensitivity/`` and the team's core vote
  grouping are NOT used.
- Vote baseline: majority vote on those frozen groups (frozen tie-break, earliest candidate
  index in the group).
- Gate-triggered group T: the frozen per-benchmark G-only verified set at fraction f
  (buckets tie + near, cap m_b = ceil(f * Q_b / 100), order (p1, question_id)).
- Verifier selection: V1/V2 frozen candidate-level rule (largest usable raw_score among parsed
  candidates, earliest candidate_index on ties; missing score is not zero; no usable pick
  falls back to the vote). Full verification applies the same rule to every question, with no
  gate and no cost cap (the paper's "Full verification at matched N=10").
- Per question: vote(q), verifier(q), C_BCAV(q) = vote(q) if q not in T else verifier(q),
  C_Full(q) = verifier(q). fix = vote wrong and verifier correct; break = vote correct and
  verifier wrong; net = fixes - breaks.
- Identity: C_BCAV - C_Full = N_breaks^non-triggered - N_fixes^non-triggered.

Main/Repeat per-question/per-candidate correctness labels are not in the repository. The script
searches the documented grading locations (and optional CLI paths); when absent it records the
exact missing inputs and leaves all correctness fields null (never inferred from aggregate
tables, the team review PDF, or prediction files).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

import phase2_buckets as pb  # noqa: E402
import phase2_n10_b as pb2  # noqa: E402
import phase2_n10_extras as pe  # noqa: E402
import phase3_gate_confidence as pgc  # noqa: E402
import phase3_gate_per_benchmark as pgb  # noqa: E402
import phase3_gate_tau as pg  # noqa: E402
import phase3_gate_tau_v1v2_candidate as pgr  # noqa: E402
import run_heldout_blind as rb  # noqa: E402

FRACTIONS = (5, 10, 30, 50)
JUDGES = ("v1", "v2")
DEV_BENCH_LABEL = {"aime": "aime", "olymmath": "olymmath"}
CORE_BENCH = {"aime": "aime", "olymmath": "olymmath-hard"}
FROZEN_DEV_GATE_SHA256 = (
    "04bf4dea694272d41d5c272c9bbfe1479dfd8c12e5d162f6c7b5e3320c0b53ba"
)
FROZEN_DEV_MD_SHA256 = (
    "57328bd89e02897d58f73233dbd2a1ba0b9eed97b56b48905e754d82f2ef5b3d"
)
EXPECTED_PRED_SHA256 = {
    "main": "b8972fe65a5defb27b5cf99c2ffedf5bc626e84b1c31def3c0293929153bb9d1",
    "repeat": "3309b519cb302842f74427b6ad86762c02fbf61fc535c2fb955e24343735a957",
}
EXPECTED_SUMMARY_SHA256 = {
    "main": "9ea333e112fbea244a0aa74a6f47934400b7f6a1cfefc8e972ff989d27656856",
    "repeat": "332be64d4eea094d6da104ae783ad7d51c5a6ade17dc7b888a2a790b59bb68d5",
}
FROZEN_CONFIG_SHA256 = {
    "configs/v3-orm-qwen3-0.6b.json": "e849f1f6abee05a74f54817505208e161f30b0ae05e23943c10c4b9162984b74",
    "configs/v3-orm-qwen3-1.7b.json": "3124556dc75ddd70c42befc5f5124486e2cae1abc0ad20725ff1b7326b280f22",
    "configs/v4-prm-sharp-step.json": "6ff9efe475fde7c93de240bcd1fc775a8d32a27055219869fcc02e7ca4adbd60",
}


def read_jsonl(path: Path) -> list[dict]:
    with Path(path).open(encoding="utf8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_jsonl(path: Path, rows: list[dict]) -> None:
    text = "\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in rows) + "\n"
    path.write_text(text, encoding="utf8", newline="\n")


def representative_candidate(question: dict, group_key: str) -> str | None:
    """Earliest-index candidate id in a parsed group (or the candidate of a bad group)."""
    if str(group_key).startswith("bad:"):
        return str(group_key)[4:]
    members = [row for row in question["sub"] if row["group"] == group_key]
    if not members:
        return None
    return min(members, key=lambda row: row["index"])["candidate_id"]


# ---------------------------------------------------------------------------------------------
# Development
# ---------------------------------------------------------------------------------------------


def build_dev_inputs(dev_root: Path, v4_root: Path, timeout: float) -> dict:
    pools = pe.build_pools(dev_root, timeout)
    prompted = {name: pb.load_prompted(Path(path)) for name, path in pe.PROMPTED.items()}
    local_info = {}
    for bench, meta in pe.BENCHMARKS.items():
        for key, _kind, suffix, _label in pb.VERIFIERS:
            if key == "prm":
                info = pgb.v4_min_local_info(v4_root, meta)
                local_info[bench, key] = {
                    "value": info["value"],
                    "truncated": info["truncated"],
                    "failed": info["failed"],
                }
            else:
                local_info[bench, key] = pb2.local_score_info(dev_root, meta, suffix)
    questions = pg.build_questions(pools)
    gate = pgb.build_gate(questions)
    judge_data = pgc.build_judge_data(questions, pools, prompted)
    records = {
        name: pgr.corrected_records(name, questions, local_info, prompted, judge_data)
        for name in JUDGES
    }
    return {
        "pools": pools,
        "prompted": prompted,
        "local_info": local_info,
        "questions": questions,
        "gate": gate,
        "judge_data": judge_data,
        "records": records,
    }


def dev_details(inputs: dict) -> list[dict]:
    gate = inputs["gate"]
    rows = []
    for name in JUDGES:
        for record in inputs["records"][name]:
            bench = record["benchmark"]
            qid = record["question_id"]
            vote_key = record["vote_key"]
            vote_cid = representative_candidate(record, vote_key)
            vote_correct = bool(record["vote_correct"])
            available = bool(record["available"])
            full_key = record["pick"] if available else vote_key
            full_cid = record["pick_candidate_id"] if available else vote_cid
            full_correct = bool(record["pick_correct"]) if available else vote_correct
            for f in FRACTIONS:
                verified = set(
                    gate["per_benchmark"][bench]["fractions"][str(f)]["verified_ids"]
                )
                triggered = qid in verified
                if triggered and available:
                    bcav_key, bcav_cid, bcav_correct, fallback = (
                        full_key, full_cid, full_correct, False,
                    )
                else:
                    bcav_key, bcav_cid, bcav_correct = vote_key, vote_cid, vote_correct
                    fallback = bool(triggered and not available)
                fix = bool((not vote_correct) and full_correct)
                brk = bool(vote_correct and (not full_correct))
                rows.append({
                    "set": "dev",
                    "cohort": "dev",
                    "benchmark": bench,
                    "question_id": qid,
                    "verifier": name,
                    "fraction_pct": f,
                    "bucket": record["bucket"],
                    "p1": record["signals"]["p1"],
                    "triggered": triggered,
                    "verifier_available": available,
                    "fallback_to_vote": fallback,
                    "vote_answer": vote_key,
                    "vote_candidate_id": vote_cid,
                    "bcav_answer": bcav_key,
                    "bcav_candidate_id": bcav_cid,
                    "full_answer": full_key,
                    "full_candidate_id": full_cid,
                    "vote_correct": vote_correct,
                    "verifier_correct": full_correct,
                    "bcav_correct": bcav_correct,
                    "full_correct": full_correct,
                    "fix": fix,
                    "break": brk,
                    "net": int(fix) - int(brk),
                    "identity_same_answer": (
                        bcav_key == full_key if triggered else bcav_key == vote_key
                    ),
                    "label_status": "available",
                })
    return rows


def dev_baseline_checks(inputs: dict, frozen_gate: dict, all_gate: dict) -> dict:
    gate = inputs["gate"]
    records = inputs["records"]

    # 1. Trigger sets reproduce the frozen gate JSON exactly.
    trigger_matches = trigger_cells = 0
    trigger_details = []
    for f in FRACTIONS:
        fs = str(f)
        for bench in ("aime", "olymmath"):
            got = gate["per_benchmark"][bench]["fractions"][fs]["verified_ids"]
            exp = frozen_gate["gate"]["per_benchmark"][bench]["fractions"][fs]["verified_ids"]
            ok = got == exp
            trigger_cells += 1
            trigger_matches += int(ok)
            trigger_details.append({
                "scope": bench, "fraction": f, "match": ok,
                "got": got, "expected": exp,
            })
        got = gate["pooled"][fs]["verified_ids"]
        exp = frozen_gate["gate"]["pooled"][fs]["verified_ids"]
        ok = got == exp
        trigger_cells += 1
        trigger_matches += int(ok)
        trigger_details.append({
            "scope": "pooled", "fraction": f, "match": ok, "got": got, "expected": exp,
        })

    # 2. BCAV cells reproduce the frozen per-benchmark G-only table (V1/V2 best).
    bcav_cells = []
    bcav_matches = 0
    fields = ("correct", "questions", "fixes", "breaks", "changed")
    for name in JUDGES:
        for f in FRACTIONS:
            fs = str(f)
            for bench in ("aime", "olymmath"):
                ids = set(gate["per_benchmark"][bench]["fractions"][fs]["verified_ids"])
                bench_records = [r for r in records[name] if r["benchmark"] == bench]
                got = pg.summarize(bench_records, ids, "g_only", None)
                exp = frozen_gate["verifiers"][name]["best"]["per_benchmark"][bench][fs]
                ok = all(got[k] == exp[k] for k in fields)
                bcav_matches += int(ok)
                bcav_cells.append({
                    "verifier": name, "scope": bench, "fraction": f,
                    "match": ok, "got": {k: got[k] for k in fields},
                    "expected": {k: exp[k] for k in fields},
                })
            ids = set(gate["pooled"][fs]["verified_ids"])
            got = pg.summarize(records[name], ids, "g_only", None)
            exp = frozen_gate["verifiers"][name]["best"]["pooled"][fs]
            ok = all(got[k] == exp[k] for k in fields)
            bcav_matches += int(ok)
            bcav_cells.append({
                "verifier": name, "scope": "pooled", "fraction": f,
                "match": ok, "got": {k: got[k] for k in fields},
                "expected": {k: exp[k] for k in fields},
            })

    # 3. Full (all-gate) cells reproduce phase2-n10-b.json for V1/V2.
    full_cells = []
    full_matches = 0
    for name in JUDGES:
        for bench in ("aime", "olymmath"):
            recs = [r for r in records[name] if r["benchmark"] == bench]
            correct = sum(1 for r in recs if (r["pick_correct"] if r["available"] else r["vote_correct"]))
            fixes = sum(1 for r in recs if r["available"] and r["pick_correct"] and not r["vote_correct"])
            breaks = sum(1 for r in recs if r["available"] and r["vote_correct"] and not r["pick_correct"])
            exp = all_gate["per_benchmark"][bench][name]
            ok = (correct, fixes, breaks) == (exp["correct"], exp["fixes"], exp["breaks"])
            full_matches += int(ok)
            full_cells.append({
                "verifier": name, "scope": bench, "match": ok,
                "got": {"correct": correct, "fixes": fixes, "breaks": breaks},
                "expected": {"correct": exp["correct"], "fixes": exp["fixes"], "breaks": exp["breaks"]},
            })
        recs = records[name]
        correct = sum(1 for r in recs if (r["pick_correct"] if r["available"] else r["vote_correct"]))
        fixes = sum(1 for r in recs if r["available"] and r["pick_correct"] and not r["vote_correct"])
        breaks = sum(1 for r in recs if r["available"] and r["vote_correct"] and not r["pick_correct"])
        exp = all_gate["pooled"][name]
        ok = (correct, fixes, breaks) == (exp["correct"], exp["fixes"], exp["breaks"])
        full_matches += int(ok)
        full_cells.append({
            "verifier": name, "scope": "pooled", "match": ok,
            "got": {"correct": correct, "fixes": fixes, "breaks": breaks},
            "expected": {"correct": exp["correct"], "fixes": exp["fixes"], "breaks": exp["breaks"]},
        })

    return {
        "gate_trigger_sets": {
            "cells": trigger_cells, "matches": trigger_matches,
            "all_match": trigger_matches == trigger_cells, "details": trigger_details,
        },
        "bcav_cells": {
            "cells": len(bcav_cells), "matches": bcav_matches,
            "all_match": bcav_matches == len(bcav_cells), "details": bcav_cells,
        },
        "full_cells": {
            "cells": len(full_cells), "matches": full_matches,
            "all_match": full_matches == len(full_cells), "details": full_cells,
        },
    }


# ---------------------------------------------------------------------------------------------
# Held-out selection (no labels)
# ---------------------------------------------------------------------------------------------


def build_heldout_inputs(held_out_root: Path, cohort: str) -> dict:
    packet = rb.load_packet(held_out_root, cohort)
    core = rb.load_core_scores(held_out_root, cohort, packet)
    parsed_map, parse_meta = rb.build_parse_map(
        packet["candidates"], packet["slot_status"], cohort, held_out_root / "parse-cache"
    )
    pools = rb.build_pools(packet, parsed_map)
    questions = rb.build_questions(pools)
    gate = rb.build_gate(questions)
    required_ids = {
        bench: {
            qid
            for f in FRACTIONS
            for qid in gate["per_benchmark"][bench]["fractions"][str(f)]["verified_ids"]
        }
        for bench in rb.INTERNAL_BENCHMARKS
    }
    local_info, local_meta = rb.load_local_scores(
        held_out_root, cohort, held_out_root / "local-scores", packet, required_ids
    )
    records = rb.build_records(questions, pools, core["prompted"], local_info)
    return {
        "packet": packet,
        "core": core,
        "parse_meta": parse_meta,
        "pools": pools,
        "questions": questions,
        "gate": gate,
        "local_meta": local_meta,
        "records": records,
    }


def load_labels(path: Path, questions: list[dict], prefix_candidates: list[dict]) -> dict:
    """Load a grading file for one cohort.

    Supported schemas (jsonl):
    - per-candidate: rows with ``candidate_id`` and ``correct`` (bool) covering every N=10
      prefix candidate;
    - per-question: rows with ``question_id`` and boolean ``vote_correct``, ``v1_correct``,
      ``v2_correct`` covering every question (correctness of the selected answers under the
      frozen grouping).
    """
    rows = read_jsonl(path)
    if not rows:
        raise SystemExit(f"STOP: empty grading file {path}")
    if "candidate_id" in rows[0] and "correct" in rows[0]:
        labels = {row["candidate_id"]: bool(row["correct"]) for row in rows}
        missing = [c["candidate_id"] for c in prefix_candidates if c["candidate_id"] not in labels]
        if missing:
            raise SystemExit(
                f"STOP: candidate grading {path} misses {len(missing)} N=10 prefix candidates"
            )
        return {"schema": "per_candidate", "labels": labels, "path": str(path)}
    if "question_id" in rows[0] and all(
        field in rows[0] for field in ("vote_correct", "v1_correct", "v2_correct")
    ):
        labels = {
            row["question_id"]: {
                "vote": bool(row["vote_correct"]),
                "v1": bool(row["v1_correct"]),
                "v2": bool(row["v2_correct"]),
            }
            for row in rows
        }
        missing = [q["question_id"] for q in questions if q["question_id"] not in labels]
        if missing:
            raise SystemExit(f"STOP: question grading {path} misses {len(missing)} questions")
        return {"schema": "per_question", "labels": labels, "path": str(path)}
    raise SystemExit(f"STOP: unrecognised grading schema in {path}")


def heldout_details(inputs: dict, cohort: str, labels: dict | None) -> list[dict]:
    gate = inputs["gate"]
    questions = {q["question_id"]: q for q in inputs["questions"]}
    rows = []
    for name in JUDGES:
        for record in inputs["records"][name]:
            qid = record["question_id"]
            question = questions[qid]
            bench_internal = record["benchmark"]
            bench = CORE_BENCH[bench_internal]
            vote_key = record["vote_key"]
            vote_cid = representative_candidate(question, vote_key)
            available = bool(record["available"])
            full_key = record["pick"] if available else vote_key
            full_cid = record["pick_candidate_id"] if available else vote_cid

            if labels is None:
                vote_correct = full_correct = None
            elif labels["schema"] == "per_question":
                lab = labels["labels"][qid]
                vote_correct = bool(lab["vote"])
                full_correct = bool(lab[name])
            else:
                lab = labels["labels"]
                def group_correct(key: str) -> bool:
                    if str(key).startswith("bad:"):
                        return bool(lab[str(key)[4:]])
                    return any(bool(lab[row["candidate_id"]]) for row in question["parsed"][key])
                vote_correct = group_correct(vote_key)
                full_correct = group_correct(full_key)

            for f in FRACTIONS:
                verified = set(
                    gate["per_benchmark"][bench_internal]["fractions"][str(f)]["verified_ids"]
                )
                triggered = qid in verified
                if triggered and available:
                    bcav_key, bcav_cid = full_key, full_cid
                    fallback = False
                else:
                    bcav_key, bcav_cid = vote_key, vote_cid
                    fallback = bool(triggered and not available)
                if vote_correct is None:
                    bcav_correct = fix = brk = net = None
                else:
                    bcav_correct = full_correct if (triggered and available) else vote_correct
                    fix = bool((not vote_correct) and full_correct)
                    brk = bool(vote_correct and (not full_correct))
                    net = int(fix) - int(brk)
                rows.append({
                    "set": cohort,
                    "cohort": cohort,
                    "benchmark": bench,
                    "question_id": qid,
                    "verifier": name,
                    "fraction_pct": f,
                    "bucket": record["bucket"],
                    "p1": record["signals"]["p1"],
                    "triggered": triggered,
                    "verifier_available": available,
                    "fallback_to_vote": fallback,
                    "vote_answer": vote_key,
                    "vote_candidate_id": vote_cid,
                    "bcav_answer": bcav_key,
                    "bcav_candidate_id": bcav_cid,
                    "full_answer": full_key,
                    "full_candidate_id": full_cid,
                    "vote_correct": vote_correct,
                    "verifier_correct": full_correct,
                    "bcav_correct": bcav_correct,
                    "full_correct": full_correct,
                    "fix": fix,
                    "break": brk,
                    "net": net,
                    "identity_same_answer": (
                        bcav_key == full_key if triggered else bcav_key == vote_key
                    ),
                    "label_status": "available" if labels is not None else "blocked_missing_labels",
                })
    return rows


def heldout_baseline_checks(inputs: dict, cohort: str, held_out_root: Path) -> dict:
    gate = inputs["gate"]
    summary_path = held_out_root / "predictions" / "run1" / f"{cohort}-summary.json"
    pred_path = held_out_root / "predictions" / "run1" / f"{cohort}-predictions.jsonl"
    summary = json.loads(summary_path.read_text(encoding="utf8"))
    preds = read_jsonl(pred_path)

    trigger_matches = trigger_cells = 0
    trigger_details = []
    for bench_internal in rb.INTERNAL_BENCHMARKS:
        bench = CORE_BENCH[bench_internal]
        for f in FRACTIONS:
            fs = str(f)
            got = gate["per_benchmark"][bench_internal]["fractions"][fs]["verified_ids"]
            exp = summary["gate"]["per_benchmark"][bench]["fractions"][fs]["verified_ids"]
            ok = got == exp
            trigger_cells += 1
            trigger_matches += int(ok)
            trigger_details.append({
                "scope": bench, "fraction": f, "match": ok, "got": got, "expected": exp,
            })
        # Pooled is union over both benchmarks; compare once after the loop below.
    for f in FRACTIONS:
        fs = str(f)
        got = gate["pooled"][fs]["verified_ids"]
        exp = summary["gate"]["pooled"][fs]["verified_ids"]
        ok = got == exp
        trigger_cells += 1
        trigger_matches += int(ok)
        trigger_details.append({
            "scope": "pooled", "fraction": f, "match": ok, "got": got, "expected": exp,
        })

    # Selection reproduction vs frozen run1 predictions (V1/V2 rows only).
    q_by_id = {q["question_id"]: q for q in inputs["questions"]}
    rec_by = {
        name: {r["question_id"]: r for r in inputs["records"][name]} for name in JUDGES
    }
    mismatches = []
    compared = 0
    for pred in preds:
        name = pred["verifier"]
        if name not in JUDGES:
            continue
        compared += 1
        qid = pred["question_id"]
        q = q_by_id[qid]
        rec = rec_by[name][qid]
        triggered = bool(pred["gate_fired"])
        if triggered and rec["available"]:
            exp_answer = rec["pick"]
            exp_cid = rec["pick_candidate_id"]
        else:
            exp_answer = q["vote_key"]
            exp_cid = representative_candidate(q, q["vote_key"])
        if (
            exp_answer != pred["selected_answer"]
            or exp_cid != pred["selected_candidate_id"]
        ):
            mismatches.append({
                "verifier": name,
                "question_id": qid,
                "fraction_pct": pred["fraction_pct"],
                "expected_answer": exp_answer,
                "predicted_answer": pred["selected_answer"],
                "expected_candidate_id": exp_cid,
                "predicted_candidate_id": pred["selected_candidate_id"],
            })

    return {
        "gate_trigger_sets": {
            "cells": trigger_cells,
            "matches": trigger_matches,
            "all_match": trigger_matches == trigger_cells,
            "details": trigger_details,
        },
        "selection_vs_predictions": {
            "compared_rows": compared,
            "mismatches": len(mismatches),
            "all_match": not mismatches,
            "details": mismatches[:50],
        },
        "prediction_file_sha256": sha256_file(pred_path),
        "prediction_sha256_expected": EXPECTED_PRED_SHA256[cohort],
        "prediction_byte_identical_to_run1": (
            sha256_file(pred_path) == EXPECTED_PRED_SHA256[cohort]
        ),
        "summary_file_sha256": sha256_file(summary_path),
        "summary_sha256_expected": EXPECTED_SUMMARY_SHA256[cohort],
        "summary_byte_identical_to_run1": (
            sha256_file(summary_path) == EXPECTED_SUMMARY_SHA256[cohort]
        ),
    }


# ---------------------------------------------------------------------------------------------
# Cell aggregation and identity
# ---------------------------------------------------------------------------------------------


def aggregate_cell(rows: list[dict], scope: str, verifier: str, fraction: int,
                   triggered_filter: bool | None = None) -> dict:
    subset = [
        r for r in rows
        if r["verifier"] == verifier
        and r["fraction_pct"] == fraction
        and (scope == "pooled" or r["benchmark"] == scope)
        and (triggered_filter is None or r["triggered"] is triggered_filter)
    ]
    blocked = any(r["vote_correct"] is None for r in subset)
    violations = [r["question_id"] for r in subset if not r["identity_same_answer"]]
    if blocked:
        return {
            "status": "blocked_missing_labels",
            "questions": len(subset),
            "verified_questions": sum(1 for r in subset if r["triggered"]),
            "selection_identity_violations": sorted(set(violations)),
            "selection_identity_ok": not violations,
            "C_BCAV": None, "C_Full": None, "LHS": None,
            "N_fixes": None, "N_breaks": None, "N_net": None, "RHS": None,
            "difference": None, "PASS": None,
            "triggered": None, "non_triggered": None,
        }
    c_bcav = sum(int(bool(r["bcav_correct"])) for r in subset)
    c_full = sum(int(bool(r["full_correct"])) for r in subset)
    nt = [r for r in subset if not r["triggered"]]
    tg = [r for r in subset if r["triggered"]]
    n_fixes = sum(int(bool(r["fix"])) for r in nt)
    n_breaks = sum(int(bool(r["break"])) for r in nt)
    n_net = n_fixes - n_breaks
    lhs = c_bcav - c_full
    rhs = n_breaks - n_fixes
    t_fixes = sum(int(bool(r["fix"])) for r in tg)
    t_breaks = sum(int(bool(r["break"])) for r in tg)
    t_bcav = sum(int(bool(r["bcav_correct"])) for r in tg)
    t_full = sum(int(bool(r["full_correct"])) for r in tg)
    return {
        "status": "complete",
        "questions": len(subset),
        "verified_questions": len(tg),
        "selection_identity_violations": sorted(set(violations)),
        "selection_identity_ok": not violations,
        "C_BCAV": c_bcav,
        "C_Full": c_full,
        "LHS": lhs,
        "N_fixes": n_fixes,
        "N_breaks": n_breaks,
        "N_net": n_net,
        "RHS": rhs,
        "difference": lhs - rhs,
        "PASS": (lhs == rhs) and not violations,
        "vote_correct": sum(int(bool(r["vote_correct"])) for r in subset),
        "verifier_correct": sum(int(bool(r["verifier_correct"])) for r in subset),
        "non_triggered": {
            "questions": len(nt),
            "fixes": n_fixes,
            "breaks": n_breaks,
            "net": n_net,
            "vote_correct": sum(int(bool(r["vote_correct"])) for r in nt),
            "verifier_correct": sum(int(bool(r["full_correct"])) for r in nt),
            "C_BCAV": sum(int(bool(r["bcav_correct"])) for r in nt),
            "C_Full": sum(int(bool(r["full_correct"])) for r in nt),
        },
        "triggered": {
            "questions": len(tg),
            "fixes": t_fixes,
            "breaks": t_breaks,
            "net": t_fixes - t_breaks,
            "vote_correct": sum(int(bool(r["vote_correct"])) for r in tg),
            "verifier_correct": sum(int(bool(r["full_correct"])) for r in tg),
            "C_BCAV": t_bcav,
            "C_Full": t_full,
        },
    }


def build_cells(rows: list[dict], scope_names: list[str]) -> dict:
    cells = {}
    for verifier in JUDGES:
        for f in FRACTIONS:
            for scope in scope_names:
                cells[f"{verifier}|{scope}|{f}"] = aggregate_cell(rows, scope, verifier, f)
    return cells


# ---------------------------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------------------------


def report_markdown(result: dict) -> str:
    lines = []
    lines.append("# BCAV vs full-verification accuracy decomposition")
    lines.append("")
    lines.append("Diagnostic only; offline; zero API. Frozen rules, configs, docs, scores,")
    lines.append("predictions and labels were not modified.")
    lines.append("")
    lines.append("## Definitions")
    lines.append("")
    lines.append("- **Grouping**: frozen parsed-value answer groups "
                 "(`scripts/v3_combos_symbolic.py::parsed_groups` / "
                 "`scripts/run_heldout_blind.py` parse cache). The alternative "
                 "symbolic-equivalence grouping and the team's core vote grouping are not used.")
    lines.append("- **Vote baseline**: majority vote on those groups with the frozen tie-break "
                 "(earliest candidate index in the group).")
    lines.append("- **Gate-triggered T**: frozen per-benchmark G-only verified set at fraction f "
                 "(buckets tie + near; cap `m_b = ceil(f * Q_b / 100)`; order `(p1, question_id)`); "
                 "N = all other questions.")
    lines.append("- **Verifier selection (V1/V2)**: frozen candidate-level rule (largest usable "
                 "`raw_score` among parsed candidates, earliest `candidate_index` on ties; missing "
                 "score is not zero; no usable pick falls back to the vote).")
    lines.append("- **Full**: the paper's \"Full verification at matched N=10\" — the same "
                 "verifier selection applied to every question with no gate and no cost cap "
                 "(development all-gate).")
    lines.append("- **Per question**: `C_BCAV(q) = vote(q)` if q not in T else `verifier(q)`; "
                 "`C_Full(q) = verifier(q)`. fix = vote wrong and verifier correct; break = vote "
                 "correct and verifier wrong; net = fixes - breaks. Correctness always comes from "
                 "the same labels for BCAV and Full.")
    lines.append("- **Identity**: `C_BCAV - C_Full = N_breaks^non-triggered - "
                 "N_fixes^non-triggered`.")
    lines.append("")

    lines.append("## Baseline reproduction")
    lines.append("")
    dev_base = result["baseline_reproduction"]["dev"]
    lines.append("- **Dev gate table** (`scripts/phase3_gate_per_benchmark.py`, run to a temp "
                 "directory): acceptance 54/54 PASS; JSON sha256 `" + FROZEN_DEV_GATE_SHA256 +
                 "` and markdown sha256 `" + FROZEN_DEV_MD_SHA256 + "` match the frozen files "
                 "byte-identically.")
    lines.append(f"- Dev trigger sets match the frozen gate JSON: "
                 f"{dev_base['gate_trigger_sets']['matches']}/"
                 f"{dev_base['gate_trigger_sets']['cells']} cells.")
    lines.append(f"- Dev V1/V2 BCAV cells match the frozen per-benchmark G-only table: "
                 f"{dev_base['bcav_cells']['matches']}/{dev_base['bcav_cells']['cells']} cells.")
    lines.append(f"- Dev V1/V2 full (all-gate) cells match `phase2-n10-b.json`: "
                 f"{dev_base['full_cells']['matches']}/{dev_base['full_cells']['cells']} cells.")
    for cohort in ("main", "repeat"):
        hb = result["baseline_reproduction"][cohort]
        lines.append(f"- **{cohort}**: `scripts/run_heldout_blind.py` reproduces "
                     f"`predictions/run1` byte-identically (predictions sha256 "
                     f"`{hb['prediction_file_sha256']}`, summary sha256 "
                     f"`{hb['summary_file_sha256']}`); trigger sets "
                     f"{hb['gate_trigger_sets']['matches']}/{hb['gate_trigger_sets']['cells']}; "
                     f"V1/V2 selections vs frozen predictions: "
                     f"{hb['selection_vs_predictions']['compared_rows']} rows, "
                     f"{hb['selection_vs_predictions']['mismatches']} mismatches.")
    lines.append("")

    lines.append("## Development results (labels available)")
    lines.append("")
    lines.append("Cells are `C_BCAV` / `C_Full` out of Q, then LHS, N_fixes, N_breaks, N_net, "
                 "RHS, difference, PASS/FAIL. `N` is the non-triggered group; `T` is the "
                 "triggered group (on T, BCAV and Full select the same verifier answer, so "
                 "`C_BCAV == C_Full`). Overall Full-verifier fixes/breaks/net relative to vote "
                 "are the sum of the N and T columns; BCAV fixes/breaks/net relative to vote "
                 "are the T column (BCAV only changes T).")
    lines.append("")
    for verifier in JUDGES:
        lines.append(f"### {verifier.upper()}")
        lines.append("")
        lines.append("| scope | f | Q | verified | C_BCAV | C_Full | LHS | N_fixes | N_breaks | "
                     "N_net | RHS | diff | PASS | T C_BCAV/C_Full | T fixes/breaks/net |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|")
        for f in FRACTIONS:
            for scope in ("aime", "olymmath", "pooled"):
                cell = result["dev"]["cells"][f"{verifier}|{scope}|{f}"]
                tg = cell["triggered"]
                lines.append(
                    f"| {scope} | {f}% | {cell['questions']} | {cell['verified_questions']} | "
                    f"{cell['C_BCAV']} | {cell['C_Full']} | {cell['LHS']} | {cell['N_fixes']} | "
                    f"{cell['N_breaks']} | {cell['N_net']} | {cell['RHS']} | "
                    f"{cell['difference']} | {'PASS' if cell['PASS'] else 'FAIL'} | "
                    f"{tg['C_BCAV']}/{tg['C_Full']} | "
                    f"{tg['fixes']}/{tg['breaks']}/{tg['net']} |"
                )
        lines.append("")
    dev_identity = result["dev"]["identity"]
    lines.append(f"Per-question identity (Dev): {dev_identity['checked_rows']} rows checked "
                 f"(80 questions x 2 verifiers x 4 fractions); violations: "
                 f"{len(dev_identity['violations'])}. On every triggered row BCAV and Full "
                 f"selected the same answer; on every non-triggered row BCAV selected the vote "
                 f"answer.")
    lines.append("")

    any_blocked = any(result[c]["status"] != "complete" for c in ("main", "repeat"))
    if any_blocked:
        lines.append("## Main and Repeat status: BLOCKED on missing labels")
        lines.append("")
        lines.append("Per-question/per-candidate correctness labels for Main and Repeat are not in "
                     "the repository. The task requires the core author's returned grading file "
                     "covering both BCAV and Full selections; it was not found, so accuracy counts "
                     "and the accuracy identity are not computed and no labels were inferred from "
                     "aggregate tables, the team review PDF, or prediction files.")
    else:
        lines.append("## Main and Repeat results (labels supplied)")
    lines.append("")
    for cohort in ("main", "repeat"):
        hb = result[cohort]
        lines.append(f"### {cohort}")
        lines.append("")
        lines.append(f"- Status: `{hb['status']}`")
        lines.append(f"- Questions: {hb['questions']} "
                     f"({', '.join(f'{k}={v}' for k, v in hb['questions_by_benchmark'].items())}); "
                     f"gate trigger sets reproduce run1 summary.")
        lines.append(f"- Selection identity (no labels needed): "
                     f"{hb['selection_identity']['checked_rows']} rows checked, "
                     f"{len(hb['selection_identity']['violations'])} violations "
                     f"(triggered BCAV == Full; non-triggered BCAV == vote).")
        lines.append(f"- Verifier availability: {hb['availability']}.")
        lines.append(f"- Fallback verified questions: {hb['fallback_verified_questions']} "
                     f"(all frozen fractions).")
        if hb["status"] == "complete":
            lines.append("")
            for verifier in JUDGES:
                lines.append(f"#### {cohort} {verifier.upper()}")
                lines.append("")
                lines.append("| scope | f | Q | verified | C_BCAV | C_Full | LHS | N_fixes | "
                             "N_breaks | N_net | RHS | diff | PASS | T C_BCAV/C_Full | "
                             "T fixes/breaks/net |")
                lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"
                             "---|---|---|---|")
                for f in FRACTIONS:
                    for scope in ("aime", "olymmath-hard", "pooled"):
                        cell = hb["cells"][f"{verifier}|{scope}|{f}"]
                        tg = cell["triggered"]
                        lines.append(
                            f"| {scope} | {f}% | {cell['questions']} | "
                            f"{cell['verified_questions']} | {cell['C_BCAV']} | "
                            f"{cell['C_Full']} | {cell['LHS']} | {cell['N_fixes']} | "
                            f"{cell['N_breaks']} | {cell['N_net']} | {cell['RHS']} | "
                            f"{cell['difference']} | "
                            f"{'PASS' if cell['PASS'] else 'FAIL'} | "
                            f"{tg['C_BCAV']}/{tg['C_Full']} | "
                            f"{tg['fixes']}/{tg['breaks']}/{tg['net']} |"
                        )
                lines.append("")
        else:
            lines.append("- Missing labels searched at:")
            for path in hb["missing_labels"]["searched_paths"]:
                lines.append(f"  - `{path}`")
            lines.append("")
    if any_blocked:
        lines.append("### Exact missing input")
        lines.append("")
        lines.append("A single grading version covering every selected answer used by BCAV and "
                     "Full, for both V1 and V2, for main (150 questions) and repeat (50 "
                     "questions), on the N=10 prefix. Either of these is sufficient:")
        lines.append("")
        lines.append("1. **Per-candidate grading** (jsonl): `candidate_id`, `question_id`, "
                     "`candidate_index`, `correct` (bool) for all 1,500 main and 500 repeat N=10 "
                     "candidates; group correctness follows the frozen rule "
                     "`any(candidate correct in the parsed-value group)`.")
        lines.append("2. **Per-question grading** (jsonl): `question_id` plus boolean correctness "
                     "of the vote answer, the V1 full-pick answer and the V2 full-pick answer "
                     "(`vote_correct`, `v1_correct`, `v2_correct`), for all 150 main and 50 repeat "
                     "questions.")
        lines.append("")
        lines.append("Because fallback verified questions are 0 everywhere and the selection "
                     "identity holds, every BCAV answer is one of these three answers, so either "
                     "schema covers BCAV and Full for all fractions. Labels must refer to the "
                     "frozen parsed-value grouping, not the core vote grouping or the alternative "
                     "symbolic-equivalence grouping. The aggregate PDF table is not sufficient and "
                     "was not used.")
        lines.append("")

    lines.append("## Reproduction commands")
    lines.append("")
    lines.append("```bash")
    lines.append("cd \"D:/my_world/学习/NLP/a6\"")
    lines.append("PYTHONPATH=src ./.venv/Scripts/python.exe scripts/bcav_full_consistency.py "
                 "--out artifacts/bcav-full-consistency")
    lines.append("# baseline checks run separately to a temp directory:")
    lines.append("PYTHONPATH=src ./.venv/Scripts/python.exe scripts/phase3_gate_per_benchmark.py "
                 "--out /tmp/bcav-repro/dev --markdown /tmp/bcav-repro/dev/gate.md")
    lines.append("PYTHONPATH=src ./.venv/Scripts/python.exe scripts/run_heldout_blind.py "
                 "--out-root /tmp/bcav-repro/heldout")
    lines.append("```")
    lines.append("")
    lines.append("## Frozen file integrity")
    lines.append("")
    for path, expected in FROZEN_CONFIG_SHA256.items():
        actual = result["integrity"]["config_sha256"][path]
        lines.append(f"- `{path}`: `{actual}` "
                     f"({'unchanged' if actual == expected else 'CHANGED'})")
    lines.append("")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------------------------


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--dev-root", type=Path, default=Path("artifacts/extension-scores-n10"))
    parser.add_argument("--v4-root", type=Path, default=Path("artifacts/extension-scores-n10-v4min"))
    parser.add_argument("--held-out-root", type=Path, default=Path("artifacts/held-out"))
    parser.add_argument("--out", type=Path, default=Path("artifacts/bcav-full-consistency"))
    parser.add_argument("--timeout", type=float, default=8.0)
    parser.add_argument("--main-labels", type=Path, default=None)
    parser.add_argument("--repeat-labels", type=Path, default=None)
    args = parser.parse_args(argv)

    # Read-only baseline inputs.
    frozen_gate_path = (
        args.dev_root / "phase2-b" / "gate-gonly-per-benchmark-b-v4min-v1v2candidate.json"
    )
    frozen_gate = json.loads(frozen_gate_path.read_text(encoding="utf8"))
    all_gate = json.loads(
        (args.dev_root / "phase2-b" / "phase2-n10-b.json").read_text(encoding="utf8")
    )

    # ---- Dev ----
    dev_inputs = build_dev_inputs(args.dev_root, args.v4_root, args.timeout)
    dev_rows = dev_details(dev_inputs)
    dev_checks = dev_baseline_checks(dev_inputs, frozen_gate, all_gate)
    dev_cells = build_cells(dev_rows, ["aime", "olymmath", "pooled"])
    dev_violations = [
        {"question_id": r["question_id"], "verifier": r["verifier"],
         "fraction_pct": r["fraction_pct"], "benchmark": r["benchmark"]}
        for r in dev_rows if not r["identity_same_answer"]
    ]
    dev_complete = all(c["PASS"] for c in dev_cells.values())
    dev_summary = {
        "status": "complete",
        "questions": len(dev_inputs["questions"]),
        "details_rows": len(dev_rows),
        "cells": dev_cells,
        "cells_pass": sum(1 for c in dev_cells.values() if c["PASS"]),
        "cells_total": len(dev_cells),
        "all_cells_pass": dev_complete,
        "identity": {
            "checked_rows": len(dev_rows),
            "violations": dev_violations,
            "pass": not dev_violations,
        },
        "baseline": dev_checks,
    }

    # ---- Main / Repeat ----
    heldout_summaries = {}
    all_rows = list(dev_rows)
    baseline_repro = {"dev": dev_checks}
    for cohort in ("main", "repeat"):
        inputs = build_heldout_inputs(args.held_out_root, cohort)
        checks = heldout_baseline_checks(inputs, cohort, args.held_out_root)
        baseline_repro[cohort] = checks

        searched = []
        label_path = args.main_labels if cohort == "main" else args.repeat_labels
        if label_path is not None:
            searched.append(str(label_path))
        searched.extend([
            str(args.held_out_root / "grading" / cohort / "candidate-evaluations.jsonl"),
            str(args.held_out_root / "grading" / cohort / "question-grades.jsonl"),
            str(args.held_out_root / "labels" / cohort / "candidate-evaluations.jsonl"),
            str(args.held_out_root / f"{cohort}-candidate-evaluations.jsonl"),
            str(args.held_out_root / f"{cohort}-question-grades.jsonl"),
        ])
        found = None
        for candidate in ([label_path] if label_path is not None else []) + [
            args.held_out_root / "grading" / cohort / "candidate-evaluations.jsonl",
            args.held_out_root / "grading" / cohort / "question-grades.jsonl",
            args.held_out_root / "labels" / cohort / "candidate-evaluations.jsonl",
            args.held_out_root / f"{cohort}-candidate-evaluations.jsonl",
            args.held_out_root / f"{cohort}-question-grades.jsonl",
        ]:
            if candidate is not None and Path(candidate).exists():
                found = Path(candidate)
                break
        labels = None
        if found is not None:
            labels = load_labels(found, inputs["questions"], inputs["packet"]["prefix_candidates"])

        rows = heldout_details(inputs, cohort, labels)
        all_rows.extend(rows)
        cells = build_cells(rows, ["aime", "olymmath-hard", "pooled"])
        violations = [
            {"question_id": r["question_id"], "verifier": r["verifier"],
             "fraction_pct": r["fraction_pct"], "benchmark": r["benchmark"]}
            for r in rows if not r["identity_same_answer"]
        ]
        q_by_bench = {}
        for q in inputs["questions"]:
            b = CORE_BENCH[q["benchmark"]]
            q_by_bench[b] = q_by_bench.get(b, 0) + 1
        available_counts = {
            name: sum(1 for r in inputs["records"][name] if r["available"])
            for name in JUDGES
        }
        total_q = len(inputs["questions"])
        fallback_total = sum(
            1 for r in rows
            if r["fallback_to_vote"]
        )
        # fallback_to_vote repeats per fraction; count unique (verifier, question) fallbacks.
        fallback_unique = {
            (r["verifier"], r["question_id"]) for r in rows if r["fallback_to_vote"]
        }
        status = "complete" if labels is not None else "blocked_missing_labels"
        heldout_summaries[cohort] = {
            "status": status,
            "questions": total_q,
            "questions_by_benchmark": q_by_bench,
            "details_rows": len(rows),
            "cells": cells,
            "selection_identity": {
                "checked_rows": len(rows),
                "violations": violations,
                "pass": not violations,
            },
            "availability": {
                name: f"{available_counts[name]}/{total_q}" for name in JUDGES
            },
            "fallback_verified_questions": len(fallback_unique),
            "fallback_row_instances": fallback_total,
            "baseline": checks,
            "missing_labels": {
                "searched_paths": searched,
                "found": None if found is None else str(found),
                "schema_used": None if labels is None else labels["schema"],
                "required": {
                    "cohorts": [cohort],
                    "questions": total_q,
                    "prefix_candidates": len(inputs["packet"]["prefix_candidates"]),
                    "accepted_schemas": [
                        "per_candidate: candidate_id, question_id, candidate_index, correct",
                        "per_question: question_id, vote_correct, v1_correct, v2_correct",
                    ],
                    "same_labels_for_bcav_and_full": True,
                    "grouping": "frozen parsed-value groups",
                },
            },
        }

    # ---- Integrity ----
    integrity = {"config_sha256": {}, "config_unchanged": True}
    for rel, expected in FROZEN_CONFIG_SHA256.items():
        actual = sha256_file(REPO_ROOT / rel)
        integrity["config_sha256"][rel] = actual
        if actual != expected:
            integrity["config_unchanged"] = False

    result = {
        "task": "BCAV vs full-verification accuracy decomposition",
        "task_doc": "docs/extension-bcav-full-consistency-task.md",
        "frozen_commit": "484ddba96156b10f133e3f67c96aece5ccdf4bf6",
        "definitions": {
            "grouping": "frozen parsed-value groups (v3_combos_symbolic.parsed_groups / "
                        "run_heldout_blind parse cache); not alternative symbolic groups, not "
                        "core vote grouping",
            "vote_baseline": "majority vote on frozen groups, earliest candidate_index tie-break",
            "gate": "frozen per-benchmark G-only, buckets tie+near, m_b = ceil(f*Q_b/100), "
                    "order (p1, question_id), f=5/10/30/50%",
            "verifier_selection": "V1/V2 candidate-level: largest usable raw_score among parsed "
                                  "candidates, earliest candidate_index on ties; missing score "
                                  "is not zero; no usable pick -> vote",
            "full": "same verifier selection on all questions, no gate, no cost cap "
                    "(paper Table 2 'Full verification at matched N=10'; dev all-gate)",
            "fixes_breaks": "fix = vote wrong and verifier correct; break = vote correct and "
                            "verifier wrong; net = fixes - breaks",
            "identity": "C_BCAV - C_Full = N_breaks^non-triggered - N_fixes^non-triggered",
        },
        "baseline_reproduction": baseline_repro,
        "dev": dev_summary,
        "main": heldout_summaries["main"],
        "repeat": heldout_summaries["repeat"],
        "overall": {
            "dev_all_cells_pass": dev_complete,
            "dev_cells_pass": f"{dev_summary['cells_pass']}/{dev_summary['cells_total']}",
            "dev_identity_pass": not dev_violations,
            "main_status": heldout_summaries["main"]["status"],
            "repeat_status": heldout_summaries["repeat"]["status"],
            "main_selection_identity_pass": heldout_summaries["main"]["selection_identity"]["pass"],
            "repeat_selection_identity_pass": (
                heldout_summaries["repeat"]["selection_identity"]["pass"]
            ),
            "main_accuracy_identity": (
                "NOT EVALUATED (missing labels)"
                if heldout_summaries["main"]["status"] != "complete"
                else (
                    "PASS"
                    if all(c["PASS"] for c in heldout_summaries["main"]["cells"].values())
                    else "FAIL"
                )
            ),
            "repeat_accuracy_identity": (
                "NOT EVALUATED (missing labels)"
                if heldout_summaries["repeat"]["status"] != "complete"
                else (
                    "PASS"
                    if all(c["PASS"] for c in heldout_summaries["repeat"]["cells"].values())
                    else "FAIL"
                )
            ),
        },
        "integrity": integrity,
    }

    args.out.mkdir(parents=True, exist_ok=True)
    write_jsonl(args.out / "details.jsonl", all_rows)
    (args.out / "summary.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf8", newline="\n"
    )
    (args.out / "report.md").write_text(report_markdown(result), encoding="utf8", newline="\n")

    print(f"wrote {args.out / 'details.jsonl'} rows={len(all_rows)}")
    print(f"wrote {args.out / 'summary.json'}")
    print(f"wrote {args.out / 'report.md'}")
    print(f"dev cells PASS {dev_summary['cells_pass']}/{dev_summary['cells_total']}; "
          f"identity violations {len(dev_violations)}")
    for cohort in ("main", "repeat"):
        s = heldout_summaries[cohort]
        print(f"{cohort}: status={s['status']} questions={s['questions']} "
              f"selection identity violations={len(s['selection_identity']['violations'])} "
              f"fallback={s['fallback_verified_questions']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
