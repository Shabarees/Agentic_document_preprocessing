from __future__ import annotations

import argparse
import sys
import textwrap
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

from agentic_document_preprocessing.configuration import Settings

# Path().resolve().parent.parent / "configuration" / "settings.toml"
DEFAULT_CONFIG = Path().resolve().parent.parent / "configuration" / "settings.toml"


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
              document-agent evaluate out/tender/01_language.json --gold gold/tender.json
              document-agent draft-gold out/tender/00_ingest.json --out gold/tender.json
            """
        ),
    )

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
    convert.add_argument("file-name", type=str, help="input PDF file name")
    convert.add_argument("source", type=Path, default=Path())
    convert.add_argument("--out", type=Path, default=Path("out"))

    return parser


def resolve_config(given: Path | None) -> Path | None:
    """Return the path to the settings file, or None if no settings file is found."""
    if given is not None:
        if not given.is_file():
            msg = f"settings file not found: {given}"
            raise FileNotFoundError(msg)
        return given
    return DEFAULT_CONFIG if DEFAULT_CONFIG.is_file() else None


def execute_subcommand(args: argparse.Namespace) -> int:
    """Run the chosen sub-command."""
    config_file = resolve_config(args.config)
    settings = Settings.load(config_file)
    print(f"Using settings from: {config_file if config_file else 'built-in defaults'}")

    if args.command == "convert":
        if not args.source.is_file():
            msg = f"input file not found: {args.source}"
            raise FileNotFoundError(msg)
        result = convert_pipeline(args.source, args.out, settings, config_file)
        print(result.markdown_path)
        return 0

    return 2


def main(argument: Sequence[str] | None = None) -> int:
    """Entry point. Returns the process exit code (0 is ok, 1 is error)."""
    args = argument_parser().parse_args(argument)
    try:
        return execute_subcommand(args)

    except (FileNotFoundError, ValueError, ValidationError) as error:
        # Expected problems (missing file, bad settings, wrong gold file, a stage
        # breaking its contract) get a one-line message instead of a traceback.
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    # Returns control to the shell
    sys.exit(main())
