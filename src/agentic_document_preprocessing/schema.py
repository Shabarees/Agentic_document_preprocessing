"""The shared data model: ``DocTree`` and its ``Block`` items.

Every stage of the pipeline reads and writes this model. Keeping provenance
(page number, bounding box, which stage last changed a block) on each block is
what later lets the RAG answer cite a page, and lets the evaluation explain
which stage made a mistake.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


class Block_Labels(StrEnum):
    """What role a piece of text plays in the document."""

    # TTITLE = "title"  # The document's title, not a heading.
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    LIST_ITEM = "list_item"
    TABLE = "table"
    CAPTION = "caption"
    FOOTNOTE = "footnote"
    PAGE_HEADER = "page_header"  # Running header repeated on many pages.
    PAGE_FOOTER = "page_footer"  # Running footer, page numbers, etc.
    TOC = "toc"  # Table-of-contents lines; not body text.
    OTHER = "other"


#: Kinds that are part of the document's body (counted for content preservation).
BODY_KINDS = frozenset(
    {
        Block_Labels.HEADING,
        Block_Labels.PARAGRAPH,
        Block_Labels.LIST_ITEM,
        Block_Labels.TABLE,
        Block_Labels.CAPTION,
        Block_Labels.FOOTNOTE,
    }
)


class Language(StrEnum):
    """Languages the pipeline supports. UNKNOWN is used when unsure."""

    DE = "de"
    EN = "en"
    UNKNOWN = "unknown"


class Block_Box(BaseModel):
    """Position of a block on its page, in PDF points, origin bottom-left."""

    # frosen=True so stages cannot change a block's bbox, extra="forbid"
    # so a typo in settings.toml fails loudly
    model_config = ConfigDict(frozen=True)

    left: float
    top: float
    right: float
    bottom: float


class Block(BaseModel):
    """One unit of content: a heading, paragraph, table, page footer, ..."""

    id: str  # Stable id, e.g. "b0042". Never reused within a document.
    kind: Block_Labels
    text: str  # Verbatim text. Stages may relabel a block but never rewrite this.
    page: int | None = None  # 1-based page number, None if unknown (text input).
    bbox: Block_Box | None = None
    level: int | None = Field(default=None, ge=1, le=6)  # Headings only.
    lang: Language | None = None
    changed_by: str = "ingest"  # Name of the last stage that modified the block.
    meta: dict[str, str] = Field(default_factory=dict)


class TocEntry(BaseModel):
    """One entry of the PDF outline (bookmarks) or the printed TOC."""

    title: str
    level: int = Field(ge=1)
    page: int | None = None


class DocTree(BaseModel):
    """The whole document as an ordered list of blocks plus metadata."""

    schema_version: int = 1
    source_file: str
    source_sha256: str
    language: Language | None = None
    blocks: list[Block] = Field(default_factory=list)
    toc: list[TocEntry] = Field(default_factory=list)
    stages: list[str] = Field(default_factory=list)  # Stages applied, in order.
    warnings: list[str] = Field(default_factory=list)  # Problems found while processing.

    def headings(self) -> list[Block]:
        """All heading blocks, in reading order."""
        return [b for b in self.blocks if b.kind is Block_Labels.HEADING]

    def body_text(self) -> str:
        """Concatenated text of body blocks (used for content preservation)."""
        return "\n".join(b.text for b in self.blocks if b.kind in BODY_KINDS)

    def save(self, path: Path) -> None:
        """Write the tree as pretty-printed JSON."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.model_dump_json(indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> DocTree:
        """Read a tree written by ``save``."""
        return cls.model_validate_json(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    """Hash a file in 1 MiB pieces so a 200-page PDF never sits in memory twice."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def block_id(index: int) -> str:
    """Format the n-th block id, zero-padded so ids sort in reading order."""
    return f"b{index:05d}"


#: A word: letters and digits of any language (umlauts included).
_WORD = re.compile(r"\w+")


def word_counts(text: str) -> Counter[str]:
    """Bag of lower-case words. Used by the stage contract and the content metric."""
    return Counter(w.lower() for w in _WORD.findall(unicodedata.normalize("NFKC", text)))
