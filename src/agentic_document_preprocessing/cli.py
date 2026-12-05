from __future__ import annotations

import argparse
import sys
import textwrap
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

# settings model and the pipeline that does the actual conversion
from agentic_document_preprocessing.configuration import Settings
from agentic_document_preprocessing.pipeline import convert_pipeline

# cli.py -> agentic_document_preprocessing -> src -> project root
DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "configuration" / "settings.toml"


# argument_parser() parses the command line and returns an argparse.Namespace object.
def argument_parser() -> argparse.ArgumentParser:
    """Create the argparse object for the command line."""
    parser = argparse.ArgumentParser(
        prog="document-agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=textwrap.dedent(
            """\
            Command line interface.

            examples:
              document-agent convert tender.pdf --out out/
            """
        ),
    )

    # optional path to a different settings file, used for experiments
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help=f"settings file (default: {DEFAULT_CONFIG} if it exists, else built-in defaults)",
    )
    # every task (convert, later eval and draft-gold) is its own sub-command
    commands = parser.add_subparsers(dest="command", required=True)

    # convert takes the pdf path and the folder where the output is written
    convert = commands.add_parser(
        "convert", help="converts a digital pdf into hierarchical Markdown file"
    )
    convert.add_argument("source", type=Path, help="path to the input PDF")
    convert.add_argument("--out", type=Path, default=Path("out"))

    return parser


# resolve_config() decides which settings file is used, given one wins over the default
def resolve_config(given: Path | None) -> Path | None:
    """Return the path to the settings file, or None if no settings file is found."""
    if given is not None:
        if not given.is_file():
            msg = f"settings file not found: {given}"
            raise FileNotFoundError(msg)
        return given
    return DEFAULT_CONFIG if DEFAULT_CONFIG.is_file() else None


# execute_subcommand() loads the settings once and hands them to the chosen sub-command
def execute_subcommand(args: argparse.Namespace) -> int:
    """Run the chosen sub-command."""
    config_file = resolve_config(args.config)
    settings = Settings.load(config_file)
    print(f"Using settings from: {config_file if config_file else 'built-in defaults'}")

    if args.command == "convert":
        # check the pdf exists before starting the pipeline
        if not args.source.is_file():
            msg = f"input file not found: {args.source}"
            raise FileNotFoundError(msg)
        result = convert_pipeline(args.source, args.out, settings, config_file)
        print(result.markdown_path)
        return 0

    # unknown sub-command, argparse should never let us get here
    return 2


# main() is what the document-agent command calls (see pyproject.toml)
def main(argument: Sequence[str] | None = None) -> int:
    """Entry point. Returns the process exit code (0 is ok, 1 is error)."""
    args = argument_parser().parse_args(argument)
    try:
        return execute_subcommand(args)

    except (FileNotFoundError, ValueError, ValidationError, NotImplementedError) as error:
        # Expected problems (missing file, bad settings, wrong gold file, a stage
        # breaking its contract) get a one-line message instead of a traceback.
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    # Returns control to the shell
    sys.exit(main())
