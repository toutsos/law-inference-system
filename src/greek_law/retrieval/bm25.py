"""BM25: rank documents by how many of the query's *rare* words they contain.

Pure Python over already-tokenized documents. Tokenizing (Greek stemming) is
Postgres's job; ranking is ours. No database and no I/O, so it is tested alone.
"""

import math
from collections import Counter
from collections.abc import Sequence

K1 = 1.2
"""How fast repeating a word stops helping. The usual default."""

B = 0.75
"""How much a long document is penalised (0 = not at all, 1 = fully). The usual default."""


class Bm25Index:
    """Scores every document against a query; built once, queried many times."""

    def __init__(
        self, documents: Sequence[Counter[str]], k1: float = K1, b: float = B
    ) -> None:
        if not documents:
            raise ValueError("BM25 needs at least one document")
        self._documents = list(documents)
        self._lengths = [document.total() for document in self._documents]
        self._average_length = sum(self._lengths) / len(self._documents) or 1.0
        self._k1 = k1
        self._b = b

        n = len(self._documents)
        document_frequency = Counter(
            term for document in self._documents for term in document
        )
        self._idf = {
            term: math.log(1 + (n - df + 0.5) / (df + 0.5))
            for term, df in document_frequency.items()
        }

    def scores(self, query: Sequence[str]) -> list[float]:
        """One score per document, in corpus order. 0 means no query word matched."""
        terms = set(query) & self._idf.keys()
        result = []
        for document, length in zip(self._documents, self._lengths, strict=True):
            norm = self._k1 * (1 - self._b + self._b * length / self._average_length)
            score = 0.0
            for term in terms:
                tf = document[term]
                if tf:
                    score += self._idf[term] * tf * (self._k1 + 1) / (tf + norm)
            result.append(score)
        return result

    def top(self, query: Sequence[str], k: int) -> list[tuple[int, float]]:
        """The ``k`` best (position, score) pairs with score > 0, best first."""
        matched = [(i, s) for i, s in enumerate(self.scores(query)) if s > 0]
        matched.sort(key=lambda pair: (-pair[1], pair[0]))
        return matched[:k]
