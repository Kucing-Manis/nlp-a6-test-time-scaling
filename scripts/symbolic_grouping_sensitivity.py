"""Parsed-value vs symbolic-equivalence answer grouping — dev N=10 sensitivity analysis.

Diagnostic only. Recomputes the frozen per-benchmark G-only gate (convention B, V4 min,
V1/V2 candidate-level) under an alternative OlymMATH grouping that merges parsed answer
groups by reference-free symbolic equivalence, and compares it with the frozen baseline.

Baseline: frozen parsed caches (tags ``aime-n10`` / ``olym-n10``) used by
``scripts/v3_combos_symbolic.py::parsed_groups``. Alternative: complete-link grouping in
ascending ``candidate_index`` using ``tts.answer_evaluation.compare_candidates``
(``bidirectional=True``, 8.0 s timeout), mirroring ``pilot_evaluation.select_prefix``:
a candidate joins a group only if it is equivalent to every member; if it matches several
groups the earliest is chosen and the ambiguity is recorded; unparsed candidates stay
``bad:<candidate_id>``. Comparisons returning ``evaluator_error`` / ``timeout`` are
recorded as unresolved, never coerced into equivalent or different; the affected question
is flagged ``unresolved`` and reported separately.

AIME is the control: its alternative grouping must equal the baseline partition exactly.

No frozen file, held-out data, prediction, config or existing dev result is written.
Outputs go only under ``--out`` (default
``artifacts/extension-scores-n10/symbolic-grouping-sensitivity``).
"""

from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import json
import re
import sys
import time
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import phase2_buckets as pb  # noqa: E402
import phase2_n10_b as pb2  # noqa: E402
import phase2_n10_extras as pe  # noqa: E402
import phase3_gate_confidence as pgc  # noqa: E402
import phase3_gate_per_benchmark as pgb  # noqa: E402
import phase3_gate_tau as pg  # noqa: E402
import phase3_gate_tau_v1v2_candidate as pgr  # noqa: E402
import v3_combos_symbolic as v3  # noqa: E402
from tts.answer_evaluation import ParsedAnswer, compare_candidates  # noqa: E402

N = 10
TIMEOUT = 8.0
FRACTIONS = (5, 10, 30, 50)
BENCHMARKS = pe.BENCHMARKS
COLUMNS = pe.COLUMNS
JUDGES = pgc.JUDGES
ALLOWED_BUCKETS = ("tie", "near")
EVALUATOR_FAILURES = ("evaluator_error", "timeout")

DEFAULT_ROOT = Path("artifacts/extension-scores-n10")
DEFAULT_V4_ROOT = Path("artifacts/extension-scores-n10-v4min")
DEFAULT_FROZEN_GATE = (DEFAULT_ROOT / "phase2-b" /
                       "gate-gonly-per-benchmark-b-v4min-v1v2candidate.json")
DEFAULT_OUT = DEFAULT_ROOT / "symbolic-grouping-sensitivity"
CACHE_DIR = Path("artifacts/v3-orm/parsed")

# Baseline expectations from the frozen dev result (task section "Reproduce baseline first").
EXPECTED_BUCKETS_POOLED = {"unanimous": 20, "tie": 6, "near": 11, "clear": 43}
EXPECTED_ELIGIBLE = {"aime": 8, "olymmath": 9}
EXPECTED_QUESTIONS = {"aime": 50, "olymmath": 30, "total": 80}
EXPECTED_VERIFIED = {
    "5": {"aime": 3, "olymmath": 2, "total": 5},
    "10": {"aime": 5, "olymmath": 3, "total": 8},
    "30": {"aime": 8, "olymmath": 9, "total": 17},
    "50": {"aime": 8, "olymmath": 9, "total": 17},
}
ACCURACY_FIELDS = ("correct", "questions", "fixes", "breaks", "changed")


# --------------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------------


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_sha256(payload) -> str:
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf8")).hexdigest()


def reconstruct_answer(benchmark: str, record: dict) -> ParsedAnswer:
    """Rebuild a ParsedAnswer from a frozen parse-cache record (no re-parsing)."""
    status = record.get("status")
    if status != "parsed":
        return ParsedAnswer("aime" if benchmark == "aime" else "math",
                            "invalid", None, None, None)
    key = record.get("key")
    if benchmark == "aime":
        match = re.fullmatch(r"Fraction\((-?\d+),\s*(\d+)\)", key or "")
        if match is None:
            raise SystemExit(f"unexpected AIME parse-cache key: {key!r}")
        value = Fraction(int(match.group(1)), int(match.group(2)))
        return ParsedAnswer("aime", "parsed", key, value, None)
    value = ast.literal_eval(key)
    if not isinstance(value, str):
        raise SystemExit(f"unexpected OlymMATH parse-cache value: {key!r}")
    return ParsedAnswer("math", "parsed", value, value, None)


def load_parse_cache(tag: str) -> dict:
    path = CACHE_DIR / f"{tag}.json"
    return json.loads(path.read_text(encoding="utf8"))


# --------------------------------------------------------------------------------------------
# baseline
# --------------------------------------------------------------------------------------------


def build_local_info(root: Path, v4_root: Path) -> dict:
    local_info = {}
    for bench, meta in BENCHMARKS.items():
        for key, _kind, suffix, _label in pb.VERIFIERS:
            if key == "prm":
                info = pgb.v4_min_local_info(v4_root, meta)
                local_info[bench, key] = {
                    "value": info["value"], "truncated": info["truncated"],
                    "failed": info["failed"],
                }
            else:
                local_info[bench, key] = pb2.local_score_info(root, meta, suffix)
    return local_info


