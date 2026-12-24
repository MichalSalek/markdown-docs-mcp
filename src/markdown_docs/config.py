"""markdown-docs.toml as typed settings. Every mistake in the file is reported in plain words with its line."""

import difflib
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, cast, get_args

FILE_NAME = "markdown-docs.toml"

Kind = Literal["current", "history", "content"]
KINDS: tuple[Kind, ...] = get_args(Kind)
Language = Literal["any", "en", "pl"]
LANGUAGES: tuple[Language, ...] = get_args(Language)


class ConfigError(Exception):
    """A mistake in the configuration, worded for the person who has to correct it."""


@dataclass(frozen=True)
class KindRules:
    """Path patterns of the document kinds, relative to the root. A document that matches none is current."""

    current: tuple[str, ...] = ()
    history: tuple[str, ...] = ()
    content: tuple[str, ...] = ()
    history_text: re.Pattern[str] | None = None  # found near the top of a document that is not in force


@dataclass(frozen=True)
class SearchSettings:
    language: Language = "any"
    passage_chars: int = 1400
    passages_per_file: int = 2
    history_weight: float = 0.7
    content_weight: float = 0.55
    # An answer weaker than this is marked as a weak match; see `strength` in search.py. The number depends neither on
    # the size of the documentation nor on the length of the question.
    weak_below: float = 0.45

    def kind_weight(self, kind: Kind) -> float:
        return {"current": 1.0, "history": self.history_weight, "content": self.content_weight}[kind]


@dataclass(frozen=True)
class LogSettings:
    file: Path
    keep_days: int


@dataclass(frozen=True)
class Project:
    name: str
    root: Path
    exclude: tuple[str, ...] = ()
    kinds: KindRules = field(default_factory=KindRules)
    search: SearchSettings = field(default_factory=SearchSettings)
    log: LogSettings | None = None  # the questions of the agents are not kept unless a file is named


@dataclass(frozen=True)
class Source:
    """The configuration file as text, to point at the line of a mistake."""

    name: str
    text: str

    def line_of(self, table: str, key: str) -> int | None:
        current = ""
        own_table = f"{table}.{key}".lstrip(".")
        for number, line in enumerate(self.text.splitlines(), start=1):
            if header := re.match(r"\s*\[\s*([^\]]+?)\s*\]", line):
                current = header[1]
                if current == own_table:
                    return number
            elif current == table and re.match(rf"""\s*["']?{re.escape(key)}["']?\s*=""", line):
                return number
        return None

    def error(self, table: str, key: str, message: str) -> ConfigError:
        line = self.line_of(table, key)
        place = f"{self.name}, line {line}" if line else self.name
        return ConfigError(f"{place}: {message}")


