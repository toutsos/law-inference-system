"""The retrieval eval set: questions labeled with the provisions to retrieve.

The questions are data, versioned in ``evals/``; this module is their schema.
Loading validates the whole file up front, so a broken label fails here, naming
the question, instead of surfacing later as an unexplained retrieval miss.
"""

from collections import Counter
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

DEFAULT_EVAL_SET_PATH = Path("evals/retrieval-v1.json")

Origin = Literal["dev", "baseline", "practical", "out_of_corpus"]


class EvalQuestion(BaseModel):
    """One question and the chunk keys a good retriever should return for it.

    A label is a chunk key or any ancestor of one: ``…/άρθρο-3`` is satisfied by
    a retrieved ``…/άρθρο-3/παρ-2``. Each question is labeled at the level that
    answers it: the article when the whole article answers, the paragraph when
    one paragraph does.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    origin: Origin
    text: str
    expected_keys: list[str]

    @model_validator(mode="after")
    def _labels_agree_with_origin(self) -> Self:
        if (self.origin == "out_of_corpus") == bool(self.expected_keys):
            raise ValueError(
                f"{self.id}: out_of_corpus questions, and only they, "
                "must have empty expected_keys"
            )
        return self

    @property
    def scorable(self) -> bool:
        """True when Recall@K is defined: there is something to find."""
        return bool(self.expected_keys)


class EvalSet(BaseModel):
    """A versioned list of questions; ids are unique within it."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    set_version: str
    note: str
    questions: list[EvalQuestion]

    @model_validator(mode="after")
    def _ids_are_unique(self) -> Self:
        counts = Counter(q.id for q in self.questions)
        duplicates = sorted(id_ for id_, n in counts.items() if n > 1)
        if duplicates:
            raise ValueError(f"duplicate question ids: {duplicates}")
        return self


def load_eval_set(path: Path = DEFAULT_EVAL_SET_PATH) -> EvalSet:
    """Read and validate an eval set file."""
    return EvalSet.model_validate_json(path.read_text(encoding="utf-8"))
