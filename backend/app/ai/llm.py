"""Minimal client for any server that implements the OpenAI Chat Completions API.

Configured only through LLM_BASE_URL / LLM_MODEL / LLM_API_KEY (see config.py), so the same code
talks to Ollama, LM Studio, vLLM or a hosted provider. Error messages never include the request
or response body, so claim data cannot leak into logs or API errors.
"""

from dataclasses import dataclass

import httpx
from fastapi import HTTPException, status

from .. import config


class LLMError(Exception):
    def __init__(self, message: str, status_code: int = status.HTTP_502_BAD_GATEWAY):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class LLMConfig:
    base_url: str
    model: str
    api_key: str = ""
    timeout_seconds: float = 120.0
    # Upper bound on generated tokens. Reasoning models (gpt-oss, o-series, DeepSeek-R1, ...) count their
    # hidden reasoning against this too, so it must leave room for reasoning *and* the answer.
    max_tokens: int = 2000


class ChatClient:
    def __init__(self, cfg: LLMConfig, transport: httpx.BaseTransport | None = None):
        self.cfg = cfg
        self._transport = transport

    @property
    def model(self) -> str:
        return self.cfg.model

    def complete(self, messages: list[dict[str, str]], *, temperature: float = 0.2) -> str:
        """Send a non-streaming chat completion and return the assistant's text."""
        url = self.cfg.base_url.rstrip("/") + "/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.cfg.api_key:
            headers["Authorization"] = f"Bearer {self.cfg.api_key}"
        body = {
            "model": self.cfg.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": self.cfg.max_tokens,
            "stream": False,
        }
        try:
            with httpx.Client(timeout=self.cfg.timeout_seconds, transport=self._transport) as http:
                res = http.post(url, json=body, headers=headers)
        except httpx.TimeoutException:
            raise LLMError("The AI model took too long to respond. Try again.", status.HTTP_504_GATEWAY_TIMEOUT) from None
        except httpx.HTTPError:
            raise LLMError(
                "Could not reach the AI model server. Check that it is running and LLM_BASE_URL is correct.",
                status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from None

        if res.status_code in (401, 403):
            raise LLMError("The AI model server rejected the API key (LLM_API_KEY).")
        if res.status_code == 429:
            wait = res.headers.get("retry-after")
            hint = f" Try again in about {wait} seconds." if wait and wait.replace(".", "", 1).isdigit() else " Wait a minute and try again."
            raise LLMError(
                "The AI provider's rate limit was reached (too many requests or tokens per minute)." + hint,
                status.HTTP_429_TOO_MANY_REQUESTS,
            )
        if res.status_code == 404:
            raise LLMError(f"The AI model server returned 404. Check LLM_BASE_URL and that model '{self.cfg.model}' is installed.")
        if res.status_code >= 400:
            raise LLMError(f"The AI model server returned an error ({res.status_code}).")

        try:
            choice = res.json()["choices"][0]
            content = choice["message"]["content"]
            finish_reason = choice.get("finish_reason")
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise LLMError("The AI model server sent a response in an unexpected format.") from None
        if not isinstance(content, str) or not content.strip():
            if finish_reason == "length":
                raise LLMError(
                    f"The AI model used its whole output limit ({self.cfg.max_tokens} tokens) before writing an "
                    "answer. Reasoning models need more room: raise LLM_MAX_TOKENS."
                )
            raise LLMError("The AI model returned an empty response. Try again.")
        return content.strip()


def get_chat_client() -> ChatClient:
    """FastAPI dependency. Tests override it with a fake."""
    if not config.LLM_BASE_URL or not config.LLM_MODEL:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "AI features are not configured: set LLM_BASE_URL and LLM_MODEL on the server.",
        )
    return ChatClient(
        LLMConfig(
            config.LLM_BASE_URL, config.LLM_MODEL, config.LLM_API_KEY, config.LLM_TIMEOUT_SECONDS, config.LLM_MAX_TOKENS
        )
    )
