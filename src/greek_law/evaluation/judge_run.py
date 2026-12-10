"""``poe judge``: run the LLM judge over V3's stored RAG answers and compare it with the human verdicts.

The answers are not regenerated, so the judge and the human read exactly the
same text. The provisions are re-retrieved (retrieval is deterministic) and
checked against the citations stored with each answer.
"""

import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg
from pydantic import BaseModel, ConfigDict

from greek_law.compositions import build_judge_client, build_retriever
from greek_law.config import Settings
from greek_law.evaluation.judge import JUDGE_PROMPT_VERSION, JudgeError, judge
from greek_law.evaluation.run import RESULTS_DIR, git_state
from greek_law.llm.client import LLMClient
from greek_law.llm.errors import LLMError
from greek_law.retrieval import Retriever

ANSWERS_RUN = "2026-11-24T18-04-04Z"
ANSWERS = Path(f"experiments/baseline_no_rag/results/{ANSWERS_RUN}.json")
ANNOTATIONS = Path(f"experiments/baseline_no_rag/annotations/{ANSWERS_RUN}.json")
K = 5
NOT_GROUNDED_FLAGS = frozenset({"unsupported_detail"})


class JudgedAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    human_grounded: bool
    judge_grounded: bool | None  # None: the judge call failed
    unsupported: str | None
    error: str | None
    seconds: float


class JudgeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    answers_run: str
    judge_model: str
    judge_prompt_version: str
    git_commit: str
    git_dirty: bool


class JudgeRun(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    started_at: datetime
    config: JudgeConfig
    answers: list[JudgedAnswer]


def human_grounded(annotation: dict[str, Any]) -> bool:
    """The human verdict, read as groundedness: no invented detail flagged."""
    return not NOT_GROUNDED_FLAGS & set(annotation["flags"])


def judge_answers(
    answers: list[dict[str, Any]],
    annotations: dict[str, dict[str, Any]],
    retriever: Retriever,
    client: LLMClient,
) -> list[JudgedAnswer]:
    results = []
    for record in answers:
        chunks = [hit.chunk for hit in retriever.retrieve(record["question"], k=K)]
        if [chunk.source.citation for chunk in chunks] != record["sources"]:
            raise ValueError(
                f"{record['id']}: retrieval no longer returns the stored sources; "
                "the judge would read other provisions than the model did"
            )
        started = time.perf_counter()
        try:
            verdict = judge(client, record["answer"], chunks)
            grounded, unsupported, error = verdict.grounded, verdict.unsupported, None
        except (JudgeError, LLMError) as failure:
            grounded, unsupported, error = None, None, str(failure)
        result = JudgedAnswer(
            id=record["id"],
            human_grounded=human_grounded(annotations[record["id"]]),
            judge_grounded=grounded,
            unsupported=unsupported,
            error=error,
            seconds=round(time.perf_counter() - started, 1),
        )
        print(f"{result.id}: judge={_label(grounded)} ({result.seconds}s)", flush=True)
        results.append(result)
    return results


def _label(grounded: bool | None) -> str:
    return "—" if grounded is None else ("yes" if grounded else "no")


def summarize(results: list[JudgedAnswer]) -> str:
    lines = [f"{'id':<5}{'human':>7}{'judge':>7}  agree"]
    for r in results:
        agree = (
            "—"
            if r.judge_grounded is None
            else ("yes" if r.judge_grounded == r.human_grounded else "NO")
        )
        lines.append(
            f"{r.id:<5}{_label(r.human_grounded):>7}{_label(r.judge_grounded):>7}  {agree}"
        )
    judged = [r for r in results if r.judge_grounded is not None]
    agreed = sum(r.judge_grounded == r.human_grounded for r in judged)
    lines.append(
        f"\nagreement: {agreed}/{len(judged)}, {len(results) - len(judged)} failed"
    )
    return "\n".join(lines)


def main() -> int:
    answers = json.loads(ANSWERS.read_text(encoding="utf-8"))["answers"]
    annotations = json.loads(ANNOTATIONS.read_text(encoding="utf-8"))["annotations"]
    settings = Settings()
    started = datetime.now(UTC).replace(microsecond=0)
    commit, dirty = git_state()
    with psycopg.connect(str(settings.database_url)) as conn:
        results = judge_answers(
            answers,
            annotations,
            build_retriever(settings, conn),
            build_judge_client(settings),
        )

    run = JudgeRun(
        started_at=started,
        config=JudgeConfig(
            answers_run=ANSWERS_RUN,
            judge_model=settings.judge_model,
            judge_prompt_version=JUDGE_PROMPT_VERSION,
            git_commit=commit,
            git_dirty=dirty,
        ),
        answers=results,
    )
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / f"judge-{started.strftime('%Y-%m-%dT%H-%M-%SZ')}.json"
    path.write_text(run.model_dump_json(indent=2) + "\n", encoding="utf-8")

    print("\n" + summarize(results))
    print(f"\nwritten {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
