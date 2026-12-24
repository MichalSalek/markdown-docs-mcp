"""Turn the measured files into RESULTS.md, the pictures and the tables inside both READMEs.

    uv run python evals/report.py

Nothing is measured here. The Polish words are in labels.pl.json; a text without a translation is an error.
"""

import json
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

import charts
from charts import Session, Words, answerable, model_name, models
from measure import CORPORA, FOLDER, NORMAL, SMALL_PROJECTS, WHOLE_WORDS, WITH_VECTORS, total

from markdown_docs.evaluation import SPLITS, Report

PICTURES = FOLDER / "charts"
READMES = {"en": FOLDER.parent / "README.md", "pl": FOLDER.parent / "README.pl.md"}
TITLES = {"kubernetes": "Kubernetes", "backstage": "Backstage", "kubernetes-pl": "Kubernetes in Polish"}

Rows = list[list[str]]


def read(name: str) -> dict[str, Any]:
    found: dict[str, Any] = json.loads((FOLDER / name).read_text(encoding="utf-8"))
    return found


class Answers:
    """The counts of results.json or vectors.json, added up as a table needs them."""

    def __init__(self, corpora: dict[str, Any]) -> None:
        self._rows = [
            row | {"corpus": corpus} for corpus, found in corpora.items() for row in found["answers"]
        ]

    def of(
        self,
        variant: str,
        keywords: str,
        splits: Iterable[str] = SPLITS,
        corpora: Iterable[str] = CORPORA,
    ) -> Report:
        wanted = (variant, keywords)
        return total(
            Report(**row["report"])
            for row in self._rows
            if (row["variant"], row["keywords"]) == wanted
            and row["split"] in splits
            and row["corpus"] in corpora
        )


def table(rows: Rows) -> str:
    head, *body = rows
    lines = [head, ["---", *["---:"] * (len(head) - 1)], *body]
    return "\n".join(f"| {' | '.join(line)} |" for line in lines)


def share(found: int, of: int, words: Words) -> str:
    return words("{} of {}").format(found, of)


def sessions_table(sessions: Sequence[Session], words: Words) -> str:
    head = [""]
    for model in models(sessions):
        short = model_name(model).removeprefix("Claude ")
        head += [f"{short}, {words('files alone')}", f"{short}, {words('with the search')}"]

    def line(name: str, value: Callable[[Sequence[Session]], str]) -> list[str]:
        cells = [
            value([s for s in sessions if s["model"] == model and s["variant"] == variant])
            for model in models(sessions)
            for variant in ("files", "search")
        ]
        return [words(name), *cells]

    def measured(measure: charts.Measure) -> Callable[[Sequence[Session]], str]:
        return lambda chosen: words.number(measure.of(chosen), measure.decimals)

    def verdicts(name: str) -> Callable[[Sequence[Session]], str]:
        def value(chosen: Sequence[Session]) -> str:
            asked = answerable(chosen)
            return share(sum(s["verdict"] == name for s in asked), len(asked), words)

        return value

    def admitted(chosen: Sequence[Session]) -> str:
        asked = [s for s in chosen if s["names_the_file"] is None]
        return share(sum(s["verdict"] == "full" for s in asked), len(asked), words)

    def price(chosen: Sequence[Session]) -> str:
        return words.dollars(sum(s["dollars"] for s in chosen) / len(chosen) * 100)

    text, tokens, calls, seconds, _ = charts.MEASURES
    rows = [
        line("Text the agent read, characters per question", measured(text)),
        line("Tokens processed per question", measured(tokens)),
        line("Tool calls per question", measured(calls)),
        line("Price of 100 questions, estimated by Claude Code", price),
        line("Time to the answer, median in seconds", measured(seconds)),
        line("Complete answers", verdicts("full")),
        line("Incomplete answers", verdicts("partial")),
        line("Wrong answers", verdicts("wrong")),
        line("Says that the documentation has no answer", admitted),
    ]
    return table([head, *rows])


def retrieval_table(answers: Answers, words: Words) -> str:
    def line(name: str, value: Callable[[Report], str], variant: str, keywords: str) -> list[str]:
        return [words(name), *(value(answers.of(variant, keywords, [split])) for split in reversed(SPLITS))]

    def found(report: Report) -> str:
        return share(report.found, report.answerable, words)

    return table(
        [
            ["", words("Held-out questions"), words("Development questions")],
            line("Right document in the top five, question with keywords", found, NORMAL, "all"),
            line("The same with the first two keywords only", found, NORMAL, "first two"),
            line("The same with the question alone", found, NORMAL, "none"),
            line("Question alone, whole words only", found, WHOLE_WORDS, "none"),
            line(
                "Right section in the top five, question with keywords",
                lambda report: share(report.sections, report.with_section, words),
                NORMAL,
                "all",
            ),
        ]
    )


def weak_table(answers: Answers, words: Words) -> str:
    def line(name: str, variant: str, keywords: str) -> list[str]:
        report = answers.of(variant, keywords)
        return [
            words(name),
            share(report.false_weak, report.answerable, words),
            share(report.caught, report.unanswerable, words),
        ]

    return table(
        [
            [
                words("`WEAK MATCH` appeared"),
                words("although there is an answer"),
                words("and there is no answer"),
            ],
            line("Whole documentation, question with keywords", NORMAL, "all"),
            line("Whole documentation, question alone", NORMAL, "none"),
            line("Projects of ten documents, question with keywords", SMALL_PROJECTS, "all"),
            line("Projects of ten documents, question alone", SMALL_PROJECTS, "none"),
        ]
    )


