"""Measure the search on the public questions and write RESULTS.md and results.json beside this file.

python evals/fetch.py                 # once: the documentation the questions are about
uv run python evals/measure.py        # everything except the comparison with vectors, under a minute
uv run --extra vectors python evals/measure.py --vectors    # also vectors: the first time about an hour on a CPU
"""

import argparse
import json
import os
import platform
import random
import shutil
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from datetime import date
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

from markdown_docs import __version__, lexical
from markdown_docs.cli import meaning_blend
from markdown_docs.config import FILE_NAME, Project, load_project
from markdown_docs.documents import find_documents
from markdown_docs.evaluation import SPLITS, Case, Report, evaluate, load_cases
from markdown_docs.index import DocumentIndex, Snapshot
from markdown_docs.search import Question, search
from markdown_docs.vectors import MODEL

FOLDER = Path(__file__).parent
CORPORA = ("kubernetes", "backstage", "kubernetes-pl")
# The other one has 53,000 passages, most of them changelogs; vectors of them would take hours on a CPU.
WITH_VECTORS = ("kubernetes", "kubernetes-pl")
SHARES = (0.3, 0.5, 1.0)
SMALL = 10  # documents of a small project
KEYWORDS = {"all": None, "first two": 2, "none": 0}

NORMAL = "words and their beginnings"

Ask = Callable[[Snapshot, Sequence[Case]], Report]


@dataclass(frozen=True)
class Timing:
    documents: int
    passages: int
    first_read_seconds: float
    check_seconds: float  # looking for changes when there are none
    question_seconds: float


@dataclass(frozen=True)
class Row:
    variant: str
    split: str
    keywords: str
    report: Report


def measure(corpus: str, vectors: bool) -> tuple[Timing, list[Row]]:
    """Everything about one corpus. Runs in a process of its own, because one variant replaces a function."""
    project = load_project(FOLDER / corpus / FILE_NAME)
    cases = load_cases(FOLDER / corpus / "questions.json")
    documents = DocumentIndex(project)
    snapshot = documents.refresh()
    timing = time_questions(documents, cases)
    ask = partial(evaluate, settings=project.search)
    rows = [*compare(NORMAL, cases, lambda chosen: ask(snapshot, chosen))]
    if vectors and corpus in WITH_VECTORS:
        meaning = meaning_blend(1.0)
        for share in SHARES:
            blend = replace(meaning, weight=share)
            answer = partial(ask, snapshot, blend=blend)
            rows += compare(f"vectors, share {share:g}", cases, answer)
    rows += compare(
        f"projects of {SMALL} documents", cases, lambda chosen: ask_small_projects(project, chosen, ask)
    )
    lexical.terms_of = lambda text: lexical.WORD.findall(lexical.fold(text))
    whole_words = DocumentIndex(project).refresh()
    rows += compare("whole words only", cases, lambda chosen: ask(whole_words, chosen))
    return timing, rows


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


def total(reports: Sequence[Report]) -> Report:
    return Report(
        answerable=sum(report.answerable for report in reports),
        found=sum(report.found for report in reports),
        with_section=sum(report.with_section for report in reports),
        sections=sum(report.sections for report in reports),
        listed=sum(report.listed for report in reports),
        false_weak=sum(report.false_weak for report in reports),
        reciprocal_ranks=sum(report.reciprocal_ranks for report in reports),
        unanswerable=sum(report.unanswerable for report in reports),
        caught=sum(report.caught for report in reports),
        missed=[name for report in reports for name in report.missed],
    )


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
    )


def times_table(timings: Mapping[str, Timing]) -> str:
    lines = [
        "| Documentation | Documents | Passages | First read | Check for changes | One question |",
        "|---|---|---|---|---|---|",
    ]
    for corpus, timing in timings.items():
        lines.append(
            f"| {corpus} | {timing.documents} | {timing.passages} | {timing.first_read_seconds:.1f} s "
            f"| {timing.check_seconds * 1000:.0f} ms | {timing.question_seconds * 1000:.1f} ms |"
        )
    return "\n".join(lines)


