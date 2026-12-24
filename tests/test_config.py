"""The configuration file and the words a person gets for each mistake in it."""

from pathlib import Path

import pytest

from markdown_docs.config import (
    FILE_NAME,
    ConfigError,
    KindRules,
    LogSettings,
    Project,
    SearchSettings,
    find_config,
    load_project,
)


@pytest.fixture
def load(tmp_path: Path):
    def load(text: str) -> Project:
        file = tmp_path / FILE_NAME
        file.write_text(text, encoding="utf-8")
        return load_project(file)

    return load


def test_empty_file_means_the_folder_it_is_in_with_the_defaults(load, tmp_path: Path) -> None:
    assert load("") == Project(name=tmp_path.name, root=tmp_path, kinds=KindRules(), search=SearchSettings())


def test_every_setting_is_read(load, tmp_path: Path) -> None:
    (tmp_path / "shop").mkdir()
    project = load("""
        name = "The shop"
        root = "shop"
        exclude = ["drafts/**"]
        [kinds]
        current = ["old/START.md"]
        history = ["old/**"]
        content = ["blog/**"]
        [search]
        language = "pl"
        passage_chars = 900
        passages_per_file = 3
        history_weight = 1
        content_weight = 0.25
        weak_below = 1.5
        [log]
        file = "log/questions.sqlite"
        keep_days = 7
    """)
    assert project == Project(
        name="The shop",
        root=tmp_path / "shop",
        exclude=("drafts/**",),
        kinds=KindRules(("old/START.md",), ("old/**",), ("blog/**",)),
        search=SearchSettings("pl", 900, 3, 1, 0.25, 1.5),
        log=LogSettings(tmp_path / "log/questions.sqlite", 7),
    )


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('naem = "x"', 'line 1: unknown setting "naem". Did you mean "name"?'),
        ("\n[search]\nzzz = 1", 'line 3: unknown setting "zzz". Known here: content_weight, history_weight'),
        ("[serach]\nweak_below = 1", 'line 1: unknown setting "serach". Did you mean "search"?'),
        ("name = 5", 'line 1: name has to be text in quotes, for example "'),
        ('kinds = "x"', "line 1: kinds has to be a table: put its settings under [kinds]"),
        ('[kinds]\nhistory = "old/**"', "line 2: history has to be a list of texts"),
        ('[kinds]\nhistory_text = "("', "line 2: history_text is not a valid regular expression: "),
        ("[kinds]\nhistory = [1]", "line 2: history has to be a list of texts"),
        ('[search]\nlanguage = "polish"', "line 2: language has to be one of: any, en, pl"),
        ("[search]\nhistory_weight = 2", "line 2: history_weight has to be a number from 0 to 1"),
        ("[search]\nhistory_weight = true", "line 2: history_weight has to be a number from 0 to 1"),
        (
            "[search]\npassage_chars = 900.5",
            "line 2: passage_chars has to be a whole number from 200 to 8000",
        ),
        ('root = "nowhere"', "line 1: root points to "),
        ("root = ", "is not valid TOML: Invalid value (at end of document)"),
    ],
)
def test_mistake_is_named_with_its_line(load, text: str, message: str) -> None:
    with pytest.raises(ConfigError) as error:
        load(text)
    assert str(error.value).startswith(FILE_NAME)
    assert message in str(error.value)


def test_words_of_outdated_documents_ignore_case_and_match_any_line(load) -> None:
    pattern = load("[kinds]\nhistory_text = '^status: draft'").kinds.history_text
    assert pattern and pattern.search("# Plan\nStatus: Draft")


def test_mark_at_the_start_of_the_file_is_accepted(load) -> None:
    assert load('\ufeffname = "x"').name == "x"


def test_missing_file_is_named(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match=f"There is no {FILE_NAME} in "):
        load_project(tmp_path / FILE_NAME)


def test_configuration_of_the_nearest_folder_above_is_used(tmp_path: Path) -> None:
    inner = tmp_path / "docs" / "guides"
    inner.mkdir(parents=True)
    with pytest.raises(ConfigError, match="or above it"):
        find_config(inner)
    (tmp_path / FILE_NAME).touch()
    assert find_config(inner) == tmp_path / FILE_NAME
