"""Report observed token usage and tariff-implied cost for one or more saved runs (offline).

Tariff: ``reference-off-peak-v1`` from ``docs/data-schema.md`` — USD 0.003 / 0.15 / 0.60 per million
cached-input, uncached-input and output tokens. The CNY column converts at a stated assumption
(7.1 CNY/USD) because the repository records no exchange rate; it is a comparison aid, not a bill.
"""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

USD_PER_MILLION = {"hit": 0.003, "miss": 0.15, "out": 0.60}
CNY_PER_USD = 7.1


def attempts(path: Path) -> list[dict]:
    rows = []
    for line in (path / "requests.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def summarise(path: Path) -> dict:
    rows = attempts(path)
    totals = defaultdict(int)
    unknown = 0
    by_status = Counter()
    for row in rows:
        by_status[row["status"]] += 1
        usage = (row.get("response") or {}).get("usage") or {}
        hit = usage.get("prompt_cache_hit_tokens")
        miss = usage.get("prompt_cache_miss_tokens")
        out = usage.get("completion_tokens")
        if None in (hit, miss, out):
            unknown += 1
            continue
        totals["hit"] += hit
        totals["miss"] += miss
        totals["out"] += out
    usd = sum(totals[key] * USD_PER_MILLION[key] for key in totals) / 1_000_000
    logical = len({row["request"]["request_id"] for row in rows})
    return {"run": path.name, "attempts": len(rows), "logical": logical, "unknown_usage": unknown,
            "tokens": dict(totals), "usd": usd, "cny": usd * CNY_PER_USD,
            "usd_per_call": usd / logical if logical else 0.0,
            "cny_per_call": usd * CNY_PER_USD / logical if logical else 0.0, "status": dict(by_status)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("runs", nargs="+", type=Path)
    args = parser.parse_args(argv)
    total_usd = 0.0
    for path in args.runs:
        if not (path / "requests.jsonl").exists():
            print(f"{path.name}: no requests.jsonl")
            continue
        row = summarise(path)
        total_usd += row["usd"]
        print(f"{row['run']} | attempts {row['attempts']} | logical {row['logical']} | "
              f"status {row['status']} | tokens hit {row['tokens'].get('hit', 0):,} "
              f"miss {row['tokens'].get('miss', 0):,} out {row['tokens'].get('out', 0):,} | "
              f"unknown usage {row['unknown_usage']} | USD {row['usd']:.4f} | CNY {row['cny']:.2f} | "
              f"CNY/call {row['cny_per_call']:.4f}")
    print(f"TOTAL | USD {total_usd:.4f} | CNY {total_usd * CNY_PER_USD:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
