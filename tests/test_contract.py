"""What a connected agent sees: the tool, its parameters and the exact text of an answer."""

import json
import os
import shutil
from pathlib import Path

import anyio
import pytest
from mcp import Client
from mcp.server import MCPServer

from markdown_docs import __version__
from markdown_docs.index import DocumentIndex
from markdown_docs.server import build_server

GOLDEN = Path(__file__).parent / "golden"


@pytest.fixture
def server(corpus_index: DocumentIndex) -> MCPServer:
    return build_server(corpus_index, "markdown-docs")


def call(server: MCPServer, **arguments: object) -> str:
    async def ask() -> str:
        async with Client(server) as client:
            result = await client.call_tool("search_docs", arguments)
            assert not result.is_error, result.content
            assert result.structured_content is None
            return result.content[0].text

    return anyio.run(ask)


def golden(name: str, found: str) -> str:
    file = GOLDEN / name
    if os.environ.get("UPDATE_GOLDEN"):
        file.write_text(found, encoding="utf-8")
    return file.read_text(encoding="utf-8")


def test_tool_as_listed(server) -> None:
    async def listed() -> list[dict]:
        async with Client(server) as client:
            return [tool.model_dump(exclude_none=True) for tool in (await client.list_tools()).tools]

    found = json.dumps(anyio.run(listed), indent=1) + "\n"
    assert found == golden("tool.json", found)


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("answer", {"query": "When is the deposit released?", "keywords": "deposit return days", "limit": 3}),
        ("answer-weak", {"query": "What is the surface temperature of Jupiter?", "limit": 1}),
        ("answer-none", {"query": "xyzzy"}),
        ("answer-history", {"query": "When is the deposit released?", "kind": "history", "limit": 1}),
    ],
)
def test_text_of_an_answer(server, name: str, arguments: dict) -> None:
    found = call(server, **arguments)
    assert found + "\n" == golden(f"{name}.txt", found + "\n")


def test_values_an_agent_often_gets_wrong_are_corrected(server) -> None:
    question = "When is the deposit released?"
    assert call(server, query=question, kind="") == call(server, query=question)
    shown = [call(server, query=question, limit=limit).count("\n[") + 1 for limit in (-1, 0, 1, 10, 99)]
    assert shown == [1, 1, 1, 10, 10]


def test_server_says_its_version(server) -> None:
    async def version() -> str:
        async with Client(server) as client:
            return client.server_info.version

    assert anyio.run(version) == __version__


def test_agent_learns_why_the_files_cannot_be_listed(server, corpus: Path) -> None:
    shutil.rmtree(corpus / ".git")
    (corpus / ".git").write_text("gitdir: /nowhere\n", encoding="utf-8")

    async def ask() -> tuple[bool, str]:
        async with Client(server) as client:
            result = await client.call_tool("search_docs", {"query": "deposit"})
            return result.is_error, result.content[0].text

    failed, message = anyio.run(ask)
    assert failed
    assert "is a git repository, but its files cannot be listed: fatal: " in message


def test_unknown_kind_is_refused_and_the_question_is_required(server) -> None:
    async def errors() -> list[bool]:
        async with Client(server) as client:
            wrong_kind = await client.call_tool("search_docs", {"query": "deposit", "kind": "old"})
            no_query = await client.call_tool("search_docs", {})
            return [wrong_kind.is_error, no_query.is_error]

    assert anyio.run(errors) == [True, True]
