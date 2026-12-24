"""The command line: init, serve, search, eval, doctor."""

import argparse
import contextlib
import json
import shlex
import sys
import threading
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict
from functools import partial
from importlib.util import find_spec
from io import TextIOWrapper
from pathlib import Path

from . import __version__
from .config import FILE_NAME, KINDS, ConfigError, Project, find_config, load_project
from .documents import Skipped, matches, skipped_documents
from .evaluation import SPLITS, Report, answers_without_a_document, evaluate, load_cases
from .index import DocumentIndex, Snapshot
from .passages import write_answer
from .question_log import QuestionLog
from .search import Blend, Question, search
from .server import build_server
from .starter import PACKAGE, client_entries, launch_command, write_config

HOST = "127.0.0.1"  # there is no login, so nobody outside this computer may connect
REPLACED = "\ufffd"  # what an undecodable byte becomes
SHOWN = 10  # documents named in one list of the doctor


def main(arguments: Sequence[str] | None = None) -> None:
    # A console or a pipe that cannot show a letter gets a question mark, not a traceback.
    if isinstance(sys.stdout, TextIOWrapper):
        sys.stdout.reconfigure(errors="replace")
    parser = build_parser()
    options = parser.parse_args(arguments)
    try:
        options.run(options)
    except ConfigError as error:
        parser.exit(1, f"{error}\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PACKAGE, description="Search the Markdown documentation of a project, also from a coding agent."
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(required=True, metavar="COMMAND")

    init = commands.add_parser("init", help=f"write {FILE_NAME} and show how to connect a coding agent")
    init.add_argument(
        "folder", nargs="?", type=Path, default=Path(), help="the project (default: this folder)"
    )
    init.set_defaults(run=run_init)

    serve = commands.add_parser("serve", help="answer a coding agent over MCP; the agent starts this itself")
    serve.add_argument(
        "--http",
        type=port,
        metavar="PORT",
        help="serve http://127.0.0.1:PORT/mcp instead of standard input; without a login",
    )
    serve.set_defaults(run=run_serve)

    find = commands.add_parser("search", help="show the answer an agent would get")
    find.add_argument("question", nargs="+")
    find.add_argument("--keywords", default="", help="words the answer is probably written in")
    find.add_argument("--kind", choices=KINDS, help="only documents of this kind")
    find.add_argument("--limit", type=int, default=5, metavar="N", help="passages to show (default: 5)")
    find.set_defaults(run=run_search)

    measure = commands.add_parser("eval", help="measure the search on questions with known answers")
    measure.add_argument("questions", type=Path, help="JSON file with the questions")
    measure.add_argument(
        "--split", choices=SPLITS, default="development", help="which half to ask (default: development)"
    )
    measure.add_argument("--without-keywords", action="store_true", help="ask with the question alone")
    measure.add_argument(
        "--vectors", type=share, default=0.0, metavar="SHARE", help="share of a ranking by meaning, 0 to 1"
    )
    measure.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="PATTERN",
        help="documents to leave out, for example reports that quote the questions",
    )
    measure.add_argument("--json", action="store_true", help="all counts in a form for programs")
    measure.set_defaults(run=run_eval)

    doctor = commands.add_parser("doctor", help="show what is searched, what is skipped and why")
    doctor.set_defaults(run=run_doctor)

    for command in (serve, find, measure, doctor):
        command.add_argument("--config", type=Path, metavar="FILE", help=f"default: the nearest {FILE_NAME}")
    return parser


def share(text: str) -> float:
    try:
        number = float(text)
    except ValueError:
        number = -1
    if not 0 <= number <= 1:
        raise argparse.ArgumentTypeError("the share has to be a number from 0 to 1")
    return number


def port(text: str) -> int:
    if text.isdecimal() and 0 < int(text) < 65536:
        return int(text)
    raise argparse.ArgumentTypeError("the port has to be a number from 1 to 65535")


def project_of(options: argparse.Namespace) -> Project:
    return load_project(options.config.resolve() if options.config else find_config(Path.cwd()))


def run_init(options: argparse.Namespace) -> None:
    folder = options.folder.resolve()
    if not folder.is_dir():
        raise ConfigError(f"There is no folder {folder}")
    file = folder / FILE_NAME
    if file.exists():
        print(f"{file} is already there and stays as it is.")
    else:
        write_config(folder)
        print(f"Wrote {file}.")
    print(count_documents(DocumentIndex(load_project(file)).refresh()))
    print(f"\nConnect your coding agent:\n\n{client_entries(launch_command('serve'))}")
    print(f"Try it here:\n  {shlex.join(launch_command('search'))} how do I run the tests")


def run_serve(options: argparse.Namespace) -> None:
    project = project_of(options)
    log = QuestionLog(project.log.file, project.log.keep_days) if project.log else None
    index = DocumentIndex(project)
    server = build_server(index, PACKAGE, partial(log.add, project.name) if log else None)
    threading.Thread(target=read_ahead, args=(index,), daemon=True).start()
    if options.http:
        # Stateless: a restart does not break agents that are already connected.
        server.run("streamable-http", host=HOST, port=options.http, stateless_http=True, json_response=True)
    else:
        server.run("stdio")


