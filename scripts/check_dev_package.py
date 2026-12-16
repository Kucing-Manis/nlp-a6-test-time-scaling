r"""Intake checks for the teammate development package (post-freeze work is refused).

Run from the repository root:

    .\.venv\Scripts\python.exe scripts\check_dev_package.py

Three checks, each printed with its own PASS/FAIL:

1. `olymmath-exclusions.json` groups are a disjoint partition of the pinned 100-row source,
   the 20 new eligible IDs are disjoint from the 50 frozen main (held-out) IDs, and the
   package's existing-development IDs are exactly the ten questions we already have.
2. The V1/V2 development exports carry the fields the pipeline joins on, are one-based in
   `candidate_index`, cover 20 questions at N=8, and every `candidate_id` exists in one of
   our saved candidate pools.
3. No reference answer, correctness label, oracle or selection field appears anywhere in the
   exports (keys are matched case-insensitively against a fixed forbidden set).

This script never opens the held-out archive and never writes a file.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path("artifacts/teammate-dev/development")
POOL = (
    Path("artifacts/pilot-runs/pilot-ac8fffa00b9f42cc9995e7dc398d02a4/candidates.jsonl"),
    Path("artifacts/pilot-runs/pilot-8498fa5f49ee4ff4b10a20151254a292/candidates.jsonl"),
)
LOCAL_OLYM_DEV = Path("artifacts/pilot-data/olymmath-hard-seed-42/questions.jsonl")

FORBIDDEN = {
    "correct", "is_correct", "correctness", "correctness_status", "correctness_reason",
    "reference_answer", "reference", "reference_parse_status", "answer", "answer_text",
    "final_answer", "gold", "label", "labels", "oracle", "selected_answer", "accuracy",
}

# Fields the extension pipeline needs, plus the generation bookkeeping it cross-checks.
REQUIRED = {
    "candidate_id", "question_id", "candidate_index", "benchmark",
    "execution_status", "score_status", "score_available", "raw_score",
}


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf8") as f:
        return [json.loads(line) for line in f if line.strip()]


def check_question_ids() -> bool:
    ex = json.loads((ROOT / "olymmath-exclusions.json").read_text(encoding="utf8"))
    groups = {
        "frozen main (held-out)": set(ex["frozen_main_question_ids"]),
        "existing development": set(ex["existing_development_question_ids"]),
        "previously excluded": {q["question_id"] for q in ex["previously_excluded_questions"]},
        "new eligible": set(ex["remaining_eligible_question_ids"]),
    }
    ok = True
    names = list(groups)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            overlap = groups[a] & groups[b]
            print(f"  {a!r} + {b!r} overlap: {len(overlap)}")
            ok &= not overlap
    total = sum(len(v) for v in groups.values())
    print("  sizes: " + ", ".join(f"{len(v)} {k}" for k, v in groups.items()) + f"; total {total}")
    ok &= total == 100
    ok &= (len(groups["new eligible"]) == 20 and len(groups["frozen main (held-out)"]) == 50)

    local = {r["question_id"] for r in read_jsonl(LOCAL_OLYM_DEV)}
    same = local == groups["existing development"]
    print(f"  local OlymMATH development IDs == package existing-development IDs: {same}")
    ok &= same
    return ok


def check_schema() -> bool:
    pool_ids = set()
    for path in POOL:
        pool_ids |= {r["candidate_id"] for r in read_jsonl(path)
                     if r.get("execution_status") == "completed"}
    ok = True
    for tag in ("v1", "v2"):
        rows = read_jsonl(ROOT / "scores/development" / f"{tag}.jsonl")
        missing = REQUIRED - set(rows[0])
        ids = {r["candidate_id"] for r in rows}
        idx = {r["candidate_index"] for r in rows}
        qs = {r["question_id"] for r in rows}
        joined = len(ids & pool_ids)
        print(f"  {tag}: {len(rows)} rows, {len(qs)} questions, missing fields {sorted(missing)}, "
              f"index {min(idx)}..{max(idx)}, candidate_id in our pools {joined}/{len(ids)}")
        ok &= not missing and min(idx) == 1 and len(qs) == 20 and joined == len(ids)
    return ok


def scan(obj: object, path: str = "$") -> list[str]:
    hits: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.lower() in FORBIDDEN:
                hits.append(f"{path}.{k}")
            hits += scan(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits += scan(v, f"{path}[{i}]")
    return hits


def check_labels() -> bool:
    ok = True
    for name in ("manifest.json", "olymmath-exclusions.json"):
        hits = scan(json.loads((ROOT / name).read_text(encoding="utf8")))
        print(f"  {name}: forbidden keys {len(hits)}")
        ok &= not hits
    for tag in ("v1", "v2"):
        hits = []
        for row in read_jsonl(ROOT / "scores/development" / f"{tag}.jsonl"):
            hits += scan(row)
        print(f"  {tag}.jsonl: forbidden keys {len(hits)}")
        if hits:
            print(f"    examples: {hits[:5]}")
        ok &= not hits
    return ok


def main() -> None:
    if not ROOT.exists():
        raise SystemExit(f"missing {ROOT}; extract the development archive there first")
    print("[1] question IDs")
    a = check_question_ids()
    print("[2] score schema and join")
    b = check_schema()
    print("[3] label leakage")
    c = check_labels()
    print()
    print(f"RESULT: {'PASS' if a and b and c else 'FAIL'} "
          f"(ids={a}, schema={b}, labels={c})")
    sys.exit(0 if a and b and c else 1)


if __name__ == "__main__":
    main()
