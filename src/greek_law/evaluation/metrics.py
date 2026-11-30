"""Retrieval metrics, computed from the rank at which each label was found.

A rank is a 1-based position in the retrieved list, or ``None`` when a
requirement was not met at all. Every function here is a pure function of ranks, so
the metrics can be tested on hand-written numbers and recomputed from a stored
run without calling the retriever again.
"""

from collections.abc import Sequence

Ranks = Sequence[int | None]


def covers(label: str, key: str) -> bool:
    """True if ``key`` is the provision ``label`` names, or lies inside it.

    Matching is on whole path segments: ``…/άρθρο-5`` covers ``…/άρθρο-5/παρ-1``
    but not ``…/άρθρο-50``.
    """
    return key == label or key.startswith(label + "/")


def label_ranks(
    requirements: Sequence[list[str]], retrieved: Sequence[str]
) -> list[int | None]:
    """For each requirement, the rank of the first key any alternative covers."""
    return [
        next(
            (
                rank
                for rank, key in enumerate(retrieved, start=1)
                if any(covers(label, key) for label in alternatives)
            ),
            None,
        )
        for alternatives in requirements
    ]


def hit_at(ranks: Ranks, k: int) -> bool:
    """At least one label was found in the top ``k``."""
    return any(rank is not None and rank <= k for rank in ranks)


def recall_at(ranks: Ranks, k: int) -> float:
    """The share of labels found in the top ``k``. ``ranks`` must not be empty."""
    return sum(1 for rank in ranks if rank is not None and rank <= k) / len(ranks)


def reciprocal_rank(ranks: Ranks) -> float:
    """1 / the rank of the first label found; 0 if none was found."""
    found = [rank for rank in ranks if rank is not None]
    return 1 / min(found) if found else 0.0


def mean(values: Sequence[float]) -> float:
    """The average of ``values``, which must not be empty."""
    return sum(values) / len(values)
