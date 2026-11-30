"""``poe misses``: which labels count as misses, and what the sheet shows.

Runs and corpora are built in memory; no result file, corpus or database is
read.
"""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from greek_law.domain import ActIdentity, SourceReference
from greek_law.evaluation.eval_set import EvalSet
from greek_law.evaluation.misses import latest_result, misses, render
from greek_law.evaluation.run import EvalRun, QuestionResult, RunConfig
from greek_law.ingestion.chunking import Chunk

_N5110 = ActIdentity(act_type="ν.", number="5110", year=2024)


def _chunk(article: str, paragraph: str | None, text: str) -> Chunk:
    return Chunk(
        document_id="test_doc",
        source=SourceReference(act=_N5110, article=article, paragraph=paragraph),
        article_title=f"Τίτλος {article}",
        text=text,
    )


def _result(
    id_: str,
    expected: list[str] | list[list[str]],
    ranks: list[int | None],
    retrieved: list[str],
) -> QuestionResult:
    return QuestionResult(
        id=id_,
        origin="baseline",
        expected_keys=[[e] if isinstance(e, str) else e for e in expected],
        label_ranks=ranks,
        retrieved_keys=retrieved,
    )


def _run(results: list[QuestionResult], set_version: str = "test-v1") -> EvalRun:
    return EvalRun(
        started_at=datetime(2026, 11, 30, 9, 0, tzinfo=UTC),
        config=RunConfig(
            set_version=set_version,
            retriever="PgVectorRetriever",
            embedding_model="bge-m3",
            depth=20,
            git_commit="c287dd4" + "0" * 33,
            git_dirty=False,
        ),
        questions=results,
    )


def _book(*ids: str) -> EvalSet:
    return EvalSet.model_validate(
        {
            "set_version": "test-v1",
            "note": "",
            "questions": [
                {
                    "id": id_,
                    "origin": "baseline",
                    "text": f"ερώτηση {id_}",
                    "expected_keys": ["ν.5110/2024/άρθρο-1"],
                }
                for id_ in ids
            ],
        }
    )


_CHUNKS = {
    chunk.key: chunk
    for chunk in [
        _chunk("3", None, "Κείμενο άρθρου 3."),
        _chunk("5", "1", "Κείμενο 5 παρ. 1."),
        _chunk("5", "2", "Κείμενο 5 παρ. 2."),
        _chunk("50", "1", "Κείμενο 50 παρ. 1."),
        _chunk("9", None, "Κείμενο άρθρου 9."),
    ]
}


def test_a_miss_is_a_label_outside_the_top_k_or_not_found() -> None:
    """Rank k is still inside; k + 1 and None are misses.

    k is the number of chunks ``poe ask`` sends to the model. Off by one in
    either direction, the sheet would either list a chunk the model *did*
    see or hide one it did not.
    """
    result = _result("q01", ["a", "b", "c", "d"], [5, 6, None, 1], [])

    assert misses(result, k=5) == [(["b"], 6), (["c"], None)]


def test_a_question_with_no_misses_is_left_out_of_the_sheet() -> None:
    """Only failing questions get a section; the header counts them.

    The sheet is for reading failures. Twenty-five passing sections in it
    would bury the six that matter.
    """
    run = _run(
        [
            _result("q01", ["ν.5110/2024/άρθρο-3"], [1], ["ν.5110/2024/άρθρο-3"]),
            _result("q02", ["ν.5110/2024/άρθρο-9"], [None], ["ν.5110/2024/άρθρο-3"]),
        ]
    )

    sheet = render(run, _book("q01", "q02"), _CHUNKS)

    assert "## q01" not in sheet
    assert "## q02" in sheet
    assert "1 of 2 questions · 1 missed labels" in sheet


