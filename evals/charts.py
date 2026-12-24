"""The pictures of the README. Every number in them comes from the files that measure.py and sessions.py wrote."""

import statistics
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from drawing import MARGIN, WIDTH, Drawing

Session = dict[str, Any]


@dataclass(frozen=True)
class Words:
    """The language of a picture: its texts and the way it writes numbers."""

    translations: Mapping[str, str] | None = None  # None: as it is, in English

    def __call__(self, text: str) -> str:
        return text if self.translations is None else self.translations[text]

    def number(self, value: float, decimals: int = 0) -> str:
        written = f"{value:,.{decimals}f}"
        return written if self.translations is None else written.translate(str.maketrans(",.", " ,"))

    def dollars(self, value: float) -> str:
        return f"${self.number(value, 2)}" if self.translations is None else f"{self.number(value, 2)} $"


BAR = 18
ROW = 94


@dataclass(frozen=True)
class Measure:
    label: str
    hint: str
    of: Callable[[Sequence[Session]], float]
    decimals: int = 0


def model_name(model: str) -> str:
    """claude-sonnet-5-6 is Claude Sonnet 5.6."""
    maker, family, *version = model.split("-")
    return f"{maker} {family}".title() + f" {'.'.join(version)}"


def models(sessions: Sequence[Session]) -> list[str]:
    return list(dict.fromkeys(session["model"] for session in sessions))


def answerable(sessions: Sequence[Session]) -> list[Session]:
    return [session for session in sessions if session["names_the_file"] is not None]


def complete(sessions: Sequence[Session]) -> float:
    asked = answerable(sessions)
    return 100 * sum(session["verdict"] == "full" for session in asked) / len(asked)


def mean(name: str) -> Callable[[Sequence[Session]], float]:
    return lambda sessions: statistics.mean(session[name] for session in sessions)


MEASURES = (
    Measure("Text the agent read", "characters per question", mean("read_characters")),
    Measure("Tokens processed", "per question", mean("tokens")),
    Measure(
        "Tool calls",
        "per question",
        lambda sessions: statistics.mean(len(session["calls"]) for session in sessions),
        decimals=1,
    ),
    Measure(
        "Time to the answer",
        "median, seconds",
        lambda sessions: statistics.median(session["seconds"] for session in sessions),
        decimals=1,
    ),
    Measure("Complete answers", "% of the questions with an answer, more is better", complete),
)


def before_and_after(sessions: Sequence[Session], words: Words) -> str:
    """The same agent on the files alone and with the search, one column for each model."""
    drawing = Drawing(words("The same agent with the files alone and with the search"))
    questions = len({(session["corpus"], session["id"]) for session in sessions})
    title = words("The same {} questions with and without the search").format(questions)
    drawing.text(MARGIN, 38, title, "title")
    legend(drawing, 62, [("orange", words("files alone")), ("blue", words("files and the search"))])
    column = (WIDTH - 2 * MARGIN) / 2
    groups = {
        (model, variant): [s for s in sessions if s["model"] == model and s["variant"] == variant]
        for model in models(sessions)
        for variant in ("files", "search")
    }
    for number, model in enumerate(models(sessions)):
        with drawing.moved(MARGIN + number * column, 92):
            drawing.text(0, 14, model_name(model), "label")
            for row, measure in enumerate(MEASURES):
                longest = max(measure.of(group) for group in groups.values())  # one scale for both models
                with drawing.moved(0, 36 + row * ROW):
                    drawing.text(0, 12, words(measure.label), "label")
                    drawing.text(0, 29, words(measure.hint), "hint")
                    for line, (variant, style) in enumerate((("files", "orange"), ("search", "blue"))):
                        value = measure.of(groups[model, variant])
                        length = value / longest * (column - 110)
                        drawing.bar(0, 36 + line * (BAR + 2), length, BAR, style)
                        shown = words.number(value, measure.decimals)
                        drawing.text(length + 8, 50 + line * (BAR + 2), shown)
    return drawing.svg(92 + 40 + len(MEASURES) * ROW + 12)


def methods(rows: Sequence[tuple[str, int, int]], questions: int, words: Words) -> str:
    """Ways to search compared: found documents with the agent's keywords and with the question alone."""
    drawing = Drawing(words("Right document in the top five, by the way of searching"))
    drawing.text(MARGIN, 38, words("Right document among the five passages"), "title")
    note = words("{} questions about the Kubernetes documentation in English and Polish").format(questions)
    drawing.text(MARGIN, 58, note, "hint")
    legend(drawing, 82, [("blue", words("question with keywords")), ("aqua", words("question alone"))])
    start = 270
    for number, (name, with_keywords, alone) in enumerate(rows):
        with drawing.moved(MARGIN, 108 + number * 58):
            drawing.text(0, 25, words(name), "label")
            for line, (value, style) in enumerate(((with_keywords, "blue"), (alone, "aqua"))):
                length = value / questions * (WIDTH - 2 * MARGIN - start - 40)
                drawing.bar(start, line * (BAR + 2), length, BAR, style)
                drawing.text(start + length + 8, 14 + line * (BAR + 2), str(value))
    return drawing.svg(108 + len(rows) * 58 + 8)


