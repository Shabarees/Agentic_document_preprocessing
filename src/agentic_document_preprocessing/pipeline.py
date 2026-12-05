"""Run the stages in order and keep every intermediate result.

Output layout for an input ``tender.pdf`` and ``--out out/``::

    out/tender/00_ingest.json     DocTree after stage 0
    out/tender/01_language.json   DocTree after stage 1
    out/tender/tender.md          Markdown of the last DocTree
    out/tender/run.json           what ran, with which settings

Keeping each JSON file means a later stage can be re-run alone, and the
evaluation can compare any two stages (the ablation table in the thesis).

After every stage, ``check_stage_output`` enforces the stage contract: the
result is still a valid DocTree, block ids are unique, and not a single word
was added or removed (decision D-006).
"""

from __future__ import annotations

import json
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from pydantic import ValidationError
from tenderprep.config import Settings
from tenderprep.ingest import ingest_file
from tenderprep.lang import LanguageStage
from tenderprep.render import render_markdown
from tenderprep.schema import DocTree, word_counts


class Stage(Protocol):
    """Anything with a ``name`` and a ``run(tree) -> tree`` method is a stage."""

    name: str

    def run(self, tree: DocTree) -> DocTree:
        """Return a new tree; never modify the input tree in place."""
        ...


def build_stages(settings: Settings) -> list[Stage]:
    """The stages that run after ingest, in order. New stages are added here."""
    return [LanguageStage(settings.language)]


class StageContractError(RuntimeError):
    """A stage returned a tree that breaks the rules every stage must follow."""


def all_words(tree: DocTree) -> Counter[str]:
    """Every word of every block, of any kind (furniture and TOC included)."""
    return word_counts("\n".join(block.text for block in tree.blocks))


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


@dataclass(frozen=True)
class RunResult:
    """Paths produced by one pipeline run."""

    tree_paths: list[Path]
    markdown_path: Path


def run_pipeline(
    source: Path, out_dir: Path, settings: Settings, config_file: Path | None = None
) -> RunResult:
    """Ingest ``source``, apply every stage, and write JSON + Markdown."""
    work = out_dir / source.stem
    work.mkdir(parents=True, exist_ok=True)
    for stale in work.glob("[0-9][0-9]_*.json"):
        stale.unlink()  # Results of an earlier run must never be mixed with this one.

    timings: dict[str, float] = {}
    started = time.perf_counter()
    tree = ingest_file(source, settings.ingest)
    timings["ingest"] = round(time.perf_counter() - started, 3)
    tree_paths = [_save(tree, work, 0, "ingest")]

    for index, stage in enumerate(build_stages(settings), start=1):
        started = time.perf_counter()
        tree = check_stage_output(stage.name, tree, stage.run(tree))
        timings[stage.name] = round(time.perf_counter() - started, 3)
        tree_paths.append(_save(tree, work, index, stage.name))

    markdown_path = work / f"{source.stem}.md"
    markdown_path.write_text(render_markdown(tree, settings.render), encoding="utf-8")

    manifest = {
        "source_file": tree.source_file,
        "source_sha256": tree.source_sha256,
        "config_file": str(config_file) if config_file else None,
        "settings_fingerprint": settings.fingerprint(),
        "stages": tree.stages,
        "timings_seconds": timings,
        "warnings": tree.warnings,
        "outputs": [p.name for p in [*tree_paths, markdown_path]],
    }
    (work / "run.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return RunResult(tree_paths=tree_paths, markdown_path=markdown_path)


def _save(tree: DocTree, work: Path, index: int, name: str) -> Path:
    """Write the tree after a stage as ``NN_name.json``."""
    path = work / f"{index:02d}_{name}.json"
    tree.save(path)
    return path
