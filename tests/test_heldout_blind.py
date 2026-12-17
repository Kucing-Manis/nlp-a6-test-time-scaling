"""Offline synthetic tests for the sanitized held-out blind runner.

No real held-out data, no GPU, no API. Synthetic packets exercise fields, convention B,
per-benchmark caps, (p1, question_id) ordering, fallback to vote, candidate-level V1/V2
selection, and main/repeat separation. Parsing is injected through a synthetic parse map so
no symbolic worker runs.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import run_heldout_blind as rhb  # noqa: E402

CONFIG_SHA = rhb.EXPECTED_CONFIG_SHA256
LOCAL_SUFFIX = {"orm_0.6b": "orm-0.6b", "orm_1.7b": "orm-1.7b", "prm": "prm"}


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def _pattern(kind: str) -> list[str]:
    """Group label per candidate index 1..10."""
    if kind == "tie":
        return ["A"] * 5 + ["B"] * 5
    if kind == "near":
        return ["A"] * 5 + ["B"] * 4 + ["C"]
    if kind == "clear":
        return ["A"] * 7 + ["B"] * 3
    if kind == "unanimous":
        return ["A"] * 10
    if kind == "tie4bad":
        return ["A"] * 4 + ["B"] * 4 + ["X", "X"]
    if kind == "q1custom":
        return ["A", "A", "B", "A", "A", "A", "B", "B", "B", "B"]
    if kind == "q2custom":
        return ["A", "A", "X", "A", "A", "B", "B", "B", "B", "B"]
    raise ValueError(kind)


def build_cohort(
    root: Path,
    cohort: str,
    n_aime: int,
    n_olym: int,
    eligible_aime: int = 12,
    eligible_olym: int = 15,
) -> dict:
    """Write a synthetic sanitized held-out cohort with local scores and core V1/V2 rows."""
    questions, candidates, slots, parse_map = [], [], [], {}
    qids_by_bench = {
        "aime": [f"aime:syn:{i:03d}" for i in range(n_aime)],
        "olymmath-hard": [f"olymmath-hard:SYN-{i:02d}" for i in range(n_olym)],
    }
    patterns = {}
    for bench, qids in qids_by_bench.items():
        eligible_n = eligible_aime if bench == "aime" else eligible_olym
        for idx, qid in enumerate(qids):
            if idx < eligible_n:
                if bench == "aime" and idx == 0:
                    kind = "tie"
                elif bench == "aime" and idx == 1:
                    kind = "q1custom"
                elif bench == "aime" and idx == 2:
                    kind = "q2custom"
                elif idx < 4:
                    kind = "tie"
                elif idx < 8:
                    kind = "near"
                elif idx < 12:
                    kind = "tie4bad"
                else:
                    kind = "near"
            else:
                kind = "clear" if idx % 2 == 0 else "unanimous"
            patterns[qid] = kind
            questions.append({"question_id": qid, "question_text": f"Question {qid}"})
            for ci, label in enumerate(_pattern(kind), 1):
                cid = f"{cohort}/{qid}/{ci}"
                content = f"solution {cid}"
                candidates.append(
                    {
                        "candidate_id": cid,
                        "question_id": qid,
                        "candidate_index": ci,
                        "content": content,
                    }
                )
                slots.append(
                    {
                        "candidate_id": cid,
                        "question_id": qid,
                        "candidate_index": ci,
                        "benchmark": bench,
                        "execution_status": "completed",
                        "finish_reason": "stop",
                        "extraction_status": "extracted" if label != "X" else "missing_marker",
                        "parse_status": "parsed" if label != "X" else "extraction_failure",
                        "in_matched_verifier_prefix": ci <= 10,
                    }
                )
                parse_map[cid] = (
                    {"status": "parsed", "key": f"g:{qid}:{label}"}
                    if label != "X"
                    else {"status": "invalid", "key": None}
                )
    packet_dir = root / "packets" / cohort
    _write_jsonl(packet_dir / "questions.jsonl", questions)
    _write_jsonl(packet_dir / "candidates.jsonl", candidates)
    _write_jsonl(packet_dir / "slot-status.jsonl", slots)

    # Core V1/V2 score rows (reference-free, no labels).
    for name in ("v1", "v2"):
        rows = []
        for cand in candidates:
            cid = cand["candidate_id"]
            qid = cand["question_id"]
            ci = cand["candidate_index"]
            slot = next(s for s in slots if s["candidate_id"] == cid)
            bench = slot["benchmark"]
            parsed = parse_map[cid]["status"] == "parsed"
            status = "scored" if parsed else "ineligible"
            raw = 100 - ci if parsed else None
            if qid.endswith(":000") and name == "v1":
                # All V1 rows fail -> fallback test on a verified question.
                status = "truncated" if parsed else "ineligible"
                raw = None
            if qid.endswith(":001") and name == "v1" and parsed:
                # Candidate-level tie: index 3 and 5 both 100; earliest index 3 wins.
                raw = 100 if ci in (3, 5) else 50
            rows.append(
                {
                    "candidate_id": cid,
                    "question_id": qid,
                    "candidate_index": ci,
                    "benchmark": bench,
                    "execution_status": "completed",
                    "finish_reason": "stop",
                    "extraction_status": slot["extraction_status"],
                    "parse_status": slot["parse_status"],
                    "score_status": status,
                    "score_available": status == "scored",
                    "raw_score": raw,
                }
            )
        _write_jsonl(root / "scores" / cohort / f"{name}.jsonl", rows)

    # Local V3/V4 scores (convention B: status scored, not truncated, score present).
    for key in ("orm_0.6b", "orm_1.7b", "prm"):
        for bench in ("aime", "olymmath-hard"):
            bench_cands = [c for c in candidates if next(s for s in slots if s["candidate_id"] == c["candidate_id"])["benchmark"] == bench]
            rows = []
            for cand in bench_cands:
                cid = cand["candidate_id"]
                qid = cand["question_id"]
                ci = cand["candidate_index"]
                score = float(10 - ci)
                truncated = False
                status = "scored"
                if qid.endswith(":000") and key == "prm":
                    truncated = True
                if qid.endswith(":002") and key == "orm_0.6b":
                    # Convention B: index 1 truncated high score; index 3 unparseable high score.
                    score = 0.1
                    if ci == 1:
                        score, truncated = 999.0, True
                    elif ci == 3:
                        score = 999.0  # unparseable candidate, not selectable
                    elif ci == 2:
                        score = 1.0
                    elif ci == 7:
                        score = 5.0
                row = {
                    "candidate_id": cid,
                    "question_id": qid,
                    "candidate_index": ci,
                    "benchmark": bench,
                    "status": status,
                    "truncated": truncated,
                    "score": score,
                    "min": score if key == "prm" else None,
                }
                rows.append(row)
            suffix = LOCAL_SUFFIX[key]
            out_dir = root / "local-scores" / cohort / f"{bench}-{suffix}"
            _write_jsonl(out_dir / "scores.jsonl", rows)
            manifest = {
                "verifier": "orm" if key.startswith("orm") else "prm",
                "cohort": cohort,
                "benchmark": bench,
                "config_sha256": CONFIG_SHA[key],
                "config": {"primary": "min"} if key == "prm" else {},
                "primary_aggregation": "min" if key == "prm" else "score",
                "questions": len(qids_by_bench[bench]),
                "candidates": len(bench_cands),
            }
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "manifest.json").write_text(
                json.dumps(manifest, indent=2) + "\n", encoding="utf8"
            )
    return {"parse_map": parse_map, "qids": qids_by_bench, "questions": questions}


def test_caps_and_ceil():
    assert [rhb.cap(f, 100) for f in (5, 10, 30, 50)] == [5, 10, 30, 50]
    assert [rhb.cap(f, 50) for f in (5, 10, 30, 50)] == [3, 5, 15, 25]
    assert [rhb.cap(f, 25) for f in (5, 10, 30, 50)] == [2, 3, 8, 13]


def test_main_cohort_blind_predictions(tmp_path):
    data = build_cohort(tmp_path, "main", 100, 50)
    result = rhb.run_cohort(
        cohort="main",
        held_out_root=tmp_path,
        parse_map=data["parse_map"],
    )
    rows = result["rows"]
    summary = result["summary"]
    assert len(result["questions"]) == 150
    assert len(rows) == 150 * 5 * 4

    # No correctness/label fields in blind output.
    assert all(not (rhb.FORBIDDEN & set(row)) for row in rows)
    assert all(
        set(row) == {
            "cohort", "benchmark", "question_id", "verifier", "fraction_pct",
            "gate_fired", "fallback_to_vote", "selected_candidate_id",
            "selected_candidate_index", "selected_answer",
        }
        for row in rows
    )
    assert all(row["cohort"] == "main" for row in rows)

    # Per-benchmark caps and verification rates.
    gate = result["gate"]
    aime = gate["per_benchmark"]["aime"]
    olym = gate["per_benchmark"]["olymmath"]
    assert aime["Q_b"] == 100 and olym["Q_b"] == 50
    assert [aime["fractions"][str(f)]["m_b"] for f in rhb.FRACTIONS] == [5, 10, 30, 50]
    assert [olym["fractions"][str(f)]["m_b"] for f in rhb.FRACTIONS] == [3, 5, 15, 25]
    # Eligible ordering is ascending by (p1, question_id).
    for bench in ("aime", "olymmath"):
        q_by_id = {q["question_id"]: q for q in result["questions"] if q["benchmark"] == bench}
        ids = gate["per_benchmark"][bench]["eligible_ids"]
        keys = [(q_by_id[qid]["signals"]["p1"], qid) for qid in ids]
        assert keys == sorted(keys)
        for f in rhb.FRACTIONS:
            frac = gate["per_benchmark"][bench]["fractions"][str(f)]
            assert frac["verified_ids"] == ids[: min(frac["m_b"], len(ids))]
            assert summary["summary"][rhb.BENCH_TO_CORE[bench]][str(f)]["verified_b"] == len(
                frac["verified_ids"]
            )
            assert summary["summary"][rhb.BENCH_TO_CORE[bench]][str(f)]["verification_rate"] == pytest.approx(
                len(frac["verified_ids"]) / gate["per_benchmark"][bench]["Q_b"]
            )
    # Simulated calls: local = 10 slots per verified question; V1/V2 = parseable slots.
    for core_bench in ("aime", "olymmath-hard"):
        for f in rhb.FRACTIONS:
            entry = summary["summary"][core_bench][str(f)]
            for key in ("orm_0.6b", "orm_1.7b", "prm"):
                assert entry["verifiers"][key]["simulated_calls"] == 10 * entry["verified_b"]
            for key in ("v1", "v2"):
                assert entry["verifiers"][key]["simulated_calls"] <= 10 * entry["verified_b"]

    # Fallback: q0 verified; V1 all truncated and PRM all input-truncated -> vote (group A, index 1).
    q0 = "aime:syn:000"
    for key in ("v1", "prm"):
        for f in (5, 10, 30, 50):
            row = next(
                r for r in rows
                if r["question_id"] == q0 and r["verifier"] == key and r["fraction_pct"] == f
            )
            assert row["gate_fired"] is True
            assert row["fallback_to_vote"] is True
            assert row["selected_answer"] == f"g:{q0}:A"
            assert row["selected_candidate_id"] == f"main/{q0}/1"
    assert summary["summary"]["aime"]["5"]["verifiers"]["v1"]["fallback_verified_questions"] >= 1
    assert summary["summary"]["aime"]["5"]["verifiers"]["prm"]["fallback_verified_questions"] >= 1

    # Candidate-level V1/V2 rule on q1: index 3 and 5 tie at 100; earliest index 3 (group B) wins
    # even though group A has the earlier group-min index.
    row = next(
        r for r in rows
        if r["question_id"] == "aime:syn:001" and r["verifier"] == "v1" and r["fraction_pct"] == 10
    )
    assert row["gate_fired"] is True and row["fallback_to_vote"] is False
    assert row["selected_candidate_id"] == "main/aime:syn:001/3"
    assert row["selected_answer"] == "g:aime:syn:001:B"

    # Convention B on q2: truncated index 1 and unparseable index 3 have high scores but are
    # not selectable; parsed index 7 (group B, score 5) beats parsed index 2 (group A, score 1).
    row = next(
        r for r in rows
        if r["question_id"] == "aime:syn:002" and r["verifier"] == "orm_0.6b" and r["fraction_pct"] == 10
    )
    assert row["selected_candidate_id"] == "main/aime:syn:002/7"
    assert row["selected_answer"] == "g:aime:syn:002:B"

    # Non-verified questions do not fire the gate and select the vote.
    row = next(
        r for r in rows
        if r["question_id"] == "aime:syn:099" and r["verifier"] == "orm_0.6b" and r["fraction_pct"] == 5
    )
    assert row["gate_fired"] is False and row["fallback_to_vote"] is False
    assert row["selected_answer"] == "g:aime:syn:099:A"


def test_repeat_cohort_separate_and_caps(tmp_path):
    main = build_cohort(tmp_path, "main", 100, 50)
    repeat = build_cohort(tmp_path, "repeat", 25, 25, eligible_aime=10, eligible_olym=10)
    main_res = rhb.run_cohort(
        cohort="main", held_out_root=tmp_path, parse_map=main["parse_map"]
    )
    rep_res = rhb.run_cohort(
        cohort="repeat", held_out_root=tmp_path, parse_map=repeat["parse_map"]
    )
    assert len(rep_res["rows"]) == 50 * 5 * 4
    assert all(r["cohort"] == "repeat" for r in rep_res["rows"])
    assert all(r["selected_candidate_id"].startswith("repeat/") for r in rep_res["rows"])
    assert all(r["selected_candidate_id"].startswith("main/") for r in main_res["rows"])
    assert all(r["question_id"].startswith(("aime:syn", "olymmath-hard:SYN")) for r in rep_res["rows"])
    gate = rep_res["gate"]
    assert gate["per_benchmark"]["aime"]["Q_b"] == 25
    assert gate["per_benchmark"]["olymmath"]["Q_b"] == 25
    assert [gate["per_benchmark"]["aime"]["fractions"][str(f)]["m_b"] for f in rhb.FRACTIONS] == [2, 3, 8, 13]
    assert [gate["per_benchmark"]["olymmath"]["fractions"][str(f)]["m_b"] for f in rhb.FRACTIONS] == [2, 3, 8, 13]
    # 10 eligible -> verified 2/3/8/10.
    assert [gate["per_benchmark"]["aime"]["fractions"][str(f)]["verified_b"] for f in rhb.FRACTIONS] == [2, 3, 8, 10]


def test_forbidden_fields_are_refused(tmp_path):
    data = build_cohort(tmp_path, "main", 100, 50)
    qpath = tmp_path / "packets" / "main" / "questions.jsonl"
    rows = [json.loads(line) for line in qpath.read_text(encoding="utf8").splitlines() if line.strip()]
    rows[0]["reference_answer"] = "42"
    _write_jsonl(qpath, rows)
    with pytest.raises(SystemExit, match="forbidden fields"):
        rhb.run_cohort(
            cohort="main", held_out_root=tmp_path, parse_map=data["parse_map"]
        )


def test_reduced_local_scores_equal_full_predictions(tmp_path):
    """Scoring only gate-verified questions must produce identical blind predictions."""
    data = build_cohort(tmp_path, "main", 100, 50)
    full = rhb.run_cohort(
        cohort="main", held_out_root=tmp_path, parse_map=data["parse_map"]
    )
    verified = {}
    for bench in ("aime", "olymmath"):
        ids = set()
        for f in rhb.FRACTIONS:
            ids |= set(full["gate"]["per_benchmark"][bench]["fractions"][str(f)]["verified_ids"])
        verified[rhb.BENCH_TO_CORE[bench]] = ids
    for key in ("orm_0.6b", "orm_1.7b", "prm"):
        for core_bench in ("aime", "olymmath-hard"):
            directory = tmp_path / "local-scores" / "main" / f"{core_bench}-{LOCAL_SUFFIX[key]}"
            rows = [
                json.loads(line)
                for line in (directory / "scores.jsonl").read_text(encoding="utf8").splitlines()
                if line.strip()
            ]
            rows = [row for row in rows if row["question_id"] in verified[core_bench]]
            _write_jsonl(directory / "scores.jsonl", rows)
            manifest = json.loads((directory / "manifest.json").read_text(encoding="utf8"))
            manifest["questions"] = len({row["question_id"] for row in rows})
            manifest["candidates"] = len(rows)
            (directory / "manifest.json").write_text(
                json.dumps(manifest, indent=2) + "\n", encoding="utf8"
            )
    reduced = rhb.run_cohort(
        cohort="main", held_out_root=tmp_path, parse_map=data["parse_map"]
    )
    assert reduced["rows"] == full["rows"]
    assert reduced["summary"]["summary"] == full["summary"]["summary"]


def test_reduced_local_scores_equal_full_predictions(tmp_path):
    """Scoring only gate-verified questions must produce identical blind predictions."""
    data = build_cohort(tmp_path, "main", 100, 50)
    full = rhb.run_cohort(
        cohort="main", held_out_root=tmp_path, parse_map=data["parse_map"]
    )
    verified = {}
    for bench in ("aime", "olymmath"):
        ids = set()
        for f in rhb.FRACTIONS:
            ids |= set(full["gate"]["per_benchmark"][bench]["fractions"][str(f)]["verified_ids"])
        verified[rhb.BENCH_TO_CORE[bench]] = ids
    for key in ("orm_0.6b", "orm_1.7b", "prm"):
        for core_bench in ("aime", "olymmath-hard"):
            directory = tmp_path / "local-scores" / "main" / f"{core_bench}-{LOCAL_SUFFIX[key]}"
            rows = [
                json.loads(line)
                for line in (directory / "scores.jsonl").read_text(encoding="utf8").splitlines()
                if line.strip()
            ]
            rows = [row for row in rows if row["question_id"] in verified[core_bench]]
            _write_jsonl(directory / "scores.jsonl", rows)
            manifest = json.loads((directory / "manifest.json").read_text(encoding="utf8"))
            manifest["questions"] = len({row["question_id"] for row in rows})
            manifest["candidates"] = len(rows)
            (directory / "manifest.json").write_text(
                json.dumps(manifest, indent=2) + "\n", encoding="utf8"
            )
    reduced = rhb.run_cohort(
        cohort="main", held_out_root=tmp_path, parse_map=data["parse_map"]
    )
    assert reduced["rows"] == full["rows"]
    assert reduced["summary"]["summary"] == full["summary"]["summary"]
