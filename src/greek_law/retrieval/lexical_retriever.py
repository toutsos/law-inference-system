"""A :class:`Retriever` that ranks chunks by BM25 over Greek word stems.

Postgres does the language work (``to_tsvector('greek', …)``: stems, accents,
capitals); :class:`Bm25Index` does the ranking in Python. The index is built
once, when the retriever is created, from every chunk's ``embedding_text``:
the same citation, title and text the vector search embeds, so a number that
appears only in the citation («άρθρο 58») is searchable.
"""

from collections import Counter
from typing import Any

import psycopg

from greek_law.ingestion.chunking import Chunk
from greek_law.retrieval.bm25 import Bm25Index
from greek_law.retrieval.retriever import DEFAULT_K, RetrievedChunk

TEXT_SEARCH_CONFIG = "greek"
"""Checked in V5 step 1: stems inflection, accents and capitals to one lexeme."""

_TOKENIZE = """
    SELECT d.position, t.lexeme, cardinality(t.positions)
    FROM unnest(%(texts)s::text[]) WITH ORDINALITY AS d(text, position),
         unnest(to_tsvector(%(config)s::regconfig, d.text)) AS t
"""


class EmptyCorpusError(Exception):
    """The chunks table is empty, so there is nothing to search."""


def tokenize(conn: psycopg.Connection[Any], texts: list[str]) -> list[Counter[str]]:
    """Each text's stems with their counts, in input order, in one round trip."""
    documents: list[Counter[str]] = [Counter() for _ in texts]
    rows = conn.execute(
        _TOKENIZE, {"texts": texts, "config": TEXT_SEARCH_CONFIG}
    ).fetchall()
    for position, lexeme, count in rows:
        documents[position - 1][lexeme] = count
    return documents


class LexicalRetriever:
    """Reads every chunk once and keeps the BM25 index in memory.

    The connection belongs to the caller, as with ``PgVectorRetriever``.
    A ``poe load`` after construction is not seen: build a new retriever.
    """

    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        rows = conn.execute("SELECT chunk FROM chunks ORDER BY key").fetchall()
        if not rows:
            raise EmptyCorpusError("the chunks table is empty; run `poe load`")
        self._conn = conn
        self._chunks = [Chunk.model_validate(chunk) for (chunk,) in rows]
        self._index = Bm25Index(
            tokenize(conn, [chunk.embedding_text for chunk in self._chunks])
        )

    def retrieve(self, question: str, k: int = DEFAULT_K) -> list[RetrievedChunk]:
        if k < 1:
            raise ValueError(f"k must be at least 1, got {k}")
        if not question.strip():
            raise ValueError("the question is empty")

        [terms] = tokenize(self._conn, [question])
        return [
            RetrievedChunk(chunk=self._chunks[position], score=score)
            for position, score in self._index.top(list(terms), k)
        ]
