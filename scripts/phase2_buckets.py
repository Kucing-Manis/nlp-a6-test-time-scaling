r"""Phase 2 — structural buckets and the consistency gate frontier.

Offline, development data only. Nothing here generates, scores or downloads: every signal is
computed from the saved candidates, and a correctness label is joined by ``candidate_id`` only
*after* a decision has been made, to score it. Labels never build a signal, choose a threshold or
order anything.

    $env:PYTHONPATH = 'src'
    .\.venv\Scripts\python.exe scripts\phase2_buckets.py --n 8

Prints the three tables (structural buckets, equal-frequency control, gate frontier) per benchmark
and per verifier, writes the same numbers as ``phase2-buckets.json`` under ``--out``, then prints
the acceptance block from ``docs/extension-phase2-buckets-task.md`` section 6. Any FAIL exits
non-zero.

Revision 2 is additive and prints after those three tables: the prompted judges (V1/V2) enter the
same table on the 20 questions where they exist, and the gate becomes two-level (bucket filter, then
a cost cap inside the eligible set). Its numbers go to ``phase2-revision2.json`` so that
``phase2-buckets.json`` stays byte-identical to the first run.

The one question: before spending a verifier call, can the candidates alone tell us whether the
majority vote is trustworthy? No rule is tuned here; the gate threshold is a rank position, i.e.
chosen by cost.
"""

from __future__ import annotations

import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import v3_combos_symbolic as v3  # noqa: E402
import v4_combos as v4  # noqa: E402

AIME_EVAL = (
    "artifacts/pilot-runs/pilot-ac8fffa00b9f42cc9995e7dc398d02a4/"
    "evaluation-d7e58a4f40cf4e8d8df660488dc54400"
)
OLYM_EVAL = (
    "artifacts/pilot-runs/pilot-8498fa5f49ee4ff4b10a20151254a292/"
    "evaluation-df4c13ac303843baa99c98bf44757232"
)

# benchmark key -> evaluation directory, parse-cache tag, exported-score prefix, display name
BENCHMARKS = {
    "aime": {
        "eval": AIME_EVAL,
        "tag": "aime",
        "prefix": "dev-aime",
        "label": "AIME",
    },
    "olymmath": {
        "eval": OLYM_EVAL,
        "tag": "olym",
        "prefix": "dev-olymmath",
        "label": "OlymMATH",
    },
}

# (result key, verifier kind, score-directory suffix, display name)
VERIFIERS = [
    ("orm_0.6b", "orm", "orm-0.6b", "ORM 0.6B"),
    ("orm_1.7b", "orm", "orm-1.7b", "ORM 1.7B"),
    ("prm", "prm", "prm", "PRM min"),
]

# Structural buckets. Order is the reporting order; the conditions are exhaustive and disjoint
# when tested top to bottom.
BUCKETS = [
    ("unanimous", "p1 == 1"),
    ("tie", "n1 == n2"),
    ("near", "n1 - n2 == 1"),
    ("clear", "n1 - n2 >= 2"),
]

# Verify fractions for the gate frontier, in percent. Fixed by the task document.
FRACTIONS = (0, 30, 50, 70, 100)

N_BINS = 5

# Revision 2: the core owner's prompted judges, so pretrained and prompted sit in one table.
# (result key, display name, path)
PROMPTED = [
    ("v1", "V1 outcome", "artifacts/teammate-dev/development/scores/development/v1.jsonl"),
    ("v2", "V2 process", "artifacts/teammate-dev/development/scores/development/v2.jsonl"),
]

# Revision 2: the bucket filter of the two-level gate.
ALLOWED_BUCKETS = ("tie", "near")


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf8") as f:
        return [json.loads(line) for line in f if line.strip()]


# --------------------------------------------------------------------------------------------
# pools
# --------------------------------------------------------------------------------------------


def build_orm_pool(eval_dir: str, tag: str, scores: Path, timeout: float) -> dict:
    pool = v3.parsed_groups(Path(eval_dir), tag, timeout)
    v3.attach_scores(pool, scores)
    return pool


def build_prm_pool(eval_dir: str, tag: str, scores: Path) -> dict:
    return v4.build_pool(Path(eval_dir), scores, tag)


def verifier_field(kind: str) -> str:
    """The per-candidate column the verifier ranks on: ORM raw score, PRM step minimum."""
    return "score" if kind == "orm" else "min"


# --------------------------------------------------------------------------------------------
# signals and decisions
# --------------------------------------------------------------------------------------------


def is_parsed(group_key: object) -> bool:
    """``v3.parsed_groups`` labels an unparsed candidate ``bad:<candidate_id>``."""
    return not str(group_key).startswith("bad:")


def signals(sub: list[dict], n: int) -> dict:
    """Candidate-only signals for one question at a fixed N.

    ``p1`` divides by N, not by the number of rows present, so a candidate that fails to parse
    lowers ``p1`` and can never be voted for — it stays in the denominator as incorrect.
    """
    groups = v3.group(sub)
    sizes = sorted((len(g) for g in groups.values()), reverse=True)
    n1 = sizes[0]
    n2 = sizes[1] if len(sizes) > 1 else 0
    parsed = sum(1 for r in sub if is_parsed(r["group"]))
    return {
        "slots": len(sub),
        "n1": n1,
        "n2": n2,
        "k": len(groups),
        "p1": n1 / n,
        "margin": (n1 - n2) / n,
        "c": parsed / n,
    }


def bucket_of(sig: dict) -> str:
    if sig["p1"] == 1.0:
        return "unanimous"
    if sig["n1"] == sig["n2"]:
        return "tie"
    if sig["n1"] - sig["n2"] == 1:
        return "near"
    return "clear"


