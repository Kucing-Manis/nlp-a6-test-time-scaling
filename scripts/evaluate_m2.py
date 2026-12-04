"""Evaluate saved unrestricted refinement trajectories offline."""

import argparse
from pathlib import Path

from tts.m2 import M2_ROOT
from tts.m2_evaluation import evaluate_m2


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("run", type=Path)
    path = parser.parse_args().run.resolve()
    if path.parent != M2_ROOT.resolve():
        parser.error("Choose a run directly under artifacts/refinement-runs")
    try:
        output = evaluate_m2(path)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"M2 offline evaluation stopped ({type(error).__name__}). Check the run and source evaluations.\n")
    print(f"Saved offline M2 evaluation to {output}")


if __name__ == "__main__":
    main()
