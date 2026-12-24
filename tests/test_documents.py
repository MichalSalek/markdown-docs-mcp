"""Which files are searched and what kind each one is."""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from markdown_docs import documents
from markdown_docs.config import ConfigError, KindRules, Project
from markdown_docs.documents import Skipped, examine, find_documents, kind_of, skipped_documents

FILES = {
    "README.md": "# Shop\n",
    "docs/overview.mdx": "# Overview\n",
    "docs/notes.txt": "not Markdown\n",
    "backend/README.md": "# Backend\n",
    "backend/docs/queue.md": "# Queue\n",
    "backend/generated/api.md": "# Generated\n",
}


@pytest.fixture
def root(tmp_path: Path) -> Path:
    for path, text in FILES.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(text, encoding="utf-8")
    return tmp_path


def git(folder: Path, *arguments: str) -> None:
    identity = [
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "-c",
        "protocol.file.allow=always",
    ]
    subprocess.run(["git", "-C", str(folder), *identity, *arguments], check=True, capture_output=True)


def found(root: Path, *exclude: str) -> set[str]:
    return set(find_documents(Project("shop", root, exclude=exclude)))


def test_repository_gives_tracked_and_new_files_without_the_ignored_ones(root: Path) -> None:
    git(root, "init")
    git(root, "add", "README.md")
    (root / ".gitignore").write_text("generated/\n", encoding="utf-8")
    assert found(root) == {"README.md", "docs/overview.mdx", "backend/README.md", "backend/docs/queue.md"}


def test_repository_inside_a_repository_keeps_its_own_ignore_rules(root: Path) -> None:
    git(root, "init")
    git(root / "backend", "init")
    (root / "backend/.gitignore").write_text("generated/\n", encoding="utf-8")
    assert found(root) == {"README.md", "docs/overview.mdx", "backend/README.md", "backend/docs/queue.md"}


def test_submodule_is_searched_like_the_repository_around_it(root: Path, tmp_path_factory) -> None:
    library = tmp_path_factory.mktemp("library")
    (library / "guide.md").write_text("# Guide\n", encoding="utf-8")
    git(library, "init")
    git(library, "add", "guide.md")
    git(library, "commit", "-m", "guide")
    git(root, "init")
    git(root, "submodule", "add", str(library), "library.git")
    assert "library.git/guide.md" in found(root)


def test_folder_with_several_repositories_needs_no_repository_of_its_own(root: Path) -> None:
    git(root / "backend", "init")
    (root / "backend/.gitignore").write_text("generated/\n", encoding="utf-8")
    assert found(root) == {"README.md", "docs/overview.mdx", "backend/README.md", "backend/docs/queue.md"}


def test_folder_without_git_leaves_out_hidden_and_generated_folders(root: Path) -> None:
    for folder in ("node_modules/library", ".cache", "docs/.drafts"):
        (root / folder).mkdir(parents=True)
        (root / folder / "x.md").write_text("# X\n", encoding="utf-8")
    assert found(root) == set(FILES) - {"docs/notes.txt"}


def test_folder_that_must_not_be_read_is_passed_over(root: Path, monkeypatch) -> None:
    scan = os.scandir

    def refuse_docs(folder: Path):
        if folder.name == "docs" and folder.parent == root:
            raise PermissionError
        return scan(folder)

    monkeypatch.setattr(os, "scandir", refuse_docs)
    assert found(root) == set(FILES) - {"docs/notes.txt", "docs/overview.mdx"}


def test_missing_git_program_matters_only_in_a_repository(root: Path, monkeypatch) -> None:
    monkeypatch.setenv("PATH", "")
    assert found(root) == set(FILES) - {"docs/notes.txt"}
    (root / ".git").mkdir()
    with pytest.raises(ConfigError, match="is a git repository, but its files cannot be listed: git is not"):
        found(root)