def group_value(g: list[dict], field: str) -> float | None:
    """Best candidate-level value inside a group; ``None`` when no member carries a score."""
    vals = [r[field] for r in g if r.get(field) is not None]
    return max(vals) if vals else None


def group_argmax(groups: dict, field: str) -> str | None:
    """Group with the highest best-member value, earliest index breaking ties.

    With ``field="score"`` this reproduces ``RULES["orm"]``; with ``field="min"`` it is the plan's
    primary V4 rule (step minimum) lifted from a candidate to its answer group, so that the
    verifier's answer is comparable with the vote's.
    """
    scored = {k: group_value(g, field) for k, g in groups.items()}
    scored = {k: v for k, v in scored.items() if v is not None}
    if not scored:
        return None
    return max(scored, key=lambda k: (scored[k], -v3.first_index(groups[k])))


def verifier_pick(groups: dict, kind: str) -> str | None:
    if kind == "orm":
        return v3.RULES["orm"](groups)
    return group_argmax(groups, "min")


def analyse(pool: dict, n: int, kind: str) -> list[dict]:
    """One record per question, with the candidate-only signals and both decisions scored."""
    field = verifier_field(kind)
    records = []
    for question_id in sorted(pool):
        sub = [r for r in pool[question_id] if r["index"] <= n]
        if len(sub) < n:
            # The pool cannot supply N slots for this question; it is not evaluable at this N.
            continue
        groups = v3.group(sub)
        sig = signals(sub, n)

        vote_key = v3.RULES["vote"](groups)
        vote_correct = v3.is_correct(groups[vote_key])

        pick_key = verifier_pick(groups, kind)
        available = pick_key is not None
        verifier_correct = v3.is_correct(groups[pick_key]) if available else vote_correct

        records.append({
            "question_id": question_id,
            "bucket": bucket_of(sig),
            **sig,
            "oracle": any(r["correct"] for r in sub),
            "vote_correct": vote_correct,
            "verifier_correct": verifier_correct,
            "verifier_available": available,
            "scored_slots": sum(1 for r in sub if r.get(field) is not None),
            "fix": verifier_correct and not vote_correct,
            "break": vote_correct and not verifier_correct,
        })
    return records


# --------------------------------------------------------------------------------------------
# revision 2 — prompted judges and the two-level gate
# --------------------------------------------------------------------------------------------


def load_prompted(path: Path) -> dict[str, list[dict]]:
    """One list of candidates per question for a prompted judge.

    A row is **usable** when the judge actually scored it: ``score_status == "scored"`` and a
    non-null ``raw_score``. Unusable rows stay in the list so they can be counted, but they are
    never selectable — the core's rule is "highest valid score wins", and a missing score is not
    a zero.
    """
    pool: dict[str, list[dict]] = {}
    for row in read_jsonl(path):
        usable = row.get("score_status") == "scored" and row.get("raw_score") is not None
        pool.setdefault(row["question_id"], []).append({
            "candidate_id": row["candidate_id"],
            "index": int(row["candidate_index"]),
            "raw": row.get("raw_score"),
            "usable": usable,
        })
    for rows in pool.values():
        rows.sort(key=lambda r: r["index"])
    return pool


def prompted_pick(rows: list[dict], n: int) -> str | None:
    """Candidate-level selection: largest raw score, earliest ``candidate_index`` on ties.

    Both prompted rules reduce to this. For V2 the exported ``raw_score`` already *is* the minimum
    step score, so it is not recomputed from ``steps`` and ``completeness_score`` is not folded in
    (that variant is secondary and out of scope).
    """
    candidates = [r for r in rows if r["index"] <= n and r["usable"]]
    if not candidates:
        return None
    return max(candidates, key=lambda r: (r["raw"], -r["index"]))["candidate_id"]


def two_level_table(records: list[dict], allowed: tuple[str, ...],
                    fractions: tuple[int, ...]) -> list[dict]:
    """Bucket filter, then a cost cap inside the eligible set.

    Eligible questions are those in ``allowed`` buckets; they are ordered by ``(p1, question_id)``
    exactly like the flat gate, and at most ``m = round(f * Q)`` of them are verified, where ``Q``
    is **every** question in the pool, not just the eligible ones. Fewer than ``m`` eligible means
    only those are verified, which is what makes the set saturate at 30% on AIME.
    """
    eligible = [r for r in records if r["bucket"] in allowed]
    ordered = sorted(eligible, key=lambda r: (r["p1"], r["question_id"]))
    q = len(records)
    rows = []
    for pct in fractions:
        m = round(Fraction(pct, 100) * q)
        verified = {r["question_id"] for r in ordered[:min(m, len(ordered))]}
        correct = 0
        for r in records:
            if r["question_id"] in verified and r["verifier_available"]:
                correct += int(r["verifier_correct"])
            else:
                correct += int(r["vote_correct"])
        rows.append({
            "fraction": pct,
            "verify": len(verified),
            "eligible": len(ordered),
            "correct": correct,
            "questions": q,
        })
    return rows


