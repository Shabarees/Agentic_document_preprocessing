from __future__ import annotations

# hashlib for the settings fingerprint, tomllib to read settings.toml
import hashlib
import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


# base for every settings section, extra="forbid" so a typo in settings.toml fails loudly
# and frozen=True so settings cannot change in the middle of a run
class config_setting(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# settings for reading the pdf with docling (stage 0)
class IngestSettings(config_setting):
    # only digital pdfs are expected, so ocr is off by default
    do_ocr: bool = False
    # for future use in case ocr is needed, documents are german and english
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


class LanguageSettings(config_setting):
    """Stopword-based language detection (stage 1)."""

    min_chars: int = 40  # Blocks shorter than this get no per-block language.
    min_margin: float = 0.02  # Required difference between DE and EN scores.


class RenderSettings(config_setting):
    """How a ``DocTree`` is written as Markdown."""

    default_heading_level: int = Field(default=2, ge=1, le=6)
    page_anchors: bool = True  # Write ``<!-- page: N -->`` comments for citations.
    keep_page_furniture: bool = False  # Page headers/footers are left out by default.
    front_matter: bool = True


class EvalSettings(config_setting):
    """Thresholds used by the evaluation harness."""

    heading_match_threshold: float = Field(default=0.85, ge=0.0, le=1.0)


class Settings(config_setting):
    """All settings. Missing sections fall back to the defaults above."""

    # one field per section in settings.toml
    ingest: IngestSettings = Field(default_factory=IngestSettings)
    language: LanguageSettings = Field(default_factory=LanguageSettings)
    render: RenderSettings = Field(default_factory=RenderSettings)
    eval: EvalSettings = Field(default_factory=EvalSettings)

    # load() is called once by the cli with the resolved settings file
    @classmethod
    def load(cls, path: Path | None) -> Settings:
        """Read a TOML file, or return the defaults when ``path`` is None."""
        if path is None:
            return cls()
        with path.open("rb") as handle:
            data = tomllib.load(handle)
        return cls.model_validate(data)

    # fingerprint() tells two runs apart when their settings are different
    def fingerprint(self) -> str:
        """Short, stable hash of all settings, stored in run.json and in evaluation reports."""
        canonical = self.model_dump_json()
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:12]
