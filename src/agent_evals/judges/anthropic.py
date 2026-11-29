"""Judge backed by the Anthropic Messages API (via httpx)."""

from __future__ import annotations

import os

import httpx

from agent_evals.judges.base import JudgeError, LLMJudge


class AnthropicJudge(LLMJudge):
    """Grade with a Claude model. The model name is always supplied by the user."""

    def __init__(
        self,
        model: str,
        api_key: str | None = None,
        base_url: str = "https://api.anthropic.com",
        timeout_s: float = 60.0,
        max_tokens: int = 400,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise JudgeError("ANTHROPIC_API_KEY is not set")
        self._model = model
        self._key = key
        self._url = base_url.rstrip("/") + "/v1/messages"
        self._timeout_s = timeout_s
        self._max_tokens = max_tokens
        self._client = client

    async def complete(self, system: str, prompt: str) -> str:
        body = {
            "model": self._model,
            "max_tokens": self._max_tokens,
            "temperature": 0,
            "system": system,
            "messages": [{"role": "user", "content": prompt}],
        }
        headers = {"x-api-key": self._key, "anthropic-version": "2023-06-01"}
        client = self._client or httpx.AsyncClient()
        try:
            reply = await client.post(
                self._url, json=body, headers=headers, timeout=self._timeout_s
            )
            reply.raise_for_status()
            blocks = reply.json().get("content", [])
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:200]
            raise JudgeError(
                f"Anthropic API returned {exc.response.status_code}: {detail}"
            ) from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise JudgeError(f"Anthropic API request failed: {exc}") from exc
        finally:
            if self._client is None:
                await client.aclose()
        return "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
