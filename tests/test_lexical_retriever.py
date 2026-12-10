"""V5 step 2b: the lexical retriever, BM25 over Postgres's Greek stems.

Marked ``db``: tokenizing is real SQL (``to_tsvector('greek', …)``) against
the compose Postgres, inside a throwaway schema (``isolated_conn``). Chunks
are stored through the real ``load``; the vectors are a fake's, since this
retriever never reads them.
"""

from typing import Any

import psycopg
import pytest

from greek_law.domain import ActIdentity, SourceReference
from greek_law.ingestion.chunking import Chunk
from greek_law.retrieval.lexical_retriever import (
    EmptyCorpusError,
    LexicalRetriever,
    tokenize,
)
from greek_law.storage.load import load
from greek_law.storage.schema import apply_schema
from tests.fakes import FakeEmbedder

pytestmark = pytest.mark.db

_LAW = ActIdentity(act_type="ν.", number="5110", year=2024)


def _chunk(article: str, text: str, title: str | None = None) -> Chunk:
    return Chunk(
        document_id="fek_a_75_2024",
        source=SourceReference(act=_LAW, article=article),
        article_title=title,
        text=text,
    )


def _store(conn: psycopg.Connection[Any], chunks: list[Chunk]) -> None:
    load(conn, chunks, FakeEmbedder())


def test_inflected_and_accented_forms_share_a_stem(
    isolated_conn: psycopg.Connection[Any],
) -> None:
    """«εργαζόμενος», «ΕΡΓΑΖΟΜΕΝΟΥ» and «εργαζομενοι» tokenize to the same lexeme.

    This is the step 1 check, pinned: if the config fell back to 'simple'
    (no Greek stemming), a question in one case would never match a
    provision written in another, and lexical recall would collapse silently.
    """
    one, two, three = tokenize(
        isolated_conn, ["εργαζόμενος", "ΕΡΓΑΖΟΜΕΝΟΥ", "εργαζομενοι"]
    )

    assert one == two == three
    assert len(one) == 1


def test_tokenize_counts_repeats_and_keeps_text_order(
    isolated_conn: psycopg.Connection[Any],
) -> None:
    """Each text gets its own Counter, in input order, with repeat counts.

    The one-round-trip query relies on ``WITH ORDINALITY``; an off-by-one or
    a lost order would give every chunk its neighbour's words.
    """
    counts = tokenize(isolated_conn, ["σκοπός σκοπός", "", "άρθρο 58"])

    assert list(counts[0].values()) == [2]
    assert counts[1] == {}
    assert "58" in counts[2]


def test_an_article_number_finds_its_article_through_the_citation(
    isolated_conn: psycopg.Connection[Any],
) -> None:
    """«άρθρο 58 του ν. 5110/2024» ranks άρθρο 58 first, though «58» is not in its text.

    The number lives only in the citation, which is part of
    ``embedding_text``. Indexing ``text`` alone would make every reference
    question (r01–r06) unanswerable for the lexical side too.
    """
    apply_schema(isolated_conn)
    target = _chunk("58", "Συστήνεται Τμήμα Τεχνητής Νοημοσύνης.")
    others = [
        _chunk("30", "Κατά το άρθρο 12 και το άρθρο 14 ορίζεται το άρθρο."),
        _chunk("29", "Το άρθρο 7 εφαρμόζεται αναλόγως."),
    ]
    _store(isolated_conn, [*others, target])

    hits = LexicalRetriever(isolated_conn).retrieve(
        "Τι ορίζει το άρθρο 58 του ν. 5110/2024;", k=3
    )

    assert hits[0].chunk == target
    assert hits[0].score > hits[1].score


def test_only_matching_chunks_come_back(
    isolated_conn: psycopg.Connection[Any],
) -> None:
    """A question sharing no stem with a chunk does not get that chunk, even below k.

    Lexical search has a real "no match"; filling the list up to k with
    zero-score chunks would give RRF fusion ranks that mean nothing.
    """
    apply_schema(isolated_conn)
    _store(
        isolated_conn,
        [_chunk("1", "Ετήσια άδεια αναψυχής."), _chunk("2", "Εργατικό ατύχημα.")],
    )

    hits = LexicalRetriever(isolated_conn).retrieve("ατυχήματος", k=5)

    assert [hit.chunk.source.article for hit in hits] == ["2"]


def test_an_empty_table_is_an_error_not_an_empty_result(
    isolated_conn: psycopg.Connection[Any],
) -> None:
    """No chunks raises EmptyCorpusError ("run `poe load`") when the retriever is built.

    Returned as "no matches", a missing load would score 0 on every
    question, and the eval would report a broken setup as a terrible retriever.
    """
    apply_schema(isolated_conn)

    with pytest.raises(EmptyCorpusError, match="poe load"):
        LexicalRetriever(isolated_conn)


@pytest.mark.parametrize(("question", "k"), [("", 5), ("   ", 5), ("άρθρο", 0)])
def test_empty_question_or_k_below_one_is_refused(
    isolated_conn: psycopg.Connection[Any], question: str, k: int
) -> None:
    """Same input rules as PgVectorRetriever: the two must be interchangeable.

    The fusion in step 3 calls both with the same arguments; one raising
    where the other quietly returns nothing would hide a caller's bug.
    """
    apply_schema(isolated_conn)
    _store(isolated_conn, [_chunk("1", "Κείμενο.")])
    retriever = LexicalRetriever(isolated_conn)

    with pytest.raises(ValueError):
        retriever.retrieve(question, k=k)
