"""V3 step 4's load pipeline: idempotent, resumable, pruning only what it loaded.

The first four tests need nothing. The rest are marked ``db`` and run against
the compose Postgres, with a fake embedder so no model is needed. ``load``
commits per batch by the step 4 decision, so a rolled-back transaction cannot
isolate these tests as it does step 2's: each test gets a fresh Postgres
*schema* (a namespace inside the database) that is dropped afterwards — the
``isolated_conn`` fixture in ``conftest.py``. The dev database's own
``chunks`` table is never touched.
"""

from pathlib import Path
from typing import Any

import psycopg
import pytest

from greek_law.domain import ActIdentity, SourceReference, StructuralUnit
from greek_law.embedding import EmbeddingUnavailableError
from greek_law.ingestion.chunking import Chunk
from greek_law.storage.load import (
    check_unique_keys,
    load,
    read_corpus,
    stale_keys,
    text_hash,
)
from greek_law.storage.schema import EMBEDDING_DIMENSIONS
from tests.fakes import FakeEmbedder

_PD = ActIdentity(act_type="π.δ.", number="62", year=2025)
_LAW = ActIdentity(act_type="ν.", number="5110", year=2024)


def _chunk(
    article: str,
    text: str = "Κείμενο.",
    act: ActIdentity = _PD,
    title: str | None = None,
) -> Chunk:
    document_id = "fek_a_121_2025" if act is _PD else "fek_a_75_2024"
    return Chunk(
        document_id=document_id,
        source=SourceReference(act=act, article=article),
        article_title=title,
        text=text,
    )


# --- no database ---------------------------------------------------------------


def test_an_empty_chunk_file_stops_the_load(tmp_path: Path) -> None:
    """A ``.jsonl`` with no chunks raises instead of loading as "no provisions".

    An empty file means ingestion broke. Read as a document with zero chunks,
    a later design that prunes by file instead of by chunk would delete every
    row of that act — so the loader refuses it up front.
    """
    (tmp_path / "fek_a_75_2024.jsonl").write_text("", encoding="utf-8")

    with pytest.raises(ValueError, match="no chunks"):
        read_corpus(tmp_path)


def test_a_missing_processed_directory_says_to_ingest(tmp_path: Path) -> None:
    """No chunk files at all points at ``poe ingest``, not at a stack trace."""
    with pytest.raises(FileNotFoundError, match="poe ingest"):
        read_corpus(tmp_path)


def test_duplicate_keys_are_refused() -> None:
    """Two chunks with one key raise, naming it.

    Upserting both would keep whichever came second and drop the other with
    no trace. Chunking guarantees unique keys today (a slow test pins it);
    this guards the loader if that ever breaks.
    """
    with pytest.raises(ValueError, match="άρθρο-7"):
        check_unique_keys([_chunk("7"), _chunk("7", text="Άλλο.")])


def test_the_hash_covers_the_header_not_only_the_text() -> None:
    """Changing an article's title changes the hash, so the chunk is re-embedded.

    The embedder sees ``embedding_text`` — citation and title, then the text.
    Hashing ``text`` alone would keep a vector computed from the old title
    after a title fix, and nothing would say so.
    """
    before = _chunk("7", title="Καταβολή μισθού")
    after = _chunk("7", title="Καταβολή του μισθού")

    assert before.text == after.text
    assert text_hash(before) != text_hash(after)


# --- with the compose Postgres ---------------------------------------------------


def _keys(isolated_conn: psycopg.Connection[Any]) -> set[str]:
    return {key for (key,) in isolated_conn.execute("SELECT key FROM chunks")}


@pytest.mark.db
def test_a_second_load_embeds_nothing_and_changes_nothing(
    isolated_conn: psycopg.Connection[Any],
) -> None:
    """Load twice: same rows, and the second run makes no embedding call.

    This is the step's definition of done — "running twice ≠ duplicates" —
    plus the hash skip that makes a re-run take seconds instead of four
    minutes.
    """
    chunks = [_chunk(str(n)) for n in range(1, 6)]
    first, second = FakeEmbedder(), FakeEmbedder()

    load(isolated_conn, chunks, first, batch_size=2)
    report = load(isolated_conn, chunks, second, batch_size=2)

    assert first.embedded == 5
    assert second.calls == []
    assert report.unchanged == 5
    assert _keys(isolated_conn) == {chunk.key for chunk in chunks}


