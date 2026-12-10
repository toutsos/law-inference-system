"""The LLM judge: is every claim in an answer backed by the provisions it was written from?

Only groundedness is judged. Correctness is a different question, and mixing
the two in one verdict makes a disagreement impossible to read.
"""

from pydantic import BaseModel, ConfigDict, ValidationError

from greek_law.ingestion.chunking import Chunk
from greek_law.llm.client import LLMClient
from greek_law.llm.models import Message

JUDGE_PROMPT_VERSION = "j1"

JUDGE_SYSTEM_PROMPT = """\
Είσαι αξιολογητής. Σου δίνονται διατάξεις νόμου και μια απάντηση που γράφτηκε από αυτές.
Έλεγξε αν ΚΑΘΕ ισχυρισμός της απάντησης στηρίζεται στις διατάξεις: αριθμοί, ποσά,
ημερομηνίες, φορείς, αριθμοί άρθρων. Ό,τι δεν γράφεται στις διατάξεις είναι μη
τεκμηριωμένο, ακόμη κι αν είναι αληθές. Μια άρνηση απάντησης είναι τεκμηριωμένη.
Απάντησε μόνο με JSON:
{"grounded": true ή false, "unsupported": "η πρώτη μη τεκμηριωμένη φράση" ή null}"""


class JudgeError(Exception):
    """The judge did not return a usable verdict."""


class Verdict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    grounded: bool
    unsupported: str | None = None


def build_judge_messages(answer: str, chunks: list[Chunk]) -> list[Message]:
    """The provisions, then the answer. The question is left out on purpose."""
    if not chunks:
        raise ValueError("the judge needs the provisions the answer was written from")
    provisions = "\n\n---\n\n".join(
        f"Διάταξη: {chunk.source.citation}\n{chunk.text}" for chunk in chunks
    )
    user = f"Διατάξεις:\n\n{provisions}\n\n---\n\nΑπάντηση:\n{answer}"
    return [
        Message(role="system", content=JUDGE_SYSTEM_PROMPT),
        Message(role="user", content=user),
    ]


def parse_verdict(text: str) -> Verdict:
    """Read the first {...} in the reply; tolerate code fences and chatter around it."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        raise JudgeError(f"no JSON object in the judge's reply: {text[:200]!r}")
    try:
        return Verdict.model_validate_json(text[start : end + 1])
    except ValidationError as error:
        raise JudgeError(f"the judge's reply is not a verdict: {error}") from error


def judge(client: LLMClient, answer: str, chunks: list[Chunk]) -> Verdict:
    response = client.chat(build_judge_messages(answer, chunks))
    if response.finish_reason == "length":
        raise JudgeError("the judge was cut off at the token limit")
    return parse_verdict(response.content)
