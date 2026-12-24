"""Verify the aggregate results bundle without private data or model dependencies."""

import csv
import hashlib
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


def read_json(name):
    return json.loads((DATA / name).read_bytes())


def main():
    checksums = read_json("SHA256SUMS.json")
    tables = read_json("results.json")["tables"]
    expected = {f"{name}.csv" for name in tables} | {"results.json", "source-provenance.json"}
    actual = {path.name for path in DATA.iterdir()}
    if set(checksums) != expected or actual != expected | {"SHA256SUMS.json"}:
        raise SystemExit("Results inventory differs from the expected bundle.")
    for name, digest in sorted(checksums.items()):
        with (DATA / name).open("rb") as stream:
            actual_digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual_digest != digest:
            raise SystemExit(f"SHA-256 mismatch: {name}")

    counts = read_json("source-provenance.json")["rows"]
    if {name: len(rows) for name, rows in tables.items()} != counts:
        raise SystemExit("JSON row counts differ from the provenance record.")
    for name, count in sorted(counts.items()):
        with (DATA / f"{name}.csv").open(encoding="utf-8", newline="") as stream:
            if sum(1 for _ in csv.DictReader(stream)) != count:
                raise SystemExit(f"CSV row count differs: {name}")
    print(f"Verified {len(checksums)} payload files and {sum(counts.values())} rows in {len(counts)} tables.")


if __name__ == "__main__":
    main()
