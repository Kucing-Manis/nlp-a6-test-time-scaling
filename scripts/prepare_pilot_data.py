"""Prepare development subsets from pinned Hugging Face sources."""

import argparse
from pathlib import Path

from tts.pilot_data import (
    AIME_AUDIT, AIME_LATE_PROPOSAL, AIME_LATE_SUBSET, AIME_SUBSET, MATH_LEVEL5_SUBSET,
    OLYMMATH_AUDIT, OLYMMATH_SUBSET, prepare_aime, prepare_math_level5, prepare_olymmath, prepare_pilot,
)
from tts.pilot_run import DEFAULT_SUBSET, load_subset


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--name", help="New comparative subset directory name under artifacts/pilot-data.")
    mode.add_argument("--math-level5", action="store_true", help="Prepare the 20-question MATH Level 5 subset.")
    mode.add_argument("--aime", action="store_true", help="Prepare the 20-question AIME subset from the local audit.")
    mode.add_argument("--aime-late", action="store_true", help="Prepare the 50-question late-position AIME subset.")
    mode.add_argument("--olymmath-hard", action="store_true", help="Freeze the approved OlymMATH-Hard development subset.")
    args = parser.parse_args()
    requested_name = MATH_LEVEL5_SUBSET.name if args.math_level5 else DEFAULT_SUBSET.name
    if args.aime:
        requested_name = AIME_SUBSET.name
    if args.aime_late:
        requested_name = AIME_LATE_SUBSET.name
    if args.olymmath_hard:
        requested_name = OLYMMATH_SUBSET.name
    if args.name is not None:
        requested_name = args.name
    name = Path(requested_name)
    if not name.name or name.name != requested_name or requested_name == "..":
        parser.error("--name must be a single directory name")
    repo_root = Path(__file__).resolve().parents[1]
    artifacts = repo_root / "artifacts"
    output = (artifacts / "pilot-data" / name).resolve()
    if not output.is_relative_to(artifacts):
        parser.error("Output must be under the repository's artifacts directory")

    from datasets import __version__, load_dataset, load_from_disk

    try:
        if args.olymmath_hard:
            prepare_olymmath(output, repo_root / OLYMMATH_AUDIT)
        elif args.aime or args.aime_late:
            prepare_aime(output, repo_root / AIME_AUDIT, load_from_disk,
                         development_root=output.parent, datasets_version=__version__,
                         previous_aime=repo_root / AIME_SUBSET if args.aime_late else None,
                         proposal=repo_root / AIME_LATE_PROPOSAL if args.aime_late else None)
        elif args.math_level5:
            identity, questions = load_subset(repo_root / DEFAULT_SUBSET)
            prepare_math_level5(output, load_dataset, datasets_version=__version__,
                                comparative_questions=questions, comparative_identity=identity)
        else:
            prepare_pilot(output, load_dataset, datasets_version=__version__)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Pilot preparation failed: {error}\n")
    print(f"Prepared {output / 'questions.jsonl'} and {output / 'manifest.json'}")


if __name__ == "__main__":
    main()
