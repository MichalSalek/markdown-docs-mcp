"""Measure the search on the public questions.

uv run python evals/fetch.py          # once: the documentation the questions are about
uv run python evals/measure.py        # writes results.json, under a minute
uv run --extra vectors python evals/measure.py --vectors    # writes vectors.json, half an hour on a CPU
uv run python evals/report.py         # RESULTS.md and the charts of the README from these files
"""

import argparse
import json
import os
import platform
import random
import shutil
import sys
import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from datetime import date
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from markdown_docs import __version__, lexical
from markdown_docs.cli import meaning_blend
from markdown_docs.config import FILE_NAME, Project, load_project
from markdown_docs.documents import find_documents
from markdown_docs.evaluation import SPLITS, Case, Report, evaluate, load_cases
from markdown_docs.index import DocumentIndex, Snapshot
from markdown_docs.search import Question, search
from markdown_docs.vectors import MODEL, MeaningRanker

FOLDER = Path(__file__).parent
CORPORA = ("kubernetes", "backstage", "kubernetes-pl")
# The other one has 53,000 passages, most of them changelogs; vectors of them would take hours on a CPU.
WITH_VECTORS = ("kubernetes", "kubernetes-pl")
SHARES = (0.3, 0.5, 1.0)
SMALL = 10  # documents of a small project
KEYWORDS = {"all": None, "first two": 2, "none": 0}

NORMAL = "words and their beginnings"
WHOLE_WORDS = "whole words only"
SMALL_PROJECTS = f"projects of {SMALL} documents"

Ask = Callable[[Snapshot, Sequence[Case]], Report]


@dataclass(frozen=True)
class Timing:
    documents: int
    passages: int
    first_read_seconds: float
    check_seconds: float  # looking for changes when there are none
    question_seconds: float
    megabytes: int | None  # most memory the process used until then; None on Windows


@dataclass(frozen=True)
class Row:
    variant: str
    split: str
    keywords: str
    report: Report


def measure(corpus: str) -> dict[str, Any]:
    """Everything about one corpus. Runs in a process of its own, because one variant replaces a function."""
    project, cases = load(corpus)
    documents = DocumentIndex(project)
    snapshot = documents.refresh()
    timing = time_questions(documents, cases)
    ask = partial(evaluate, settings=project.search)
    rows = [*compare(NORMAL, cases, lambda chosen: ask(snapshot, chosen))]
    rows += compare(SMALL_PROJECTS, cases, lambda chosen: ask_small_projects(project, chosen, ask))
    lexical.terms_of = lambda text: lexical.WORD.findall(lexical.fold(text))
    whole_words = DocumentIndex(project).refresh()
    rows += compare(WHOLE_WORDS, cases, lambda chosen: ask(whole_words, chosen))
    return {"timing": asdict(timing), "answers": [asdict(row) for row in rows]}


def measure_vectors(corpus: str) -> dict[str, Any]:
    """The search mixed with a ranking by meaning, and what the vectors cost."""
    project, cases = load(corpus)
    snapshot = DocumentIndex(project).refresh()
    meaning = meaning_blend(1.0)
    assert isinstance(meaning.ranker, MeaningRanker)
    started = time.perf_counter()
    computed = meaning.ranker.prepare(snapshot)
    seconds = round(time.perf_counter() - started)
    rows: list[Row] = []
    for share in SHARES:
        ask = partial(evaluate, snapshot, settings=project.search, blend=replace(meaning, weight=share))
        rows += compare(f"vectors, share {share:g}", cases, ask)
    return {"vectors": {"computed": computed, "seconds": seconds}, "answers": [asdict(row) for row in rows]}


def load(corpus: str) -> tuple[Project, list[Case]]:
    return load_project(FOLDER / corpus / FILE_NAME), load_cases(FOLDER / corpus / "questions.json")


def compare(variant: str, cases: Sequence[Case], ask: Callable[[Sequence[Case]], Report]) -> Iterator[Row]:
    for split in SPLITS:
        for keywords, count in KEYWORDS.items():
            chosen = [
                replace(case, keywords=" ".join(case.keywords.split()[:count]))
                for case in cases
                if case.split == split
            ]
            yield Row(variant, split, keywords, ask(chosen))


def ask_small_projects(project: Project, cases: Sequence[Case], ask: Ask) -> Report:
    """Five questions at a time, on the documents that answer them and a few others: a documentation of its own."""
    everything = sorted(find_documents(project))
    count = len(cases) // 5
    reports: list[Report] = []
    for number in range(count):
        chosen = cases[number::count]
        answers = {path for case in chosen for path in case.paths}
        others = [path for path in everything if path not in answers]
        kept = [*answers, *random.Random(number).sample(others, max(SMALL - len(answers), 0))]
        with TemporaryDirectory() as folder:
            for path in kept:
                (Path(folder) / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(project.root / path, Path(folder) / path)
            reports.append(ask(DocumentIndex(replace(project, root=Path(folder))).refresh(), chosen))
    return total(reports)


def total(reports: Iterable[Report]) -> Report:
    together = Report()
    for report in reports:
        for name, value in vars(report).items():
            setattr(together, name, getattr(together, name) + value)
    return together


def time_questions(documents: DocumentIndex, cases: list[Case]) -> Timing:
    snapshot = documents.snapshot
    started = time.perf_counter()
    documents.refresh()
    checked = time.perf_counter()
    for case in cases:
        search(snapshot, Question(case.question, case.keywords), documents.project.search)
    asked = time.perf_counter()
    return Timing(
        documents=snapshot.files,
        passages=len(snapshot.passages),
        first_read_seconds=documents.refreshes[0].seconds,
        check_seconds=round(checked - started, 3),
        question_seconds=round((asked - checked) / len(cases), 4),
        megabytes=most_memory(),
    )


def most_memory() -> int | None:
    if sys.platform == "win32":
        return None
    import resource

    used = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(used * (1 if sys.platform == "darwin" else 1024) / 1_000_000)


def about() -> dict[str, Any]:
    return {
        "version": __version__,
        "date": date.today().isoformat(),
        "python": platform.python_version(),
        "system": platform.system(),
        "processors": os.cpu_count(),
    }


def write(file: Path, content: dict[str, Any]) -> None:
    file.write_text(json.dumps(content, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {file}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--vectors", action="store_true", help="only the comparison with a ranking by meaning"
    )
    options = parser.parse_args()
    if options.vectors:
        found = {corpus: measure_vectors(corpus) for corpus in WITH_VECTORS}
        write(FOLDER / "vectors.json", {"about": about() | {"model": MODEL}, "corpora": found})
        return
    with ProcessPoolExecutor(len(CORPORA), max_tasks_per_child=1) as processes:
        found = dict(zip(CORPORA, processes.map(measure, CORPORA), strict=True))
    write(FOLDER / "results.json", {"about": about(), "corpora": found})


if __name__ == "__main__":
    main()