def build_revision2(all_pools: dict, results: dict, n: int, allowed: tuple[str, ...],
                    fractions: tuple[int, ...]) -> dict | None:
    """Assemble the revision-2 tables. Returns ``None`` when the prompted files are absent."""
    loaded: dict[str, dict[str, list[dict]]] = {}
    for key, _label, path in PROMPTED:
        p = Path(path)
        if not p.exists():
            return None
        loaded[key] = load_prompted(p)

    qids = set(loaded["v1"])
    if set(loaded["v2"]) != qids:
        raise SystemExit("V1 and V2 do not cover the same question set; refusing to tabulate")

    q_bench: dict[str, str] = {}
    for bench, pools in all_pools.items():
        for qid in pools["orm_0.6b"]:
            q_bench[qid] = bench
    missing = sorted(q for q in qids if q not in q_bench)
    if missing:
        raise SystemExit(f"prompted judges cover questions absent from the pools: {missing}")

    rec_by_q = {}
    for bench, per_verifier in results.items():
        for r in per_verifier["orm_0.6b"]:
            rec_by_q[r["question_id"]] = r

    # At an N the pools cannot supply, those questions are simply not evaluable; tabulate the
    # covered subset rather than failing, so ``--n 10`` keeps working before the pool exists.
    not_covered = sorted(q for q in qids if q not in rec_by_q)
    qids = {q for q in qids if q in rec_by_q}
    if not qids:
        return None

    labels = {bench: {r["candidate_id"]: r["correct"]
                      for rows in pools["orm_0.6b"].values() for r in rows}
              for bench, pools in all_pools.items()}

    rule_keys = (["vote"] + [k for k, _l, _p in PROMPTED] + [k for k, _k, _s, _l in VERIFIERS])
    labels_by_key = {"vote": "vote"}
    labels_by_key.update({k: l for k, l, _p in PROMPTED})
    labels_by_key.update({k: l for k, _k, _s, l in VERIFIERS})

    per_question: dict[str, list[dict]] = {k: [] for k in rule_keys}

    def add(key: str, qid: str, bench: str, base: dict,
            correct: bool, available: bool) -> None:
        per_question[key].append({
            "question_id": qid,
            "benchmark": bench,
            "bucket": base["bucket"],
            "p1": base["p1"],
            "vote_correct": base["vote_correct"],
            "correct": bool(correct),
            "available": available,
            "fix": bool(correct) and not base["vote_correct"],
            "break": base["vote_correct"] and not correct,
        })

    for qid in sorted(qids):
        bench = q_bench[qid]
        base = rec_by_q[qid]

        add("vote", qid, bench, base, base["vote_correct"], True)
        for key, _label, _path in PROMPTED:
            pick = prompted_pick(loaded[key][qid], n)
            # No usable score anywhere in the question: the judge is unselectable, so the vote
            # stands, exactly as an unavailable ORM/PRM pick falls back in ``analyse``.
            add(key, qid, bench, base,
                labels[bench][pick] if pick is not None else base["vote_correct"],
                pick is not None)
        for key, _kind, _suffix, _label in VERIFIERS:
            rec = next(x for x in results[bench][key] if x["question_id"] == qid)
            add(key, qid, bench, base, rec["verifier_correct"], rec["verifier_available"])

    def summarise(rows: list[dict]) -> dict:
        return {
            "questions": len(rows),
            "correct": sum(1 for r in rows if r["correct"]),
            "aime": sum(1 for r in rows if r["benchmark"] == "aime" and r["correct"]),
            "olymmath": sum(1 for r in rows if r["benchmark"] == "olymmath" and r["correct"]),
            "fixes": sum(1 for r in rows if r["fix"]),
            "breaks": sum(1 for r in rows if r["break"]),
            "aime_fixes": sum(1 for r in rows if r["benchmark"] == "aime" and r["fix"]),
            "aime_breaks": sum(1 for r in rows if r["benchmark"] == "aime" and r["break"]),
            "unavailable": sum(1 for r in rows if not r["available"]),
        }

    table = {k: summarise(per_question[k]) for k in rule_keys}

    usable = {}
    for key, _label, _path in PROMPTED:
        usable[key] = sum(1 for q in qids for r in loaded[key][q] if r["index"] <= n and r["usable"])
    for key, _kind, _suffix, _label in VERIFIERS:
        usable[key] = sum(1 for q in qids
                          for r in all_pools[q_bench[q]][key][q]
                          if r["index"] <= n and (r.get(verifier_field(_kind)) is not None))
    usable["vote"] = len(qids) * n

    buckets = []
    for bucket, _rule in BUCKETS:
        for key in rule_keys:
            rows = [r for r in per_question[key] if r["bucket"] == bucket]
            agg = summarise(rows)
            buckets.append({
                "bucket": bucket,
                "rule": key,
                "label": labels_by_key[key],
                "questions": agg["questions"],
                "vote": sum(1 for r in rows if r["vote_correct"]),
                "correct": agg["correct"],
                "fixes": agg["fixes"],
                "breaks": agg["breaks"],
                "oracle": None,  # filled from the pool below; oracle is a property of the bucket
            })

    # oracle per bucket comes from the pool, not from a rule
    oracle_by_bucket = {}
    for bucket, _rule in BUCKETS:
        qs = {r["question_id"] for r in per_question["vote"] if r["bucket"] == bucket}
        oracle_by_bucket[bucket] = sum(1 for q in qs if rec_by_q[q]["oracle"])
    for row in buckets:
        row["oracle"] = oracle_by_bucket[row["bucket"]]

    two_level = {}
    for bench in BENCHMARKS:
        two_level[bench] = {}
        for key, kind, _suffix, _label in VERIFIERS:
            rows = two_level_table(results[bench][key], allowed, fractions)
            flat = {r["fraction"]: r for r in frontier_table(results[bench][key])}
            for row in rows:
                f = flat.get(row["fraction"])
                row["flat_verify"] = f["verify"] if f else None
                row["flat_correct"] = f["correct"] if f else None
            two_level[bench][key] = {
                "eligible": len([r for r in results[bench][key] if r["bucket"] in allowed]),
                "vote_accuracy": sum(1 for r in results[bench][key] if r["vote_correct"]),
                "rows": rows,
            }

    excluded = sorted(q for q in all_pools["aime"]["orm_0.6b"] if q not in qids)
    return {
        "questions": len(qids),
        "composition": {b: sum(1 for q in qids if q_bench[q] == b) for b in BENCHMARKS},
        "question_ids": sorted(qids),
        "excluded_aime": excluded,
        "not_evaluable_at_this_n": not_covered,
        "n": n,
        "allowed_buckets": list(allowed),
        "fractions": list(fractions),
        "rules": [{"key": k, "label": labels_by_key[k], "usable_slots": usable[k],
                   **table[k]} for k in rule_keys],
        "buckets": buckets,
        "per_question": per_question,
        "two_level": two_level,
    }


