"""The retrieval eval set: questions labeled with the provisions to retrieve.

The questions are data, versioned in ``evals/``; this module is their schema.
Loading validates the whole file up front, so a broken label fails here, naming
the question, instead of surfacing later as an unexplained retrieval miss.
"""

from collections import Counter
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

DEFAULT_EVAL_SET_PATH = Path("evals/retrieval-v3.json")

# Where a question came from; metrics are reported per origin as well as overall.
#   dev            d01–d17  embedding-dev-v1: chose the embedding model in V3,
#                           so its scores are optimistic.
#   baseline       q01–q10  n5110-2024-v1 (V1, frozen): never used for tuning.
#   practical      p01–p04  retrieval-inspection-v1: everyday wording, the
#                           hardest style for retrieval.
#   out_of_corpus  x1–x2    retrieval-inspection-v1: the answer is not in the
#                           corpus; unlabeled and excluded from the metrics.
#   reference      r01–r06  retrieval-v3 (V5): names an article or paragraph
#                           by number; the case vector search misses.
Origin = Literal["dev", "baseline", "practical", "out_of_corpus", "reference"]


def _bare_key_is_one_alternative(value: object) -> object:
    """Read ``"key"`` as ``["key"]``: a requirement with a single alternative."""
    if isinstance(value, list):
        return [[item] if isinstance(item, str) else item for item in value]
    return value


# What a question needs: one entry per requirement, each a list of alternative
# keys, any one of which satisfies it. In the JSON a requirement with a single
# alternative may be written as a bare key.
Requirements = Annotated[
    list[Annotated[list[str], Field(min_length=1)]],
    BeforeValidator(_bare_key_is_one_alternative),
]


class EvalQuestion(BaseModel):
    """One question and the chunk keys a good retriever should return for it.

    A label is a chunk key or any ancestor of one: ``…/άρθρο-3`` is satisfied by
    a retrieved ``…/άρθρο-3/παρ-2``. Each question is labeled at the level that
    answers it: the article when the whole article answers, the paragraph when
    one paragraph does. When the same content sits in two places (the law and
    its ratified statute), both are alternatives of one requirement.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    origin: Origin
    text: str
    expected_keys: Requirements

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
