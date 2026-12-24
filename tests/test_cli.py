"""The commands as a stranger types them."""

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import anyio
import pytest
from mcp import Client, StdioServerParameters

from markdown_docs import cli, starter
from markdown_docs.cli import main
from markdown_docs.config import FILE_NAME, load_project
from markdown_docs.index import DocumentIndex


@pytest.fixture
def project(corpus: Path, monkeypatch) -> Path:
    monkeypatch.chdir(corpus)
    return corpus


@pytest.fixture
def run(project: Path, capsys):
    def run(*arguments: str) -> str:
        main(arguments)
        return capsys.readouterr().out

    return run


def test_init_writes_a_file_that_works_unchanged_and_keeps_it_the_second_time(run, project: Path) -> None:
    first = run("init")
    assert f"Wrote {project / FILE_NAME}." in first
    assert "17 documents (13 current, 3 history, 1 content)" in first
    assert "claude mcp add --scope project docs -- uvx" in first
    kinds = load_project(project / FILE_NAME).kinds
    assert kinds.history == ("**/CHANGELOG.md", "**/archive/**")
    assert kinds.content == ("**/blog/**",)

    (project / FILE_NAME).write_text('name = "Mine"\n', encoding="utf-8")
    assert "is already there and stays as it is" in run("init")
    assert load_project(project / FILE_NAME).name == "Mine"


def test_init_suggests_only_places_that_exist(run, project: Path) -> None:
    shutil.rmtree(project / "blog")
    (project / "CHANGELOG.md").unlink()
    run("init", str(project))
    kinds = load_project(project / FILE_NAME).kinds
    assert (kinds.history, kinds.content) == (("**/archive/**",), ())


HERE = Path(__file__).parent


@pytest.mark.parametrize(
    ("origin", "source"),
    [
        (None, []),
        ({"url": HERE.as_uri(), "dir_info": {}}, ["--from", str(HERE)]),
        (
            {"url": "https://example.org/a/b", "vcs_info": {"vcs": "git"}},
            ["--from", "git+https://example.org/a/b"],
        ),
        (
            {"url": "https://example.org/a/b", "vcs_info": {"vcs": "git", "requested_revision": "v1"}},
            ["--from", "git+https://example.org/a/b@v1"],
        ),
    ],
)
def test_agent_starts_the_package_from_where_it_was_installed(monkeypatch, origin, source: list[str]) -> None:
    class Installed:
        def read_text(self, _: str) -> str | None:
            return json.dumps(origin) if origin else None

    monkeypatch.setattr(starter.metadata, "distribution", lambda _: Installed())
    assert starter.launch_command("serve") == ["uvx", *source, "markdown-docs-mcp", "serve"]


def test_init_in_a_folder_without_documents_says_so(run, tmp_path: Path) -> None:
    (tmp_path / "empty").mkdir()
    assert "No Markdown files here." in run("init", str(tmp_path / "empty"))


def test_command_without_a_configuration_says_what_to_do(run, project: Path, capsys) -> None:
    with pytest.raises(SystemExit) as stopped:
        run("search", "deposit")
    assert stopped.value.code == 1
    assert "or above it. Create one with: markdown-docs-mcp init" in capsys.readouterr().err


def test_search_finds_the_configuration_above_and_prints_what_an_agent_gets(
    run, project: Path, monkeypatch
) -> None:
    run("init")
    monkeypatch.chdir(project / "docs" / "adr")
    answer = run(
        "search", "When", "is", "the", "deposit", "released?", "--keywords", "return", "--limit", "1"
    )
    assert "[1] docs/deposits.md:10-13 | current" in answer
    history = run("search", "deposit released", "--kind", "history")
    assert history.startswith("[1] docs/archive/deposits-2023.md:3-5")


def test_eval_measures_one_split(run, project: Path) -> None:
    run("init")
    answers = [{"path": "docs/deposits.md", "heading": "When it is released"}]
    cases = [
        {"id": "a", "question": "When is a deposit released?", "answers": answers, "split": "development"},
        {"id": "b", "question": "When?", "answers": [{"path": "gone.md"}], "split": "held-out"},
    ]
    (project / "questions.json").write_text(json.dumps(cases), encoding="utf-8")
    assert "right document among the passages: 1 of 1" in run("eval", "questions.json")
    held_out = run("eval", "questions.json", "--split", "held-out")
    assert "names a document that is not searched: b" in held_out
    assert "missed: b" in held_out
    assert json.loads(run("eval", "questions.json", "--json"))["found"] == 1
    assert "missed: a" in run("eval", "questions.json", "--ignore", "docs/deposits.md")


def test_eval_without_questions_of_that_half_says_so(run, project: Path, capsys) -> None:
    run("init")
    (project / "questions.json").write_text("[]", encoding="utf-8")
    with pytest.raises(SystemExit):
        run("eval", "questions.json", "--split", "held-out")
    assert "questions.json has no held-out questions" in capsys.readouterr().err


def test_doctor_checks_the_log_and_damaged_files(run, project: Path, capsys) -> None:
    (project / "docs/old.md").write_bytes("# Zasady\n\nz\u0142oty\n".encode("cp1250"))
    run("init")
    assert "Not UTF-8, so some words cannot be found:\n  docs/old.md" in run("doctor")
    (project / FILE_NAME).write_text('[log]\nfile = "docs"\n', encoding="utf-8")
    with pytest.raises(SystemExit):
        run("doctor")
    assert "The questions cannot be kept in" in capsys.readouterr().err