# --------------------------------------------------------------------------------------------
# aggregations
# --------------------------------------------------------------------------------------------


def aggregate(records: list[dict], label: str) -> dict:
    return {
        "group": label,
        "questions": len(records),
        "vote_correct": sum(1 for r in records if r["vote_correct"]),
        "verifier_correct": sum(1 for r in records if r["verifier_correct"]),
        "fixes": sum(1 for r in records if r["fix"]),
        "breaks": sum(1 for r in records if r["break"]),
        "oracle": sum(1 for r in records if r["oracle"]),
        "question_ids": [r["question_id"] for r in records],
    }


def rank_order(records: list[dict]) -> list[dict]:
    """Gate ordering: ``p1`` ascending, ``question_id`` breaking ties inside a value."""
    return sorted(records, key=lambda r: (r["p1"], r["question_id"]))


def bucket_table(records: list[dict]) -> list[dict]:
    rows = []
    for name, _rule in BUCKETS:
        rows.append(aggregate([r for r in records if r["bucket"] == name], name))
    return rows


def bin_table(records: list[dict]) -> list[dict]:
    ordered = rank_order(records)
    q = len(ordered)
    rows = []
    for i in range(N_BINS):
        lo = (i * q) // N_BINS
        hi = ((i + 1) * q) // N_BINS
        chunk = ordered[lo:hi]
        row = aggregate(chunk, f"bin{i + 1}")
        row["p1_min"] = min((r["p1"] for r in chunk), default=None)
        row["p1_max"] = max((r["p1"] for r in chunk), default=None)
        rows.append(row)
    return rows


def frontier_table(records: list[dict]) -> list[dict]:
    """Rank-based gate: verify the first ``m = round(f * Q)`` questions by ``(p1, question_id)``.

    Rank position rather than a strict ``p1 < g`` cut, because ``p1`` repeats heavily (at N=8 it
    takes eight values) and a value threshold would not land on the nominal fraction. The sets are
    nested, so one pass yields every fraction, and ``g`` is reported as the largest verified ``p1``.
    """
    ordered = rank_order(records)
    q = len(ordered)
    rows = []
    for pct in FRACTIONS:
        m = round(Fraction(pct, 100) * q)
        verified = ordered[:m]
        correct = 0
        for i, r in enumerate(ordered):
            if i < m and r["verifier_available"]:
                correct += int(r["verifier_correct"])
            else:
                correct += int(r["vote_correct"])
        slots = sum(r["slots"] for r in verified)
        scored = sum(r["scored_slots"] for r in verified)
        rows.append({
            "fraction": pct,
            "verify": m,
            "implied_g": max((r["p1"] for r in verified), default=None),
            "coverage": (scored / slots) if slots else None,
            "correct": correct,
            "questions": q,
        })
    return rows


# --------------------------------------------------------------------------------------------
# printing
# --------------------------------------------------------------------------------------------


def ratio(correct: int, total: int) -> str:
    return f"{correct}/{total}"


def print_table_a(label: str, name: str, rows: list[dict], q: int) -> None:
    print(f"### A. Structural buckets — {label} ({name})")
    print()
    print("| bucket | condition | questions | vote | verifier | fixes | breaks | oracle |")
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    for (bucket, rule), row in zip(BUCKETS, rows):
        k = row["questions"]
        print(f"| {bucket} | `{rule}` | {k} | {ratio(row['vote_correct'], k)} "
              f"| {ratio(row['verifier_correct'], k)} | {row['fixes']} | {row['breaks']} "
              f"| {ratio(row['oracle'], k)} |")
    total = sum(r["questions"] for r in rows)
    vote = sum(r["vote_correct"] for r in rows)
    ver = sum(r["verifier_correct"] for r in rows)
    fixes = sum(r["fixes"] for r in rows)
    breaks = sum(r["breaks"] for r in rows)
    oracle = sum(r["oracle"] for r in rows)
    print(f"| **total** | | **{total}** | **{ratio(vote, q)}** | **{ratio(ver, q)}** "
          f"| **{fixes}** | **{breaks}** | **{ratio(oracle, q)}** |")
    print()


def print_table_b(label: str, name: str, rows: list[dict], q: int) -> None:
    print(f"### B. Equal-frequency control — {label} ({name})")
    print()
    print("| bin | p1 range | questions | vote | verifier | fixes | breaks | oracle |")
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    for row in rows:
        lo, hi = row["p1_min"], row["p1_max"]
        span = "—" if lo is None else f"{lo:.3f}–{hi:.3f}"
        k = row["questions"]
        print(f"| {row['group']} | {span} | {k} "
              f"| {ratio(row['vote_correct'], k)} | {ratio(row['verifier_correct'], k)} "
              f"| {row['fixes']} | {row['breaks']} | {ratio(row['oracle'], k)} |")
    print()