def test_an_article_label_shows_every_chunk_it_covers_and_no_other() -> None:
    """A missed ``άρθρο-5`` shows παρ. 1 and παρ. 2, but not άρθρο 50.

    Reading why an article was missed needs its whole text. A prefix match
    without the segment rule would also paste in article 50, and the reader
    would be analysing the wrong provision.
    """
    run = _run(
        [_result("q01", ["ν.5110/2024/άρθρο-5"], [None], ["ν.5110/2024/άρθρο-9"])]
    )

    sheet = render(run, _book("q01"), _CHUNKS)

    assert "Κείμενο 5 παρ. 1." in sheet
    assert "Κείμενο 5 παρ. 2." in sheet
    assert "Κείμενο 50 παρ. 1." not in sheet


def test_a_missed_requirement_names_and_shows_every_alternative() -> None:
    """Alternatives are listed with "or", and each one's text is shown.

    Reading a q02-style miss means checking both places the content lives.
    Showing only the first alternative would hide the one the retriever was
    closest to.
    """
    run = _run(
        [
            _result(
                "q01",
                [["ν.5110/2024/άρθρο-3", "ν.5110/2024/άρθρο-5/παρ-2"]],
                [None],
                ["ν.5110/2024/άρθρο-9"],
            )
        ]
    )

    sheet = render(run, _book("q01"), _CHUNKS)

    assert "`ν.5110/2024/άρθρο-3` or `ν.5110/2024/άρθρο-5/παρ-2`" in sheet
    assert "Κείμενο άρθρου 3." in sheet
    assert "Κείμενο 5 παρ. 2." in sheet


def test_the_sheet_shows_the_text_of_what_ranked_at_the_top() -> None:
    """The top retrieved chunks appear with their text, in rank order.

    These are the other half of the comparison. A miss can only be explained
    by reading what beat it, for example a statute article saying the same
    thing as the labeled one.
    """
    run = _run(
        [
            _result(
                "q01",
                ["ν.5110/2024/άρθρο-5/παρ-2"],
                [None],
                ["ν.5110/2024/άρθρο-9", "ν.5110/2024/άρθρο-3"],
            )
        ]
    )

    sheet = render(run, _book("q01"), _CHUNKS)

    assert sheet.index("Κείμενο άρθρου 9.") < sheet.index("Κείμενο άρθρου 3.")


def test_a_key_missing_from_the_corpus_is_marked_not_dropped() -> None:
    """A retrieved key the corpus no longer has is shown and flagged.

    An old result file read after re-ingestion can name keys that no longer
    exist. Dropping them silently would make the sheet show a different
    top 3 from what the retriever actually returned.
    """
    run = _run(
        [_result("q01", ["ν.5110/2024/άρθρο-3"], [None], ["ν.5110/2024/άρθρο-99"])]
    )

    sheet = render(run, _book("q01"), _CHUNKS)

    assert "`ν.5110/2024/άρθρο-99` (not in the current corpus)" in sheet


def test_a_run_from_a_different_eval_set_version_is_refused() -> None:
    """The run's set_version must match the eval set the texts come from.

    Question ids are reused across versions. Pairing a retrieval-v1 run with
    a later set would print the new question text above the old run's ranks,
    which is a sheet that looks right and describes the wrong question.
    """
    run = _run([], set_version="retrieval-v0")

    with pytest.raises(ValueError, match="retrieval-v0"):
        render(run, _book(), _CHUNKS)


def test_latest_result_picks_the_newest_timestamp(tmp_path: Path) -> None:
    """The default file is the newest run, by its UTC timestamp name.

    Picking by modification time instead would break after a checkout or a
    copy, which touch the files in arbitrary order.
    """
    for name in [
        "2026-11-29T11-52-34Z",
        "2026-12-01T08-00-00Z",
        "2026-11-30T23-59-59Z",
    ]:
        (tmp_path / f"{name}.json").write_text("{}")
    (tmp_path / "2026-12-02T00-00-00Z.misses.md").write_text("")

    assert latest_result(tmp_path).name == "2026-12-01T08-00-00Z.json"