def legend(drawing: Drawing, y: float, entries: Sequence[tuple[str, str]]) -> None:
    x: float = MARGIN
    for style, name in entries:
        drawing.box(x, y - 11, 12, 12, style, 3)
        drawing.text(x + 18, y, name)
        x += 18 + 7.6 * len(name) + 24


def kinds(words: Words) -> str:
    """Two documents that disagree, and what tells the agent which one to follow."""
    drawing = Drawing(words("Two documents disagree; the label says which one is in force"))
    drawing.text(MARGIN, 38, words("Two documents, two answers"), "title")
    drawing.text(MARGIN, 58, words("The agent asks: when is the deposit released?"), "hint")
    width = (WIDTH - 2 * MARGIN - 20) / 2
    cards = (
        ("docs/deposits.md:10-13", "current", "blue", "two days after the return", "In force. Comes first."),
        (
            "docs/archive/deposits-2023.md:3-5",
            "history",
            "gray",
            "seven days after the return",
            "The old rule. Ranked lower, not hidden.",
        ),
    )
    for number, (path, kind, style, answer, meaning) in enumerate(cards):
        with drawing.moved(MARGIN + number * (width + 20), 78):
            drawing.box(0, 0, width, 128, "panel")
            drawing.text(16, 26, path, "mono")
            drawing.box(width - 84, 11, 68, 22, style, 11)
            drawing.text(width - 50, 26.5, kind, "inside", "middle")
            drawing.text(16, 62, words("The deposit is released"))
            drawing.text(16, 82, words(answer), "label")
            drawing.text(16, 110, words(meaning), "hint")
    return drawing.svg(78 + 128 + MARGIN)


def one_question(sessions: Sequence[Session], words: Words) -> str:
    """What a question costs the agent, drawn as the text it has to read. Averages over all sessions."""
    drawing = Drawing(words("What the agent reads to answer one question"))
    drawing.text(MARGIN, 38, words("What the agent reads to answer one question"), "title")
    note = words("One sheet stands for about 1,000 characters; averages over {} sessions").format(
        len(sessions)
    )
    drawing.text(MARGIN, 58, note, "hint")
    width = (WIDTH - 2 * MARGIN - 20) / 2
    panels = (
        ("files", "orange", "Files alone", "searches for words, opens files, reads around them"),
        ("search", "blue", "With the search", "asks once, gets passages with their place and kind"),
    )
    for number, (variant, style, name, how) in enumerate(panels):
        chosen = [session for session in sessions if session["variant"] == variant]
        characters = mean("read_characters")(chosen)
        calls = statistics.mean(len(session["calls"]) for session in chosen)
        with drawing.moved(MARGIN + number * (width + 20), 78):
            drawing.box(0, 0, width, 196, "panel")
            drawing.box(16, 16, 12, 12, style, 3)
            drawing.text(36, 27, words(name), "label")
            drawing.text(16, 50, words(how), "hint")
            for sheet in range(round(characters / 1000)):
                left, top = 16 + sheet % 10 * 36, 66 + sheet // 10 * 42
                drawing.box(left, top, 27, 34, "card", 3)
                for line, length in enumerate((17, 13, 17, 10)):
                    drawing.box(left + 5, top + 7 + line * 6, length, 2.5, style, 1)
            summary = words("{} characters, {} tool calls").format(
                words.number(characters), words.number(calls, 1)
            )
            drawing.text(16, 180, summary, "label")
    return drawing.svg(78 + 196 + MARGIN)


def pipeline(words: Words) -> str:
    """The way of a question through the server."""
    drawing = Drawing(words("The way of a question through the server"))
    drawing.text(MARGIN, 38, words("What happens with a question"), "title")
    steps = (
        ("1", "Look", "which files are", "new or changed"),
        ("2", "Read", "only those, cut", "at the headings"),
        ("3", "Match", "words and their", "beginnings"),
        ("4", "Weigh", "in force above", "history"),
        ("5", "Judge", "is the match", "strong enough?"),
    )
    gap = 20
    width = (WIDTH - 2 * MARGIN - gap * (len(steps) - 1)) / len(steps)
    for number, (digit, name, first, second) in enumerate(steps):
        with drawing.moved(MARGIN + number * (width + gap), 58):
            drawing.box(0, 0, width, 96, "panel")
            drawing.box(12, 13, 20, 20, "blue", 10)
            drawing.text(22, 27.5, digit, "inside", "middle")
            drawing.text(40, 28, words(name), "label")
            drawing.text(12, 58, words(first), "hint")
            drawing.text(12, 76, words(second), "hint")
            if number:
                drawing.arrow(-gap + 3, 48, -3, 48)
    left = WIDTH - MARGIN - width
    drawing.arrow(left + width / 2, 157, left + width / 2, 182)
    outcomes = (
        ("blue", "yes", "passages with their place and kind, then more documents by name"),
        ("orange", "no", "the same, below WEAK MATCH: search the files as well"),
    )
    for number, (style, name, meaning) in enumerate(outcomes):
        with drawing.moved(MARGIN, 186 + number * 38):
            drawing.box(0, 0, WIDTH - 2 * MARGIN, 32, "panel")
            drawing.box(12, 6, 44, 20, style, 10)
            drawing.text(34, 20.5, words(name), "inside", "middle")
            drawing.text(68, 21, words(meaning))
    return drawing.svg(186 + 76 + MARGIN - 8)
