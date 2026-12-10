"""The LLM judge (``judge.py``) and ``poe judge``'s runner (``judge_run.py``).

A fake LLM client and a fake retriever stand in for Ollama and Postgres.
``main`` (the database, git, the file write) is exercised by running
``poe judge``, not here.
"""

from typing import Any

import pytest

from greek_law.domain import ActIdentity, SourceReference
from greek_law.evaluation.judge import (
    JudgeError,
    Verdict,
    build_judge_messages,
    judge,
    parse_verdict,
)
from greek_law.evaluation.judge_run import (
    JudgedAnswer,
    human_grounded,
    judge_answers,
    summarize,
)
from greek_law.ingestion.chunking import Chunk
from greek_law.llm.errors import LLMTimeoutError
from greek_law.llm.models import ChatResponse
from greek_law.retrieval import DEFAULT_K, RetrievedChunk
from tests.fakes import FakeLLMClient, FlakyLLMClient

_N5110 = ActIdentity(act_type="ν.", number="5110", year=2024)


def _chunk(
    article: str, text: str = "Το κεφάλαιο ορίζεται σε 1.000.000 ευρώ."
) -> Chunk:
    return Chunk(
        document_id="test_doc",
        source=SourceReference(act=_N5110, article=article, paragraph="1"),
        article_title=None,
        text=text,
    )


def _response(content: str, finish_reason: str = "stop") -> ChatResponse:
    return ChatResponse(
        model="qwen3:30b",
        content=content,
        finish_reason=finish_reason,  # type: ignore[arg-type]
        tokens_in=100,
        tokens_out=10,
        duration_seconds=0.1,
    )


class _FixedRetriever:
    """Returns the same chunks for every question."""

    def __init__(self, chunks: list[Chunk]) -> None:
        self._chunks = chunks

    def retrieve(self, question: str, k: int = DEFAULT_K) -> list[RetrievedChunk]:
        return [RetrievedChunk(chunk=c, distance=0.3) for c in self._chunks[:k]]


def _record(qid: str, sources: list[str]) -> dict[str, Any]:
    return {
        "id": qid,
        "question": "Ερώτηση;",
        "answer": "Απάντηση.",
        "sources": sources,
    }


# --- parse_verdict ---------------------------------------------------------


def test_plain_json_reply_is_parsed() -> None:
    """A bare JSON object becomes a Verdict with both fields.

    This is the reply the prompt asks for; if it failed to parse, every
    answer would be recorded as a judge failure and agreement would be 0/0.
    """
    verdict = parse_verdict('{"grounded": false, "unsupported": "1.008.000€"}')

    assert verdict == Verdict(grounded=False, unsupported="1.008.000€")


def test_json_inside_a_code_fence_is_parsed() -> None:
    """A verdict wrapped in ```json fences or chatter is still read.

    Models often fence JSON even when told not to. Failing on the fence would
    count a correct verdict as a judge failure, a parsing bug that looks
    like a bad judge.
    """
    verdict = parse_verdict(
        'Ορίστε:\n```json\n{"grounded": true, "unsupported": null}\n```'
    )

    assert verdict == Verdict(grounded=True, unsupported=None)


def test_reply_without_json_raises() -> None:
    """A reply with no JSON object is a JudgeError, not a default verdict.

    Defaulting to "grounded" (or "not grounded") would silently add a vote
    the judge never cast, and inflate or deflate the agreement rate.
    """
    with pytest.raises(JudgeError):
        parse_verdict("Η απάντηση είναι τεκμηριωμένη.")


def test_json_of_the_wrong_shape_raises() -> None:
    """JSON without a boolean ``grounded`` is a JudgeError.

    A judge answering {"grounded": "maybe"} or with another key has not given
    a verdict; accepting it would turn a truthy string into a "yes".
    """
    with pytest.raises(JudgeError):
        parse_verdict('{"verdict": "grounded"}')


# --- build_judge_messages / judge ------------------------------------------


def test_judge_prompt_carries_the_provisions_and_the_answer() -> None:
    """The user message holds every provision's citation and text, and the answer.

    The judge can only check support against what it is shown; a provision
    missing from the prompt would make a grounded claim look invented.
    """
    chunks = [_chunk("5"), _chunk("7", text="Ειδικό κείμενο.")]

    system, user = build_judge_messages("Η απάντηση.", chunks)

    assert system.role == "system"
    assert user.role == "user"
    assert "ν. 5110/2024, άρθρο 5 παρ. 1" in user.content
    assert "Ειδικό κείμενο." in user.content
    assert user.content.endswith("Η απάντηση.")


def test_judge_prompt_without_provisions_is_refused() -> None:
    """An empty provision list raises instead of building a prompt.

    With nothing to check against, every claim is "unsupported"; the run
    would report a broken setup as an answer full of inventions.
    """
    with pytest.raises(ValueError):
        build_judge_messages("Η απάντηση.", [])


