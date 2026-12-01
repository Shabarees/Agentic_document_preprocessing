from __future__ import annotations

import tomllib
from configparser import _Section
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


class Base(BaseModel):
    """Base class for every settings section.

    ``extra="forbid"`` makes a typo in settings.toml (for example
    ``do_orc = true``) an error instead of being silently ignored.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)


class IngestSettings(_Section):
    """How the PDF is converted by Docling (stage 0)."""

    do_ocr: bool = False  # Tender PDFs are digital, so OCR is off (decision D-003).
    ocr_languages: list[str] = Field(default_factory=lambda: ["de", "en"])
    table_structure: bool = True  # Needed later for Leistungsverzeichnis tables.
    read_pdf_outline: bool = True  # PDF bookmarks become ``DocTree.toc``.
    # Docling's own heading-level model (bookmarks, then numbering, then font style).
    # Off by default so the baseline shows Docling's flat levels (decision P-013).
    docling_heading_hierarchy: bool = False
    # German words that introduce numbered headings, for Docling's numbering signal.
    numbering_keywords: dict[str, list[str]] = Field(
        default_factory=lambda: {
            "part": ["teil", "anlage"],
            "chapter": ["kapitel", "abschnitt"],
            "article": ["artikel", "art."],
        }
    )


class LanguageSettings(_Section):
    """Stopword-based language detection (stage 1)."""

    min_chars: int = 40  # Blocks shorter than this get no per-block language.
    min_margin: float = 0.02  # Required difference between DE and EN scores.


class RenderSettings(_Section):
    """How a ``DocTree`` is written as Markdown."""

    default_heading_level: int = Field(default=2, ge=1, le=6)
    page_anchors: bool = True  # Write ``<!-- page: N -->`` comments for citations.
    keep_page_furniture: bool = False  # Page headers/footers are left out by default.
    front_matter: bool = True


class EvalSettings(_Section):
    """Thresholds used by the evaluation harness."""

    heading_match_threshold: float = Field(default=0.85, ge=0.0, le=1.0)


class Settings(Base):
    """All settings. Missing sections fall back to the defaults above."""

    ingest: IngestSettings = Field(default_factory=IngestSettings)
    language: LanguageSettings = Field(default_factory=LanguageSettings)
    render: RenderSettings = Field(default_factory=RenderSettings)
    eval: EvalSettings = Field(default_factory=EvalSettings)

    @classmethod
    def load(cls, path: Path | None) -> Settings:
        """Read a TOML file, or return the defaults when ``path`` is None."""
        if path is None:
            return cls()
        with path.open("rb") as handle:
            data = tomllib.load(handle)
        return cls.model_validate(data)