@pytest.mark.db
def test_only_a_changed_chunk_is_re_embedded(
    isolated_conn: psycopg.Connection[Any],
) -> None:
    """After one paragraph's text changes, only that paragraph is sent."""
    load(isolated_conn, [_chunk("1"), _chunk("2")], FakeEmbedder())
    embedder = FakeEmbedder()

    load(isolated_conn, [_chunk("1"), _chunk("2", text="Νέο κείμενο.")], embedder)

    assert embedder.calls == [[_chunk("2", text="Νέο κείμενο.").embedding_text]]


@pytest.mark.db
def test_a_metadata_change_rewrites_the_json_without_re_embedding(
    isolated_conn: psycopg.Connection[Any],
) -> None:
    """A changed ``document_id`` reaches the stored chunk; the vector is kept.

    ``document_id`` is not in ``embedding_text``, so the hash does not change. A
    loader that skipped on the hash alone would leave the old JSON (a stale
    link to the source PDF) in the table forever. Until V4 step 4a this test
    used ``path``, which is now embedded; see the next test.
    """
    original = _chunk("1")
    load(isolated_conn, [original], FakeEmbedder())
    moved = original.model_copy(update={"document_id": "fek_a_121_2025_v2"})
    embedder = FakeEmbedder()

    report = load(isolated_conn, [moved], embedder)

    stored = isolated_conn.execute("SELECT chunk FROM chunks").fetchone()
    assert stored is not None
    assert Chunk.model_validate(stored[0]) == moved
    assert embedder.calls == []
    assert report.rewritten == 1


@pytest.mark.db
def test_a_path_change_re_embeds_the_chunk(
    isolated_conn: psycopg.Connection[Any],
) -> None:
    """Since V4 step 4a the headings are embedded, so a new path is a new vector.

    Fixing a heading (say, V2's «ΕΡΓ ΑΣΙΑ» kerning split) changes what the
    model sees. A loader that treated ``path`` as metadata would keep the old
    vector, and retrieval would go on matching the broken heading.
    """
    original = _chunk("1")
    load(isolated_conn, [original], FakeEmbedder())
    moved = original.model_copy(
        update={"path": [StructuralUnit(kind="ΜΕΡΟΣ", number="Α’", title="ΕΡΓΑΣΙΑ")]}
    )
    embedder = FakeEmbedder()

    load(isolated_conn, [moved], embedder)

    assert embedder.calls == [[moved.embedding_text]]


@pytest.mark.db
def test_a_freshly_loaded_table_has_no_stale_keys(
    isolated_conn: psycopg.Connection[Any],
) -> None:
    """Right after ``load``, every chunk's stored hash matches its text.

    This is the state ``poe eval`` requires. If ``stale_keys`` hashed
    differently from ``load`` (say, ``text`` instead of ``embedding_text``),
    every eval would be refused even on a correct table.
    """
    chunks = [_chunk("1"), _chunk("2")]
    load(isolated_conn, chunks, FakeEmbedder())

    assert stale_keys(isolated_conn, chunks, "bge-m3") == []


@pytest.mark.db
def test_stale_keys_finds_changed_text_missing_rows_and_other_models(
    isolated_conn: psycopg.Connection[Any],
) -> None:
    """Three ways a table can lag the code, each reported by key.

    Changed embedding text (code edited, ``poe load`` not run: the step 4a
    trap), a chunk with no row at all, and a table embedded by a different
    model. In each case an eval would measure vectors of something other than
    what the current code embeds, and record the new commit as their source.
    """
    loaded = [_chunk("1"), _chunk("2")]
    load(isolated_conn, loaded, FakeEmbedder())
    edited = loaded[0].model_copy(update={"text": "Νέο κείμενο."})
    never_loaded = _chunk("3")

    assert stale_keys(isolated_conn, [edited, loaded[1], never_loaded], "bge-m3") == [
        edited.key,
        never_loaded.key,
    ]
    assert stale_keys(isolated_conn, loaded, "other-model") == sorted(
        c.key for c in loaded
    )


