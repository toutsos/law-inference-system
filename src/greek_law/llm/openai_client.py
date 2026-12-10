"""An LLMClient for any server that speaks the OpenAI chat API (oMLX, vLLM, LM Studio, OpenAI).

Second implementation of the LLMClient protocol, beside OllamaClient: callers
such as the judge cannot tell which one they hold.
"""

import time

import httpx

from greek_law.llm.errors import LLMProtocolError, LLMTimeoutError, LLMUnavailableError
from greek_law.llm.models import ChatResponse, Message
from greek_law.llm.ollama_client import _FINISH_REASONS, _translate_status


class OpenAICompatibleClient:
    def __init__(
        self,
        base_url: str,
        model: str,
        timeout: float,
        api_key: str | None = None,
        temperature: float | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._model = model
        self._temperature = temperature
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._http = http_client or httpx.Client(
            base_url=base_url, timeout=timeout, headers=headers
        )

    def chat(self, messages: list[Message]) -> ChatResponse:
        payload: dict[str, object] = {
            "model": self._model,
            "messages": [message.model_dump() for message in messages],
        }
        if self._temperature is not None:
            payload["temperature"] = self._temperature
        started = time.perf_counter()
        try:
            response = self._http.post("chat/completions", json=payload)
            response.raise_for_status()
        except httpx.TimeoutException as error:
            raise LLMTimeoutError(
                f"The provider did not respond in time: {error}"
            ) from error
        except httpx.HTTPStatusError as error:
            raise _translate_status(error) from error
        except httpx.RequestError as error:
            raise LLMUnavailableError(
                f"Could not reach the provider: {error}"
            ) from error
        elapsed = time.perf_counter() - started

        try:
            body = response.json()
            choice = body["choices"][0]
            return ChatResponse(
                model=body["model"],
                content=choice["message"]["content"],
                finish_reason=_FINISH_REASONS.get(choice["finish_reason"], "other"),
                tokens_in=body["usage"]["prompt_tokens"],
                tokens_out=body["usage"]["completion_tokens"],
                duration_seconds=elapsed,
            )
        except (ValueError, KeyError, TypeError, IndexError) as error:
            raise LLMProtocolError(
                f"Unreadable response from the provider: {error!r}"
            ) from error
