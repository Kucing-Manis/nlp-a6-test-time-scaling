"""Derive offline V4-min score exports from the existing PRM score files (no GPU/API).

The 2026-12-10 V4 exports wrote the single-value ``score`` field with the old config
``primary=mean``, while every row also carries the step-minimum field ``min`` computed from
the same scored steps. The owner froze V4 primary as ``min`` on 2026-12-16
(``docs/extension-plan.md`` section 4 already pre-declared ``min``). This script writes new
V4-min export directories (``scores.jsonl`` + ``manifest.json``) with ``score`` set to the
existing ``min`` value, the new config identity (``primary=min`` and its SHA-256) and an
explicit offline-derivation provenance note. The old mean files are read-only and are not
modified. No rescoring is performed and no model/GPU is used.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

BENCHMARKS = ("aime", "olymmath")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def derive_benchmark(source_root: Path, out_root: Path, bench: str, config_bytes: bytes) -> dict:
    source_dir = source_root / f"n10-{bench}-prm"
    target_dir = out_root / f"n10-{bench}-prm"
    source_scores_path = source_dir / "scores.jsonl"
    source_manifest_path = source_dir / "manifest.json"
    source_bytes = source_scores_path.read_bytes()
    rows = read_jsonl(source_scores_path)
    source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))

    derived_rows = []
    scored = 0
    for row in rows:
        if row.get("status") == "scored":
            if row.get("min") is None:
                raise SystemExit(f"scored row without min in {source_scores_path}: {row.get('candidate_id')}")
            scored += 1
        new_row = dict(row)
        if row.get("status") == "scored":
            new_row["score"] = row["min"]
        derived_rows.append(new_row)

    target_dir.mkdir(parents=True, exist_ok=True)
    scores_text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in derived_rows)
    (target_dir / "scores.jsonl").write_text(scores_text, encoding="utf-8", newline="\n")

    manifest = dict(source_manifest)
    manifest["config"] = dict(source_manifest["config"])
    manifest["config"]["primary"] = "min"
    manifest["config_sha256"] = sha256_bytes(config_bytes)
    manifest["primary_aggregation"] = "min"
    manifest["derived_offline_from"] = {
        "source_dir": source_dir.as_posix(),
        "source_scores_sha256": sha256_bytes(source_bytes),
        "source_manifest_sha256": sha256_bytes(source_manifest_path.read_bytes()),
        "source_config_sha256": source_manifest.get("config_sha256"),
        "note": "offline derivation: single-value score set to the existing min field; "
                "no rescoring, no GPU, no API; old mean files left untouched",
    }
    (target_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8", newline="\n",
    )
    return {
        "benchmark": bench,
        "rows": len(derived_rows),
        "scored": scored,
        "score_eq_min": sum(1 for r in derived_rows
                            if r.get("status") == "scored" and r.get("score") == r.get("min")),
        "source_scores_sha256": sha256_bytes(source_bytes),
        "derived_scores_sha256": sha256_bytes((target_dir / "scores.jsonl").read_bytes()),
        "derived_manifest_sha256": sha256_bytes((target_dir / "manifest.json").read_bytes()),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=Path("artifacts/extension-scores-n10"))
    parser.add_argument("--out", type=Path, default=Path("artifacts/extension-scores-n10-v4min"))
    parser.add_argument("--config", type=Path, default=Path("configs/v4-prm-sharp-step.json"))
    args = parser.parse_args(argv)

    config_bytes = args.config.read_bytes()
    config = json.loads(config_bytes)
    if config.get("primary") != "min":
        raise SystemExit(f"{args.config} primary is {config.get('primary')!r}, expected 'min'")

    summary = []
    for bench in BENCHMARKS:
        summary.append(derive_benchmark(args.root, args.out, bench, config_bytes))
    print(json.dumps({"config_sha256": sha256_bytes(config_bytes), "benchmarks": summary},
                     indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
