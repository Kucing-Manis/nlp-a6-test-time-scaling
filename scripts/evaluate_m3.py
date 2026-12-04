"""Evaluate a frozen M3 verifier run offline using only saved responses."""

import argparse
from pathlib import Path

from tts.m3 import CORRECTED_SCORE_POLICY, M3_ROOT, STRICT_SCORE_POLICY
from tts.m3_evaluation import evaluate_m3
from tts.m3_process import CORRECTED_POLICY, POLICY


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("run", type=Path)
    parser.add_argument("--score-policy", choices=(STRICT_SCORE_POLICY, CORRECTED_SCORE_POLICY, POLICY, CORRECTED_POLICY),
                        help="Replay a parser for this method. Defaults to conservative-v2 for outcome scores "
                             "and process-json-v2 for process scores.")
    args = parser.parse_args(argv)
    path = args.run.resolve()
    if path.parent != M3_ROOT.resolve():
        parser.error("Choose a run directly under artifacts/verifier-runs")
    try:
        output = evaluate_m3(path, score_policy=args.score_policy)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"M3 offline evaluation stopped ({type(error).__name__}). Check the source and verifier journals.\n")
    print(f"Saved offline M3 evaluation to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
