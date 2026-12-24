"""Tokens, folding and coverage. Letters outside ASCII are written as escapes to keep the file plain."""

import random

import bm25s
import numpy as np
import pytest

from markdown_docs.lexical import LexicalIndex, Vocabulary, fold, terms_of


def lexical(*texts: str) -> LexicalIndex:
    return LexicalIndex(Vocabulary(), [(str(number), text) for number, text in enumerate(texts)])


def test_letters_with_marks_and_strokes_fold_to_plain_ones() -> None:
    assert fold("Za\u017c\u00f3\u0142\u0107 G\u0118\u015aL\u0104 JA\u0179\u0143") == "zazolc gesla jazn"
    assert fold("Stra\u00dfe caf\u00e9 \ufb01le") == "strase cafe file"


def test_longer_word_is_matched_whole_and_by_its_beginning() -> None:
    assert terms_of("The deposit is due") == ["the", "deposit", "is", "due", "depo"]
    assert terms_of("snake_case, v2.4") == ["snake", "case", "v2", "4", "snak"]
    assert terms_of("???") == []


def test_words_of_other_scripts_are_found() -> None:
    assert terms_of("\u0417\u0430\u043b\u043e\u0433 \u6771\u4eac") == [
        "\u0437\u0430\u043b\u043e\u0433",
        "\u6771\u4eac",
        "\u0437\u0430\u043b\u043e",
    ]


def test_vowel_signs_do_not_cut_a_word() -> None:
    assert len(terms_of("\u0939\u093f\u0928\u094d\u0926\u0940")) == 1


def test_weight_grows_with_what_the_query_asks_for() -> None:
    index = lexical("tool ladder", "tool saw", "tool")
    assert 0 < index.weight("tool") < index.weight("ladder") < index.weight("ladder unknownword")
    assert index.weight("???") == 0


def test_an_inflected_word_still_matches() -> None:
    index = lexical("p\u0142atno\u015bci kart\u0105", "dostawa kurierem")
    scores = index.scores("p\u0142atno\u015b\u0107")
    assert scores[0] > 0 and scores[1] == 0


def test_exact_word_scores_higher_than_another_form_of_it() -> None:
    index = lexical("deposit", "deposits", "ladder")
    exact, other, unrelated = index.scores("deposits")[[1, 0, 2]]
    assert exact > other > unrelated == 0


def test_unit_is_a_word_found_in_one_passage_whatever_the_size() -> None:
    for size in (3, 900):
        index = lexical("saw", *(f"x{number}" for number in range(size)))
        assert index.rarity[0] == pytest.approx(1)
        assert index.scores("saw")[0] == pytest.approx(0.4)


def test_rare_word_scores_higher_than_a_common_one() -> None:
    index = lexical("tool ladder", "tool drill", "tool saw")
    assert index.scores("ladder")[0] > index.scores("tool")[0] > 0


def test_coverage_is_the_share_of_the_question_found_in_the_passage() -> None:
    index = lexical("ladder drill", "ladder", "saw")
    assert index.coverage("ladder drill", 0) == 1
    assert 0 < index.coverage("ladder drill", 1) < 0.5
    assert index.coverage("ladder drill", 2) == 0
    assert index.coverage("ladder unknownword", 0) < 0.5
    assert index.coverage("???", 0) == 0


def test_empty_index_and_unknown_words_score_nothing() -> None:
    assert lexical().scores("ladder").shape == (0,)
    assert not np.any(lexical("ladder").scores("unknown"))


def test_words_added_to_the_shared_vocabulary_later_do_not_disturb_an_older_index() -> None:
    vocabulary = Vocabulary()
    older = LexicalIndex(vocabulary, [("a", "ladder")])
    before = older.scores("ladder drill").tolist()
    LexicalIndex(vocabulary, [("a", "ladder"), ("b", "drill")])
    assert older.scores("ladder drill").tolist() == before
    assert older.coverage("drill", 0) == 0


def test_scores_equal_those_of_an_independent_bm25() -> None:
    draw = random.Random(7)
    words = ["ladder", "drill", "saw", "deposit", "deposits", "returned", "return", "member", "a", "42"]
    texts = [" ".join(draw.choices(words, k=draw.randint(1, 30))) for _ in range(60)]
    ours = lexical(*texts)
    tokens = [terms_of(text) for text in texts]
    reference = bm25s.BM25(method="lucene", k1=1.5, b=0.75)
    reference.index(tokens, show_progress=False)
    for query in ("deposit returned", "a ladder", "member 42 saw drill"):
        unit = np.log((len(texts) - 1 + 0.5) / 1.5 + 1)
        assert ours.scores(query) * unit == pytest.approx(
            reference.get_scores(sorted(set(terms_of(query)))), abs=1e-4
        )