def summarize_all(questions: list[dict], gate: dict, local_info: dict, prompted: dict,
                  pools: dict) -> tuple[dict, dict]:
    """Recompute every frozen G-only per-benchmark cell for all verifiers/aggregations."""
    judge_data = pgc.build_judge_data(questions, pools, prompted)
    candidate_records = {
        name: pgr.corrected_records(name, questions, local_info, prompted, judge_data)
        for name in JUDGES
    }
    summaries = {}
    records_by_key = {}
    for key, _label in COLUMNS:
        summaries[key] = {}
        records_by_key[key] = {}
        for aggregation in ("best", "sum"):
            if key in JUDGES:
                records = candidate_records[key]
            else:
                records = pg.build_records(key, questions, local_info, prompted, aggregation)
            records_by_key[key][aggregation] = records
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
            summaries[key][aggregation] = {"per_benchmark": per_benchmark, "pooled": pooled}
    return summaries, records_by_key


def check_baseline(questions: list[dict], gate: dict, frozen: dict,
                   summaries: dict) -> dict:
    """Verify exact baseline reproduction; exit non-zero on any mismatch."""
    checks = {}
    problems = []
    q_counts = Counter(q["benchmark"] for q in questions)
    checks["questions"] = {"aime": q_counts["aime"], "olymmath": q_counts["olymmath"],
                           "total": len(questions)}
    for bench, want in EXPECTED_QUESTIONS.items():
        if checks["questions"][bench] != want:
            problems.append(f"questions {bench}: got {checks['questions'][bench]}, want {want}")

    bucket_counts = Counter(q["bucket"] for q in questions)
    checks["buckets_pooled"] = {name: bucket_counts[name] for name in
                                ("unanimous", "tie", "near", "clear")}
    if checks["buckets_pooled"] != EXPECTED_BUCKETS_POOLED:
        problems.append(f"buckets pooled: got {checks['buckets_pooled']}, "
                        f"want {EXPECTED_BUCKETS_POOLED}")

    eligible = {bench: gate["per_benchmark"][bench]["eligible_b"] for bench in BENCHMARKS}
    eligible["total"] = sum(eligible.values())
    checks["eligible"] = eligible
    for bench, want in EXPECTED_ELIGIBLE.items():
        if eligible[bench] != want:
            problems.append(f"eligible {bench}: got {eligible[bench]}, want {want}")
    if eligible["total"] != 17:
        problems.append(f"eligible total: got {eligible['total']}, want 17")

    verified = {}
    for f in FRACTIONS:
        entry = {bench: gate["per_benchmark"][bench]["fractions"][str(f)]["verified_b"]
                 for bench in BENCHMARKS}
        entry["total"] = gate["pooled"][str(f)]["verified"]
        verified[str(f)] = entry
        for scope, want in EXPECTED_VERIFIED[str(f)].items():
            if entry[scope] != want:
                problems.append(f"verified f={f}% {scope}: got {entry[scope]}, want {want}")
    checks["verified"] = verified

    frozen_gate = {k: v for k, v in frozen["gate"].items() if k != "eligible"}
    local_gate = {k: v for k, v in gate.items() if k != "eligible"}
    gate_match = frozen_gate == local_gate
    checks["gate_equals_frozen"] = gate_match
    if not gate_match:
        problems.append("recomputed gate differs from frozen gate JSON")

    cells_total = cells_match = 0
    mismatches = []
    for key, _label in COLUMNS:
        for aggregation in ("best", "sum"):
            for bench in (*BENCHMARKS, "pooled"):
                for f in FRACTIONS:
                    if bench == "pooled":
                        got = summaries[key][aggregation]["pooled"][str(f)]
                        exp = frozen["verifiers"][key][aggregation]["pooled"][str(f)]
                    else:
                        got = summaries[key][aggregation]["per_benchmark"][bench][str(f)]
                        exp = frozen["verifiers"][key][aggregation]["per_benchmark"][bench][str(f)]
                    cells_total += 1
                    got_sub = {x: got[x] for x in ACCURACY_FIELDS}
                    exp_sub = {x: exp[x] for x in ACCURACY_FIELDS}
                    if got_sub == exp_sub:
                        cells_match += 1
                    else:
                        mismatches.append({"verifier": key, "aggregation": aggregation,
                                           "benchmark": bench, "fraction": f,
                                           "got": got_sub, "expected": exp_sub})
    checks["accuracy_cells"] = {"match": cells_match, "total": cells_total,
                                "mismatches": mismatches}
    if cells_match != cells_total:
        problems.append(f"accuracy cells match {cells_match}/{cells_total}")

    return {"ok": not problems, "problems": problems, "checks": checks}


# --------------------------------------------------------------------------------------------
# alternative symbolic grouping
# --------------------------------------------------------------------------------------------