def test_doctor_explains_what_is_searched(run, project: Path) -> None:
    (project / "link.md").symlink_to(project / "README.md")
    (project / FILE_NAME).write_text(
        'exclude = ["old/**"]\n[kinds]\nhistory = ["docs/archive"]\n[log]\nfile = "log.sqlite"\n',
        encoding="utf-8",
    )
    report = run("doctor")
    assert "17 documents (16 current, 1 history, 0 content)" in report
    assert "History:\n  docs/adr/0002-redis-queue.md\n" in report
    assert "Skipped:\n  link.md (a link to another file)\n" in report
    assert 'No document matches the history pattern "docs/archive".' in report
    assert 'No document matches the exclude pattern "old/**".' in report
    assert f"Questions are kept in {project / 'log.sqlite'}" in report
    assert "A sample question: " in report


def test_long_lists_of_the_doctor_are_cut(run, project: Path, write) -> None:
    write(project, {f"docs/archive/{number:02}.md": "# Old\n\nText.\n" for number in range(12)})
    run("init")
    assert "  docs/archive/07.md\n  and 5 more\n" in run("doctor")


def test_init_needs_a_folder(run, tmp_path: Path, capsys) -> None:
    with pytest.raises(SystemExit):
        run("init", str(tmp_path / "nowhere"))
    assert "There is no folder" in capsys.readouterr().err


@pytest.mark.parametrize("share", ["30", "-1", "x"])
def test_impossible_share_is_refused(run, share: str, capsys) -> None:
    with pytest.raises(SystemExit):
        run("eval", "questions.json", "--vectors", share)
    assert "the share has to be a number from 0 to 1" in capsys.readouterr().err


@pytest.mark.parametrize("port", ["0", "99999", "x"])
def test_impossible_port_is_refused(run, port: str, capsys) -> None:
    with pytest.raises(SystemExit):
        run("serve", "--http", port)
    assert "the port has to be a number from 1 to 65535" in capsys.readouterr().err


def test_vectors_without_their_packages_say_what_is_missing(run, project: Path, monkeypatch, capsys) -> None:
    run("init")
    question = '[{"id": "a", "question": "When?", "answers": [], "split": "development"}]'
    (project / "questions.json").write_text(question, encoding="utf-8")
    monkeypatch.setattr(cli, "find_spec", lambda _: None)
    with pytest.raises(SystemExit):
        run("eval", "questions.json", "--vectors", "0.3")
    assert "Vectors need the extra packages of markdown-docs-mcp[vectors]" in capsys.readouterr().err


def test_letter_the_console_does_not_have_is_replaced(run, project: Path) -> None:
    run("init")
    (project / "docs/setup.md").write_text("# Setup\n\nWybierz j\u0119zyk polski.\n", encoding="utf-8")
    command = [sys.executable, "-m", "markdown_docs", "search", "wybierz"]
    environment = {**os.environ, "PYTHONIOENCODING": "ascii"}
    shown = subprocess.run(command, cwd=project, env=environment, check=True, capture_output=True, text=True)
    assert "Wybierz j?zyk polski." in shown.stdout


def test_files_are_read_before_the_first_question(run, project: Path, monkeypatch) -> None:
    run("init")
    seen: list[DocumentIndex] = []

    class Server:
        def run(self, _: str) -> None:
            deadline = time.monotonic() + 10
            while not seen[0].refreshes and time.monotonic() < deadline:
                time.sleep(0.01)

    monkeypatch.setattr(cli, "build_server", lambda index, *_: seen.append(index) or Server())
    run("serve")
    assert seen[0].snapshot.files == 17


def test_agent_talks_to_the_server_over_http(run, project: Path) -> None:
    run("init")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    command = [sys.executable, "-m", "markdown_docs", "serve", "--http", str(port)]

    async def ask() -> str:
        for _ in range(100):
            try:
                async with Client(f"http://127.0.0.1:{port}/mcp") as client:
                    result = await client.call_tool("search_docs", {"query": "When is the deposit released?"})
                    return result.content[0].text
            except Exception:  # noqa: BLE001 - the server needs a moment to start
                await anyio.sleep(0.1)
        raise TimeoutError

    server = subprocess.Popen(command, cwd=project)
    try:
        assert "docs/deposits.md:10-13 | current" in anyio.run(ask)
        # A page in the browser that points its own name at this computer must not get an answer.
        json_headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        for header in ({"Host": "evil.example"}, {"Origin": "https://evil.example"}):
            request = urllib.request.Request(
                f"http://127.0.0.1:{port}/mcp", b"{}", header | json_headers, method="POST"
            )
            with pytest.raises(urllib.error.HTTPError) as refused:
                urllib.request.urlopen(request)
            assert refused.value.code in (403, 421)
    finally:
        server.terminate()
        server.wait(10)


def test_agent_talks_to_the_server_over_standard_input(run, project: Path) -> None:
    run("init")
    with (project / FILE_NAME).open("a", encoding="utf-8") as file:
        file.write('[log]\nfile = "log.sqlite"\n')

    async def ask() -> str:
        command = StdioServerParameters(
            command=sys.executable, args=["-m", "markdown_docs", "serve"], cwd=project
        )
        async with Client(command) as client:
            result = await client.call_tool("search_docs", {"query": "When is the deposit released?"})
            return result.content[0].text

    assert "docs/deposits.md:10-13 | current" in anyio.run(ask)
    assert (project / "log.sqlite").exists()