def answers_table(rows: Mapping[str, Sequence[Row]], split: str) -> str:
    """One line for each way to search: the right document in the top five for every corpus, the rest together."""
    columns = [
        "Search",
        "Keywords",
        *rows,
        "Together",
        "At least named",
        "Right section",
        "Mean reciprocal rank",
        "Answerable, called weak",
        "No answer, called weak",
    ]
    lines = [f"| {' | '.join(columns)} |", "|---" * len(columns) + "|"]
    chosen = ([row for row in of_corpus if row.split == split] for of_corpus in rows.values())
    for group in zip(*chosen, strict=True):
        all_of_them = total([row.report for row in group])
        cells = [
            group[0].variant,
            group[0].keywords,
            *(f"{row.report.found} of {row.report.answerable}" for row in group),
            f"{all_of_them.found} of {all_of_them.answerable}",
            f"{all_of_them.listed}",
            f"{all_of_them.sections} of {all_of_them.with_section}",
            f"{all_of_them.mean_reciprocal_rank:.2f}",
            f"{all_of_them.false_weak}",
            f"{all_of_them.caught} of {all_of_them.unanswerable}",
        ]
        lines.append(f"| {' | '.join(cells)} |")
    return "\n".join(lines)


def without_vectors(rows: Mapping[str, Sequence[Row]]) -> dict[str, list[Row]]:
    return {corpus: [row for row in found if "vectors" not in row.variant] for corpus, found in rows.items()}


def only_vectors(rows: Mapping[str, Sequence[Row]]) -> dict[str, list[Row]]:
    """The normal search again beside the vectors, for the corpora that have them."""
    return {
        corpus: [row for row in rows[corpus] if "vectors" in row.variant or row.variant == NORMAL]
        for corpus in WITH_VECTORS
    }


def write_results(timings: Mapping[str, Timing], rows: Mapping[str, list[Row]]) -> str:
    about = {
        "version": __version__,
        "date": date.today().isoformat(),
        "python": platform.python_version(),
        "system": platform.system(),
        "processors": os.cpu_count(),
    }
    details = {
        corpus: {"timing": asdict(timings[corpus]), "answers": [asdict(row) for row in rows[corpus]]}
        for corpus in rows
    }
    (FOLDER / "results.json").write_text(json.dumps({"about": about, **details}, indent=1) + "\n")
    parts = [
        "# Results",
        f"Written by `evals/measure.py`: {', '.join(f'{name} {value}' for name, value in about.items())}.",
        "Together and the columns before it count the questions with the right document among the five passages.",
    ]
    for split in reversed(SPLITS):
        parts += [f"## {split.capitalize()} questions", answers_table(without_vectors(rows), split)]
    if any("vectors" in row.variant for found in rows.values() for row in found):
        parts += [
            "## Compared with vectors",
            f"The same search mixed with a ranking by meaning ({MODEL}). Share 1 uses the meaning alone.",
        ]
        for split in reversed(SPLITS):
            parts += [f"{split.capitalize()} questions:", answers_table(only_vectors(rows), split)]
    parts += ["## Time", times_table(timings)]
    text = "\n\n".join(parts)
    (FOLDER / "RESULTS.md").write_text(text + "\n")
    return text


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--vectors", action="store_true", help="compare with a ranking by meaning")
    options = parser.parse_args()
    with ProcessPoolExecutor(len(CORPORA), max_tasks_per_child=1) as processes:
        results = list(processes.map(partial(measure, vectors=options.vectors), CORPORA))
    timings = {corpus: timing for corpus, (timing, _) in zip(CORPORA, results, strict=True)}
    rows = {corpus: answers for corpus, (_, answers) in zip(CORPORA, results, strict=True)}
    print(write_results(timings, rows))


if __name__ == "__main__":
    main()