def alternative_groups(eval_dir: Path, tag: str, benchmark: str, timeout: float,
                       compare_cache: dict, stats: dict) -> dict:
    """Complete-link grouping using reference-free compare_candidates(bidirectional=True)."""
    parsed_cache = load_parse_cache(tag)
    rows = [c for c in pb.read_jsonl(eval_dir / "candidate-evaluations.jsonl")
            if c.get("execution_status") == "completed"]
    by_question = defaultdict(list)
    for row in rows:
        by_question[row["question_id"]].append(row)

    def compare(left: ParsedAnswer, right: ParsedAnswer):
        cache_key = (left.benchmark, repr(left.value), repr(right.value))
        if cache_key in compare_cache:
            stats["cache_hits"] += 1
            return compare_cache[cache_key]
        stats["compare_calls"] += 1
        if left.benchmark == "math":
            stats["worker_calls"] += 1
        started = time.perf_counter()
        result = compare_candidates(left, right, timeout_seconds=timeout)
        stats["compare_seconds"] += time.perf_counter() - started
        stats["status_counts"][result.status] += 1
        compare_cache[cache_key] = result
        return result

    out = {}
    for question_id in sorted(by_question):
        candidates = sorted(by_question[question_id],
                            key=lambda c: int(c["candidate_index"]))
        parsed = {}
        parse_status = {}
        for c in candidates:
            cid = c["candidate_id"]
            rec = parsed_cache.get(cid)
            if rec is None:
                raise SystemExit(f"candidate {cid} missing from parse cache {tag}")
            parse_status[cid] = rec.get("status")
            parsed[cid] = reconstruct_answer(benchmark, rec)

        groups: list[dict] = []
        group_of: dict[str, str] = {}
        ambiguities = []
        issues = []
        for c in candidates:
            cid = c["candidate_id"]
            answer = parsed[cid]
            if answer.status != "parsed":
                key = f"bad:{cid}"
                groups.append({"key": key, "members": [cid]})
                group_of[cid] = key
                continue
            matches = []
            for gi, group in enumerate(groups):
                if group["key"].startswith("bad:"):
                    continue
                statuses = []
                for member in group["members"]:
                    result = compare(parsed[member], answer)
                    statuses.append(result.status)
                    if result.status in EVALUATOR_FAILURES:
                        issues.append({
                            "question_id": question_id,
                            "candidate_ids": [member, cid],
                            "status": result.status,
                            "reason": result.reason,
                        })
                if all(status == "equivalent" for status in statuses):
                    matches.append(gi)
                # An unresolved comparison is NOT treated as equivalent or different:
                # the candidate does not join this group and the question is flagged.
            if matches:
                if len(matches) > 1:
                    ambiguities.append({
                        "candidate_id": cid,
                        "group_indices": matches,
                        "group_keys": [groups[i]["key"] for i in matches],
                    })
                chosen = groups[matches[0]]
                chosen["members"].append(cid)
                group_of[cid] = chosen["key"]
            else:
                key = f"sym:{cid}"
                groups.append({"key": key, "members": [cid]})
                group_of[cid] = key

        out[question_id] = {
            "group_of": group_of,
            "groups": groups,
            "issues": issues,
            "ambiguities": ambiguities,
            "unresolved": bool(issues),
            "parse_status": parse_status,
        }
    return out


def partition_of(group_of: dict[str, str]) -> frozenset:
    parts = defaultdict(set)
    for cid, key in group_of.items():
        parts[key].add(cid)
    return frozenset(frozenset(members) for members in parts.values())


def pool_group_of(pool_rows: list[dict]) -> dict[str, str]:
    return {row["candidate_id"]: str(row["group"]) for row in pool_rows}


def replace_pool_groups(pools: dict, alt: dict) -> dict:
    """Return a copy of the pools with OlymMATH/AIME group keys replaced."""
    new_pools = {}
    for (bench, key), pool in pools.items():
        new_pool = {}
        for question_id, rows in pool.items():
            new_rows = []
            for row in rows:
                new_row = dict(row)
                new_row["group"] = alt[bench][question_id]["group_of"][row["candidate_id"]]
                new_rows.append(new_row)
            new_pool[question_id] = new_rows
        new_pools[bench, key] = new_pool
    return new_pools


# --------------------------------------------------------------------------------------------
# comparison tables
# --------------------------------------------------------------------------------------------


