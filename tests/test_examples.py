"""The example files stay valid, and `init` prints the same client entries."""

import json
import shutil
import tomllib
from pathlib import Path

import pytest

from markdown_docs.config import FILE_NAME, load_project
from markdown_docs.starter import client_entries

EXAMPLES = Path(__file__).parents[1] / "examples"
REPOSITORY = "git+https://github.com/MichalSalek/markdown-docs-mcp"
COMMAND = ["uvx", "--from", REPOSITORY, "markdown-docs-mcp", "serve"]


@pytest.mark.parametrize("layout", ["one-repository", "monorepo", "several-repositories"])
def test_configuration_is_valid(tmp_path: Path, layout: str) -> None:
    shutil.copy(EXAMPLES / layout / FILE_NAME, tmp_path)
    assert load_project(tmp_path / FILE_NAME).root == tmp_path


def test_client_entries_equal_the_printed_ones() -> None:
    printed = client_entries(COMMAND)
    claude = json.loads((EXAMPLES / "clients/.mcp.json").read_text(encoding="utf-8"))["mcpServers"]
    assert claude == {"docs": {"command": COMMAND[0], "args": COMMAND[1:]}}

    codex = (EXAMPLES / "clients/.codex/config.toml").read_text(encoding="utf-8")
    assert tomllib.loads(codex)["mcp_servers"] == claude
    assert all(line in printed for line in codex.splitlines())

    opencode = json.loads((EXAMPLES / "clients/opencode.json").read_text(encoding="utf-8"))
    assert json.dumps({"mcp": opencode["mcp"]}) in printed
