"""Evaluate saved unrestricted refinement trajectories offline."""

import argparse
from pathlib import Path

from tts.m2 import M2_ROOT
from tts.m2_evaluation import evaluate_m2
from tts.pilot_evaluation import add_symbolic_timeout_option


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("run", type=Path)
    add_symbolic_timeout_option(parser)
    args = parser.parse_args()
    path = args.run.resolve()
    if path.parent != M2_ROOT.resolve():
        parser.error("Choose a run directly under artifacts/refinement-runs")
    try:
        output = evaluate_m2(path, symbolic_timeouts=args.symbolic_timeouts)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"M2 offline evaluation stopped ({type(error).__name__}). See evaluation-diagnostics.json in the new snapshot if created.\n")
    print(f"Saved offline M2 evaluation to {output}")


if __name__ == "__main__":
    main()
