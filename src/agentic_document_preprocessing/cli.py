from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

DEFAULT_CONFIG = Path(__file__).parent / "default_config.json"


def argument_parser() -> argparse.ArgumentParser:
    # add sub-commands and their arguments
    parser = argparse.ArgumentParser(prog="agentic_document_preprocessing", description=__doc__)
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help=f"settings file (default: {DEFAULT_CONFIG} if it exists, else built-in defaults)",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    convert = commands.add_parser(
        "convert", help="converts a digital pdf into hierarchical Markdown file"
    )
    convert.add_argument("source", type=Path)
    convert.add_argument("--out", type=Path, default=Path("out"))


def main(argument: Sequence[str] | None = None) -> int:
    # Entry point. Returns the process exit code (0 is ok, 1 is error)

    args = argument_parser().parse_args(argument)
    try:
        return _dispatch(args)
    except (FileNotFoundError, ValueError, ValidationError, StageContractError) as error:
        # Expected problems (missing file, bad settings, wrong gold file, a stage
        # breaking its contract) get a one-line message instead of a traceback.
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    # Returns control to the shell
    sys.exit(main())
