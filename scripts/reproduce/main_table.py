"""Export the matched N=10 manuscript table using the reviewed primary group-tie rule."""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "results/data/matched-n10-results.csv"
OUTPUT = ROOT / "artifacts/reproduction/matched-n10.md"
PANELS = (
    ("main", "aime", 100),
    ("main", "olymmath-hard", 50),
    ("repeat", "aime", 25),
    ("repeat", "olymmath-hard", 25),
)
METHODS = ("M1", "V1", "V2-Min", "V3 ORM 0.6B", "V3 ORM 1.7B", "V4 PRM-Min", "Oracle", "BCAV vote")


def main():
    cells = {}
    with INPUT.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["method"], row["cohort"], row["benchmark"]
            if key in cells or row["split"] != "held_out" or row["n"] != "10":
                raise ValueError(f"Duplicate or out-of-scope result: {key}")
            cells[key] = row
    if len(cells) != len(PANELS) * len(METHODS):
        raise ValueError("Incomplete or unexpected N=10 table")

    lines = [
        "# Accuracy on the first ten original candidates",
        "",
        "| Method | Main AIME | Main OlymMATH-Hard | Repeat AIME | Repeat OlymMATH-Hard |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for method in METHODS:
        values = []
        for cohort, benchmark, n in PANELS:
            row = cells[method, cohort, benchmark]
            correct = int(row["correct"])
            if int(row["questions"]) != n or not 0 <= correct <= n or float(row["accuracy"]) != correct / n:
                raise ValueError(f"Inconsistent accuracy for {method}, {cohort}, {benchmark}")
            values.append(f"{correct}/{n} ({100 * correct / n:.1f}%)")
        lines.append("| " + " | ".join([method, *values]) + " |")
    lines.extend([
        "",
        "Cells show correct answers / questions (accuracy). Repeat uses new generations on matched questions.",
        "The oracle uses reference grades. BCAV voting and core M1 use different answer grouping rules.",
        "Local verifier results follow frozen Convention B with answer-group tie-breaking.",
    ])
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT.name} from {len(cells)} matched cells.")


if __name__ == "__main__":
    main()
