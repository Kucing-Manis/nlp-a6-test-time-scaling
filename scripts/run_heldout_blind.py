"""Sanitized held-out blind runner for the frozen extension gate (no labels).

Reads only the core owner's sanitized held-out packet (questions, candidates, slot-status),
the core owner's reference-free V1/V2 score rows, and the local V3/V4 scores produced by
``scripts/export_scores.py`` under the three frozen configs. It applies the frozen rule:

- convention B: V3/V4 candidates are selectable only when the final answer parses and the
  local score row is usable (status == "scored", not truncated, score present); V1/V2 use the
  candidate-level rule (largest usable raw_score among parsed candidates, earliest index on
  ties); a missing score is never zero;
- V4 (PRM) primary aggregation is ``min`` (verified: score == min);
- frozen two-level G-only gate: bucket filter tie + near, per-benchmark cap
  m_b = ceil(f * Q_b / 100) at shared f = 5/10/30/50%, ordered ascending by (p1, question_id);
- G only: when verified and the verifier has a usable pick, adopt its answer group; when
  verified with no usable pick, fall back to the vote; non-verified questions use the vote.

Outputs per question x verifier x fraction: the selected candidate/answer and whether the gate
fired. No correctness labels, references or scores are written. The summary reports, per
benchmark and fraction, Q_b, eligible, m_b, verified count, verification rate (verified / Q_b)
and per-verifier simulated call counts (saved-score replay, not new API spend; this script
makes zero verifier calls).

The V1/V2 selection path reuses ``phase3_gate_confidence.build_judge_data`` and
``phase3_gate_tau_v1v2_candidate.corrected_records``; candidate groups are rebuilt with the
same reference-free parser as ``v3_combos_symbolic.parsed_groups``. Labels are not present:
rows carry a dummy ``correct=False`` so the frozen helpers run unchanged; correctness fields
are never read for selection or written to output.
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
import phase2_n10_extras as pe  # noqa: E402
import phase3_gate_confidence as pgc  # noqa: E402
import phase3_gate_tau as pg  # noqa: E402
import phase3_gate_tau_v1v2_candidate as pgr  # noqa: E402
import v3_combos_symbolic as v3  # noqa: E402
from tts.answer_evaluation import SymbolicEvaluation, extract_final_answer  # noqa: E402
from tts.pilot_evaluation import OLYMMATH_MODE, parse_pilot_answer  # noqa: E402

N = 10
INTERNAL_BENCHMARKS = ("aime", "olymmath")
BENCH_TO_CORE = {"aime": "aime", "olymmath": "olymmath-hard"}
CORE_TO_BENCH = {value: key for key, value in BENCH_TO_CORE.items()}
EXPECTED_QUESTIONS = {
    "main": {"aime": 100, "olymmath-hard": 50},
    "repeat": {"aime": 25, "olymmath-hard": 25},
}
VERIFIERS = ("orm_0.6b", "orm_1.7b", "prm", "v1", "v2")
JUDGES = ("v1", "v2")
FRACTIONS = (5, 10, 30, 50)
ALLOWED_BUCKETS = ("tie", "near")
LOCAL_SUFFIX = {"orm_0.6b": "orm-0.6b", "orm_1.7b": "orm-1.7b", "prm": "prm"}
EXPECTED_CONFIG_SHA256 = {
    "orm_0.6b": "e849f1f6abee05a74f54817505208e161f30b0ae05e23943c10c4b9162984b74",
    "orm_1.7b": "3124556dc75ddd70c42befc5f5124486e2cae1abc0ad20725ff1b7326b280f22",
    "prm": "6ff9efe475fde7c93de240bcd1fc775a8d32a27055219869fcc02e7ca4adbd60",
}
FORBIDDEN = {
    "correct",
    "correctness_status",
    "reference_answer",
    "reference",
    "score",
    "label",
    "answer",
    "final_answer",
    "gold",
    "is_correct",
}


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def reject_forbidden(rows: list[dict], name: str) -> None:
    for row in rows:
        leaked = FORBIDDEN & set(row)
        if leaked:
            raise SystemExit(f"STOP: {name} carries forbidden fields {sorted(leaked)}")


def check_sentinel() -> None:
    if (REPO_ROOT / "STOP-EXTENSION").exists():
        raise SystemExit("STOP: STOP-EXTENSION sentinel present")


def cap(fraction: int, questions: int) -> int:
    """Integer ceiling of f * Q_b / 100."""
    return (fraction * questions + 99) // 100


# ---------------------------------------------------------------------------------------------
# reference-free answer parsing (same rule as v3_combos_symbolic.parsed_groups)
# ---------------------------------------------------------------------------------------------


def parse_group_key(content: str, core_benchmark: str) -> dict:
    """Parse one candidate answer without any reference or correctness label."""
    extraction = extract_final_answer(
        content, "math" if core_benchmark == OLYMMATH_MODE else core_benchmark
    )
    if extraction.answer_text is None:
        return {"status": "invalid", "key": None}
    try:
        parsed = parse_pilot_answer(extraction.answer_text, core_benchmark, answer_format="expression")
        return {
            "status": parsed.status,
            "key": repr(parsed.value) if parsed.status == "parsed" else None,
        }
    except Exception:  # noqa: BLE001 - unparseable answers become bad groups, like dev
        return {"status": "invalid", "key": None}


def build_parse_map(
    candidates: list[dict],
    slot_status: dict[str, dict],
    cohort: str,
    cache_dir: Path | None,
    given: dict[str, dict] | None = None,
) -> tuple[dict[str, dict], dict]:
    """Return candidate_id -> parse result for the N=10 prefix, using a cache if present."""
    prefix = [c for c in candidates if int(c["candidate_index"]) <= N]
    prefix.sort(key=lambda c: (c["question_id"], int(c["candidate_index"])))
    if given is not None:
        missing = [c["candidate_id"] for c in prefix if c["candidate_id"] not in given]
        if missing:
            raise SystemExit(f"STOP: parse map missing {len(missing)} candidates")
        parse_map = {c["candidate_id"]: given[c["candidate_id"]] for c in prefix}
        return parse_map, {"source": "given", "candidates": len(prefix), "parse_mismatches": []}

    cache_path = None if cache_dir is None else cache_dir / f"{cohort}.json"
    cached = None
    if cache_path is not None and cache_path.exists():
        cached = json.loads(cache_path.read_text(encoding="utf8"))
    fingerprint = {
        c["candidate_id"]: sha256_bytes(c["content"].encode("utf8"))
        for c in prefix
    }
    if (
        cached is not None
        and cached.get("content_sha256") == fingerprint
        and set(cached.get("parsed", {})) == set(fingerprint)
    ):
        parse_map = cached["parsed"]
        source = "cache"
    else:
        jobs = [
            (
                c["candidate_id"],
                c["content"],
                slot_status[c["candidate_id"]]["benchmark"],
            )
            for c in prefix
        ]
        parse_map = {}
        # One symbolic session caches identical normalized answers across candidates; the
        # parse result and timeouts are identical to the frozen per-candidate rule.
        with SymbolicEvaluation().activate():
            for candidate_id, content, core_benchmark in jobs:
                parse_map[candidate_id] = parse_group_key(content, core_benchmark)
        if cache_path is not None:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "cohort": cohort,
                "content_sha256": fingerprint,
                "parsed": {key: parse_map[key] for key in sorted(parse_map)},
            }
            cache_path.write_text(
                json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf8"
            )
        source = "computed"

    mismatches = []
    for c in prefix:
        cid = c["candidate_id"]
        slot_parsed = slot_status[cid]["parse_status"] == "parsed"
        v3_parsed = parse_map[cid]["status"] == "parsed"
        if slot_parsed != v3_parsed:
            mismatches.append(
                {
                    "candidate_id": cid,
                    "slot_parse_status": slot_status[cid]["parse_status"],
                    "slot_extraction_status": slot_status[cid]["extraction_status"],
                    "v3_status": parse_map[cid]["status"],
                }
            )
    return parse_map, {
        "source": source,
        "candidates": len(prefix),
        "parse_mismatches": mismatches,
    }


# ---------------------------------------------------------------------------------------------
# input loading and validation
# ---------------------------------------------------------------------------------------------


def load_packet(held_out_root: Path, cohort: str) -> dict:
    packet = held_out_root / "packets" / cohort
    questions = read_jsonl(packet / "questions.jsonl")
    candidates = read_jsonl(packet / "candidates.jsonl")
    slot_rows = read_jsonl(packet / "slot-status.jsonl")
    reject_forbidden(questions, f"packets/{cohort}/questions.jsonl")
    reject_forbidden(candidates, f"packets/{cohort}/candidates.jsonl")
    reject_forbidden(slot_rows, f"packets/{cohort}/slot-status.jsonl")

    if len({q["question_id"] for q in questions}) != len(questions):
        raise SystemExit(f"STOP: duplicate question_id in {cohort}")
    slot_status = {row["candidate_id"]: row for row in slot_rows}
    if len(slot_status) != len(slot_rows):
        raise SystemExit(f"STOP: duplicate candidate_id in {cohort} slot-status")
    if len(candidates) != len(slot_rows):
        raise SystemExit(f"STOP: {cohort} candidate/slot-status count mismatch")
    for row in candidates:
        if row["candidate_id"] not in slot_status:
            raise SystemExit(f"STOP: candidate {row['candidate_id']} missing slot-status")
        slot = slot_status[row["candidate_id"]]
        if (
            slot["question_id"] != row["question_id"]
            or int(slot["candidate_index"]) != int(row["candidate_index"])
        ):
            raise SystemExit(f"STOP: slot-status join mismatch for {row['candidate_id']}")

    prefix = [c for c in candidates if int(c["candidate_index"]) <= N]
    counts: dict[str, set[str]] = {}
    for c in prefix:
        slot = slot_status[c["candidate_id"]]
        core_bench = slot["benchmark"]
        if core_bench not in CORE_TO_BENCH:
            raise SystemExit(f"STOP: unknown benchmark {core_bench!r}")
        counts.setdefault(core_bench, set()).add(c["question_id"])
    expected = EXPECTED_QUESTIONS[cohort]
    for core_bench, want in expected.items():
        got = len(counts.get(core_bench, set()))
        if got != want:
            raise SystemExit(f"STOP: {cohort} {core_bench} questions {got} != {want}")
    if len(questions) != sum(expected.values()):
        raise SystemExit(f"STOP: {cohort} question count {len(questions)} != {sum(expected.values())}")
    per_question: dict[str, int] = {}
    for c in prefix:
        per_question[c["question_id"]] = per_question.get(c["question_id"], 0) + 1
    if set(per_question) != {q["question_id"] for q in questions}:
        raise SystemExit(f"STOP: {cohort} question coverage mismatch in N=10 prefix")
    if any(v != N for v in per_question.values()):
        raise SystemExit(f"STOP: {cohort} N=10 prefix does not have {N} candidates per question")
    return {
        "packet_dir": packet,
        "questions": questions,
        "candidates": candidates,
        "slot_status": slot_status,
        "prefix_candidates": prefix,
    }


def load_core_scores(held_out_root: Path, cohort: str, packet: dict) -> dict:
    scores_dir = held_out_root / "scores" / cohort
    present = sorted(p.name for p in scores_dir.iterdir() if p.is_file())
    if present != ["v1.jsonl", "v2.jsonl"]:
        raise SystemExit(f"STOP: unexpected core score files in {scores_dir}: {present}")
    prefix = {c["candidate_id"]: c for c in packet["prefix_candidates"]}
    slot_status = packet["slot_status"]
    prompted = {}
    meta = {}
    for name in JUDGES:
        path = scores_dir / f"{name}.jsonl"
        rows = read_jsonl(path)
        reject_forbidden(rows, f"scores/{cohort}/{name}.jsonl")
        if len(rows) != len(prefix):
            raise SystemExit(
                f"STOP: {cohort} {name} rows {len(rows)} != N=10 slots {len(prefix)}"
            )
        seen = set()
        for row in rows:
            cid = row["candidate_id"]
            if cid not in prefix:
                raise SystemExit(f"STOP: {cohort} {name} row for unknown candidate {cid}")
            if cid in seen:
                raise SystemExit(f"STOP: {cohort} {name} duplicate candidate {cid}")
            seen.add(cid)
            cand = prefix[cid]
            slot = slot_status[cid]
            if (
                row["question_id"] != cand["question_id"]
                or int(row["candidate_index"]) != int(cand["candidate_index"])
                or row["benchmark"] != slot["benchmark"]
            ):
                raise SystemExit(f"STOP: {cohort} {name} join mismatch for {cid}")
        if seen != set(prefix):
            raise SystemExit(f"STOP: {cohort} {name} does not cover the N=10 prefix")
        prompted[name] = pb.load_prompted(path)
        meta[name] = {
            "path": f"scores/{cohort}/{name}.jsonl",
            "sha256": sha256_file(path),
            "rows": len(rows),
        }
    return {"prompted": prompted, "meta": meta}


def load_local_scores(
    held_out_root: Path,
    cohort: str,
    local_root: Path,
    packet: dict,
    required_ids: dict[str, set[str]],
) -> tuple[dict, dict]:
    """Load local V3/V4 scores covering every gate-verified question.

    Local scores are only consulted on verified questions, so scoring may be restricted to the
    union of verified questions (or cover a superset, e.g. a full-packet run). Every candidate
    slot of every required question must be present.
    """
    prefix = {c["candidate_id"]: c for c in packet["prefix_candidates"]}
    slot_status = packet["slot_status"]
    local_info = {}
    meta = {}
    for key in ("orm_0.6b", "orm_1.7b", "prm"):
        for core_bench in ("aime", "olymmath-hard"):
            bench = CORE_TO_BENCH[core_bench]
            bench_cids = {
                cid
                for cid, c in prefix.items()
                if slot_status[cid]["benchmark"] == core_bench
            }
            required_cids = {
                cid
                for cid in bench_cids
                if prefix[cid]["question_id"] in required_ids[bench]
            }
            out_dir = local_root / cohort / f"{core_bench}-{LOCAL_SUFFIX[key]}"
            scores_path = out_dir / "scores.jsonl"
            manifest_path = out_dir / "manifest.json"
            if not scores_path.exists() or not manifest_path.exists():
                raise SystemExit(f"STOP: missing local scores/manifest at {out_dir}")
            manifest = json.loads(manifest_path.read_text(encoding="utf8"))
            if manifest.get("config_sha256") != EXPECTED_CONFIG_SHA256[key]:
                raise SystemExit(
                    f"STOP: config_sha256 mismatch for {out_dir}: "
                    f"{manifest.get('config_sha256')} != {EXPECTED_CONFIG_SHA256[key]}"
                )
            if key == "prm":
                if manifest.get("primary_aggregation") != "min":
                    raise SystemExit(f"STOP: PRM manifest primary != min at {out_dir}")
                if manifest.get("config", {}).get("primary") != "min":
                    raise SystemExit(f"STOP: PRM config primary != min at {out_dir}")
            if manifest.get("benchmark") != core_bench:
                raise SystemExit(f"STOP: local manifest benchmark mismatch at {out_dir}")
            rows = read_jsonl(scores_path)
            if manifest.get("questions") != len({row["question_id"] for row in rows}):
                raise SystemExit(f"STOP: local manifest question count mismatch at {out_dir}")
            if manifest.get("candidates") != len(rows):
                raise SystemExit(f"STOP: local manifest candidate count mismatch at {out_dir}")
            usable: dict[str, float] = {}
            truncated: set[str] = set()
            failed: set[str] = set()
            seen = set()
            for row in rows:
                cid = row["candidate_id"]
                if cid not in bench_cids:
                    raise SystemExit(f"STOP: local score for unknown candidate {cid} at {out_dir}")
                if cid in seen:
                    raise SystemExit(f"STOP: duplicate local score candidate {cid} at {out_dir}")
                seen.add(cid)
                cand = prefix[cid]
                if (
                    row["question_id"] != cand["question_id"]
                    or int(row["candidate_index"]) != int(cand["candidate_index"])
                    or row["benchmark"] != core_bench
                ):
                    raise SystemExit(f"STOP: local score join mismatch for {cid} at {out_dir}")
                if row.get("truncated"):
                    truncated.add(cid)
                if key == "prm" and row.get("status") == "scored":
                    if row.get("min") is None or row.get("score") != row.get("min"):
                        raise SystemExit(
                            f"STOP: PRM score != min for {cid} at {out_dir}: "
                            f"score={row.get('score')!r}, min={row.get('min')!r}"
                        )
                if row.get("status") != "scored" or row.get("score") is None:
                    failed.add(cid)
                if (
                    row.get("status") == "scored"
                    and not row.get("truncated")
                    and row.get("score") is not None
                ):
                    usable[cid] = row["score"]
            missing = required_cids - seen
            if missing:
                raise SystemExit(
                    f"STOP: local scores at {out_dir} miss {len(missing)} candidates "
                    f"of gate-verified questions"
                )
            local_info[bench, key] = {
                "value": usable,
                "truncated": truncated,
                "failed": failed,
            }
            meta[f"{core_bench}-{LOCAL_SUFFIX[key]}"] = {
                "scores_sha256": sha256_file(scores_path),
                "manifest_sha256": sha256_file(manifest_path),
                "config_sha256": manifest.get("config_sha256"),
                "rows": len(rows),
                "questions_covered": len({row["question_id"] for row in rows}),
                "required_candidates": len(required_cids),
                "usable": len(usable),
                "truncated_rows": sum(1 for r in rows if r.get("truncated")),
                "failed_rows": len(failed),
            }
    return local_info, meta


# ---------------------------------------------------------------------------------------------
# frozen gate and records
# ---------------------------------------------------------------------------------------------


def build_pools(packet: dict, parse_map: dict[str, dict]) -> dict:
    slot_status = packet["slot_status"]
    pools: dict[str, dict[str, list[dict]]] = {bench: {} for bench in INTERNAL_BENCHMARKS}
    for cand in packet["prefix_candidates"]:
        cid = cand["candidate_id"]
        core_bench = slot_status[cid]["benchmark"]
        bench = CORE_TO_BENCH[core_bench]
        result = parse_map[cid]
        group = result["key"] if result["status"] == "parsed" else f"bad:{cid}"
        pools[bench].setdefault(cand["question_id"], []).append(
            {
                "index": int(cand["candidate_index"]),
                "candidate_id": cid,
                "group": group,
                "score": None,
                # Labels are absent by construction; dummy False keeps frozen helpers runnable.
                "correct": False,
            }
        )
    for bench in pools:
        for rows in pools[bench].values():
            rows.sort(key=lambda row: row["index"])
    return pools


def build_questions(pools: dict) -> list[dict]:
    """Same construction as phase3_gate_tau.build_questions, with labels absent."""
    questions = []
    for bench in INTERNAL_BENCHMARKS:
        pool = pools[bench]
        for question_id in sorted(pool):
            sub = [row for row in pool[question_id] if row["index"] <= N]
            if len(sub) != N:
                raise SystemExit(f"STOP: {question_id} has {len(sub)} N=10 slots")
            groups = v3.group(sub)
            parsed = {
                key: group for key, group in groups.items() if not str(key).startswith("bad:")
            }
            signals = pb.signals(sub, N)
            vote_key = v3.RULES["vote"](groups)
            questions.append(
                {
                    "benchmark": bench,
                    "core_benchmark": BENCH_TO_CORE[bench],
                    "question_id": question_id,
                    "sub": sub,
                    "parsed": parsed,
                    "parsed_ids": {
                        row["candidate_id"]
                        for group in parsed.values()
                        for row in group
                    },
                    "signals": signals,
                    "bucket": pb.bucket_of(signals),
                    "vote_key": vote_key,
                    "vote_correct": False,
                }
            )
    return questions


def build_gate(questions: list[dict]) -> dict:
    per_benchmark = {}
    for bench in INTERNAL_BENCHMARKS:
        bench_questions = [q for q in questions if q["benchmark"] == bench]
        eligible = sorted(
            (q for q in bench_questions if q["bucket"] in ALLOWED_BUCKETS),
            key=lambda q: (q["signals"]["p1"], q["question_id"]),
        )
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
        ids = sorted(
            {
                qid
                for bench in INTERNAL_BENCHMARKS
                for qid in per_benchmark[bench]["fractions"][str(f)]["verified_ids"]
            }
        )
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


def build_records(
    questions: list[dict],
    pools: dict,
    prompted: dict,
    local_info: dict,
) -> dict[str, list[dict]]:
    """Frozen records: local V3/V4 via build_records, V1/V2 via the candidate-level rule."""
    pools_for_judge = {(bench, "orm_0.6b"): pools[bench] for bench in INTERNAL_BENCHMARKS}
    judge_data = pgc.build_judge_data(questions, pools_for_judge, prompted)
    records: dict[str, list[dict]] = {}
    for key in ("orm_0.6b", "orm_1.7b", "prm"):
        records[key] = pg.build_records(key, questions, local_info, prompted, "best")
    for name in JUDGES:
        records[name] = pgr.corrected_records(name, questions, local_info, prompted, judge_data)
    return records


def _vote_representative(question: dict, group_key: str) -> str:
    members = [row for row in question["sub"] if row["group"] == group_key]
    if not members and str(group_key).startswith("bad:"):
        return str(group_key)[4:]
    return min(members, key=lambda row: row["index"])["candidate_id"]


def _local_pick_representative(question: dict, record: dict, key: str, local_info: dict) -> str:
    usable = local_info[question["benchmark"], key]["value"]
    members = question["parsed"][record["pick"]]
    scored = [row for row in members if row["candidate_id"] in usable]
    if not scored:
        raise SystemExit(f"STOP: local pick {record['pick']} has no usable member")
    best = max(scored, key=lambda row: (usable[row["candidate_id"]], -row["index"]))
    return best["candidate_id"]


def predict(
    cohort: str,
    questions: list[dict],
    gate: dict,
    records: dict[str, list[dict]],
    prompted: dict,
    local_info: dict,
) -> tuple[list[dict], dict]:
    """Per-question x verifier x fraction blind predictions and replay summary."""
    q_by_id = {q["question_id"]: q for q in questions}
    rec_by = {
        key: {row["question_id"]: row for row in rows} for key, rows in records.items()
    }
    bench_order = {bench: idx for idx, bench in enumerate(INTERNAL_BENCHMARKS)}
    verifier_order = {key: idx for idx, key in enumerate(VERIFIERS)}

    rows_out = []
    for bench in INTERNAL_BENCHMARKS:
        core_bench = BENCH_TO_CORE[bench]
        bench_questions = sorted(
            (q for q in questions if q["benchmark"] == bench),
            key=lambda q: q["question_id"],
        )
        for f in FRACTIONS:
            verified_ids = gate["per_benchmark"][bench]["fractions"][str(f)]["verified_ids"]
            verified = set(verified_ids)
            for question in bench_questions:
                qid = question["question_id"]
                is_verified = qid in verified
                vote_key = question["vote_key"]
                vote_cid = _vote_representative(question, vote_key)
                for key in VERIFIERS:
                    record = rec_by[key][qid]
                    if is_verified and record["available"]:
                        selected_answer = record["pick"]
                        if key in JUDGES:
                            selected_cid = record["pick_candidate_id"]
                        else:
                            selected_cid = _local_pick_representative(
                                question, record, key, local_info
                            )
                        fallback = False
                    else:
                        selected_answer = vote_key
                        selected_cid = vote_cid
                        fallback = bool(is_verified and not record["available"])
                    cand_index = None
                    for cand in question["sub"]:
                        if cand["candidate_id"] == selected_cid:
                            cand_index = cand["index"]
                            break
                    rows_out.append(
                        {
                            "cohort": cohort,
                            "benchmark": core_bench,
                            "question_id": qid,
                            "verifier": key,
                            "fraction_pct": f,
                            "gate_fired": bool(is_verified),
                            "fallback_to_vote": fallback,
                            "selected_candidate_id": selected_cid,
                            "selected_candidate_index": cand_index,
                            "selected_answer": selected_answer,
                        }
                    )

    rows_out.sort(
        key=lambda row: (
            bench_order[CORE_TO_BENCH[row["benchmark"]]],
            row["question_id"],
            verifier_order[row["verifier"]],
            row["fraction_pct"],
        )
    )

    summary: dict = {
        "cohort": cohort,
        "convention": "B",
        "n": N,
        "gate": {
            "allowed_buckets": list(ALLOWED_BUCKETS),
            "cap_rule": gate["cap_rule"],
            "ordering": gate["ordering"],
            "fractions": list(FRACTIONS),
            "per_benchmark": {
                BENCH_TO_CORE[bench]: {
                    "Q_b": gate["per_benchmark"][bench]["Q_b"],
                    "eligible_b": gate["per_benchmark"][bench]["eligible_b"],
                    "eligible_ids": gate["per_benchmark"][bench]["eligible_ids"],
                    "fractions": gate["per_benchmark"][bench]["fractions"],
                }
                for bench in INTERNAL_BENCHMARKS
            },
            "pooled": gate["pooled"],
        },
        "summary": {},
        "note": (
            "Saved-score replay: simulated gated inference consumption, not new API spend; "
            "this run makes zero verifier calls. No correctness labels or per-question grades."
        ),
    }
    for bench in INTERNAL_BENCHMARKS:
        core_bench = BENCH_TO_CORE[bench]
        gate_block = gate["per_benchmark"][bench]
        Q_b = gate_block["Q_b"]
        block = {}
        for f in FRACTIONS:
            frac = gate_block["fractions"][str(f)]
            ids = frac["verified_ids"]
            qs = [q_by_id[qid] for qid in ids]
            entry = {
                "Q_b": Q_b,
                "eligible_b": gate_block["eligible_b"],
                "m_b": frac["m_b"],
                "verified_b": frac["verified_b"],
                "verification_rate": frac["verified_b"] / Q_b,
                "verifiers": {},
            }
            for key in VERIFIERS:
                if key in JUDGES:
                    calls = sum(len(q["parsed_ids"]) for q in qs)
                    usable = sum(
                        1
                        for q in qs
                        for row in prompted[key].get(q["question_id"], [])
                        if row["index"] <= N
                        and row["usable"]
                        and row["candidate_id"] in q["parsed_ids"]
                    )
                else:
                    calls = sum(len(q["sub"]) for q in qs)
                    usable = sum(
                        1
                        for q in qs
                        for row in q["sub"]
                        if row["candidate_id"] in local_info[bench, key]["value"]
                        and not str(row["group"]).startswith("bad:")
                    )
                fallback = [qid for qid in ids if not rec_by[key][qid]["available"]]
                entry["verifiers"][key] = {
                    "simulated_calls": calls,
                    "usable_slots": usable,
                    "fallback_verified_questions": len(fallback),
                    "fallback_ids": fallback,
                }
            block[str(f)] = entry
        summary["summary"][core_bench] = block

    pooled = {}
    for f in FRACTIONS:
        ids = sorted(
            {
                qid
                for bench in INTERNAL_BENCHMARKS
                for qid in gate["per_benchmark"][bench]["fractions"][str(f)]["verified_ids"]
            }
        )
        qs = [q_by_id[qid] for qid in ids]
        entry = {
            "Q_b": len(questions),
            "verified": len(ids),
            "verification_rate": len(ids) / len(questions),
            "verifiers": {},
        }
        for key in VERIFIERS:
            calls = sum(
                len(q["parsed_ids"]) if key in JUDGES else len(q["sub"]) for q in qs
            )
            fallback = [qid for qid in ids if not rec_by[key][qid]["available"]]
            entry["verifiers"][key] = {
                "simulated_calls": calls,
                "fallback_verified_questions": len(fallback),
                "fallback_ids": fallback,
            }
        pooled[str(f)] = entry
    summary["pooled"] = pooled
    return rows_out, summary


def run_cohort(
    *,
    cohort: str,
    held_out_root: Path,
    local_scores_root: Path | None = None,
    parse_map: dict[str, dict] | None = None,
    cache_dir: Path | None = None,
) -> dict:
    """Load one cohort, apply the frozen rule and return rows, summary and manifest."""
    check_sentinel()
    if cohort not in EXPECTED_QUESTIONS:
        raise SystemExit(f"STOP: unknown cohort {cohort!r}")
    held_out_root = Path(held_out_root)
    local_scores_root = (
        held_out_root / "local-scores" if local_scores_root is None else Path(local_scores_root)
    )
    cache_dir = held_out_root / "parse-cache" if cache_dir is None else Path(cache_dir)
    packet = load_packet(held_out_root, cohort)
    core = load_core_scores(held_out_root, cohort, packet)
    parsed_map, parse_meta = build_parse_map(
        packet["candidates"],
        packet["slot_status"],
        cohort,
        cache_dir,
        given=parse_map,
    )
    pools = build_pools(packet, parsed_map)
    questions = build_questions(pools)
    gate = build_gate(questions)
    required_ids = {
        bench: {
            qid
            for f in FRACTIONS
            for qid in gate["per_benchmark"][bench]["fractions"][str(f)]["verified_ids"]
        }
        for bench in INTERNAL_BENCHMARKS
    }
    local_info, local_meta = load_local_scores(
        held_out_root, cohort, local_scores_root, packet, required_ids
    )
    records = build_records(questions, pools, core["prompted"], local_info)
    rows, summary = predict(
        cohort, questions, gate, records, core["prompted"], local_info
    )

    input_hashes = {
        "packets/questions.jsonl": sha256_file(packet["packet_dir"] / "questions.jsonl"),
        "packets/candidates.jsonl": sha256_file(packet["packet_dir"] / "candidates.jsonl"),
        "packets/slot-status.jsonl": sha256_file(packet["packet_dir"] / "slot-status.jsonl"),
        "scores/v1.jsonl": core["meta"]["v1"]["sha256"],
        "scores/v2.jsonl": core["meta"]["v2"]["sha256"],
        "local_scores": local_meta,
    }
    manifest = {
        "cohort": cohort,
        "runner": "scripts/run_heldout_blind.py",
        "frozen_commit": "484ddba96156b10f133e3f67c96aece5ccdf4bf6",
        "config_sha256": EXPECTED_CONFIG_SHA256,
        "inputs": input_hashes,
        "parse": {
            "candidates": parse_meta["candidates"],
            "parse_map_sha256": sha256_bytes(
                (json.dumps(parsed_map, sort_keys=True) + "\n").encode("utf8")
            ),
            "parse_mismatches_vs_slot_status": len(parse_meta["parse_mismatches"]),
            "parse_mismatch_details": parse_meta["parse_mismatches"],
        },
        "row_counts": {
            "questions": len(questions),
            "predictions": len(rows),
            "per_question_verifier_fraction": len(VERIFIERS) * len(FRACTIONS),
        },
        "outputs": {
            "predictions_sha256": sha256_bytes(
                ("\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in rows)
                 + "\n").encode("utf8")
            ),
            "summary_sha256": sha256_bytes(
                (json.dumps(summary, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode(
                    "utf8"
                )
            ),
        },
    }
    return {
        "rows": rows,
        "summary": summary,
        "manifest": manifest,
        "questions": questions,
        "gate": gate,
        "parse_meta": parse_meta,
    }


def write_outputs(result: dict, out_dir: Path, cohort: str) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    predictions_path = out_dir / f"{cohort}-predictions.jsonl"
    summary_path = out_dir / f"{cohort}-summary.json"
    manifest_path = out_dir / f"{cohort}-manifest.json"
    predictions_text = (
        "\n".join(
            json.dumps(row, ensure_ascii=False, sort_keys=True) for row in result["rows"]
        )
        + "\n"
    )
    predictions_path.write_text(predictions_text, encoding="utf8", newline="\n")
    summary_text = (
        json.dumps(result["summary"], indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    )
    summary_path.write_text(summary_text, encoding="utf8", newline="\n")
    manifest = dict(result["manifest"])
    manifest["outputs"] = {
        "predictions_path": f"{cohort}-predictions.jsonl",
        "predictions_sha256": sha256_file(predictions_path),
        "predictions_rows": len(result["rows"]),
        "summary_path": f"{cohort}-summary.json",
        "summary_sha256": sha256_file(summary_path),
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf8",
        newline="\n",
    )
    return manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--held-out-root", type=Path, default=Path("artifacts/held-out"))
    parser.add_argument("--local-scores-root", type=Path, default=None)
    parser.add_argument("--out-root", type=Path, required=True)
    parser.add_argument("--cohort", choices=("main", "repeat", "all"), default="all")
    args = parser.parse_args(argv)

    check_sentinel()
    cohorts = ("main", "repeat") if args.cohort == "all" else (args.cohort,)
    for cohort in cohorts:
        result = run_cohort(
            cohort=cohort,
            held_out_root=args.held_out_root,
            local_scores_root=args.local_scores_root,
        )
        manifest = write_outputs(result, args.out_root, cohort)
        print(
            f"{cohort}: questions={len(result['questions'])} "
            f"predictions={len(result['rows'])} "
            f"parse_source={result['parse_meta']['source']} "
            f"parse_mismatches={len(result['parse_meta']['parse_mismatches'])} "
            f"sha256={manifest['outputs']['predictions_sha256']}"
        )
        for bench, block in result["summary"]["summary"].items():
            for f, entry in block.items():
                print(
                    f"  {bench} f={f}% Q_b={entry['Q_b']} eligible={entry['eligible_b']} "
                    f"m_b={entry['m_b']} verified={entry['verified_b']} "
                    f"rate={entry['verification_rate']:.1%}"
                )
    return 0


if __name__ == "__main__":
    sys.exit(main())
