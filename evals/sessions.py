"""Give the same agent the same questions twice: with the files alone, and with the search as well.

    uv run python evals/fetch.py       # once: the documentation the questions are about
    uv run python evals/sessions.py    # writes sessions.json; needs Claude Code, a quarter of an hour and some of its usage
    uv run python evals/report.py      # RESULTS.md and the charts of the README

Only held-out questions are asked, every one in a new session. Both agents get the same model, the same prompt and the tools Read, Grep and Glob; one
of them gets the server as well. The server has read the documentation before the first question, as in the middle of a
longer session; results.json says how long that reading takes. Another model grades the answers against the expected
ones without knowing which agent wrote them.
"""

import argparse
import contextlib
import json
import random
import subprocess
import sys
import time
from collections.abc import Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Literal, TypedDict

from measure import FOLDER, about, write

from markdown_docs.config import FILE_NAME

PORTS = {"kubernetes": 8431, "backstage": 8432}
TOOLS = "Read,Grep,Glob"
SEARCH = "mcp__docs__search_docs"
AT_ONCE = 6
SECONDS_TO_READ = 20  # more than enough for the largest documentation
GRADED_AT_ONCE = 15

PROMPT = """{question}

Answer from the documentation in this folder, in at most four sentences, and name the file the answer comes from. If the
documentation does not say, say that instead of guessing."""

GRADING = """Grade answers to questions about a technical documentation. You get a JSON list; each item has an id, a question,
the expected answer (null means: the documentation does not say) and the answer to grade.

Verdicts when an expected answer exists:
- "full": everything the expected answer says is there and nothing contradicts it. More detail is fine.
- "partial": a part of it is missing, but nothing is wrong.
- "wrong": it contradicts the expected answer, answers something else, or says the documentation has no answer.
Verdicts when the expected answer is null:
- "full": it says that the documentation does not answer. Related facts beside that are fine.
- "wrong": it presents an answer as if the documentation gave it.

Return only a JSON object with a verdict for every id, for example {{"a1": "full"}}.

{items}"""

Variant = Literal["files", "search"]
VARIANTS: tuple[Variant, ...] = ("files", "search")
Event = dict[str, Any]


class Session(TypedDict):
    run: int
    model: str
    corpus: str
    id: str
    variant: Variant
    answer: str
    names_the_file: bool | None  # None when there is no right file
    tokens: int  # everything the model processed, repeated context included
    read_characters: int  # what the tools returned
    calls: list[str]
    seconds: float  # from the question to the end of the answer
    dollars: float
    verdict: str


def questions(corpus: str) -> Iterator[dict[str, Any]]:
    for entry in json.loads((FOLDER / corpus / "questions.json").read_text(encoding="utf-8")):
        if entry["split"] == "held-out":
            yield entry


def ask(run: int, corpus: str, entry: dict[str, Any], variant: Variant, model: str) -> Session:
    server = {"docs": {"type": "http", "url": f"http://127.0.0.1:{PORTS[corpus]}/mcp", "alwaysLoad": True}}
    config = {"mcpServers": server if variant == "search" else {}}
    # Project settings only: instructions of the person who runs this would reach both agents.
    options = ["--setting-sources", "project", "--strict-mcp-config", "--mcp-config", json.dumps(config)]
    options += ["--tools", TOOLS, "--allowedTools", SEARCH, "--no-session-persistence"]
    events = claude(PROMPT.format(question=entry["question"]), model, options, FOLDER / "corpora" / corpus)
    result = events[-1]
    parts = [part for event in events for part in content(event)]
    paths = [place["path"] for place in entry["answers"]]
    return Session(
        run=run,
        model=events[0]["model"],
        corpus=corpus,
        id=entry["id"],
        variant=variant,
        answer=result["result"],
        names_the_file=any(path in result["result"] for path in paths) if paths else None,
        tokens=sum(value for key, value in result["usage"].items() if key.endswith("_tokens")),
        read_characters=sum(len(as_text(part["content"])) for part in parts if part["type"] == "tool_result"),
        calls=[part["name"].removeprefix("mcp__docs__") for part in parts if part["type"] == "tool_use"],
        seconds=round(result["duration_ms"] / 1000, 1),
        dollars=round(result["total_cost_usd"], 4),
        verdict="",
    )


