"""``poe eval``'s runner: what it asks the retriever, records, and reports.

A fake retriever answers per question, so no Postgres or Ollama is needed.
``main`` itself (the database connection, git, the file write) is exercised by
running ``poe eval``, not here.
"""

from datetime import UTC, datetime

from greek_law.domain import ActIdentity, SourceReference
from greek_law.evaluation.eval_set import EvalSet
from greek_law.evaluation.run import (
    DEPTH,
    EvalRun,
    RunConfig,
    evaluate,
    summarize,
)
from greek_law.ingestion.chunking import Chunk
from greek_law.retrieval import DEFAULT_K, RetrievedChunk

_N5110 = ActIdentity(act_type="ν.", number="5110", year=2024)


def _hit(article: str, paragraph: str) -> RetrievedChunk:
    return RetrievedChunk(
        chunk=Chunk(
            document_id="test_doc",
            source=SourceReference(act=_N5110, article=article, paragraph=paragraph),
            article_title=None,
            text=f"Κείμενο του άρθρου {article}.",
        ),
        distance=0.3,
    )


class _ByQuestionRetriever:
    """Returns canned hits keyed by question text, and records every call."""

    def __init__(self, hits: dict[str, list[RetrievedChunk]]) -> None:
        self._hits = hits
        self.calls: list[tuple[str, int]] = []

    def retrieve(self, question: str, k: int = DEFAULT_K) -> list[RetrievedChunk]:
        self.calls.append((question, k))
        return self._hits[question]


_BOOK = EvalSet.model_validate(
    {
        "set_version": "test-v1",
        "note": "",
        "questions": [
            {
                "id": "d01",
                "origin": "dev",
                "text": "dev question",
                "expected_keys": ["ν.5110/2024/άρθρο-5"],
            },
            {
                "id": "q01",
                "origin": "baseline",
                "text": "baseline question",
                "expected_keys": ["ν.5110/2024/άρθρο-3", "ν.5110/2024/άρθρο-4/παρ-1"],
            },
            {
                "id": "x1",
                "origin": "out_of_corpus",
                "text": "out of corpus",
                "expected_keys": [],
            },
        ],
    }
)

_RETRIEVER_HITS = {
    "dev question": [_hit("9", "1"), _hit("5", "2")],
    "baseline question": [_hit("3", "1"), _hit("7", "1")],
}


def test_evaluate_asks_every_scorable_question_at_the_given_depth() -> None:
    """Each labeled question is retrieved once, at ``depth``, never at the default.

    A runner that forgot to pass ``depth`` would retrieve DEFAULT_K = 5 and
    report Hit@10 and Hit@20 as copies of Hit@5. The table would look plausible
    and be wrong in every deep column.
    """
    retriever = _ByQuestionRetriever(_RETRIEVER_HITS)

    evaluate(_BOOK, retriever, depth=DEPTH)

    assert retriever.calls == [("dev question", DEPTH), ("baseline question", DEPTH)]


def test_evaluate_skips_out_of_corpus_questions() -> None:
    """x1 is never retrieved and never appears in the results.

    Its empty label list would make ``recall_at`` divide by zero, and counting
    it as a miss would drag every average down for a question with nothing to
    find.
    """
    retriever = _ByQuestionRetriever(_RETRIEVER_HITS)

    results = evaluate(_BOOK, retriever, depth=DEPTH)

    assert [r.id for r in results] == ["d01", "q01"]


def test_evaluate_records_ranks_and_the_retrieved_keys() -> None:
    """Per question: each label's rank and the full retrieved list, in order.

    The retrieved keys are what step 3's error analysis reads. Without them a
    miss says *that* the label was not found but not *what was found instead*,
    and the only way to see it is to re-run retrieval, by which time the
    code may have changed.
    """
    retriever = _ByQuestionRetriever(_RETRIEVER_HITS)

    dev, baseline = evaluate(_BOOK, retriever, depth=DEPTH)

    assert dev.label_ranks == [2]
    assert dev.retrieved_keys == [
        "ν.5110/2024/άρθρο-9/παρ-1",
        "ν.5110/2024/άρθρο-5/παρ-2",
    ]
    assert baseline.label_ranks == [1, None]


def test_summarize_has_an_overall_row_then_one_row_per_origin() -> None:
    """The table reports ``all`` first, then each origin with its own count.

    The per-origin rows are how the dev set's optimism stays visible. If they
    went missing, the 17 questions that chose the embedding model would
    quietly dominate the one number anyone reads.
    """
    results = evaluate(_BOOK, _ByQuestionRetriever(_RETRIEVER_HITS), depth=DEPTH)

    rows = summarize(results).splitlines()

    assert [row.split()[0] for row in rows[1:]] == ["all", "dev", "baseline"]
    assert [row.split()[1] for row in rows[1:]] == ["2", "1", "1"]
    # all: Hit@1 is 0.50 (only q01 at rank 1); MRR is (1/2 + 1/1) / 2 = 0.75
    assert rows[1].split()[2] == "0.50"
    assert rows[1].split()[-1] == "0.75"


def test_a_run_survives_the_round_trip_through_json() -> None:
    """A written result file reads back equal: ``None`` ranks and Greek intact.

    Step 4 compares runs by reading old files. If ``None`` came back as 0, or
    a key lost its accents, an old run would score differently from the
    numbers printed when it was made.
    """
    results = evaluate(_BOOK, _ByQuestionRetriever(_RETRIEVER_HITS), depth=DEPTH)
    run = EvalRun(
        started_at=datetime(2026, 11, 29, 12, 0, tzinfo=UTC),
        config=RunConfig(
            set_version="test-v1",
            retriever="FakeRetriever",
            embedding_model="bge-m3",
            depth=DEPTH,
            git_commit="0" * 40,
            git_dirty=False,
        ),
        questions=results,
    )

    assert EvalRun.model_validate_json(run.model_dump_json()) == run
