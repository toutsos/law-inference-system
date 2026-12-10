"""OpenAICompatibleClient: the request it sends and how it reads the reply.

A fake httpx transport stands in for the server, so no oMLX is needed. The
body shape is the one the oMLX probe returned on 2026-12-10.
"""

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from greek_law.llm.errors import (
    LLMProtocolError,
    LLMRateLimitedError,
    LLMRequestError,
    LLMTimeoutError,
    LLMUnavailableError,
)
from greek_law.llm.models import Message
from greek_law.llm.openai_client import OpenAICompatibleClient

_BODY: dict[str, Any] = {
    "model": "judge-model",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": '{"grounded": true, "unsupported": null}',
                "reasoning_content": "Σκέψη…",
            },
            "finish_reason": "stop",
        }
    ],
    "usage": {"prompt_tokens": 4438, "completion_tokens": 126},
}

_MESSAGES = [Message(role="user", content="Γεια")]


def _client(
    handler: Callable[[httpx.Request], httpx.Response],
    api_key: str | None = "sk-test",
    temperature: float | None = 0.0,
) -> OpenAICompatibleClient:
    """A client wired to a fake transport, the way the real one is built."""
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    return OpenAICompatibleClient(
        base_url="http://server/v1",
        model="judge-model",
        timeout=5.0,
        api_key=api_key,
        temperature=temperature,
        http_client=httpx.Client(
            base_url="http://server/v1",
            headers=headers,
            transport=httpx.MockTransport(handler),
        ),
    )


def _returning(
    body: dict[str, Any], status: int = 200, captured: list[httpx.Request] | None = None
) -> OpenAICompatibleClient:
    def handler(request: httpx.Request) -> httpx.Response:
        if captured is not None:
            captured.append(request)
        return httpx.Response(status, json=body)

    return _client(handler)


def test_request_goes_to_chat_completions_with_model_messages_and_temperature() -> None:
    """The request is POST /v1/chat/completions carrying model, messages, temperature.

    A wrong path (e.g. dropping /v1) is a 404 from every OpenAI-compatible
    server; a missing temperature lets the judge sample, so the same answer
    could get a different verdict on each run.
    """
    captured: list[httpx.Request] = []

    _returning(_BODY, captured=captured).chat(_MESSAGES)

    request = captured[0]
    assert request.method == "POST"
    assert request.url.path == "/v1/chat/completions"
    payload = json.loads(request.content)
    assert payload["model"] == "judge-model"
    assert payload["messages"] == [{"role": "user", "content": "Γεια"}]
    assert payload["temperature"] == 0.0


def test_the_real_client_sends_the_api_key_as_a_bearer_token() -> None:
    """Built without an injected http client, the client sends ``Authorization: Bearer``.

    oMLX refuses every request without it ("API key required"); this pins the
    header on the client the composition root actually builds.
    """
    client = OpenAICompatibleClient(
        base_url="http://server/v1", model="m", timeout=5.0, api_key="sk-test"
    )

    assert client._http.headers["Authorization"] == "Bearer sk-test"


def test_without_an_api_key_no_authorization_header_is_sent() -> None:
    """No key means no header, not ``Bearer None``.

    Servers without auth (vLLM, LM Studio) would otherwise receive a bogus
    token, and some reject a malformed one.
    """
    client = OpenAICompatibleClient(base_url="http://server/v1", model="m", timeout=5.0)

    assert "Authorization" not in client._http.headers


def test_reply_is_read_from_the_first_choice() -> None:
    """Content, finish reason and token counts come from choices[0] and usage.

    The reasoning stays out of ``content``; if it leaked in, the judge's
    JSON parser would read the first ``{`` in the model's thinking.
    """
    response = _returning(_BODY).chat(_MESSAGES)

    assert response.content == '{"grounded": true, "unsupported": null}'
    assert response.finish_reason == "stop"
    assert response.tokens_in == 4438
    assert response.tokens_out == 126
    assert response.model == "judge-model"


def test_length_finish_reason_is_reported_as_length() -> None:
    """``finish_reason: "length"`` maps to "length".

    That is what lets the judge refuse a cut-off verdict instead of parsing it.
    """
    body = json.loads(json.dumps(_BODY))
    body["choices"][0]["finish_reason"] = "length"

    assert _returning(body).chat(_MESSAGES).finish_reason == "length"


@pytest.mark.parametrize(
    ("status", "error"),
    [(401, LLMRequestError), (429, LLMRateLimitedError), (503, LLMUnavailableError)],
)
def test_http_errors_map_onto_the_seams_errors(
    status: int, error: type[Exception]
) -> None:
    """HTTP failures become the same LLMError types OllamaClient raises.

    A wrong API key (401) must be a permanent error the runner records, not
    an httpx exception that crashes a 10-answer run at answer 1.
    """
    with pytest.raises(error):
        _returning({"error": "x"}, status=status).chat(_MESSAGES)


def test_timeout_is_an_llm_timeout() -> None:
    """A transport timeout becomes LLMTimeoutError, which the judge runner catches."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(LLMTimeoutError):
        _client(handler).chat(_MESSAGES)


def test_body_without_choices_is_a_protocol_error() -> None:
    """A 200 with an empty ``choices`` list is LLMProtocolError, not an IndexError.

    Some servers answer an overloaded request with ``choices: []``; an
    IndexError would escape the runner's error handling and stop the run.
    """
    body = dict(_BODY, choices=[])

    with pytest.raises(LLMProtocolError):
        _returning(body).chat(_MESSAGES)