def compare_gates(baseline_questions: list[dict], alt_questions: list[dict],
                  baseline_gate: dict, alt_gate: dict) -> dict:
    base_by_id = {q["question_id"]: q for q in baseline_questions}
    alt_by_id = {q["question_id"]: q for q in alt_questions}

    def bucket_counts(questions):
        out = {}
        for bench in BENCHMARKS:
            counts = Counter(q["bucket"] for q in questions if q["benchmark"] == bench)
            out[bench] = {name: counts[name] for name in
                          ("unanimous", "tie", "near", "clear")}
        counts = Counter(q["bucket"] for q in questions)
        out["pooled"] = {name: counts[name] for name in
                         ("unanimous", "tie", "near", "clear")}
        return out

    base_buckets = bucket_counts(baseline_questions)
    alt_buckets = bucket_counts(alt_questions)
    changed_buckets = []
    for qid in sorted(base_by_id):
        bq, aq = base_by_id[qid], alt_by_id[qid]
        if bq["bucket"] != aq["bucket"]:
            changed_buckets.append({
                "question_id": qid, "benchmark": bq["benchmark"],
                "baseline_bucket": bq["bucket"], "alternative_bucket": aq["bucket"],
                "baseline_p1": bq["signals"]["p1"], "alternative_p1": aq["signals"]["p1"],
                "baseline_n1": bq["signals"]["n1"], "alternative_n1": aq["signals"]["n1"],
                "baseline_n2": bq["signals"]["n2"], "alternative_n2": aq["signals"]["n2"],
            })

    eligible = {}
    for bench in BENCHMARKS:
        base_ids = baseline_gate["per_benchmark"][bench]["eligible_ids"]
        alt_ids = alt_gate["per_benchmark"][bench]["eligible_ids"]
        base_rank = {qid: i + 1 for i, qid in enumerate(base_ids)}
        alt_rank = {qid: i + 1 for i, qid in enumerate(alt_ids)}
        common = [qid for qid in alt_ids if qid in base_rank]
        order_changed = [qid for qid in common if base_rank[qid] != alt_rank[qid]]
        eligible[bench] = {
            "baseline_count": len(base_ids),
            "alternative_count": len(alt_ids),
            "baseline_ids": base_ids,
            "alternative_ids": alt_ids,
            "added": sorted(set(alt_ids) - set(base_ids)),
            "removed": sorted(set(base_ids) - set(alt_ids)),
            "order_changed": order_changed,
            "baseline_ranks": base_rank,
            "alternative_ranks": alt_rank,
        }
    eligible["pooled"] = {
        "baseline_count": sum(eligible[b]["baseline_count"] for b in BENCHMARKS),
        "alternative_count": sum(eligible[b]["alternative_count"] for b in BENCHMARKS),
    }

    verified = {}
    for f in FRACTIONS:
        fs = str(f)
        entry = {}
        for bench in BENCHMARKS:
            base_ids = baseline_gate["per_benchmark"][bench]["fractions"][fs]["verified_ids"]
            alt_ids = alt_gate["per_benchmark"][bench]["fractions"][fs]["verified_ids"]
            entry[bench] = {
                "m_b": alt_gate["per_benchmark"][bench]["fractions"][fs]["m_b"],
                "baseline_count": len(base_ids),
                "alternative_count": len(alt_ids),
                "baseline_ids": base_ids,
                "alternative_ids": alt_ids,
                "added": sorted(set(alt_ids) - set(base_ids)),
                "removed": sorted(set(base_ids) - set(alt_ids)),
            }
        base_pooled = baseline_gate["pooled"][fs]["verified_ids"]
        alt_pooled = alt_gate["pooled"][fs]["verified_ids"]
        entry["pooled"] = {
            "baseline_count": len(base_pooled),
            "alternative_count": len(alt_pooled),
            "baseline_ids": base_pooled,
            "alternative_ids": alt_pooled,
            "added": sorted(set(alt_pooled) - set(base_pooled)),
            "removed": sorted(set(base_pooled) - set(alt_pooled)),
        }
        verified[fs] = entry

    p1_changes = []
    for qid in sorted(base_by_id):
        bq, aq = base_by_id[qid], alt_by_id[qid]
        bs, as_ = bq["signals"], aq["signals"]
        if (bs["p1"] != as_["p1"] or bs["n1"] != as_["n1"]
                or bs["n2"] != as_["n2"] or bs["k"] != as_["k"]):
            p1_changes.append({
                "question_id": qid, "benchmark": bq["benchmark"],
                "baseline_p1": bs["p1"], "alternative_p1": as_["p1"],
                "delta_p1": as_["p1"] - bs["p1"],
                "baseline_n1": bs["n1"], "alternative_n1": as_["n1"],
                "baseline_n2": bs["n2"], "alternative_n2": as_["n2"],
                "baseline_k": bs["k"], "alternative_k": as_["k"],
                "baseline_bucket": bq["bucket"], "alternative_bucket": aq["bucket"],
                "baseline_vote_size": len(v3.group(
                    [r for r in bq["sub"] if r["index"] <= N])[bq["vote_key"]]),
            })

    order_changes = {}
    for bench in BENCHMARKS:
        base_order = [q["question_id"] for q in
                      sorted((q for q in baseline_questions if q["benchmark"] == bench),
                             key=lambda q: (q["signals"]["p1"], q["question_id"]))]
        alt_order = [q["question_id"] for q in
                     sorted((q for q in alt_questions if q["benchmark"] == bench),
                            key=lambda q: (q["signals"]["p1"], q["question_id"]))]
        base_rank = {qid: i + 1 for i, qid in enumerate(base_order)}
        alt_rank = {qid: i + 1 for i, qid in enumerate(alt_order)}
        changes = [{
            "question_id": qid, "baseline_rank": base_rank[qid], "alternative_rank": alt_rank[qid],
            "baseline_p1": base_by_id[qid]["signals"]["p1"],
            "alternative_p1": alt_by_id[qid]["signals"]["p1"],
        } for qid in base_order if base_rank[qid] != alt_rank[qid]]
        order_changes[bench] = {
            "baseline_order": base_order, "alternative_order": alt_order,
            "changed": changes,
        }

    return {
        "buckets": {"baseline": base_buckets, "alternative": alt_buckets,
                    "changed_questions": changed_buckets},
        "eligible": eligible,
        "verified_sets": verified,
        "p1_changes": p1_changes,
        "order_changes": order_changes,
    }


def grouping_diffs(baseline_questions: list[dict], alt_groups: dict) -> dict:
    """Merged answer keys, split baseline groups, and per-question group summaries."""
    merged = []
    splits = []
    for q in baseline_questions:
        if q["benchmark"] != "olymmath":
            continue
        qid = q["question_id"]
        alt = alt_groups[qid]
        base_key_of = pool_group_of(q["sub"])
        index_of = {r["candidate_id"]: r["index"] for r in q["sub"]}
        alt_members = defaultdict(list)
        for cid, key in alt["group_of"].items():
            alt_members[key].append(cid)
        for alt_key in sorted(alt_members):
            members = sorted(alt_members[alt_key], key=lambda c: index_of[c])
            base_keys = sorted({base_key_of[c] for c in members})
            parsed_keys = [k for k in base_keys if not k.startswith("bad:")]
            if alt_key.startswith("bad:"):
                continue
            if len(parsed_keys) > 1:
                merged.append({
                    "question_id": qid,
                    "alternative_group_key": alt_key,
                    "size": len(members),
                    "baseline_keys": parsed_keys,
                    "members": [{
                        "candidate_index": index_of[c],
                        "candidate_id": c,
                        "baseline_key": base_key_of[c],
                    } for c in members],
                })
        alt_key_of = alt["group_of"]
        for base_key in sorted({k for k in base_key_of.values() if not k.startswith("bad:")}):
            member_ids = [c for c, k in base_key_of.items() if k == base_key]
            split_keys = sorted({alt_key_of[c] for c in member_ids})
            if len(split_keys) > 1:
                splits.append({
                    "question_id": qid, "baseline_key": base_key,
                    "alternative_group_keys": split_keys,
                    "candidate_ids": sorted(member_ids, key=lambda c: index_of[c]),
                })
    merged.sort(key=lambda row: (row["question_id"], row["members"][0]["candidate_index"]))
    splits.sort(key=lambda row: (row["question_id"], row["baseline_key"]))
    return {
        "merged_group_count": len(merged),
        "merged_questions": sorted({row["question_id"] for row in merged}),
        "merged_groups": merged,
        "split_group_count": len(splits),
        "split_groups": splits,
    }