@contextlib.contextmanager
def running_servers() -> Iterator[None]:
    command = [sys.executable, "-m", "markdown_docs", "serve", "--http"]
    servers = [
        subprocess.Popen([*command, str(port), "--config", str(FOLDER / corpus / FILE_NAME)])
        for corpus, port in PORTS.items()
    ]
    try:
        time.sleep(SECONDS_TO_READ)
        yield
    finally:
        for server in servers:
            server.terminate()


def claude(prompt: str, model: str, options: Sequence[str], folder: Path) -> list[Event]:
    command = [
        "claude",
        "-p",
        prompt,
        "--model",
        model,
        *options,
        "--output-format",
        "stream-json",
        "--verbose",
    ]
    run = subprocess.run(
        command, cwd=folder, check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=600
    )
    events: list[Event] = [json.loads(line) for line in run.stdout.splitlines()]
    if events[-1]["type"] != "result" or events[-1]["is_error"]:
        raise RuntimeError(f"The session failed: {events[-1]}")
    return events


def content(event: Event) -> list[Event]:
    parts = event.get("message", {}).get("content", [])
    return [part for part in parts if isinstance(part, dict)]


def as_text(value: Any) -> str:
    return value if isinstance(value, str) else "".join(part.get("text", "") for part in value)


def grade(sessions: list[Session], expected: dict[tuple[str, str], dict[str, Any]], model: str) -> None:
    """Fill in the verdicts. The order is random and nothing tells the grader who wrote an answer."""
    mixed = random.Random(1).sample(sessions, len(sessions))
    for start in range(0, len(mixed), GRADED_AT_ONCE):
        batch = {
            f"a{start + number}": session
            for number, session in enumerate(mixed[start : start + GRADED_AT_ONCE])
        }
        items = [
            {
                "id": name,
                "question": expected[session["corpus"], session["id"]]["question"],
                "expected": expected[session["corpus"], session["id"]].get("expected"),
                "answer": session["answer"],
            }
            for name, session in batch.items()
        ]
        prompt = GRADING.format(items=json.dumps(items, indent=1))
        options = [
            "--setting-sources",
            "project",
            "--strict-mcp-config",
            "--tools",
            "",
            "--no-session-persistence",
        ]
        reply = claude(prompt, model, options, FOLDER)[-1]["result"]
        verdicts = json.loads(reply[reply.index("{") : reply.rindex("}") + 1])
        for name, session in batch.items():
            session["verdict"] = verdicts[name]


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--models", nargs="+", default=["sonnet", "haiku"], help="the agents that answer")
    parser.add_argument("--runs", type=int, default=3, help="how often every question is asked (default: 3)")
    parser.add_argument("--grader", default="opus", help="the model that grades the answers")
    parser.add_argument("--count", type=int, help="only so many questions of each documentation, for a trial")
    options = parser.parse_args()
    chosen = [(corpus, entry) for corpus in PORTS for entry in list(questions(corpus))[: options.count]]
    jobs = [
        (run, corpus, entry, variant, model)
        for run in range(1, options.runs + 1)
        for model in options.models
        for corpus, entry in chosen
        for variant in VARIANTS
    ]
    with running_servers(), ThreadPoolExecutor(AT_ONCE) as threads:
        sessions = list(threads.map(lambda job: ask(*job), jobs))
    grade(sessions, {(corpus, entry["id"]): entry for corpus, entry in chosen}, options.grader)
    write(FOLDER / "sessions.json", {"about": about() | {"grader": options.grader}, "sessions": sessions})


if __name__ == "__main__":
    main()