def print_table_c(label: str, name: str, rows: list[dict], vote_correct: int, q: int) -> None:
    print(f"### C. Gate frontier — {label} ({name})")
    print()
    print("| verify | m | implied g | coverage | accuracy | vs vote |")
    print("|---|---:|---:|---:|---:|---:|")
    for row in rows:
        g = "—" if row["implied_g"] is None else f"{row['implied_g']:.3f}"
        cov = "—" if row["coverage"] is None else f"{row['coverage'] * 100:.0f}%"
        delta = row["correct"] - vote_correct
        print(f"| {row['fraction']}% | {row['verify']} | {g} | {cov} "
              f"| {ratio(row['correct'], q)} | {delta:+d} |")
    print()


def print_id_list(ids: list[str], per_line: int = 5) -> None:
    for i in range(0, len(ids), per_line):
        print("  " + ", ".join(f"`{q}`" for q in ids[i:i + per_line]))
    print()


def print_revision2(data: dict, bench_labels: dict) -> None:
    n = data["n"]
    comp = data["composition"]
    print("## Revision 2 — prompted judges in the same table, and the two-level gate")
    print()
    print(f"### D1. Question set — {data['questions']} questions "
          f"({comp['aime']} {bench_labels['aime']} + {comp['olymmath']} "
          f"{bench_labels['olymmath']}), N={n}")
    print()
    print("The prompted judges exist on these questions only. Every number below is on this set,")
    print(f"not on the {comp['aime'] + len(data['excluded_aime'])}-question pool.")
    print()
    print(f"{bench_labels['aime']} ({comp['aime']}):")
    print_id_list([q for q in data["question_ids"] if q.startswith("aime:")])
    print(f"{bench_labels['olymmath']} ({comp['olymmath']}):")
    print_id_list([q for q in data["question_ids"] if not q.startswith("aime:")])
    print(f"{bench_labels['aime']} questions in the pool but outside this set "
          f"({len(data['excluded_aime'])}):")
    print_id_list(data["excluded_aime"])
    print(f"### D2. Accuracy on those {data['questions']} questions")
    print()
    if data.get("not_evaluable_at_this_n"):
        print(f"{len(data['not_evaluable_at_this_n'])} question(s) are not evaluable at N={n} and")
        print("are left out of this table; the pool must be extended before they count.")
        print()
    print(f"| rule | usable slots | AIME | OlymMATH | all {data['questions']} | fixes | breaks |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    qa, qo = comp["aime"], comp["olymmath"]
    for row in data["rules"]:
        print(f"| {row['label']} | {row['usable_slots']} | {ratio(row['aime'], qa)} "
              f"| {ratio(row['olymmath'], qo)} | {ratio(row['correct'], data['questions'])} "
              f"| {row['fixes']} | {row['breaks']} |")
    print()
    print("Fixes and breaks are against the vote on the same questions. A candidate the judge did")
    print("not score is unselectable, never zero.")
    print()
    print(f"### D3. Structural buckets on those {data['questions']} questions")
    print()
    print("| bucket | rule | questions | vote | correct | fixes | breaks | oracle |")
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    for bucket, _rule in BUCKETS:
        rows = [b for b in data["buckets"] if b["bucket"] == bucket]
        for b in rows:
            k = b["questions"]
            print(f"| {bucket} | {b['label']} | {k} | {ratio(b['vote'], k)} "
                  f"| {ratio(b['correct'], k)} | {b['fixes']} | {b['breaks']} "
                  f"| {ratio(b['oracle'], k)} |")
    print()
    print("| total | rule | questions | vote | correct | fixes | breaks | oracle |")
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    oracle_total = sum(b["oracle"] for b in data["buckets"] if b["rule"] == "vote")
    for row in data["rules"]:
        k = data["questions"]
        vote_total = row["correct"] - row["fixes"] + row["breaks"]
        print(f"| **total** | {row['label']} | **{k}** "
              f"| **{ratio(vote_total, k)}** "
              f"| **{ratio(row['correct'], k)}** | **{row['fixes']}** | **{row['breaks']}** "
              f"| **{ratio(oracle_total, k)}** |")
    print()
    print(f"### E. Two-level gate vs the flat rank gate (filter: {', '.join(data['allowed_buckets'])})")
    print()
    print("The flat gate verifies the first `m = round(f · Q)` questions by `(p1, question_id)`;")
    print("the two-level gate restricts to the allowed buckets first and then spends at most `m`")
    print("calls inside them. `Q` is every question in the pool, so the eligible set saturates.")
    print()
    for bench in BENCHMARKS:
        block = data["two_level"][bench]
        label = bench_labels[bench]
        q = next(iter(block.values()))["rows"][0]["questions"]
        print(f"**{label}** — {q} questions, vote {block['orm_0.6b']['vote_accuracy']}/{q}, "
              f"eligible {block['orm_0.6b']['eligible']} "
              f"({', '.join(data['allowed_buckets'])})")
        print()
        print("| verifier | verify % | flat m | flat acc | flat Δ | 2-level m | 2-level acc "
              "| 2-level Δ |")
        print("|---|---:|---:|---:|---:|---:|---:|---:|")
        vote = block["orm_0.6b"]["vote_accuracy"]
        for key, _kind, _suffix, vlabel in VERIFIERS:
            for row in block[key]["rows"]:
                fm = "—" if row["flat_verify"] is None else str(row["flat_verify"])
                fa = "—" if row["flat_correct"] is None else ratio(row["flat_correct"], q)
                fd = "—" if row["flat_correct"] is None else f"{row['flat_correct'] - vote:+d}"
                print(f"| {vlabel} | {row['fraction']}% | {fm} | {fa} | {fd} "
                      f"| {row['verify']} | {ratio(row['correct'], q)} "
                      f"| {row['correct'] - vote:+d} |")
        print()


# --------------------------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--n", type=int, default=8,
                    help="fixed slot budget per question (default 8: the frozen development pools)")
    ap.add_argument("--out", default="artifacts/extension-scores/phase2",
                    help="directory for the JSON deliverable")
    ap.add_argument("--root", default="artifacts/extension-scores",
                    help="root of the exported per-candidate scores")
    ap.add_argument("--timeout", type=float, default=8.0,
                    help="parse timeout passed to the shared parse cache (unused when cached)")
    ap.add_argument("--allowed-buckets", default=",".join(ALLOWED_BUCKETS),
                    help="buckets the two-level gate may verify (default: tie,near)")
    ap.add_argument("--fractions", default=",".join(str(f) for f in FRACTIONS),
                    help="verify fractions in percent for the two-level gate")
    ap.add_argument("--eval-dir", action="append", metavar="KEY=PATH",
                    help="override a benchmark's label directory (repeatable; default: the frozen N=8 pools)")
    ap.add_argument("--tag", action="append", metavar="KEY=TAG",
                    help="override a benchmark's parse-cache tag (repeatable)")
    ap.add_argument("--pool-prefix", action="append", metavar="KEY=PREFIX",
                    help="override a benchmark's exported-score directory prefix (repeatable)")
    ap.add_argument("--skip-revision2", action="store_true",
                    help="do not compute the 20-question revision-2 table (used when N != 8, where the "
                         "prompted files no longer describe the pool)")
    args = ap.parse_args()

    n = args.n
    root = Path(args.root)
    if n < 1:
        raise SystemExit("--n must be at least 1")

    def pairs(values, flag):
        out = {}
        for item in values or []:
            key, sep, value = item.partition("=")
            if not sep or key not in BENCHMARKS or not value:
                raise SystemExit(f"{flag} expects KEY=VALUE with KEY in {sorted(BENCHMARKS)}: {item!r}")
            out[key] = value
        return out

    eval_dirs, tags, prefixes = pairs(args.eval_dir, "--eval-dir"), pairs(args.tag, "--tag"), \
        pairs(args.pool_prefix, "--pool-prefix")
    benchmarks = {}
    for bench, meta in BENCHMARKS.items():
        meta = dict(meta)
        meta["eval"] = eval_dirs.get(bench, meta["eval"])
        meta["tag"] = tags.get(bench, meta["tag"])
        meta["prefix"] = prefixes.get(bench, meta["prefix"])
        benchmarks[bench] = meta

    allowed = tuple(b.strip() for b in args.allowed_buckets.split(",") if b.strip())
    unknown = [b for b in allowed if b not in {name for name, _r in BUCKETS}]
    if unknown:
        raise SystemExit(f"unknown bucket(s) in --allowed-buckets: {unknown}")
    fractions = tuple(int(f) for f in args.fractions.split(",") if f.strip())

    results: dict[str, dict] = {}
    skipped_counts: dict[str, int] = {}
    all_pools: dict[str, dict] = {}
    for bench, meta in benchmarks.items():
        print(f"loading {bench}", flush=True)
        pools = {}
        for key, kind, suffix, _label in VERIFIERS:
            scores = root / f"{meta['prefix']}-{suffix}" / "scores.jsonl"
            if not scores.exists():
                raise SystemExit(f"missing exported scores: {scores}")
            if kind == "orm":
                pools[key] = build_orm_pool(meta["eval"], meta["tag"], scores, args.timeout)
            else:
                pools[key] = build_prm_pool(meta["eval"], meta["tag"], scores)

        per_verifier = {}
        skipped = 0
        reference = None
        for key, kind, _suffix, _label in VERIFIERS:
            records = analyse(pools[key], n, kind)
            skipped = len(pools[key]) - len(records)
            # Signals and the vote are verifier-independent; if they disagree the pools are not
            # the same candidate set and nothing below can be trusted.
            fingerprint = [(r["question_id"], r["n1"], r["n2"], r["p1"], r["c"], r["vote_correct"])
                           for r in records]
            if reference is None:
                reference = fingerprint
            elif fingerprint != reference:
                raise SystemExit(f"{bench}: signals or vote differ between verifier pools")
            per_verifier[key] = records

        results[bench] = per_verifier
        skipped_counts[bench] = skipped
        all_pools[bench] = pools

    # ---------------------------------------------------------------- tables
    json_out: dict[str, dict] = {}
    for bench, meta in benchmarks.items():
        per_verifier = results[bench]
        any_records = next(iter(per_verifier.values()))
        q = len(any_records)
        oracle = sum(1 for r in any_records if r["oracle"])
        print()
        if skipped_counts[bench]:
            print(f"{skipped_counts[bench]} question(s) in this pool have fewer than {n} slots and "
                  f"are not evaluable at N={n}.")
            print()
        print(f"## {meta['label']} — {q} questions, N={n}, oracle {ratio(oracle, q)}")
        print()
        if q == 0:
            print(f"No question has {n} slots in this pool at N={n}; nothing to report.")
            print()
            json_out[bench] = {"questions": 0, "n": n,
                               "skipped_fewer_slots": skipped_counts[bench], "verifiers": {}}
            continue

        json_out[bench] = {
            "questions": q,
            "n": n,
            "skipped_fewer_slots": skipped_counts[bench],
            "oracle": oracle,
            "signals": [{k: r[k] for k in
                         ("question_id", "bucket", "slots", "n1", "n2", "p1", "margin", "c", "k",
                          "oracle", "vote_correct")}
                        for r in any_records],
            "verifiers": {},
        }

        for key, kind, _suffix, label in VERIFIERS:
            records = per_verifier[key]
            vote_correct = sum(1 for r in records if r["vote_correct"])
            verifier_correct = sum(1 for r in records if r["verifier_correct"])
            available = sum(1 for r in records if r["verifier_available"])
            buckets = bucket_table(records)
            bins = bin_table(records)
            frontier = frontier_table(records)

            print(f"### {label} — verifier-only {ratio(verifier_correct, q)}, "
                  f"vote {ratio(vote_correct, q)}, "
                  f"scored {available}/{q} questions")
            print()
            print_table_a(label, meta["label"], buckets, q)
            print_table_b(label, meta["label"], bins, q)
            print_table_c(label, meta["label"], frontier, vote_correct, q)

            json_out[bench]["verifiers"][key] = {
                "verifier": kind,
                "label": label,
                "field": verifier_field(kind),
                "verifier_only_accuracy": verifier_correct,
                "vote_accuracy": vote_correct,
                "questions_with_score": available,
                "per_question": [
                    {k: r[k] for k in
                     ("question_id", "bucket", "p1", "n1", "n2", "c", "k", "oracle",
                      "vote_correct", "verifier_correct", "verifier_available", "fix", "break")}
                    for r in records
                ],
                "buckets": buckets,
                "bins": bins,
                "frontier": frontier,
            }

    # ---------------------------------------------------------------- write
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "phase2-buckets.json"
    payload = {
        "script": "scripts/phase2_buckets.py",
        "n": n,
        "fractions": list(FRACTIONS),
        "buckets": [b for b, _ in BUCKETS],
        "benchmarks": json_out,
    }
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    print(f"wrote {out_path}")
    print()

    # ---------------------------------------------------------------- revision 2
    # The phase-2-buckets.json file above is deliberately left byte-identical to the first run:
    # revision 2 is additive, and its numbers go to a second file so the earlier research log
    # still describes the file it cites.
    rev2 = None if args.skip_revision2 else build_revision2(all_pools, results, n, allowed, fractions)
    if rev2 is None:
        print("## Revision 2 — skipped")
        print()
        print("The prompted judge files are not present, so the 20-question table and the")
        print("two-level gate are not computed and no revision-2 acceptance row is asserted.")
        print()
    else:
        bench_labels = {b: m["label"] for b, m in benchmarks.items()}
        print_revision2(rev2, bench_labels)
        rev2_path = out_dir / "phase2-revision2.json"
        rev2_path.write_text(
            json.dumps({"script": "scripts/phase2_buckets.py", "revision": 2, **rev2},
                       indent=2, ensure_ascii=False) + "\n",
            encoding="utf8")
        print(f"wrote {rev2_path}")
        print()

    # ---------------------------------------------------------------- acceptance
    if n != 8:
        print("## Acceptance — skipped")
        print()
        print(f"The acceptance table in docs/extension-phase2-buckets-task.md is stated at N=8; "
              f"this run used N={n}. Nothing is asserted and no exit code follows from it. The "
              f"pool must be regenerated at N={n} before those rows have a meaning.")
        print()
        return

    failures = check_acceptance(json_out, n, rev2)
    if failures:
        print(f"RESULT: FAIL - {failures} acceptance row(s) differ from the phase-1 table. "
              "Stop and diagnose; do not retune the grouping, the buckets or the aggregation.")
        raise SystemExit(1)
    print("RESULT: PASS - every acceptance row reproduces the reference tables exactly.")


