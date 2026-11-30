"""Retrieval metrics on hand-written ranks: no retriever, no database.

The numbers here are small enough to check by hand. That is the reason the
metrics are written as pure functions of ranks.
"""

import pytest

from greek_law.evaluation.metrics import (
    covers,
    hit_at,
    label_ranks,
    mean,
    recall_at,
    reciprocal_rank,
)

_ART5 = "ν.5110/2024/άρθρο-5"


def test_a_label_covers_its_own_key_and_the_keys_inside_it() -> None:
    """An article label is hit by the article chunk and by its paragraphs.

    This is the rule the eval set's labels were written to. Without the
    ancestor case, q01, q10 and p02 could never be hit: their labelled articles
    exist only as paragraph chunks.
    """
    assert covers(_ART5, _ART5)
    assert covers(_ART5, f"{_ART5}/παρ-1")
    assert covers(_ART5, f"{_ART5}/παρ-1/περ-α")


def test_a_label_does_not_cover_a_key_that_only_shares_its_prefix() -> None:
    """``άρθρο-5`` does not cover ``άρθρο-50``: matching is on whole segments.

    A plain ``startswith`` would count article 50, 51 … 59 as hits for an
    article-5 label, inflating every article-level score without any error.
    """
    assert not covers(_ART5, "ν.5110/2024/άρθρο-50")
    assert not covers(_ART5, "ν.5110/2024/άρθρο-50/παρ-1")


def test_a_paragraph_label_is_not_covered_by_its_parent_article() -> None:
    """Matching runs one way: a paragraph label needs that paragraph.

    If it ran both ways, the article's opening chunk would satisfy every
    paragraph label of the article, and a paragraph-level label would mean
    nothing more than an article-level one.
    """
    assert not covers(f"{_ART5}/παρ-1", _ART5)
    assert not covers(f"{_ART5}/παρ-1", f"{_ART5}/παρ-2")


def test_label_ranks_gives_each_label_its_first_covering_position() -> None:
    """Ranks are 1-based, per label, in label order; ``None`` when not found.

    An article label covered by several chunks takes the *first* one's rank.
    Taking the last would understate MRR. An off-by-one (0-based) would
    make every reciprocal rank wrong and rank 1 a division by zero.
    """
    retrieved = [
        "ν.5110/2024/άρθρο-9",
        f"{_ART5}/παρ-2",
        "ν.5110/2024/άρθρο-11/παρ-1",
        f"{_ART5}/παρ-1",
    ]

    ranks = label_ranks(
        [[_ART5], ["ν.5110/2024/άρθρο-11/παρ-1"], ["ν.5110/2024/άρθρο-12"]], retrieved
    )

    assert ranks == [2, 3, None]


def test_a_requirement_with_alternatives_takes_the_best_rank_among_them() -> None:
    """Either the law's article or the statute's copy satisfies the requirement.

    This is q02: άρθρο 5 and the statute's άρθρο έβδομο say the same thing.
    Requiring a specific one of the two, as retrieval-v1 did, scored the
    retriever as failing for finding the copy at rank 1.
    """
    retrieved = [
        "ν.5110/2024/άρθρο-13/άρθρο-έβδομο",
        "ν.5110/2024/άρθρο-9",
        f"{_ART5}/παρ-2",
    ]

    ranks = label_ranks(
        [
            [f"{_ART5}/παρ-2", "ν.5110/2024/άρθρο-13/άρθρο-έβδομο"],
            [f"{_ART5}/παρ-2", "ν.5110/2024/άρθρο-12"],
            ["ν.5110/2024/άρθρο-12", "ν.5110/2024/άρθρο-14"],
        ],
        retrieved,
    )

    assert ranks == [1, 3, None]


def test_hit_at_counts_any_label_and_includes_rank_k() -> None:
    """Hit@k is true when *some* label is at rank ≤ k, k itself included.

    ``<`` instead of ``<=`` is the classic off-by-one: Hit@1 would be 0 for a
    perfect retriever.
    """
    assert hit_at([None, 3], 3)
    assert not hit_at([None, 4], 3)
    assert hit_at([1], 1)
    assert not hit_at([None], 20)


def test_recall_at_is_the_share_of_labels_found() -> None:
    """Recall@k counts every label, so a half-answered question scores 0.5.

    This is the difference from Hit@k, and it is why both are reported. p01's
    probe ranks [3, None] are a hit but only half the evidence.
    """
    assert recall_at([3, None], 5) == 0.5
    assert recall_at([3, 10, 4], 5) == pytest.approx(2 / 3)
    assert recall_at([3, 10, 4], 10) == 1.0


def test_reciprocal_rank_uses_the_best_label_and_is_zero_when_none_is_found() -> None:
    """RR = 1 / the best rank among the labels; a total miss contributes 0.

    Taking the first label's rank instead of the best would penalise q04
    (ranks [11, 8]) for the order its labels happen to be written in.
    """
    assert reciprocal_rank([11, 8]) == 1 / 8
    assert reciprocal_rank([None, 2]) == 0.5
    assert reciprocal_rank([None, None]) == 0.0


def test_mean_averages_booleans_as_zero_and_one() -> None:
    """Hit@k is averaged straight from booleans: True counts 1, False 0.

    Pins the Python behaviour ``summarize`` relies on (``bool`` is a subclass
    of ``int``), so a refactor to a non-numeric type would fail here.
    """
    assert mean([True, False, True, True]) == 0.75