def read_ahead(index: DocumentIndex) -> None:
    """Read the files while the agent is still thinking, so that its first question does not wait for them."""
    with contextlib.suppress(ConfigError):  # The first question reports it to the agent.
        index.refresh()


def run_search(options: argparse.Namespace) -> None:
    project = project_of(options)
    question = Question(" ".join(options.question), options.keywords, options.kind, max(options.limit, 1))
    print(write_answer(search(DocumentIndex(project).refresh(), question, project.search)).text)


def run_eval(options: argparse.Namespace) -> None:
    project = project_of(options)
    cases = [case for case in load_cases(options.questions) if case.split == options.split]
    if not cases:
        raise ConfigError(f"{options.questions} has no {options.split} questions")
    snapshot = DocumentIndex(project).refresh()
    if missing := answers_without_a_document(snapshot, cases):
        print(f"The answer to these questions names a document that is not searched: {', '.join(missing)}")
    blend = meaning_blend(options.vectors) if options.vectors else None
    report = evaluate(
        snapshot,
        cases,
        project.search,
        keywords=not options.without_keywords,
        ignored_paths=snapshot.paths_matching(tuple(options.ignore)),
        blend=blend,
    )
    print(json.dumps(asdict(report)) if options.json else describe_report(report))


def meaning_blend(weight: float) -> Blend:
    if not find_spec("sentence_transformers"):
        raise ConfigError(f"Vectors need the extra packages of {PACKAGE}[vectors]; see the README")
    from .vectors import MeaningRanker

    return Blend(MeaningRanker(Path.home() / ".cache" / PACKAGE), weight)


def describe_report(report: Report) -> str:
    return "\n".join(
        [
            f"right document among the passages: {report.found} of {report.answerable}",
            f"  its mean reciprocal rank:        {report.mean_reciprocal_rank:.2f}",
            f"  right section among them:        {report.sections} of {report.with_section}",
            f"right document at least named:     {report.listed} of {report.answerable}",
            f"answerable, but called weak:       {report.false_weak} of {report.answerable}",
            f"without an answer, called weak:    {report.caught} of {report.unanswerable}",
            f"missed: {', '.join(report.missed) or 'none'}",
        ]
    )


def run_doctor(options: argparse.Namespace) -> None:
    project = project_of(options)
    index = DocumentIndex(project)
    snapshot = index.refresh()
    print(f"{project.name}: {project.root}")
    print(count_documents(snapshot))
    if index.refreshes:
        print(f"Reading all of them took {index.refreshes[-1].seconds} s; later only changed files are read.")
    if project.log:
        QuestionLog(
            project.log.file, project.log.keep_days
        )  # fails here instead of when the agent starts the server
        print(f"Questions are kept in {project.log.file}")
    else:
        print("Questions are not kept.")
    for kind in ("history", "content"):
        paths = {passage.path for passage in snapshot.passages if passage.kind == kind}
        print_some(f"{kind.capitalize()}:", sorted(paths))
    skipped = skipped_documents(project)
    print_some("Skipped:", [f"{item.path} ({item.reason})" for item in skipped])
    damaged = {passage.path for passage in snapshot.passages if REPLACED in passage.text}
    print_some("Not UTF-8, so some words cannot be found:", sorted(damaged))
    print_unused_patterns(project, snapshot, skipped)
    if snapshot.passages:
        sample = Question(" ".join(snapshot.passages[0].headings) or snapshot.passages[0].path, limit=1)
        print(f"\nA sample question: {sample.text}\n")
        print(write_answer(search(snapshot, sample, project.search)).text)


def count_documents(snapshot: Snapshot) -> str:
    if not snapshot.files:
        return "No Markdown files here. Is this the right folder, and does git not ignore them?"
    kinds = Counter({passage.path: passage.kind for passage in snapshot.passages}.values())
    shares = [f"{kinds[kind]} {kind}" for kind in KINDS]
    if empty := snapshot.files - kinds.total():
        shares.append(f"{empty} without text")
    return f"{snapshot.files} documents ({', '.join(shares)}) in {len(snapshot.passages)} passages."


def print_some(title: str, items: Sequence[str]) -> None:
    if items:
        print("\n  ".join([title, *items[:SHOWN]]))
    if len(items) > SHOWN:
        print(f"  and {len(items) - SHOWN} more")


def print_unused_patterns(project: Project, snapshot: Snapshot, skipped: Sequence[Skipped]) -> None:
    """A pattern without a match is usually a mistake, for example `docs/old` instead of `docs/old/**`."""
    searched = {passage.path for passage in snapshot.passages}
    lists = {
        "exclude": (project.exclude, {item.path for item in skipped}),
        "current": (project.kinds.current, searched),
        "history": (project.kinds.history, searched),
        "content": (project.kinds.content, searched),
    }
    for name, (patterns, paths) in lists.items():
        for pattern in patterns:
            if not any(matches(path, (pattern,)) for path in paths):
                print(f'No document matches the {name} pattern "{pattern}".')