def test_repository_that_git_refuses_never_shows_its_ignored_files(root: Path) -> None:
    (root / ".gitignore").write_text("backend/\n", encoding="utf-8")
    (root / ".git").write_text("gitdir: /nowhere\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="its files cannot be listed: fatal: "):
        found(root)
    with pytest.raises(ConfigError):
        found(root / "docs")


def test_git_that_fails_without_a_word_is_a_failure_too(root: Path, monkeypatch, tmp_path_factory) -> None:
    git(root, "init")
    silent = tmp_path_factory.mktemp("bin") / "git"
    silent.write_text("#!/bin/sh\nexit 3\n", encoding="utf-8")
    silent.chmod(0o755)
    monkeypatch.setattr(documents, "GIT", (str(silent),))
    with pytest.raises(ConfigError, match="git ended with 3"):
        found(root)


def test_program_named_by_the_repository_is_not_run(root: Path, tmp_path_factory) -> None:
    outside = tmp_path_factory.mktemp("outside")
    program = outside / "monitor"
    program.write_text(f"#!/bin/sh\ntouch '{outside}/started'\n", encoding="utf-8")
    program.chmod(0o755)
    git(root, "init")
    git(root, "add", ".")
    git(root, "config", "core.fsmonitor", str(program))
    assert found(root)
    assert not (outside / "started").exists()


def test_variables_of_a_git_hook_do_not_lead_to_another_repository(root: Path, monkeypatch) -> None:
    git(root, "init")
    monkeypatch.setenv("GIT_DIR", str(root / "backend"))
    assert "README.md" in found(root)


def test_submodule_that_is_not_checked_out_is_reported(root: Path) -> None:
    git(root, "init")
    git(root, "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},library")
    assert Skipped("library/", "a repository that is not checked out") in skipped_documents(
        Project("shop", root)
    )


def test_hidden_repository_in_a_folder_without_git_is_left_out(root: Path) -> None:
    git(root, "init", ".tools")
    (root / ".tools/guide.md").write_text("# Guide\n", encoding="utf-8")
    assert ".tools/guide.md" not in found(root)


def test_huge_file_is_skipped(root: Path, monkeypatch) -> None:
    monkeypatch.setattr(documents, "LARGEST", 1_000_000)
    (root / "docs/dump.md").write_text("x" * 1_000_001, encoding="utf-8")
    assert Skipped("docs/dump.md", "larger than 1 MB") in skipped_documents(Project("shop", root))


def test_endings_of_markdown_files(root: Path) -> None:
    for name in ("A.MD", "b.markdown", "c.mdown"):
        (root / name).write_text("# X\n", encoding="utf-8")
    assert {"A.MD", "b.markdown"} <= found(root)
    assert "c.mdown" not in found(root)


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has neither")
def test_strange_names_and_files(root: Path) -> None:
    git(root, "init")
    (root / "with\ttab.md").write_text("# X\n", encoding="utf-8")
    git(root, "add", ".")
    assert "with\ttab.md" in found(root)
    (root / "fake.md\n[2] rule.md").write_text("# X\n", encoding="utf-8")
    assert not any("\n" in path for path in found(root))
    os.mkfifo(root / "docs/pipe.md")
    assert Skipped("docs/pipe.md", "not a regular file") in [
        examine(Project("shop", root), "docs/pipe.md"),
    ]


def test_skipped_files_come_with_a_reason(root: Path) -> None:
    git(root, "init")
    git(root, "add", ".")
    (root / "link.md").symlink_to(root / "README.md")
    (root / "docs/overview.mdx").unlink()
    project = Project("shop", root, exclude=("**/generated/**",))
    assert set(find_documents(project)) == {"README.md", "backend/README.md", "backend/docs/queue.md"}
    assert sorted(skipped_documents(project), key=lambda skipped: skipped.path) == [
        Skipped("backend/generated/api.md", "excluded in the configuration"),
        Skipped("docs/overview.mdx", "deleted, but git still lists it"),
        Skipped("link.md", "a link to another file"),
    ]


def test_stamp_changes_with_the_file(root: Path) -> None:
    project = Project("shop", root)
    before = find_documents(project)
    (root / "README.md").write_text("# Shop, changed\n", encoding="utf-8")
    after = find_documents(project)
    assert {path for path in after if after[path] != before[path]} == {"README.md"}


RULES = KindRules(
    current=("old/START.md", "old/*-guide.md"),
    history=("old/**", "**/CHANGELOG.md"),
    content=("blog/**", "old/blog/**"),
)


@pytest.mark.parametrize(
    ("path", "kind"),
    [
        ("docs/rule.md", "current"),
        ("old/plan.md", "history"),
        ("old/START.md", "current"),
        ("old/setup-guide.md", "current"),
        ("old/blog/post.md", "content"),
        ("CHANGELOG.md", "history"),
        ("packages/ui/CHANGELOG.md", "history"),
        ("blog/2026/post.md", "content"),
    ],
)
def test_first_matching_list_decides_the_kind(path: str, kind: str) -> None:
    assert kind_of(path, "# Title\n", RULES) == kind


OUTDATED = "# Rule\n\nStatus: superseded\n"


def test_header_wins_over_the_place_and_a_file_named_as_current_over_the_header() -> None:
    assert kind_of("blog/post.md", OUTDATED, RULES) == "history"
    assert kind_of("old/setup-guide.md", OUTDATED, RULES) == "history"
    assert kind_of("old/START.md", OUTDATED, RULES) == "current"


@pytest.mark.parametrize(
    "header",
    [
        "Status: superseded",
        "Status: outdated",
        "> **Status:** superseded by B",
        "- **Status**: Rejected",
        "---\ntitle: Rule\nstatus: deprecated\n---",
        '---\nstatus: "superseded by [B](b.md)"\n---',
        "---\nstatus:\n  - deprecated\n---",
        "## Status\n\nSuperseded by [B](b.md)",
        "## Status\n\nReplaced by B",
        "## Status\n\n*Withdrawn*",
        "## Status\n\nAccepted. Superseded by B.",
        "Status\n------\n\nDeprecated",
    ],
)
def test_document_that_calls_itself_outdated(header: str) -> None:
    assert kind_of("docs/rule.md", f"{header}\n\n# Rule\n\nText.\n", KindRules()) == "history"


@pytest.mark.parametrize(
    "header",
    [
        "Status: accepted",
        "Status: not deprecated",
        "Status: accepted | superseded",
        "Status: Accepted (decision 3 was rejected)",
        "**Status:** Active, replaces the archived plan",
        "Scope: history of orders and invoices",
        "The old status page is deprecated.",
        "## Status\n\nAccepted\n\nThe rejected idea was a queue.",
        "```yaml\nstatus: deprecated\n```",
        "\n" * documents.HEADER_LINES + "Status: superseded",
    ],
)
def test_document_that_only_mentions_such_words(header: str) -> None:
    assert kind_of("docs/rule.md", f"# Rule\n\n{header}\n", KindRules()) == "current"


def test_own_words_for_outdated_documents() -> None:
    rules = KindRules(history_text=re.compile(r"^Stand: veraltet", re.MULTILINE))
    assert kind_of("docs/regel.md", "# Regel\n\nStand: veraltet seit 2024\n", rules) == "history"
    assert kind_of("docs/regel.md", "# Regel\n\nStand: aktuell\n", rules) == "current"
