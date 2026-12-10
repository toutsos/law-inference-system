"""``poe eval``: score the retriever on the eval set and keep the evidence.

Every scorable question goes through the real Retriever once, at a fixed depth.
The scores are printed overall and per origin, and a result file is written
holding each question's ranks, its retrieved keys, and the configuration that
produced them. Any number can then be traced back to the code that made it.
"""

import argparse
import subprocess
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import psycopg
from pydantic import BaseModel, ConfigDict

from greek_law.compositions import (
    EMBEDDING_MODEL,
    build_lexical_retriever,
    build_retriever,
)
from greek_law.config import Settings
from greek_law.embedding import EmbeddingError
from greek_law.evaluation.eval_set import EvalSet, Origin, Requirements, load_eval_set
from greek_law.evaluation.metrics import (
    hit_at,
    label_ranks,
    mean,
    recall_at,
    reciprocal_rank,
)
from greek_law.ingestion.processed import DEFAULT_PROCESSED_DIR
from greek_law.retrieval import EmptyCorpusError, NoEmbeddingsError, Retriever
from greek_law.storage.load import read_corpus, stale_keys

RESULTS_DIR = Path("evals/results")
DEPTH = 20
REPORT_K = (1, 5, 10, 20)
RETRIEVERS = ("semantic", "lexical")


class QuestionResult(BaseModel):
    """One question's outcome: where each label ranked, and what came back."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    origin: Origin
    expected_keys: Requirements
    label_ranks: list[int | None]
    retrieved_keys: list[str]


class RunConfig(BaseModel):
    """Everything that, if changed, could change the numbers."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    set_version: str
    retriever: str
    embedding_model: str
    depth: int
    git_commit: str
    git_dirty: bool


class EvalRun(BaseModel):
    """One ``poe eval`` run, as written to ``evals/results/``."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    started_at: datetime
    config: RunConfig
    questions: list[QuestionResult]


def evaluate(book: EvalSet, retriever: Retriever, depth: int) -> list[QuestionResult]:
    """Retrieve ``depth`` chunks per scorable question and rank its labels."""
    results = []
    for question in book.questions:
        if not question.scorable:
            continue
        keys = [hit.chunk.key for hit in retriever.retrieve(question.text, k=depth)]
        results.append(
            QuestionResult(
                id=question.id,
                origin=question.origin,
                expected_keys=question.expected_keys,
                label_ranks=label_ranks(question.expected_keys, keys),
                retrieved_keys=keys,
            )
        )
    return results


def summarize(results: Sequence[QuestionResult]) -> str:
    """A table: one row for all questions, then one per origin."""
    groups: dict[str, list[QuestionResult]] = {"all": list(results)}
    for result in results:
        groups.setdefault(result.origin, []).append(result)

    columns = [f"Hit@{k}" for k in REPORT_K] + [f"R@{k}" for k in REPORT_K] + ["MRR"]
    lines = [f"{'':<14}{'n':>3}" + "".join(f"{c:>7}" for c in columns)]
    for name, group in groups.items():
        ranks = [result.label_ranks for result in group]
        scores = (
            [mean([hit_at(r, k) for r in ranks]) for k in REPORT_K]
            + [mean([recall_at(r, k) for r in ranks]) for k in REPORT_K]
            + [mean([reciprocal_rank(r) for r in ranks])]
        )
        lines.append(
            f"{name:<14}{len(group):>3}" + "".join(f"{s:>7.2f}" for s in scores)
        )
    return "\n".join(lines)


def git_state() -> tuple[str, bool]:
    """The current commit, and whether anything outside the results differs from it."""

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], capture_output=True, text=True, check=True
        ).stdout.strip()

    commit = git("rev-parse", "HEAD")
    changes = git("status", "--porcelain", "--", ".", f":(exclude){RESULTS_DIR}")
    return commit, bool(changes)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score a retriever on the eval set.")
    parser.add_argument("--retriever", choices=RETRIEVERS, default="semantic")
    args = parser.parse_args(argv)

    book = load_eval_set()
    settings = Settings()
    started = datetime.now(UTC).replace(microsecond=0)
    commit, dirty = git_state()
    chunks = read_corpus(DEFAULT_PROCESSED_DIR)
    try:
        with psycopg.connect(str(settings.database_url)) as conn:
            stale = stale_keys(conn, chunks, EMBEDDING_MODEL)
            if stale:
                print(
                    f"eval refused: {len(stale)} of {len(chunks)} chunks are "
                    f"embedded from out-of-date text (first: {stale[0]}); "
                    "run `poe load` first",
                    file=sys.stderr,
                )
                return 1
            retriever = (
                build_lexical_retriever(conn)
                if args.retriever == "lexical"
                else build_retriever(settings, conn)
            )
            results = evaluate(book, retriever, DEPTH)
    except (EmbeddingError, NoEmbeddingsError, EmptyCorpusError) as error:
        print(f"eval failed: {error}", file=sys.stderr)
        return 1

    run = EvalRun(
        started_at=started,
        config=RunConfig(
            set_version=book.set_version,
            retriever=type(retriever).__name__,
            embedding_model=EMBEDDING_MODEL,
            depth=DEPTH,
            git_commit=commit,
            git_dirty=dirty,
        ),
        questions=results,
    )
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / f"{started.strftime('%Y-%m-%dT%H-%M-%SZ')}.json"
    path.write_text(run.model_dump_json(indent=2) + "\n", encoding="utf-8")

    print(summarize(results))
    if dirty:
        print(
            "\nwarning: uncommitted changes; git_commit alone cannot reproduce this run",
            file=sys.stderr,
        )
    print(f"\nwritten {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
