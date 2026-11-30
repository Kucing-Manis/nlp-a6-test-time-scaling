"""Prepare the comparative math development subset from pinned Hugging Face sources."""

import argparse
from pathlib import Path

from tts.pilot_data import prepare_pilot


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="seed-42", help="New subset directory name under artifacts/pilot-data.")
    args = parser.parse_args()
    name = Path(args.name)
    if not name.name or name.name != args.name or args.name == "..":
        parser.error("--name must be a single directory name")
    artifacts = Path(__file__).resolve().parents[1] / "artifacts"
    output = (artifacts / "pilot-data" / name).resolve()
    if not output.is_relative_to(artifacts):
        parser.error("Output must be under the repository's artifacts directory")

    from datasets import __version__, load_dataset

    try:
        prepare_pilot(output, load_dataset, datasets_version=__version__)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Pilot preparation failed: {error}\n")
    print(f"Prepared {output / 'questions.jsonl'} and {output / 'manifest.json'}")


if __name__ == "__main__":
    main()
