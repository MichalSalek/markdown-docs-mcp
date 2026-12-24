"""The first configuration of a project and the entries that connect a coding agent to it."""

import json
import shlex
from collections.abc import Iterable
from importlib import metadata
from pathlib import Path

from .config import FILE_NAME, Project
from .documents import find_documents, matches

PACKAGE = "markdown-docs-mcp"
SERVER_NAME = "docs"

# Usual places of documents that are not in force. Only those that exist in the project are written to the file.
HISTORY_PLACES = (
    "**/CHANGELOG.md",
    "**/changelogs/**",
    "**/release-notes/**",
    "**/archive/**",
    "**/archived/**",
    "**/deprecated/**",
)
CONTENT_PLACES = ("**/blog/**",)

TEMPLATE = """\
# Which Markdown files to search. Git's ignore rules apply where there is a repository.
root = "."
# exclude = ["drafts/**"]     # patterns are relative to the root; ** stands for any number of folders

[kinds]                       # everything is "current", which means in force, until you say otherwise
history = {history}
content = {content}
# history_text = "^Status: draft"   # a regular expression; a document with it near its top is history as well

[search]
language = "any"              # "en" or "pl" tells the agent which language to ask in

# [log]                       # questions of the agents, kept on this machine; off until you name a file
# file = ".markdown-docs/questions.sqlite"     # add the folder to .gitignore
# keep_days = 90
"""


def write_config(folder: Path) -> Path:
    file = folder / FILE_NAME
    paths = find_documents(Project(folder.name, folder))
    file.write_text(
        TEMPLATE.format(history=present(HISTORY_PLACES, paths), content=present(CONTENT_PLACES, paths)),
        encoding="utf-8",
    )
    return file


def present(patterns: Iterable[str], paths: Iterable[str]) -> str:
    """The patterns that match something, as a TOML list."""
    known = list(paths)
    return json.dumps([pattern for pattern in patterns if any(matches(path, (pattern,)) for path in known)])


def launch_command(command: str) -> list[str]:
    """How to start this package again: from the repository or folder it came from, else from the package index."""
    origin = metadata.distribution(PACKAGE).read_text("direct_url.json")
    source = json.loads(origin) if origin else {}
    if version := source.get("vcs_info"):
        revision = f"@{version['requested_revision']}" if "requested_revision" in version else ""
        return ["uvx", "--from", f"git+{source['url']}{revision}", PACKAGE, command]
    if "dir_info" in source:
        return ["uvx", "--from", str(Path.from_uri(source["url"])), PACKAGE, command]
    return ["uvx", PACKAGE, command]


def client_entries(command: list[str]) -> str:
    """One entry for each coding agent, ready to paste. The agent starts the server in the project folder."""
    program, *arguments = command
    opencode = {"mcp": {SERVER_NAME: {"type": "local", "command": command, "enabled": True}}}
    return f"""\
Claude Code, in the project folder:
  claude mcp add --scope project {SERVER_NAME} -- {shlex.join(command)}

Codex, in .codex/config.toml of the project:
  [mcp_servers.{SERVER_NAME}]
  command = {json.dumps(program)}
  args = {json.dumps(arguments)}

OpenCode, in opencode.json of the project:
  {json.dumps(opencode)}
"""
