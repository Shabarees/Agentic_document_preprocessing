"""Conversion pipeline: PDF -> DocTree -> hierarchical Markdown."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from agentic_document_preprocessing.configuration import Settings


# ConvertResult is what the pipeline gives back to the cli, more fields come later
@dataclass(frozen=True)
class ConvertResult:
    """What a finished conversion produced."""

    # path of the markdown file, the cli prints it at the end
    markdown_path: Path


# convert_pipeline() will run the stages: ingest -> language -> render
# for now it is only a placeholder so the cli can be tested end to end
def convert_pipeline(
    source: Path, out_dir: Path, settings: Settings, config_file: Path | None
) -> ConvertResult:
    """Convert ``source`` into Markdown under ``out_dir``. Not built yet."""
    # not built yet, the cli catches this and prints a one-line error
    msg = f"convert pipeline not built yet (source={source}, out={out_dir})"
    raise NotImplementedError(msg)