def cost_table(corpora: dict[str, Any], words: Words) -> str:
    names = [
        "Documentation",
        "Documents",
        "Passages",
        "First reading",
        "Looking for changes",
        "One question",
        "Memory",
    ]
    rows = [[words(name) for name in names]]
    for corpus in CORPORA:
        timing = corpora[corpus]["timing"]
        rows.append(
            [
                words(TITLES[corpus]),
                words.number(timing["documents"]),
                words.number(timing["passages"]),
                f"{words.number(timing['first_read_seconds'], 1)} s",
                f"{timing['check_seconds'] * 1000:.0f} ms",
                f"{timing['question_seconds'] * 1000:.0f} ms",
                f"{timing['megabytes']} MB",
            ]
        )
    return table(rows)


def full_table(answers: Answers, corpora: Sequence[str], variants: Sequence[str], split: str) -> str:
    """Everything that was counted for one half of the questions."""
    rows = [
        [
            "Search",
            "Keywords",
            *(TITLES[corpus] for corpus in corpora),
            "At least named",
            "Right section",
            "Mean reciprocal rank",
            "Answerable, called weak",
            "No answer, called weak",
        ]
    ]
    for variant in variants:
        for keywords in ("all", "first two", "none"):
            each = [answers.of(variant, keywords, [split], [corpus]) for corpus in corpora]
            together = total(each)
            rows.append(
                [
                    variant,
                    keywords,
                    *(f"{report.found} of {report.answerable}" for report in each),
                    f"{together.listed} of {together.answerable}",
                    f"{together.sections} of {together.with_section}",
                    f"{together.mean_reciprocal_rank:.2f}",
                    f"{together.false_weak} of {together.answerable}",
                    f"{together.caught} of {together.unanswerable}",
                ]
            )
    return table(rows)


def about(found: dict[str, Any], script: str) -> str:
    facts = ", ".join(f"{name} {value}" for name, value in found["about"].items())
    return f"Measured by `{script}`: {facts}."


def results_page(
    results: dict[str, Any], vectors: dict[str, Any], sessions: dict[str, Any], words: Words
) -> str:
    parts = ["# Results", "Written by `evals/report.py` from the JSON files beside it."]
    parts += ["## Agents with and without the search", about(sessions, "sessions.py")]
    parts += [sessions_table(sessions["sessions"], words)]
    parts += ["## The search on its own", about(results, "measure.py")]
    parts += [
        "The columns with a documentation count the questions with the right document among the five passages."
    ]
    answers = Answers(results["corpora"])
    mixed = Answers(vectors["corpora"])
    shares = [f"vectors, share {number:g}" for number in (0.3, 0.5, 1.0)]
    for split in reversed(SPLITS):
        title = f"### {split.capitalize()} questions"
        parts += [title, full_table(answers, CORPORA, [NORMAL, SMALL_PROJECTS, WHOLE_WORDS], split)]
    parts += ["## Mixed with a ranking by meaning", about(vectors, "measure.py --vectors")]
    parts += ["Share 1 uses the meaning alone."]
    for split in reversed(SPLITS):
        parts += [f"### {split.capitalize()} questions", full_table(mixed, WITH_VECTORS, shares, split)]
    parts += ["## Time and memory", cost_table(results["corpora"], words)]
    return "\n\n".join(parts) + "\n"


def compared_methods(
    results: dict[str, Any], vectors: dict[str, Any]
) -> tuple[list[tuple[str, int, int]], int]:
    plain, mixed = Answers(results["corpora"]), Answers(vectors["corpora"])
    ways = (
        ("Words and their beginnings", plain, NORMAL),
        ("Whole words only", plain, WHOLE_WORDS),
        ("Words mixed with vectors", mixed, "vectors, share 0.3"),
        ("Vectors alone", mixed, "vectors, share 1"),
    )

    def found(answers: Answers, variant: str, keywords: str) -> int:
        return answers.of(variant, keywords, corpora=WITH_VECTORS).found

    rows = [(name, found(of, variant, "all"), found(of, variant, "none")) for name, of, variant in ways]
    return rows, plain.of(NORMAL, "all", corpora=WITH_VECTORS).answerable


def fill(readme: Path, blocks: dict[str, str]) -> None:
    text = readme.read_text(encoding="utf-8")
    for name, block in blocks.items():
        start, end = f"<!-- {name} -->", f"<!-- /{name} -->"
        before, _, rest = text.partition(start)
        _, found, after = rest.partition(end)
        if not found:
            raise ValueError(f"{readme.name} has no place for {name}")
        text = f"{before}{start}\n{block}\n{end}{after}"
    readme.write_text(text, encoding="utf-8")


def main() -> None:
    results, vectors, sessions = read("results.json"), read("vectors.json"), read("sessions.json")
    polish = read("labels.pl.json")
    languages = {"en": Words(), "pl": Words(polish)}
    (FOLDER / "RESULTS.md").write_text(
        results_page(results, vectors, sessions, languages["en"]), encoding="utf-8"
    )
    answers = Answers(results["corpora"])
    methods, questions = compared_methods(results, vectors)
    PICTURES.mkdir(exist_ok=True)
    for language, words in languages.items():
        pictures = {
            "one-question": charts.one_question(sessions["sessions"], words),
            "before-and-after": charts.before_and_after(sessions["sessions"], words),
            "kinds": charts.kinds(words),
            "pipeline": charts.pipeline(words),
            "methods": charts.methods(methods, questions, words),
        }
        for name, picture in pictures.items():
            (PICTURES / f"{name}.{language}.svg").write_text(picture, encoding="ascii")
        blocks = {
            "sessions": sessions_table(sessions["sessions"], words),
            "retrieval": retrieval_table(answers, words),
            "weak": weak_table(answers, words),
            "cost": cost_table(results["corpora"], words),
        }
        fill(READMES[language], blocks)


if __name__ == "__main__":
    main()