@pytest.mark.db
def test_pruning_deletes_only_inside_the_loaded_documents(
    isolated_conn: psycopg.Connection[Any],
) -> None:
    """A key gone from one act is deleted; the other act's rows are untouched.

    The scoped DELETE agreed in step 4. Simplified to ``key <> ALL(…)``
    without the ``document_id`` condition, it would delete all of ν. 5110/2024
    the first time only π.δ. 62/2025 is loaded — this test fails if so.
    """
    law = [_chunk("1", act=_LAW), _chunk("2", act=_LAW)]
    decree = [_chunk("1"), _chunk("2"), _chunk("3")]
    load(isolated_conn, law + decree, FakeEmbedder())

    report = load(isolated_conn, decree[:2], FakeEmbedder())

    assert report.deleted == 1
    assert _keys(isolated_conn) == {chunk.key for chunk in law + decree[:2]}


@pytest.mark.db
def test_a_failed_load_keeps_finished_batches_and_deletes_nothing(
    isolated_conn: psycopg.Connection[Any],
) -> None:
    """Embedding fails on batch 2: batch 1 stays, nothing is pruned, re-run resumes.

    The step 4 transaction decision (commit per batch, prune last). A stale
    row from an earlier load must survive the failed run — pruning before
    all batches succeed could delete on the evidence of half a corpus.
    """
    stale = _chunk("99")
    load(isolated_conn, [stale], FakeEmbedder())
    chunks = [_chunk(str(n)) for n in range(1, 5)]

    with pytest.raises(EmbeddingUnavailableError):
        load(isolated_conn, chunks, FakeEmbedder(fail_on_call=2), batch_size=2)
    isolated_conn.rollback()

    assert _keys(isolated_conn) == {stale.key, chunks[0].key, chunks[1].key}

    resumed = FakeEmbedder()
    load(isolated_conn, chunks, resumed, batch_size=2)

    assert resumed.calls == [[chunks[2].embedding_text, chunks[3].embedding_text]]
    assert _keys(isolated_conn) == {chunk.key for chunk in chunks}


@pytest.mark.db
def test_a_different_model_re_embeds_everything(
    isolated_conn: psycopg.Connection[Any],
) -> None:
    """Rows embedded by another model are not "unchanged", whatever their hash.

    Vectors from two models live in unrelated spaces. Skipping on the hash
    alone would keep bge-m3 vectors under a new model's name, and similarity
    search would compare the question against them — meaningless, no error.
    """
    chunks = [_chunk("1"), _chunk("2")]
    load(isolated_conn, chunks, FakeEmbedder(model="bge-m3"))
    other = FakeEmbedder(model="other-model")

    load(isolated_conn, chunks, other)

    assert other.embedded == 2
    models = {
        model
        for (model,) in isolated_conn.execute("SELECT embedding_model FROM chunks")
    }
    assert models == {"other-model"}


@pytest.mark.db
def test_the_stored_vector_is_the_one_the_embedder_returned(
    isolated_conn: psycopg.Connection[Any],
) -> None:
    """A vector round-trips through pgvector unchanged, and next to its own key.

    Checks the ``register_vector`` wiring and the batch zip together: each
    chunk gets a distinct vector, and each row must hold exactly its own.
    """

    class Distinct(FakeEmbedder):
        def embed(self, texts: list[str]) -> list[list[float]]:
            super().embed(texts)
            return [[float(len(t))] * EMBEDDING_DIMENSIONS for t in texts]

    chunks = [_chunk("1", text="α"), _chunk("2", text="ββββ")]
    load(isolated_conn, chunks, Distinct(), batch_size=2)

    for chunk in chunks:
        row = isolated_conn.execute(
            "SELECT embedding FROM chunks WHERE key = %s", (chunk.key,)
        ).fetchone()
        assert row is not None
        expected = float(len(chunk.embedding_text))
        assert row[0].to_list() == pytest.approx([expected] * EMBEDDING_DIMENSIONS)