class Table:
    """One table of the file. Reading a value checks its type, `finish` reports the names nobody asked for."""

    def __init__(self, source: Source, values: Mapping[str, object], name: str = "") -> None:
        self.source = source
        self.values = values
        self.name = name
        self.known: set[str] = set()

    def error(self, key: str, message: str) -> ConfigError:
        return self.source.error(self.name, key, message)

    def table(self, key: str) -> "Table":
        value = self._take(key, {})
        if not isinstance(value, dict):
            raise self.error(key, f"{key} has to be a table: put its settings under [{key}]")
        return Table(self.source, cast("dict[str, object]", value), f"{self.name}.{key}".lstrip("."))

    def text(self, key: str, default: str) -> str:
        value = self._take(key, default)
        if not isinstance(value, str):
            raise self.error(key, f'{key} has to be text in quotes, for example "{default}"')
        return value

    def expression(self, key: str) -> re.Pattern[str] | None:
        text = self.text(key, "")
        try:
            return re.compile(text, re.IGNORECASE | re.MULTILINE) if text else None
        except re.error as error:
            raise self.error(key, f"{key} is not a valid regular expression: {error}") from None

    def choice[Option: str](self, key: str, default: Option, options: tuple[Option, ...]) -> Option:
        value = self._take(key, default)
        for option in options:
            if value == option:
                return option
        raise self.error(key, f"{key} has to be one of: {', '.join(options)}")

    def texts(self, key: str) -> tuple[str, ...]:
        value = self._take(key, [])
        if not isinstance(value, list) or not all(isinstance(v, str) for v in cast("list[object]", value)):
            raise self.error(key, f'{key} has to be a list of texts, for example ["docs/archive/**"]')
        return tuple(cast("list[str]", value))

    def number(self, key: str, default: float, low: float, high: float) -> float:
        value = self._take(key, default)
        if isinstance(value, bool) or not isinstance(value, int | float) or not low <= value <= high:
            raise self.error(key, f"{key} has to be a number from {low:g} to {high:g}")
        return value

    def whole_number(self, key: str, default: int, low: int, high: int) -> int:
        value = self.number(key, default, low, high)
        if not isinstance(value, int):
            raise self.error(key, f"{key} has to be a whole number from {low} to {high}")
        return value

    def finish(self) -> None:
        for key in (key for key in self.values if key not in self.known):
            known = ", ".join(sorted(self.known))
            close = difflib.get_close_matches(key, self.known, 1)
            hint = f'Did you mean "{close[0]}"?' if close else f"Known here: {known}."
            raise self.error(key, f'unknown setting "{key}". {hint}')

    def _take(self, key: str, default: object) -> object:
        self.known.add(key)
        return self.values.get(key, default)


def read_toml(file: Path) -> Table:
    try:
        text = file.read_text(encoding="utf-8-sig")  # Some Windows editors put a mark at the start.
    except FileNotFoundError:
        raise ConfigError(f"There is no {file.name} in {file.parent}") from None
    except (OSError, UnicodeDecodeError) as error:
        raise ConfigError(f"{file} cannot be read: {error}") from None
    try:
        return Table(Source(file.name, text), tomllib.loads(text))
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"{file.name} is not valid TOML: {error}") from None


def find_config(folder: Path) -> Path:
    """The configuration of the project that `folder` belongs to: here or in the nearest folder above."""
    for candidate in (folder, *folder.parents):
        if (candidate / FILE_NAME).is_file():
            return candidate / FILE_NAME
    raise ConfigError(
        f"There is no {FILE_NAME} in {folder} or above it. Create one with: markdown-docs-mcp init"
    )


def load_project(file: Path) -> Project:
    return read_project(read_toml(file), file.parent)


def read_project(table: Table, folder: Path) -> Project:
    """Read one project from a table; relative paths start in `folder`."""
    root = (folder / Path(table.text("root", ".")).expanduser()).resolve()
    if not root.is_dir():
        raise table.error("root", f"root points to {root}, which is not a folder")
    name = table.text("name", root.name)
    kinds = table.table("kinds")
    rules = KindRules(
        current=kinds.texts("current"),
        history=kinds.texts("history"),
        content=kinds.texts("content"),
        history_text=kinds.expression("history_text"),
    )
    kinds.finish()
    search = read_search(table.table("search"))
    project = Project(name, root, table.texts("exclude"), rules, search, read_log(table.table("log"), folder))
    table.finish()
    return project


def read_search(table: Table) -> SearchSettings:
    default = SearchSettings()
    settings = SearchSettings(
        language=table.choice("language", default.language, LANGUAGES),
        passage_chars=table.whole_number("passage_chars", default.passage_chars, 200, 8000),
        passages_per_file=table.whole_number("passages_per_file", default.passages_per_file, 1, 10),
        history_weight=table.number("history_weight", default.history_weight, 0, 1),
        content_weight=table.number("content_weight", default.content_weight, 0, 1),
        weak_below=table.number("weak_below", default.weak_below, 0, 10),
    )
    table.finish()
    return settings


def read_log(table: Table, folder: Path) -> LogSettings | None:
    file = table.text("file", "")
    keep_days = table.whole_number("keep_days", 90, 1, 3650)
    table.finish()
    return LogSettings(folder / Path(file).expanduser(), keep_days) if file else None
