"""The retrieval eval set: its schema rules and the committed file itself.

The first tests build small sets in memory. ``test_the_committed_set_loads``
reads ``evals/retrieval-v3.json`` and is fast. The last test is ``slow``: it
opens the processed corpus and checks that every label points at something that
exists.
"""

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from greek_law.evaluation.eval_set import (
    DEFAULT_EVAL_SET_PATH,
    EvalQuestion,
    EvalSet,
    load_eval_set,
)
from greek_law.evaluation.metrics import covers
from greek_law.evaluation.run import EvalRun
from greek_law.ingestion.processed import DEFAULT_PROCESSED_DIR, read_chunks


def _question(**overrides: Any) -> dict[str, Any]:
    question: dict[str, Any] = {
        "id": "d01",
        "origin": "dev",
        "text": "Πόσο κρατά η δοκιμαστική περίοδος;",
        "expected_keys": ["π.δ.62/2025/άρθρο-2/παρ-1"],
    }
    return question | overrides


def test_a_labeled_question_is_scorable() -> None:
    """A question with expected keys counts towards Recall@K.

    ``scorable`` is the filter step 2's metrics will apply. If it were wrong
    for a labeled question, that question would silently drop out of the
    denominator, and Recall would rise without retrieval getting any better.
    """
    assert EvalQuestion.model_validate(_question()).scorable


def test_an_out_of_corpus_question_has_no_labels_and_is_not_scorable() -> None:
    """x1/x2 load with an empty label list and are excluded from Recall.

    Recall is undefined when nothing should be found: counted as misses they
    would cap the set below 100% forever; counted as hits they would inflate it.
    """
    question = EvalQuestion.model_validate(
        _question(id="x1", origin="out_of_corpus", expected_keys=[])
    )

    assert not question.scorable


def test_an_in_corpus_question_without_labels_is_rejected() -> None:
    """A forgotten label is a load error, not a quietly unscored question.

    The likely slip is adding a question and meaning to label it later. Without
    this rule it would vanish from every metric, and the set would look 32
    questions strong while measuring 31.
    """
    with pytest.raises(ValidationError, match="d01"):
        EvalQuestion.model_validate(_question(expected_keys=[]))


def test_an_out_of_corpus_question_with_labels_is_rejected() -> None:
    """The opposite slip: tagged out-of-corpus but labeled anyway.

    The tag and the labels contradict each other; whichever one is wrong, a
    report grouped by origin would put the question in the wrong row.
    """
    with pytest.raises(ValidationError, match="x1"):
        EvalQuestion.model_validate(_question(id="x1", origin="out_of_corpus"))


def test_an_unknown_origin_is_rejected() -> None:
    """``origin`` is a closed set, so a typo cannot invent a reporting group.

    «baselin» would otherwise become its own row in the per-origin report,
    holding one question and hiding it from the row it belongs to.
    """
    with pytest.raises(ValidationError):
        EvalQuestion.model_validate(_question(origin="baselin"))


def test_a_misspelled_field_is_rejected() -> None:
    """``extra="forbid"``: «expected_key» fails instead of being ignored.

    Pydantic ignores unknown fields by default. A hand-edited JSON file is
    where a typo in a field name is most likely, and the result would be a
    question missing a field it was supposed to have.
    """
    with pytest.raises(ValidationError):
        EvalQuestion.model_validate(
            _question() | {"expected_key": ["π.δ.62/2025/άρθρο-2"]}
        )


def test_a_bare_key_is_read_as_a_requirement_with_one_alternative() -> None:
    """``"key"`` and ``["key"]`` mean the same; both forms can be mixed.

    Thirty of the questions have one place their answer lives, and writing
    each as ``[["key"]]`` would bury the one question that has two. If the
    conversion were lost, every bare key would fail to load, or (worse) be
    iterated character by character, because in Python a str is itself a
    sequence of one-character strings.
    """
    question = EvalQuestion.model_validate(
        _question(expected_keys=["π.δ.62/2025/άρθρο-2", ["a", "b"]])
    )

    assert question.expected_keys == [["π.δ.62/2025/άρθρο-2"], ["a", "b"]]


def test_a_requirement_with_no_alternatives_is_rejected() -> None:
    """``[[]]`` is a requirement nothing can satisfy, so it fails to load.

    It would count as a permanent miss that no retriever could ever fix,
    capping Recall below 1.0 for a reason that has nothing to do with
    retrieval.
    """
    with pytest.raises(ValidationError):
        EvalQuestion.model_validate(_question(expected_keys=[[]]))


def test_duplicate_question_ids_are_rejected() -> None:
    """Two questions with one id make every per-question result ambiguous.

    Results are reported and compared by id (``poe compare`` already works
    this way). The realistic cause is copying a block to make a new question
    and forgetting to rename it.
    """
    with pytest.raises(ValidationError, match="d01"):
        EvalSet.model_validate(
            {"set_version": "t", "note": "", "questions": [_question(), _question()]}
        )


def test_the_committed_set_loads() -> None:
    """``evals/retrieval-v3.json`` parses and passes every rule above.

    The file is edited by hand. This is what turns a broken comma or a missing
    label into a failure in ``poe test`` rather than in the middle of an
    eval run.
    """
    book = load_eval_set(DEFAULT_EVAL_SET_PATH)

    assert book.set_version == "retrieval-v3"
    assert len(book.questions) == 39
    assert sum(q.scorable for q in book.questions) == 37


def test_a_retrieval_v1_result_file_still_loads() -> None:
    """The committed v1 baseline reads back, its flat labels as requirements.

    Result files are the record behind the numbers in the V4 note. If a schema
    change made them unreadable, the baseline could no longer be re-scored or
    re-read with ``poe misses``, and the history would exist only as copied
    numbers.
    """
    path = Path("evals/results/2026-11-29T11-52-34Z.json")

    run = EvalRun.model_validate_json(path.read_text(encoding="utf-8"))

    assert run.config.set_version == "retrieval-v1"
    assert run.questions[0].expected_keys == [["π.δ.62/2025/άρθρο-2/παρ-1"]]


@pytest.mark.slow
def test_every_label_points_at_a_chunk_in_the_corpus() -> None:
    """Each expected key is a chunk key, or an ancestor of one.

    A label that resolves to nothing can never be hit, so it shows up as a
    permanent retrieval miss and looks like the retriever's fault. That happens
    after a typo, and also when re-ingestion renames keys (a parser fix that
    renumbers an article). Uses the metrics' own ``covers``, so "resolves"
    here means exactly what "hit" means when scoring.
    """
    keys = {
        chunk.key
        for path in sorted(DEFAULT_PROCESSED_DIR.glob("*.jsonl"))
        for chunk in read_chunks(path)
    }
    book = load_eval_set(DEFAULT_EVAL_SET_PATH)

    unresolved = [
        f"{q.id}: {label}"
        for q in book.questions
        for alternatives in q.expected_keys
        for label in alternatives
        if not any(covers(label, key) for key in keys)
    ]

    assert keys, "no processed chunks; run `poe ingest` first"
    assert unresolved == []