def test_judge_returns_the_parsed_verdict() -> None:
    """``judge`` sends one request and returns the verdict from its reply."""
    client = FakeLLMClient(_response('{"grounded": true, "unsupported": null}'))

    verdict = judge(client, "Η απάντηση.", [_chunk("5")])

    assert verdict.grounded is True
    assert len(client.calls) == 1


def test_judge_cut_off_at_the_token_limit_raises() -> None:
    """A reply that stopped at the token limit is a JudgeError.

    qwen3 thinks before it answers; if thinking fills the context, the reply
    can be truncated mid-JSON or, worse, end on a partial but parseable
    object. "length" must never be read as a verdict.
    """
    client = FakeLLMClient(
        _response('{"grounded": true, "unsupported": null}', finish_reason="length")
    )

    with pytest.raises(JudgeError):
        judge(client, "Η απάντηση.", [_chunk("5")])


# --- judge_run -------------------------------------------------------------


def test_unsupported_detail_flag_means_not_grounded() -> None:
    """Only the ``unsupported_detail`` flag makes a human verdict "not grounded".

    The human verdicts measure correctness; this mapping is what turns them
    into groundedness. A refusal (``spurious_refusal``) is grounded: it claims
    nothing. Getting the mapping wrong changes the agreement for every row.
    """
    assert human_grounded({"verdict": "correct", "flags": []}) is True
    assert human_grounded({"verdict": "refused", "flags": ["spurious_refusal"]}) is True
    assert (
        human_grounded(
            {"verdict": "partially_correct", "flags": ["unsupported_detail"]}
        )
        is False
    )


def test_judge_answers_compares_judge_and_human() -> None:
    """Each stored answer gets the judge's verdict beside the human one."""
    chunks = [_chunk("5")]
    citations = [c.source.citation for c in chunks]
    client = FakeLLMClient(_response('{"grounded": false, "unsupported": "Χ"}'))

    results = judge_answers(
        [_record("q01", citations)],
        {"q01": {"flags": ["unsupported_detail"]}},
        _FixedRetriever(chunks),
        client,
    )

    assert len(results) == 1
    assert results[0].id == "q01"
    assert results[0].human_grounded is False
    assert results[0].judge_grounded is False
    assert results[0].unsupported == "Χ"


def test_retrieval_that_differs_from_the_stored_sources_stops_the_run() -> None:
    """If re-retrieval returns other provisions than the answer was written from, it raises.

    The judge would then check the answer against text the answering model
    never saw, and a grounded answer would look invented. Retrieval is
    deterministic today; a re-load or a retriever change would break that
    silently without this check.
    """
    client = FakeLLMClient(_response('{"grounded": true, "unsupported": null}'))

    with pytest.raises(ValueError, match="q01"):
        judge_answers(
            [_record("q01", ["ν. 5110/2024, άρθρο 99 παρ. 1"])],
            {"q01": {"flags": []}},
            _FixedRetriever([_chunk("5")]),
            client,
        )
    assert client.calls == []


def test_a_failed_judge_call_is_recorded_not_fatal() -> None:
    """An LLM error on one answer is recorded with no verdict, and the run goes on.

    Each call takes up to minutes; one timeout should not throw away the
    others. Recording it as "no verdict" keeps it out of the agreement count
    instead of counting it as a disagreement.
    """
    chunks = [_chunk("5")]
    citations = [c.source.citation for c in chunks]
    client = FlakyLLMClient(
        _response('{"grounded": true, "unsupported": null}'),
        failures=[LLMTimeoutError("slow")],
    )

    results = judge_answers(
        [_record("q01", citations), _record("q02", citations)],
        {"q01": {"flags": []}, "q02": {"flags": []}},
        _FixedRetriever(chunks),
        client,
    )

    assert results[0].judge_grounded is None
    assert results[0].error is not None
    assert results[1].judge_grounded is True


def test_summary_counts_agreement_over_judged_answers_only() -> None:
    """Agreement is agreed / judged; failed calls are reported separately.

    Counting a failed call as a disagreement would blame the judge for an
    infrastructure problem; counting it as agreement would flatter it.
    """
    results = [
        JudgedAnswer(
            id="q01",
            human_grounded=True,
            judge_grounded=True,
            unsupported=None,
            error=None,
            seconds=1.0,
        ),
        JudgedAnswer(
            id="q02",
            human_grounded=False,
            judge_grounded=True,
            unsupported=None,
            error=None,
            seconds=1.0,
        ),
        JudgedAnswer(
            id="q03",
            human_grounded=True,
            judge_grounded=None,
            unsupported=None,
            error="timeout",
            seconds=1.0,
        ),
    ]

    text = summarize(results)

    assert "agreement: 1/2" in text
    assert "1 failed" in text