def compare_accuracy(baseline_summaries: dict, alt_summaries: dict) -> dict:
    rows = []
    changed = []
    for key, _label in COLUMNS:
        for aggregation in ("best", "sum"):
            for bench in (*BENCHMARKS, "pooled"):
                for f in FRACTIONS:
                    if bench == "pooled":
                        old = baseline_summaries[key][aggregation]["pooled"][str(f)]
                        new = alt_summaries[key][aggregation]["pooled"][str(f)]
                    else:
                        old = baseline_summaries[key][aggregation]["per_benchmark"][bench][str(f)]
                        new = alt_summaries[key][aggregation]["per_benchmark"][bench][str(f)]
                    old_sub = {x: old[x] for x in ACCURACY_FIELDS}
                    new_sub = {x: new[x] for x in ACCURACY_FIELDS}
                    row = {
                        "verifier": key, "aggregation": aggregation,
                        "benchmark": bench, "fraction": f,
                        "baseline": old_sub, "alternative": new_sub,
                        "changed": old_sub != new_sub,
                    }
                    rows.append(row)
                    if row["changed"]:
                        changed.append(row)
    return {"cells": len(rows), "changed_count": len(changed),
            "changed": changed, "rows": rows}


# --------------------------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------------------------


def question_record(q: dict, alt_q: dict, alt: dict) -> dict:
    def summarize(question: dict, groups: list[dict], group_of: dict[str, str]) -> dict:
        signals = question["signals"]
        sizes = sorted((len(g["members"]) for g in groups if not g["key"].startswith("bad:")),
                       reverse=True)
        parsed_groups = [g for g in groups if not g["key"].startswith("bad:")]
        return {
            "groups": [{
                "key": g["key"], "size": len(g["members"]),
                "candidate_ids": g["members"],
            } for g in groups],
            "group_sizes": sorted((len(g["members"]) for g in groups), reverse=True),
            "parsed_group_sizes": sizes,
            "parsed_group_count": len(parsed_groups),
            "n1": signals["n1"], "n2": signals["n2"], "k": signals["k"],
            "p1": signals["p1"], "margin": signals["margin"], "c": signals["c"],
            "bucket": question["bucket"],
            "vote_key": question["vote_key"],
            "candidate_to_group": dict(sorted(group_of.items())),
        }

    baseline_groups = v3.group(q["sub"])
    base_groups_list = [{"key": key, "members": [r["candidate_id"] for r in members]}
                        for key, members in baseline_groups.items()]
    # group order deterministic by earliest candidate index
    base_groups_list.sort(key=lambda g: min(
        r["index"] for r in q["sub"] if r["candidate_id"] in g["members"]))
    alt_groups_list = [{"key": g["key"], "members": g["members"]} for g in alt["groups"]]
    return {
        "question_id": q["question_id"],
        "benchmark": q["benchmark"],
        "baseline": summarize(q, base_groups_list, pool_group_of(q["sub"])),
        "alternative": {
            **summarize(alt_q, alt_groups_list, alt["group_of"]),
            "unresolved": alt["unresolved"],
            "comparison_issues": alt["issues"],
            "ambiguities": alt["ambiguities"],
            "parse_status": alt["parse_status"],
        },
        "unresolved": alt["unresolved"],
        "p1_changed": q["signals"]["p1"] != alt_q["signals"]["p1"],
        "bucket_changed": q["bucket"] != alt_q["bucket"],
    }


