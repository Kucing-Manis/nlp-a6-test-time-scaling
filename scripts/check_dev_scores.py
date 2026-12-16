"""Acceptance gate for extension phase 1: recompute the reference table from exported scores.

This is the **only** script allowed to read development correctness labels. It never writes a
scoring input: labels are joined to exported scores by ``candidate_id`` after the fact, and the
selection rules come from ``scripts/v3_combos_symbolic.py`` and ``scripts/v4_combos.py``
unchanged, so nothing here re-derives a rule or tunes a scorer.

    python scripts/check_dev_scores.py

Every row of the reference table in ``docs/extension-phase1-scoring-task.md`` section 6 must
match exactly. A one-question difference means the pipeline changed something it should not
have; the script exits non-zero so the run cannot be reported as passing.
"""

from __future__ import annotations

import argparse
import json
import sys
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

# Reference table, task document section 6. Scores are deterministic given the same model,
# dtype and candidates, so these are exact expectations, not tolerances.
AIME_EXPECTED = {
    "vote": {8: 45, 16: 45},
    "orm_0.6b": {8: 43, 16: 42},
    "orm_1.7b": {8: 45, 16: 44},
    "tie_0.6b": {8: 46, 16: 46},
    "tie_1.7b": {8: 47, 16: 45},
    "sum_0.6b": {8: 45, 16: 47},
    "sum_1.7b": {8: 47, 16: 47},
}
AIME_LABELS = {
    "vote": "majority vote",
    "orm_0.6b": "ORM 0.6B argmax",
    "orm_1.7b": "ORM 1.7B argmax",
    "tie_0.6b": "vote -> 0.6B tie-break",
    "tie_1.7b": "vote -> 1.7B tie-break",
    "sum_0.6b": "score sum, 0.6B",
    "sum_1.7b": "score sum, 1.7B",
}

OLYM_EXPECTED = {
    "vote": 4,
    "orm_0.6b": 4,
    "orm_1.7b": 4,
    "tie_0.6b": 5,
    "tie_1.7b": 5,
    "sum_0.6b": 5,
    "sum_1.7b": 5,
    "prm_mean": 5,
    "prm_last": 4,
    "prm_min": 2,
}
OLYM_LABELS = {
    "vote": "majority vote",
    "orm_0.6b": "ORM 0.6B argmax",
    "orm_1.7b": "ORM 1.7B argmax",
    "tie_0.6b": "vote -> 0.6B tie-break",
    "tie_1.7b": "vote -> 1.7B tie-break",
    "sum_0.6b": "score sum, 0.6B",
    "sum_1.7b": "score sum, 1.7B",
    "prm_mean": "PRM mean",
    "prm_last": "PRM last",
    "prm_min": "PRM min",
}

def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf8") as f:
        return [json.loads(line) for line in f if line.strip()]


def score_file(root: Path, name: str) -> Path:
    path = root / name / "scores.jsonl"
    if not path.exists():
        raise SystemExit(f"missing exported scores: {path}")
    return path


def orm_pool(eval_dir: str, tag: str, scores: Path, timeout: float) -> dict:
    pool = v3.parsed_groups(Path(eval_dir), tag, timeout)
    v3.attach_scores(pool, scores)
    return pool


def prm_pool(eval_dir: str, tag: str, scores: Path) -> dict:
    return v4.build_pool(Path(eval_dir), scores, tag)