def check_acceptance(data: dict, n: int, rev2: dict | None = None) -> int:
    """Acceptance table from the task document, section 6.

    These are checks that this script agrees with the already-accepted phase-1 pipeline and with
    the revision-2 expectations, not new targets. Every row is exact: a one-question difference
    means the pipeline changed.
    """
    def bench(name: str) -> dict:
        return data.get(name) or {"questions": 0, "verifiers": {}}

    def ver(bench_name: str, key: str) -> dict:
        return bench(bench_name)["verifiers"].get(key) or {}

    def q_of(bench_name: str) -> int:
        return bench(bench_name).get("questions", 0)

    aime_q, olym_q = q_of("aime"), q_of("olymmath")
    aime_vote = ver("aime", "orm_0.6b").get("vote_accuracy")
    olym_vote = ver("olymmath", "orm_0.6b").get("vote_accuracy")

    rows: list[tuple[str, object, object]] = []

    # accuracy rows
    rows.append((f"AIME N={n}, vote accuracy",
                 aime_vote, 45))
    rows.append((f"AIME N={n}, ORM 0.6B verifier-only",
                 ver("aime", "orm_0.6b").get("verifier_only_accuracy"), 43))
    rows.append((f"AIME N={n}, ORM 1.7B verifier-only",
                 ver("aime", "orm_1.7b").get("verifier_only_accuracy"), 45))
    rows.append((f"OlymMATH N={n}, vote accuracy",
                 olym_vote, 4))
    rows.append((f"OlymMATH N={n}, ORM 0.6B verifier-only",
                 ver("olymmath", "orm_0.6b").get("verifier_only_accuracy"), 4))
    rows.append((f"OlymMATH N={n}, ORM 1.7B verifier-only",
                 ver("olymmath", "orm_1.7b").get("verifier_only_accuracy"), 4))
    rows.append((f"OlymMATH N={n}, PRM min verifier-only",
                 ver("olymmath", "prm").get("verifier_only_accuracy"), 2))

    # bucket counts sum
    rows.append(("bucket question counts sum (AIME)", aime_q, 50))
    rows.append(("bucket question counts sum (OlymMATH)", olym_q, 10))
    for bench_name, want in (("aime", [10, 10, 10, 10, 10]), ("olymmath", [2, 2, 2, 2, 2])):
        rows.append((f"equal-frequency bin counts ({BENCHMARKS[bench_name]['label']})",
                     [r["questions"] for r in ver(bench_name, "orm_0.6b").get("bins", [])], want))
    for bench_name, want in (("aime", [0, 15, 25, 35, 50]), ("olymmath", [0, 3, 5, 7, 10])):
        rows.append((f"frontier verify counts ({BENCHMARKS[bench_name]['label']})",
                     [r["verify"] for r in ver(bench_name, "orm_0.6b").get("frontier", [])], want))

    # frontier endpoints
    keys = [k for k, _kind, _s, _l in VERIFIERS]
    for bench_name in ("aime", "olymmath"):
        label = BENCHMARKS[bench_name]["label"]

        def endpoint(key: str, i: int) -> object:
            rows_ = ver(bench_name, key).get("frontier") or []
            return rows_[i].get("correct") if len(rows_) > i else None

        rows.append((f"frontier at 0% equals the vote ({label})",
                     [endpoint(k, 0) for k in keys],
                     [ver(bench_name, k).get("vote_accuracy") for k in keys]))
        rows.append((f"frontier at 100% equals verifier-only ({label})",
                     [endpoint(k, -1) for k in keys],
                     [ver(bench_name, k).get("verifier_only_accuracy") for k in keys]))

    # ---- revision-2 rows: the 20-question table and the two-level gate
    if rev2 is not None:
        rules = {r["key"]: r for r in rev2["rules"]}
        comp = rev2["composition"]

        rows.append(("20-question set size", rev2["questions"], 20))
        rows.append(("20-question set composition (AIME, OlymMATH)",
                     [comp["aime"], comp["olymmath"]], [10, 10]))
        rows.append(("vote on the 20", rules["vote"]["correct"], 14))
        rows.append(("V1 on the 20", rules["v1"]["correct"], 16))
        rows.append(("V2 on the 20", rules["v2"]["correct"], 16))
        rows.append(("ORM 0.6B / 1.7B / PRM on the 20",
                     [rules["orm_0.6b"]["correct"], rules["orm_1.7b"]["correct"],
                      rules["prm"]["correct"]], [14, 14, 12]))
        rows.append(("V1 fixes / breaks on the 20",
                     [rules["v1"]["fixes"], rules["v1"]["breaks"]], [3, 1]))
        rows.append(("V2 fixes / breaks on the 20",
                     [rules["v2"]["fixes"], rules["v2"]["breaks"]], [2, 0]))
        rows.append(("ORM 0.6B fixes / breaks on the 20",
                     [rules["orm_0.6b"]["fixes"], rules["orm_0.6b"]["breaks"]], [2, 2]))
        rows.append(("ORM 1.7B fixes / breaks on the 20",
                     [rules["orm_1.7b"]["fixes"], rules["orm_1.7b"]["breaks"]], [1, 1]))
        rows.append(("PRM fixes / breaks on the 20",
                     [rules["prm"]["fixes"], rules["prm"]["breaks"]], [0, 2]))

        aime_rules = [rules[k]["aime"] for k in ("vote", "v1", "v2", "orm_0.6b", "orm_1.7b", "prm")]
        aime_fb = [v for k in ("v1", "v2", "orm_0.6b", "orm_1.7b", "prm")
                   for v in (rules[k]["aime_fixes"], rules[k]["aime_breaks"])]
        rows.append(("AIME half of the 20: vote and all five verifiers",
                     aime_rules, [10] * 6))
        rows.append(("AIME half of the 20: fixes and breaks, all zero", aime_fb, [0] * 10))

        for bench_name in ("aime", "olymmath"):
            block = rev2["two_level"][bench_name]
            label = BENCHMARKS[bench_name]["label"]
            gate_rows = {k: block[k]["rows"] for k in ("orm_0.6b", "orm_1.7b", "prm")}
            eligible_want = 9 if bench_name == "aime" else 3
            late = [r for r in gate_rows["orm_0.6b"] if r["fraction"] >= 30]
            rows.append((f"two-level gate, {label} eligible set at f>=30%",
                         [r["verify"] for r in late], [eligible_want] * len(late)))
            for key in ("orm_0.6b", "orm_1.7b", "prm"):
                want_acc = {"aime": {"orm_0.6b": 45, "orm_1.7b": 46, "prm": 43},
                            "olymmath": {"orm_0.6b": 5, "orm_1.7b": 5, "prm": 4}}[bench_name][key]
                key_late = [r for r in gate_rows[key] if r["fraction"] >= 30]
                rows.append((f"two-level gate, {label} accuracy "
                             f"({dict((k, l) for k, _k, _s, l in VERIFIERS)[key]}) at f>=30%",
                             [r["correct"] for r in key_late], [want_acc] * len(key_late)))
            at0 = [r["correct"] for r in gate_rows["orm_0.6b"] if r["fraction"] == 0]
            zero = {"aime": 45, "olymmath": 4}[bench_name]
            rows.append((f"two-level gate, {label} accuracy at 0%",
                         at0, [zero] * len(at0)))

    print("## Acceptance — agreement with the accepted phase-1 pipeline")
    print()
    print("| check | got | expected | result |")
    print("|---|---|---|---|")
    failures = 0
    for label, got, want in rows:
        ok = got == want
        failures += 0 if ok else 1
        print(f"| {label} | {_show(got)} | {_show(want)} | {'PASS' if ok else 'FAIL'} |")
    print()
    print("AIME PRM has no accepted phase-1 reference row: those numbers are exploratory.")
    print()
    return failures


def _show(value: object) -> str:
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return "—" if value is None else str(value)


if __name__ == "__main__":
    main()
