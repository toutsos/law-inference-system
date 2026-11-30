"""``poe misses``: a reading sheet of the retrieval failures in one eval run.

A miss is a label outside the top ``k``, the chunks ``poe ask`` would put in
front of the model. For each one the sheet shows the question, the text of the
provision that was missed, and the text of the chunks that ranked above it. It
reads a stored result file and the processed corpus; it never retrieves.
"""

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from greek_law.evaluation.eval_set import EvalSet, load_eval_set
from greek_law.evaluation.metrics import covers
from greek_law.evaluation.run import RESULTS_DIR, EvalRun, QuestionResult
from greek_law.ingestion.chunking import Chunk
from greek_law.ingestion.processed import DEFAULT_PROCESSED_DIR, read_chunks
from greek_law.retrieval import DEFAULT_K

SHOWN_ABOVE = 3


def misses(result: QuestionResult, k: int) -> list[tuple[list[str], int | None]]:
    """The requirements not met in the top ``k``, each with its rank."""
    return [
        (requirement, rank)
        for requirement, rank in zip(
            result.expected_keys, result.label_ranks, strict=True
        )
        if rank is None or rank > k
    ]


def _chunk_block(key: str, chunks: Mapping[str, Chunk]) -> list[str]:
    chunk = chunks.get(key)
    if chunk is None:
        return [f"`{key}` (not in the current corpus)", ""]
    title = f" · {chunk.article_title}" if chunk.article_title else ""
    return [f"`{key}` · {chunk.source.citation}{title}", "", chunk.text, ""]


def _render_question(
    result: QuestionResult,
    text: str,
    missed: Sequence[tuple[list[str], int | None]],
    chunks: Mapping[str, Chunk],
) -> list[str]:
    lines = [f"## {result.id} · {result.origin}", "", f"**Q:** {text}", ""]
    for alternatives, rank in missed:
        where = "not in the top 20" if rank is None else f"rank {rank}"
        named = " or ".join(f"`{label}`" for label in alternatives)
        lines += [f"### Missed: {named} ({where})", ""]
        for key in chunks:
            if any(covers(label, key) for label in alternatives):
                lines += _chunk_block(key, chunks)
    lines += [f"### Ranked at the top instead (top {SHOWN_ABOVE})", ""]
    for rank, key in enumerate(result.retrieved_keys[:SHOWN_ABOVE], start=1):
        lines += [f"**{rank}.**", *_chunk_block(key, chunks)]
    return lines


def render(
    run: EvalRun, book: EvalSet, chunks: Mapping[str, Chunk], k: int = DEFAULT_K
) -> str:
    """The whole sheet, in Markdown: a header, then one section per failing question."""
    if book.set_version != run.config.set_version:
        raise ValueError(
            f"the run used {run.config.set_version!r}, "
            f"the eval set is {book.set_version!r}"
        )
    texts = {question.id: question.text for question in book.questions}
    failing = [(result, misses(result, k)) for result in run.questions]
    failing = [(result, missed) for result, missed in failing if missed]

    config = run.config
    lines = [
        f"# Misses: run {run.started_at.isoformat()}",
        "",
        f"set `{config.set_version}` · {config.retriever} · {config.embedding_model}"
        f" · commit `{config.git_commit[:7]}` · a miss is a label outside the top {k}",
        "",
        f"{len(failing)} of {len(run.questions)} questions · "
        f"{sum(len(missed) for _, missed in failing)} missed labels",
        "",
    ]
    for result, missed in failing:
        lines += _render_question(result, texts[result.id], missed, chunks)
    return "\n".join(lines)


def latest_result(directory: Path = RESULTS_DIR) -> Path:
    """The newest result file; names are UTC timestamps, so they sort by time."""
    files = sorted(directory.glob("*.json"))
    if not files:
        raise FileNotFoundError(f"no results in {directory}; run `poe eval` first")
    return files[-1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="misses", description="Write a reading sheet of one run's misses."
    )
    parser.add_argument(
        "result", nargs="?", type=Path, help="result file (default: the newest)"
    )
    args = parser.parse_args(argv)

    path = args.result or latest_result()
    run = EvalRun.model_validate_json(path.read_text(encoding="utf-8"))
    chunks = {
        chunk.key: chunk
        for file in sorted(DEFAULT_PROCESSED_DIR.glob("*.jsonl"))
        for chunk in read_chunks(file)
    }
    sheet = path.with_suffix(".misses.md")
    sheet.write_text(render(run, load_eval_set(), chunks), encoding="utf-8")
    print(f"written {sheet}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
