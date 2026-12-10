from __future__ import annotations

import argparse
import sys
import textwrap
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

# the docling baseline pipeline and the settings model
from agentic_document_preprocessing.baseline import docling_baseline, input_pdf
from agentic_document_preprocessing.configuration import Settings

# cli.py -> agentic_document_preprocessing -> src -> project root
DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "configuration" / "settings.toml"


# argument_parser() parses the command line and returns an argparse.Namespace object.
def argument_parser() -> argparse.ArgumentParser:
    """Argument parser for the command line interface."""
    """Returns an ``argparse.ArgumentParser`` object."""
    """main parser
            │
            ├── --config                 global argument
            │
            └── add_subparsers()         creates the subcommand mechanism
                │
                ├── add_parser("convert")    creates the convert command
                │   ├── pipeline             argument for convert
                │   └── pdf_name             argument for convert
                |   └── output_name          argument for convert
                │
                ├── add_parser("evaluvate")   creates the eval command
                │   └── ...              arguments for eval
                │
                └── add_parser("draft-gold")
                    └── ...              arguments for draft-gold"""
    """Create the argparse object for the command line."""
    parser = argparse.ArgumentParser(
        prog="document-agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=textwrap.dedent(
            """\
            Command line interface.

            examples:
              document-agent convert docling tender.pdf my_tender
              document-agent convert agentic tender.pdf my_tender

            the pdf is read from data/input/, the result goes to data/output/<output_name>/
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

    # convert takes the pipeline, the pdf name in data/input and the name of the output
    convert = commands.add_parser(
        "convert", help="converts a digital pdf into hierarchical Markdown file"
    )
    # docling is the baseline, agentic is the agent pipeline on top of it
    convert.add_argument("pipeline", choices=["docling", "agentic"], help="which pipeline to run")
    convert.add_argument("pdf_name", help="pdf file in data/input (.pdf ending optional)")
    convert.add_argument("output_name", help="name of the output file in data/output")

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
        # check the pdf exists in data/input before starting the pipeline
        source = input_pdf(args.pdf_name)
        if args.pipeline == "docling":
            result = docling_baseline(source, args.output_name, settings)
            print(result.markdown_path)
            return 0
        # agentic pipeline is not built yet, the cli prints a one-line error
        msg = "agentic pipeline not built yet"
        raise NotImplementedError(msg)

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
