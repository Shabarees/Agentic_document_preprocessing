"""Baseline pipeline: Docling reads the PDF and exports Markdown."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from agentic_document_preprocessing.configuration import Settings

# project root -> data/input for raw pdfs, data/output/<output_name>/ for results
PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_DIR = PROJECT_ROOT / "data" / "input"
OUTPUT_DIR = PROJECT_ROOT / "data" / "output"


# ConvertResult is what a pipeline gives back to the cli
@dataclass(frozen=True)
class ConvertResult:
    """Paths produced by one conversion."""

    # path of the markdown file, the cli prints it at the end
    markdown_path: Path
    # run.json with what ran and with which settings
    manifest_path: Path


# input_pdf() finds the raw pdf in data/input, the .pdf ending is optional
def input_pdf(pdf_name: str) -> Path:
    """Return the path of ``pdf_name`` inside ``data/input``."""
    name = pdf_name if pdf_name.lower().endswith(".pdf") else f"{pdf_name}.pdf"
    path = INPUT_DIR / name
    # check if the file exists, if not raise a FileNotFoundError
    if not path.is_file():
        msg = f"input file not found: {path}"
        raise FileNotFoundError(msg)
    return path


# docling_baseline() is the baseline, docling does the layout and we only save the result
def docling_baseline(source: Path, output_name: str, settings: Settings) -> ConvertResult:
    """Convert ``source`` with Docling into ``data/output/<output_name>/``."""
    # imported here because docling is an optional extra and slow to import
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    # one folder per output_name, everything of this run goes in there
    timestamp = datetime.now().strftime("%d-%m-%y_%H-%M-%S")
    work = OUTPUT_DIR / f"{output_name}_{timestamp}"
    work.mkdir(parents=True, exist_ok=True)

    # take the docling options from the [ingest] section of settings.toml
    options = PdfPipelineOptions(
        do_ocr=settings.ingest.do_ocr,
        do_table_structure=settings.ingest.table_structure,
    )
    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
    )

    started = time.perf_counter()
    document = converter.convert(source).document
    seconds = round(time.perf_counter() - started, 3)

    # markdown for rag, and docling's own json so later stages can start from it
    markdown_path = work / f"{output_name}.md"
    markdown_path.write_text(document.export_to_markdown(), encoding="utf-8")
    (work / "00_docling.json").write_text(
        json.dumps(document.export_to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # run.json tells later which pdf, pipeline and settings made this output
    manifest = {
        "pipeline": "docling",
        "source_file": str(source.relative_to(PROJECT_ROOT)),
        "settings_fingerprint": settings.fingerprint(),
        "seconds": seconds,
        "outputs": [markdown_path.name, "00_docling.json"],
    }
    manifest_path = work / "run.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return ConvertResult(markdown_path=markdown_path, manifest_path=manifest_path)
