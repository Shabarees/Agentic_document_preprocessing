"""Baseline step: Docling reads the PDF and exports Markdown."""

from __future__ import annotations

import json
from pathlib import Path

from agentic_document_preprocessing.configuration import Settings


# docling_convert() is the baseline, docling does the layout and we only save the result
# the run folder (work) is made by run_pipeline() in pipeline.py
def docling_convert(source: Path, work: Path, output_name: str, settings: Settings) -> list[Path]:
    """Convert ``source`` with Docling and write the files into ``work``."""
    # imported here because docling is an optional extra and slow to import
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    # take the docling options from the [ingest] section of settings.toml
    options = PdfPipelineOptions(
        do_ocr=settings.ingest.do_ocr,
        do_table_structure=settings.ingest.table_structure,
    )
    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
    )
    document = converter.convert(source).document

    # markdown for rag, and docling's own json so later stages can start from it
    markdown_path = work / f"{output_name}.md"
    markdown_path.write_text(document.export_to_markdown(), encoding="utf-8")
    json_path = work / "00_docling.json"
    json_path.write_text(
        json.dumps(document.export_to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    # markdown first, run_pipeline() takes it as the main result
    return [markdown_path, json_path]
