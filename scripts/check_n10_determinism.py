"""Determinism check between the N=8 and N=10 local-verifier exports (offline, no GPU).

The overlap is a free reproducibility test: every candidate that already existed at N=8 must receive
exactly the same score at N=10. File SHA-256 cannot be compared because each row carries ``latency_s``
and each manifest carries per-run timings, so the invariant is the **score projection** — rows sorted by
``candidate_id``, each rendered as ``candidate_id<TAB>score`` — restricted to the candidate IDs the two
exports share.

Prints PASS/FAIL per verifier and benchmark, exits non-zero on any FAIL.
"""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

PAIRS = (
    ("orm-0.6b", "dev-aime-orm-0.6b", "n10-aime-orm-0.6b"),
    ("orm-0.6b", "dev-olymmath-orm-0.6b", "n10-olymmath-orm-0.6b"),
    ("orm-1.7b", "dev-aime-orm-1.7b", "n10-aime-orm-1.7b"),
    ("orm-1.7b", "dev-olymmath-orm-1.7b", "n10-olymmath-orm-1.7b"),
    ("prm", "dev-aime-prm", "n10-aime-prm"),
    ("prm", "dev-olymmath-prm", "n10-olymmath-prm"),
)


def load(path: Path) -> dict:
    rows = {}
    for line in (path / "scores.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            rows[row["candidate_id"]] = row
    return rows


def projection(rows: dict, ids) -> str:
    lines = []
    for candidate_id in sorted(ids):
        score = rows[candidate_id]["score"]
        lines.append(f"{candidate_id}\t{'' if score is None else repr(float(score))}")
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--n8", type=Path, default=Path("artifacts/extension-scores"))
    parser.add_argument("--n10", type=Path, default=Path("artifacts/extension-scores-n10"))
    args = parser.parse_args(argv)
    failures = 0
    print(f"{'verifier':9} {'export':28} {'overlap':>7} {'projection':>10} {'mismatch':>8} {'max|d|':>9} result")
    for label, old_name, new_name in PAIRS:
        old_dir, new_dir = args.n8 / old_name, args.n10 / new_name
        if not (old_dir / "scores.jsonl").exists() or not (new_dir / "scores.jsonl").exists():
            print(f"{label:9} {new_name:28} {'-':>7} {'-':>10} {'-':>8} {'-':>9} MISSING")
            failures += 1
            continue
        old, new = load(old_dir), load(new_dir)
        shared = sorted(set(old) & set(new))
        mismatch, worst = 0, 0.0
        for candidate_id in shared:
            left, right = old[candidate_id]["score"], new[candidate_id]["score"]
            if left is None or right is None:
                mismatch += left != right
                continue
            if float(left) != float(right):
                mismatch += 1
                worst = max(worst, abs(float(left) - float(right)))
        same = projection(old, shared) == projection(new, shared) and mismatch == 0
        failures += 0 if same else 1
        print(f"{label:9} {new_name:28} {len(shared):7d} "
              f"{projection(new, shared)[:10]:>10} {mismatch:8d} {worst:9.6f} "
              f"{'PASS' if same else 'FAIL'}")
        print(f"          file sha256  n8 {file_sha256(old_dir / 'scores.jsonl')[:16]}  "
              f"n10 {file_sha256(new_dir / 'scores.jsonl')[:16]}  (expected to differ: latency_s)")
    print(f"RESULT: {'PASS' if not failures else 'FAIL'}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
