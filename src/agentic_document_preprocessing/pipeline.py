"""Run a pipeline on one PDF and keep every result.

The pdf is always read from ``data/input/`` and every run gets its own folder
in ``data/output/``. Output layout for ``convert docling tender my_tender``::

    data/output/my_tender_12-12-26_14-30-05/
        my_tender.md        Markdown of the document
        00_docling.json     Docling's own document (stage 0)
        run.json            what ran, with which settings

The date and time in the folder name means a new run never overwrites an older
one, so runs can be compared later (the ablation table in the thesis).

After every later stage, ``check_stage_output`` enforces the stage contract: the
result is still a valid DocTree, block ids are unique, and not a single word
was added or removed (decision D-006).
"""

from __future__ import annotations

import json
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from pydantic import ValidationError

from agentic_document_preprocessing.baseline import docling_convert
from agentic_document_preprocessing.configuration import Settings
from agentic_document_preprocessing.schema import DocTree, word_counts

# project root -> data/input for raw pdfs, data/output for results
PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_DIR = PROJECT_ROOT / "data" / "input"
OUTPUT_DIR = PROJECT_ROOT / "data" / "output"


# a stage is anything with a name and a run(tree) -> tree method, used once
# the rule-based and agent stages are built
class Stage(Protocol):
    """Anything with a ``name`` and a ``run(tree) -> tree`` method is a stage."""

    name: str

    def run(self, tree: DocTree) -> DocTree:
        """Return a new tree; never modify the input tree in place."""
        ...


# raised when a stage breaks the rules every stage must follow
class StageContractError(RuntimeError):
    """A stage returned a tree that breaks the rules every stage must follow."""


# all_words() counts every word, so we can see if a stage lost or added text
def all_words(tree: DocTree) -> Counter[str]:
    """Every word of every block, of any kind (furniture and TOC included)."""
    return word_counts("\n".join(block.text for block in tree.blocks))


# check_stage_output() is run after every stage, before its result is saved
def check_stage_output(name: str, before: DocTree, after: DocTree) -> DocTree:
    """Validate a stage's result and return it re-validated.

    ``model_copy`` does not run pydantic validation, so a stage could set a
    heading level of 9 without an error. Re-validating catches that. The word
    check allows relabelling, re-levelling, moving, splitting and merging
    blocks, but not deleting or inventing text.
    """
    try:
        checked = DocTree.model_validate(after.model_dump())
    except ValidationError as error:
        msg = f"stage {name!r} produced an invalid tree: {error}"
        raise StageContractError(msg) from error
    ids = [block.id for block in checked.blocks]
    if len(ids) != len(set(ids)):
        msg = f"stage {name!r} produced duplicate block ids"
        raise StageContractError(msg)
    lost, added = all_words(before) - all_words(checked), all_words(checked) - all_words(before)
    if lost or added:
        msg = (
            f"stage {name!r} changed the text: {sum(lost.values())} words lost "
            f"(e.g. {list(lost)[:5]}), {sum(added.values())} words added (e.g. {list(added)[:5]})"
        )
        raise StageContractError(msg)
    return checked


# RunResult is what run_pipeline() gives back to the cli
@dataclass(frozen=True)
class RunResult:
    """Paths produced by one pipeline run."""

    # the run folder, data/output/<output_name>_<date>_<time>
    work_dir: Path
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


# output_dir() makes a new folder per run: <output_name>_<dd-mm-yy>_<HH-MM-SS>
def output_dir(output_name: str) -> Path:
    """Create and return ``data/output/<output_name>_<date>_<time>``."""
    timestamp = datetime.now().strftime("%d-%m-%y_%H-%M-%S")
    work = OUTPUT_DIR / f"{output_name}_{timestamp}"
    # exist_ok=False so two runs in the same second never mix their files
    work.mkdir(parents=True, exist_ok=False)
    return work


# run_pipeline() is called by the cli with the pdf name, output name and settings
def run_pipeline(pdf_name: str, output_name: str, settings: Settings) -> RunResult:
    """Read ``data/input/<pdf_name>``, run the baseline and write into a new run folder."""
    # check the pdf first, so no empty output folder is made for a missing pdf
    source = input_pdf(pdf_name)
    work = output_dir(output_name)

    # stage 0: docling baseline, later the rule-based and agent stages follow here
    timings: dict[str, float] = {}
    started = time.perf_counter()
    outputs = docling_convert(source, work, output_name, settings)
    timings["docling"] = round(time.perf_counter() - started, 3)

    # run.json tells later which pdf, pipeline and settings made this output
    manifest = {
        "pipeline": "docling",
        "source_file": str(source.relative_to(PROJECT_ROOT)),
        "settings_fingerprint": settings.fingerprint(),
        "timings_seconds": timings,
        "outputs": [path.name for path in outputs],
    }
    manifest_path = work / "run.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return RunResult(work_dir=work, markdown_path=outputs[0], manifest_path=manifest_path)