def check_export(path: Path, verifier: str, benchmark: str) -> None:
    """Cheap integrity check on the exported file itself, before any label is read."""
    rows = read_jsonl(path)
    if not rows:
        raise SystemExit(f"{path} is empty")
    for row in rows:
        if row["verifier"] != verifier:
            raise SystemExit(f"{path}: row for {row['candidate_id']} has verifier {row['verifier']!r}")
        if row["benchmark"] != benchmark:
            raise SystemExit(f"{path}: row for {row['candidate_id']} has benchmark {row['benchmark']!r}")
        if row["status"] == "scored" and row["score"] is None:
            raise SystemExit(f"{path}: scored row without a score: {row['candidate_id']}")
        if row["status"] == "failed" and row["score"] is not None:
            raise SystemExit(f"{path}: failed row carrying a score: {row['candidate_id']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="artifacts/extension-scores")
    ap.add_argument("--aime-eval", default=AIME_EVAL)
    ap.add_argument("--olym-eval", default=OLYM_EVAL)
    ap.add_argument("--timeout", type=float, default=8.0)
    args = ap.parse_args()

    root = Path(args.root)
    aime = {
        "orm_0.6b": score_file(root, "dev-aime-orm-0.6b"),
        "orm_1.7b": score_file(root, "dev-aime-orm-1.7b"),
        "prm": score_file(root, "dev-aime-prm"),
    }
    olym = {
        "orm_0.6b": score_file(root, "dev-olymmath-orm-0.6b"),
        "orm_1.7b": score_file(root, "dev-olymmath-orm-1.7b"),
        "prm": score_file(root, "dev-olymmath-prm"),
    }
    for tag, files, bench in (("aime", aime, "aime"), ("olymmath", olym, "olymmath")):
        for key, path in files.items():
            check_export(path, "prm" if key == "prm" else "orm", bench)
        print(f"{tag}: score files present ({', '.join(sorted(files))})", flush=True)

    # --- AIME: 50 questions, N in {8, 16}
    pools = {
        "orm_0.6b": orm_pool(args.aime_eval, "aime", aime["orm_0.6b"], args.timeout),
        "orm_1.7b": orm_pool(args.aime_eval, "aime", aime["orm_1.7b"], args.timeout),
    }
    aime_sel = {}
    for n in (8, 16):
        r06 = v3.evaluate(pools["orm_0.6b"], n)
        r17 = v3.evaluate(pools["orm_1.7b"], n)
        aime_sel[n] = {
            "vote": r06["vote"],
            "orm_0.6b": r06["orm"],
            "orm_1.7b": r17["orm"],
            "tie_0.6b": r06["vote_then_orm"],
            "tie_1.7b": r17["vote_then_orm"],
            "sum_0.6b": r06["score_sum"],
            "sum_1.7b": r17["score_sum"],
            "oracle": r06["oracle"],
        }
        if r06["vote"] != r17["vote"]:
            raise SystemExit("vote differs between ORM pools; the pools are not identical")

    # --- OlymMATH: 10 questions, N=8
    olym_pools = {
        "orm_0.6b": orm_pool(args.olym_eval, "olym", olym["orm_0.6b"], args.timeout),
        "orm_1.7b": orm_pool(args.olym_eval, "olym", olym["orm_1.7b"], args.timeout),
    }
    o06 = v3.evaluate(olym_pools["orm_0.6b"], 8)
    o17 = v3.evaluate(olym_pools["orm_1.7b"], 8)
    prm_eval = v4.evaluate(prm_pool(args.olym_eval, "olym", olym["prm"]), 8)
    olym_sel = {
        "vote": o06["vote"],
        "orm_0.6b": o06["orm"],
        "orm_1.7b": o17["orm"],
        "tie_0.6b": o06["vote_then_orm"],
        "tie_1.7b": o17["vote_then_orm"],
        "sum_0.6b": o06["score_sum"],
        "sum_1.7b": o17["score_sum"],
        "prm_mean": prm_eval["prm_mean"],
        "prm_last": prm_eval["prm_last"],
        "prm_min": prm_eval["prm_min"],
    }

    failures = 0
    print("\nAIME - 50 questions, correct out of 50 "
          f"(oracle {aime_sel[8]['oracle']} at N=8, {aime_sel[16]['oracle']} at N=16)")
    print(f"{'rule':28s} {'N=8':>14s} {'N=16':>14s}   row")
    for key in AIME_EXPECTED:
        cells = []
        ok = True
        for n in (8, 16):
            got, want = aime_sel[n][key], AIME_EXPECTED[key][n]
            good = got == want
            ok = ok and good
            cells.append(f"{got}/{want} {'PASS' if good else 'FAIL'}")
        failures += 0 if ok else 1
        print(f"{AIME_LABELS[key]:28s} {cells[0]:>14s} {cells[1]:>14s}   {'PASS' if ok else 'FAIL'}")

    print("\nOlymMATH - 10 questions, N=8, correct out of 10")
    print(f"{'rule':28s} {'N=8':>14s}   row")
    for key in OLYM_EXPECTED:
        got, want = olym_sel[key], OLYM_EXPECTED[key]
        good = got == want
        failures += 0 if good else 1
        print(f"{OLYM_LABELS[key]:28s} {f'{got}/{want} ' + ('PASS' if good else 'FAIL'):>14s}"
              f"   {'PASS' if good else 'FAIL'}")

    print()
    if failures:
        print(f"RESULT: FAIL - {failures} row(s) differ from the reference table. "
              "Stop and diagnose; do not tune the scorer, segmentation or aggregation.")
        raise SystemExit(1)
    print("RESULT: PASS - every row reproduces the reference table exactly.")


if __name__ == "__main__":
    main()
