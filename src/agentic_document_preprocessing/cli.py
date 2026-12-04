from __future__ import annotations

import argparse
import sys
import textwrap
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

from agentic_document_preprocessing.configuration import Settings

DEFAULT_CONFIG = Path(__file__).parent / "default_config.json"


def argument_parser() -> argparse.ArgumentParser:
    # add sub-commands and their arguments
    parser = argparse.ArgumentParser(
        prog="Preprocessor-agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=textwrap.dedent(
            """\
            Command line interface.

            examples:
              Preprocessor-agent convert tender.pdf --out out/
              Preprocessor-agent evaluvate out/tender/01_language.json --gold gold/tender.json
              Preprocessor-agent draft-gold out/tender/00_ingest.json --out gold/tender.json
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
    convert.add_argument("source", type=Path)
    convert.add_argument("--out", type=Path, default=Path("out"))

    ev = commands.add_parser("eval", help="score a pipeline output")
    ev.add_argument("tree", type=Path, help="DocTree JSON to evaluate (usually the last stage)")
    ev.add_argument("--gold", type=Path, default=None)
    ev.add_argument(
        "--reference",
        type=Path,
        default=None,
        help="tree to check content against (default: 00_ingest.json next to it)",
    )

    draft = commands.add_parser("draft-gold", help="start a gold file from the PDF bookmarks")
    draft.add_argument("tree", type=Path)
    draft.add_argument("--out", type=Path, required=True)
    return parser


def resolve_config(given: Path | None) -> Path | None:
    # Return the path to the settings file, or None if no settings file is found.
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

    if args.command == "run":
        if not args.source.is_file():
            msg = f"input file not found: {args.source}"
            raise FileNotFoundError(msg)
        result = run_pipeline(args.source, args.out, settings, config_file)
        print(result.markdown_path)
        return 0

    if args.command == "eval":
        tree = DocTree.load(args.tree)
        reference_path = args.reference or args.tree.with_name("00_ingest.json")
        reference = DocTree.load(reference_path)
        gold = GoldDocument.load(args.gold) if args.gold else None
        print(evaluate(tree, reference, gold, settings).model_dump_json(indent=2))
        return 0

    if args.command == "draft-gold":
        tree = DocTree.load(args.tree)
        if not tree.toc:
            msg = "this document has no PDF bookmarks; write the gold file by hand"
            raise ValueError(msg)
        draft = draft_from_outline(tree)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(draft.model_dump_json(indent=2), encoding="utf-8")
        print(f"{len(draft.headings)} headings written to {args.out}; review them by hand.")
        return 0

    return 2


def main(argument: Sequence[str] | None = None) -> int:
    # Entry point. Returns the process exit code (0 is ok, 1 is error)

    args = argument_parser().parse_args(argument)
    try:
        return execute_subcommand(args)

    except (FileNotFoundError, ValueError, ValidationError, StageContractError) as error:
        # Expected problems (missing file, bad settings, wrong gold file, a stage
        # breaking its contract) get a one-line message instead of a traceback.
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    # Returns control to the shell
    sys.exit(main())