def make_report(summary: dict) -> str:
    lines = []
    a = lines.append
    a("# Parsed-value vs symbolic-equivalence answer grouping — dev N=10 sensitivity analysis")
    a("")
    a("Diagnostic only. Baseline = frozen parsed-value groups (`repr(parsed.value)`); alternative = "
      "complete-link symbolic equivalence grouping for OlymMATH using "
      "`tts.answer_evaluation.compare_candidates(..., bidirectional=True)` with timeout 8.0 s. "
      "AIME is a control and must not change. No frozen rule, config, document, held-out file, "
      "prediction or existing dev result was modified.")
    a("")
    a("## Method")
    a("")
    a("- Inputs: dev N=10 candidate evaluations "
      "`artifacts/extension-scores-n10/labels/{aime,olymmath}/candidate-evaluations.jsonl`; "
      "frozen parsed caches `artifacts/v3-orm/parsed/{aime-n10,olym-n10}.json`; frozen gate "
      "`artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b-v4min-v1v2candidate.json`.")
    a("- Baseline: frozen `parsed_groups` groups (tags `aime-n10` / `olym-n10`, timeout 8.0), "
      "80 questions (50 AIME + 30 OlymMATH), N=10.")
    a("- Alternative (OlymMATH): parse-cache values reconstructed from the same frozen "
      "extraction/parsing; candidates processed in ascending `candidate_index`; a parsed candidate "
      "joins an existing group only if `compare_candidates(member, candidate)` returns "
      "`equivalent` for every member; multiple matching groups record an ambiguity and choose the "
      "earliest; unparsed candidates stay `bad:<candidate_id>`; `evaluator_error` / `timeout` "
      "comparisons are recorded as unresolved, never coerced to equivalent or different, and the "
      "question is flagged unresolved.")
    a("- AIME control: the same complete-link algorithm is run on AIME; its partition must equal "
      "the baseline exactly.")
    a("- Gate: frozen per-benchmark G-only gate, convention B; buckets tie + near only; "
      "`m_b = ceil(f * Q_b / 100)`; order `(p1, question_id)`; `f = 5/10/30/50%`; V4 `min`; "
      "V1/V2 candidate-level rule; denominators 50 / 30 / 80. Labels are a scorecard only.")
    a("")
    a("## Baseline reproduction")
    a("")
    b = summary["baseline_reproduction"]
    a(f"Result: **{'PASS' if b['ok'] else 'FAIL'}** — recomputed gate equals frozen JSON: "
      f"`{b['checks']['gate_equals_frozen']}`; accuracy cells match "
      f"`{b['checks']['accuracy_cells']['match']}/{b['checks']['accuracy_cells']['total']}`; "
      f"questions `{b['checks']['questions']}`; buckets pooled `{b['checks']['buckets_pooled']}`; "
      f"eligible `{b['checks']['eligible']}`; verified `{b['checks']['verified']}`.")
    a("")
    c = summary["aime_control"]
    a(f"## AIME control")
    a("")
    a(f"Result: **{'PASS' if c['passed'] else 'FAIL'}** — alternative partition equals baseline on "
      f"all {c['questions']} AIME questions; baseline vs alternative bucket/p1/signals identical: "
      f"`{c['signals_equal']}`.")
    a("")
    u = summary["unresolved"]
    a("## Unresolved comparisons")
    a("")
    a(f"Timeout: {u['timeout_seconds']} s per comparison. Comparisons: {u['comparisons']} "
      f"(worker calls {u['worker_calls']}, cache hits {u['cache_hits']}); status counts: "
      f"`{u['status_counts']}`; unresolved comparisons: {u['comparison_count']}; unresolved "
      f"questions: {u['question_count']}.")
    if u["questions"]:
        a("")
        a("Unresolved questions (reported separately, not forced into equivalent/different): "
          + ", ".join(f"`{q}`" for q in u["questions"]) + ".")
    else:
        a("No `evaluator_error` or `timeout` comparison occurred; no question is unresolved.")
    a("")
    a("## Bucket counts")
    a("")
    a("| scope | bucket | baseline | alternative | delta |")
    a("|---|---|---:|---:|---:|")
    for scope in ("aime", "olymmath", "pooled"):
        for name in ("unanimous", "tie", "near", "clear"):
            old = summary["comparison"]["buckets"]["baseline"][scope][name]
            new = summary["comparison"]["buckets"]["alternative"][scope][name]
            a(f"| {scope} | {name} | {old} | {new} | {new - old:+d} |")
    a("")
    changed_buckets = summary["comparison"]["buckets"]["changed_questions"]
    a(f"Questions whose bucket changes ({len(changed_buckets)}):")
    a("")
    if changed_buckets:
        a("| question_id | benchmark | baseline bucket (p1) | alternative bucket (p1) |")
        a("|---|---|---|---|")
        for row in changed_buckets:
            a(f"| `{row['question_id']}` | {row['benchmark']} | {row['baseline_bucket']} "
              f"({row['baseline_p1']:.1f}) | {row['alternative_bucket']} "
              f"({row['alternative_p1']:.1f}) |")
    else:
        a("None.")
    a("")
    a("## Eligible sets")
    a("")
    a("| benchmark | baseline eligible | alternative eligible | added | removed |")
    a("|---|---:|---:|---|---|")
    for bench in ("aime", "olymmath"):
        e = summary["comparison"]["eligible"][bench]
        a(f"| {bench} | {e['baseline_count']} | {e['alternative_count']} | "
          f"{', '.join(f'`{x}`' for x in e['added']) or '—'} | "
          f"{', '.join(f'`{x}`' for x in e['removed']) or '—'} |")
    a("")
    a("Alternative eligible order:")
    a("")
    for bench in ("aime", "olymmath"):
        e = summary["comparison"]["eligible"][bench]
        a(f"- {bench}: " + ", ".join(f"`{x}`" for x in e["alternative_ids"]))
    a("")
    a("## Verified sets")
    a("")
    a("| fraction | scope | baseline | alternative | added | removed |")
    a("|---:|---|---:|---:|---|---|")
    for f in FRACTIONS:
        for scope in ("aime", "olymmath", "pooled"):
            v = summary["comparison"]["verified_sets"][str(f)][scope]
            a(f"| {f}% | {scope} | {v['baseline_count']} | {v['alternative_count']} | "
              f"{', '.join(f'`{x}`' for x in v['added']) or '—'} | "
              f"{', '.join(f'`{x}`' for x in v['removed']) or '—'} |")
    a("")
    a("## p1 and order changes")
    a("")
    p1_changes = summary["comparison"]["p1_changes"]
    a(f"Questions with p1 / group-size changes: {len(p1_changes)}.")
    a("")
    if p1_changes:
        a("| question_id | benchmark | p1 baseline -> alternative | n1/n2/k baseline -> alternative | bucket |")
        a("|---|---|---|---|---|")
        for row in p1_changes:
            a(f"| `{row['question_id']}` | {row['benchmark']} | "
              f"{row['baseline_p1']:.1f} -> {row['alternative_p1']:.1f} | "
              f"{row['baseline_n1']}/{row['baseline_n2']}/{row['baseline_k']} -> "
              f"{row['alternative_n1']}/{row['alternative_n2']}/{row['alternative_k']} | "
              f"{row['baseline_bucket']} -> {row['alternative_bucket']} |")
    a("")
    for bench in ("aime", "olymmath"):
        oc = summary["comparison"]["order_changes"][bench]
        a(f"{bench} rank-order changes: {len(oc['changed'])}")
        if oc["changed"]:
            a("")
            a("| question_id | baseline rank | alternative rank | p1 baseline -> alternative |")
            a("|---|---:|---:|---|")
            for row in oc["changed"]:
                a(f"| `{row['question_id']}` | {row['baseline_rank']} | "
                  f"{row['alternative_rank']} | {row['baseline_p1']:.1f} -> "
                  f"{row['alternative_p1']:.1f} |")
        a("")
    a("## Merged answer-key examples")
    a("")
    g = summary["grouping"]
    a(f"Merged alternative groups (OlymMATH): {g['merged_group_count']} across "
      f"{len(g['merged_questions'])} questions; split baseline groups: {g['split_group_count']}.")
    a("")
    if g["merged_groups"]:
        a("| question_id | alternative key | size | baseline keys merged | member candidate indices |")
        a("|---|---|---:|---|---|")
        for row in g["merged_groups"]:
            idxs = ", ".join(str(m["candidate_index"]) for m in row["members"])
            keys = " ; ".join(f"`{k}`" for k in row["baseline_keys"])
            a(f"| `{row['question_id']}` | `{row['alternative_group_key']}` | {row['size']} | "
              f"{keys} | {idxs} |")
    else:
        a("None.")
    a("")
    a("## Gate accuracy (diagnostic)")
    a("")
    acc = summary["gate_accuracy"]
    a(f"Recomputed G-only cells changed under the alternative grouping: "
      f"{acc['changed_count']}/{acc['cells']} (all 5 verifiers x best/sum x "
      f"aime/olymmath/pooled x 5/10/30/50%).")
    a("")
    if acc["changed"]:
        a("| verifier | agg | scope | f | baseline correct (fixes+/breaks-) | alternative correct (fixes+/breaks-) |")
        a("|---|---|---|---:|---|---|")
        for row in acc["changed"]:
            old, new = row["baseline"], row["alternative"]
            a(f"| {row['verifier']} | {row['aggregation']} | {row['benchmark']} | "
              f"{row['fraction']}% | {old['correct']}/{old['questions']} "
              f"({old['fixes']}+/{old['breaks']}-) | {new['correct']}/{new['questions']} "
              f"({new['fixes']}+/{new['breaks']}-) |")
    else:
        a("None changed.")
    a("")
    a("## Commands")
    a("")
    a("```bash")
    a("cd D:/my_world/学习/NLP/a6")
    a("PYTHONPATH=src ./.venv/Scripts/python.exe scripts/symbolic_grouping_sensitivity.py \\")
    a("  --out artifacts/extension-scores-n10/symbolic-grouping-sensitivity")
    a("```")
    a("")
    a("## Outputs")
    a("")
    a("- `questions.jsonl` — one row per question: baseline/alternative groups, sizes, p1, bucket, unresolved.")
    a("- `summary.json` — comparison tables, unresolved counts, method/timeout notes, timing.")
    a("- `report.md` — this report.")
    a("")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------------------------


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--v4-root", type=Path, default=DEFAULT_V4_ROOT)
    parser.add_argument("--frozen-gate", type=Path, default=DEFAULT_FROZEN_GATE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--timeout", type=float, default=TIMEOUT)
    args = parser.parse_args(argv)

    started = time.perf_counter()
    pools = pe.build_pools(args.root, args.timeout)
    prompted = {name: pb.load_prompted(Path(path)) for name, path in pe.PROMPTED.items()}
    local_info = build_local_info(args.root, args.v4_root)
    frozen = json.loads(args.frozen_gate.read_text(encoding="utf8"))

    baseline_questions = pg.build_questions(pools)
    baseline_gate = pgb.build_gate(baseline_questions)
    baseline_gate["eligible"] = sum(
        baseline_gate["per_benchmark"][bench]["eligible_b"] for bench in BENCHMARKS)
    baseline_summaries, _ = summarize_all(baseline_questions, baseline_gate, local_info,
                                          prompted, pools)
    baseline_report = check_baseline(baseline_questions, baseline_gate, frozen,
                                     baseline_summaries)
    if not baseline_report["ok"]:
        print("BASELINE REPRODUCTION FAILED — STOP")
        for problem in baseline_report["problems"]:
            print(" -", problem)
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "baseline_failure.json").write_text(
            json.dumps(baseline_report, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
        return 2
    print(f"baseline reproduction PASS: gate matches frozen, "
          f"accuracy {baseline_report['checks']['accuracy_cells']['match']}/"
          f"{baseline_report['checks']['accuracy_cells']['total']}", flush=True)

    # Alternative grouping for both benchmarks (AIME is the control).
    compare_cache = {}
    stats = {"compare_calls": 0, "worker_calls": 0, "cache_hits": 0,
             "compare_seconds": 0.0, "status_counts": Counter()}
    alt_groups = {}
    for bench in BENCHMARKS:
        meta = BENCHMARKS[bench]
        print(f"alternative grouping: {bench}", flush=True)
        alt_groups[bench] = alternative_groups(
            Path(meta["eval"]), meta["tag"], bench, args.timeout, compare_cache, stats)

    # AIME control: partition, signals, bucket and vote correctness must equal baseline.
    control_problems = []
    control_questions = 0
    for q in baseline_questions:
        if q["benchmark"] != "aime":
            continue
        control_questions += 1
        qid = q["question_id"]
        if partition_of(pool_group_of(q["sub"])) != partition_of(alt_groups["aime"][qid]["group_of"]):
            control_problems.append(f"partition differs for {qid}")
        if alt_groups["aime"][qid]["unresolved"]:
            control_problems.append(f"unresolved comparison on AIME {qid}")
    if control_problems:
        print("AIME CONTROL FAILED — STOP")
        for problem in control_problems:
            print(" -", problem)
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "control_failure.json").write_text(
            json.dumps({"problems": control_problems}, indent=2) + "\n", encoding="utf8")
        return 3

    alt_pools = replace_pool_groups(pools, {
        bench: alt_groups[bench] for bench in BENCHMARKS
    })
    alt_questions = pg.build_questions(alt_pools)
    signals_equal = True
    for bq in baseline_questions:
        if bq["benchmark"] != "aime":
            continue
        aq = next(q for q in alt_questions if q["question_id"] == bq["question_id"])
        if (bq["signals"] != aq["signals"] or bq["bucket"] != aq["bucket"]
                or bq["vote_correct"] != aq["vote_correct"]):
            signals_equal = False
            control_problems.append(f"signals/bucket/vote differ for {bq['question_id']}")
    if not signals_equal:
        print("AIME CONTROL FAILED (signals) — STOP")
        for problem in control_problems:
            print(" -", problem)
        return 3
    print("AIME control PASS", flush=True)

    alt_gate = pgb.build_gate(alt_questions)
    alt_gate["eligible"] = sum(
        alt_gate["per_benchmark"][bench]["eligible_b"] for bench in BENCHMARKS)
    alt_summaries, _ = summarize_all(alt_questions, alt_gate, local_info, prompted, alt_pools)

    comparison = compare_gates(baseline_questions, alt_questions, baseline_gate, alt_gate)
    grouping = grouping_diffs(baseline_questions, alt_groups["olymmath"])
    gate_accuracy = compare_accuracy(baseline_summaries, alt_summaries)

    # Unresolved comparisons, collected per benchmark/question.
    unresolved_issues = []
    unresolved_questions = []
    for bench in BENCHMARKS:
        for qid, alt in alt_groups[bench].items():
            if alt["issues"]:
                unresolved_questions.append(qid)
                unresolved_issues.extend(alt["issues"])
    unresolved_questions = sorted(unresolved_questions)

    # Per-question output rows.
    alt_by_id = {q["question_id"]: q for q in alt_questions}
    rows = []
    for q in baseline_questions:
        bench = q["benchmark"]
        rows.append(question_record(q, alt_by_id[q["question_id"]],
                                    alt_groups[bench][q["question_id"]]))

    status_counts = {status: int(stats["status_counts"].get(status, 0))
                     for status in sorted(stats["status_counts"])}
    timing = {
        "elapsed_seconds": round(time.perf_counter() - started, 3),
        "compare_seconds": round(stats["compare_seconds"], 3),
        "compare_calls": stats["compare_calls"],
        "worker_calls": stats["worker_calls"],
        "cache_hits": stats["cache_hits"],
        "status_counts": status_counts,
        "timeout_seconds": args.timeout,
    }

    summary = {
        "task": "parsed-value vs symbolic-equivalence answer grouping — dev N=10 sensitivity",
        "diagnostic_only": True,
        "n": N,
        "inputs": {
            "candidate_evaluations": {
                "aime": "artifacts/extension-scores-n10/labels/aime/candidate-evaluations.jsonl",
                "olymmath": "artifacts/extension-scores-n10/labels/olymmath/candidate-evaluations.jsonl",
            },
            "parse_cache": {
                "aime": "artifacts/v3-orm/parsed/aime-n10.json",
                "olymmath": "artifacts/v3-orm/parsed/olym-n10.json",
            },
            "frozen_gate": args.frozen_gate.as_posix(),
            "v4_root": args.v4_root.as_posix(),
            "frozen_gate_sha256": sha256_file(args.frozen_gate),
        },
        "method": {
            "baseline_grouping": "frozen parsed_groups (repr(parsed.value)); tags aime-n10 / olym-n10; timeout 8.0",
            "alternative_grouping": "complete-link in ascending candidate_index using "
                                    "tts.answer_evaluation.compare_candidates(bidirectional=True) "
                                    "with timeout 8.0 s; joins only if equivalent to every member; "
                                    "multiple matches -> record ambiguity, choose earliest; "
                                    "unparsed -> bad:<candidate_id>",
            "unresolved_policy": "evaluator_error / timeout comparisons are recorded and the "
                                 "question is flagged unresolved; never coerced into equivalent "
                                 "or different; affected candidate does not join the group",
            "aime_control": "same complete-link algorithm must equal baseline partition",
            "gate": "frozen per-benchmark G-only gate, convention B: buckets tie+near; "
                    "m_b=ceil(f*Q_b/100); order (p1, question_id); f=5/10/30/50%; "
                    "V4 min; V1/V2 candidate-level; denominators 50/30/80",
        },
        "baseline_reproduction": baseline_report,
        "aime_control": {
            "passed": not control_problems,
            "questions": control_questions,
            "signals_equal": signals_equal,
            "problems": control_problems,
        },
        "unresolved": {
            "timeout_seconds": args.timeout,
            "comparisons": stats["compare_calls"],
            "worker_calls": stats["worker_calls"],
            "cache_hits": stats["cache_hits"],
            "status_counts": status_counts,
            "comparison_count": len(unresolved_issues),
            "question_count": len(unresolved_questions),
            "questions": unresolved_questions,
            "comparisons_detail": unresolved_issues,
            "note": "No evaluator_error/timeout comparison occurred."
                    if not unresolved_issues else
                    "Unresolved comparisons are listed; affected questions are flagged and "
                    "reported separately, not treated as equivalent or different.",
        },
        "comparison": comparison,
        "grouping": grouping,
        "gate_accuracy": gate_accuracy,
        "timing": timing,
    }

    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "questions.jsonl").open("w", encoding="utf8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    (args.out / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
    report_body = make_report(summary)
    report_runtime = (
        "\n## Runtime\n\n"
        f"- total elapsed: {timing['elapsed_seconds']} s\n"
        f"- symbolic comparison time: {timing['compare_seconds']} s\n"
        f"- compare_candidates calls: {timing['compare_calls']} "
        f"(worker calls {timing['worker_calls']}, cache hits {timing['cache_hits']})\n"
        f"- status counts: `{timing['status_counts']}`\n"
        f"- timeout per comparison: {timing['timeout_seconds']} s\n"
    )
    (args.out / "report.md").write_text(report_body + report_runtime, encoding="utf8",
                                        newline="\n")

    deterministic = {k: v for k, v in summary.items() if k != "timing"}
    print(f"wrote {args.out / 'questions.jsonl'}")
    print(f"wrote {args.out / 'summary.json'}")
    print(f"wrote {args.out / 'report.md'}")
    print("hashes:")
    print("  questions.jsonl", sha256_file(args.out / "questions.jsonl"))
    print("  summary.json(canonical,no timing)", canonical_sha256(deterministic))
    print("  report.md(body,no runtime)", hashlib.sha256(report_body.encode("utf8")).hexdigest())
    print(f"elapsed {timing['elapsed_seconds']} s; unresolved questions "
          f"{len(unresolved_questions)}; merged groups {grouping['merged_group_count']}; "
          f"changed buckets {len(comparison['buckets']['changed_questions'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
