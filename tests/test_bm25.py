"""BM25 ranking (``bm25.py``): pure functions over already-stemmed tokens.

Documents here are tiny Counters of made-up lexemes, so each test isolates one
property of the formula: rarity (IDF), saturation (k1), length (b).
"""

from collections import Counter

import pytest

from greek_law.retrieval.bm25 import Bm25Index


def _doc(*terms: str) -> Counter[str]:
    return Counter(terms)


def test_a_rare_word_outweighs_a_common_one() -> None:
    """A document matching the rare query word ranks above one matching the common word more often.

    This is the V5 probe's failure: Postgres's ts_rank put άρθρο 30 (many
    «άρθρο») above άρθρο 58 (one «58»). Without IDF, «άρθρο 58» questions
    keep missing.
    """
    index = Bm25Index(
        [
            _doc("αρθρ", "αρθρ", "αρθρ", "εταιρ"),  # common word, three times
            _doc("αρθρ", "58", "εταιρ", "σκοπ"),  # the rare word once
            _doc("αρθρ", "εταιρ", "σκοπ", "μελ"),
            _doc("αρθρ", "εταιρ", "μελ", "σκοπ"),
        ]
    )

    [(best, _), *_] = index.top(["αρθρ", "58"], k=4)

    assert best == 1


def test_a_word_in_every_document_never_lowers_a_score() -> None:
    """A query word present in all documents adds a small positive amount, never a negative one.

    The textbook IDF, log((N - df + 0.5) / (df + 0.5)), is negative when a
    word is in more than half the documents. Then «άρθρο», which is in every
    chunk's header, would *penalise* the chunks that contain it.
    """
    index = Bm25Index([_doc("αρθρ", "58"), _doc("αρθρ", "47"), _doc("αρθρ", "3")])

    with_common = index.scores(["αρθρ", "58"])
    without = index.scores(["58"])

    assert with_common[0] > without[0]
    assert all(score > 0 for score in index.scores(["αρθρ"]))


def test_repeating_a_word_helps_less_and_less() -> None:
    """Term frequency saturates: ten occurrences score far less than ten times one.

    Without saturation a long paragraph repeating «εργαζόμενος» would beat
    the short paragraph that actually answers, the q03 pattern from V4
    («long names win over short answers»).
    """
    index = Bm25Index([_doc("εργαζ"), _doc(*["εργαζ"] * 10), _doc("αλλο")])

    once, ten_times, _ = index.scores(["εργαζ"])

    assert ten_times > once
    assert ten_times < 3 * once


def test_a_longer_document_with_the_same_matches_ranks_lower() -> None:
    """Length normalisation: the same one match counts more in a short document.

    A match in a two-word paragraph is more telling than the same match in a
    long one; without ``b`` the long one would win ties by accident.
    """
    index = Bm25Index(
        [
            _doc("58", "σκοπ"),
            _doc("58", *[f"λεξ{i}" for i in range(20)]),
        ]
    )

    short, long = index.scores(["58"])

    assert short > long


def test_documents_without_any_query_word_are_left_out() -> None:
    """``top`` returns only documents that match at least one query word.

    Padding the result with zero-score documents would hand RRF fusion
    (step 3) fake ranks, and an arbitrary chunk would gain fused score.
    """
    index = Bm25Index([_doc("58"), _doc("47"), _doc("3")])

    assert index.top(["58"], k=3) == [(0, index.scores(["58"])[0])]


def test_a_query_of_unknown_words_returns_nothing() -> None:
    """Words that appear in no document score nothing and raise nothing."""
    index = Bm25Index([_doc("58"), _doc("47")])

    assert index.top(["ανυπαρκτ"], k=5) == []
    assert index.scores(["ανυπαρκτ"]) == [0.0, 0.0]


def test_top_returns_at_most_k_best_first_with_ties_by_position() -> None:
    """Results are sorted by score, cut at ``k``; equal scores keep corpus order.

    Without a tie-break, equal scores would come back in an order that can
    change between runs, and V4's "same input → same ranks" guarantee for
    ``poe eval`` would no longer hold.
    """
    index = Bm25Index([_doc("58"), _doc("58"), _doc("58"), _doc("47")])

    top = index.top(["58"], k=2)

    assert [position for position, _ in top] == [0, 1]


def test_an_empty_corpus_is_refused() -> None:
    """Building an index over no documents raises.

    An empty index would answer every question with nothing, which reads as
    "no keyword match" instead of "the corpus was never loaded".
    """
    with pytest.raises(ValueError):
        Bm25Index([])
