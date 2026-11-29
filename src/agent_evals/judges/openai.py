"""Judge backed by an OpenAI-compatible chat completions API (via httpx)."""

from __future__ import annotations

import os

import httpx

from agent_evals.judges.base import JudgeError, LLMJudge


class OpenAIJudge(LLMJudge):
    """Grade with an OpenAI model. ``base_url`` also allows compatible servers."""

    def __init__(
        self,
        model: str,
        api_key: str | None = None,
        base_url: str = "https://api.openai.com",
        timeout_s: float = 60.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        key = api_key or os.environ.get("OPENAI_API_KEY")
        if not key:
            raise JudgeError("OPENAI_API_KEY is not set")
        self._model = model
        self._key = key
        self._url = base_url.rstrip("/") + "/v1/chat/completions"
        self._timeout_s = timeout_s
        self._client = client

    async def complete(self, system: str, prompt: str) -> str:
        body = {
            "model": self._model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        }
        headers = {"Authorization": f"Bearer {self._key}"}
        client = self._client or httpx.AsyncClient()
        try:
            reply = await client.post(
                self._url, json=body, headers=headers, timeout=self._timeout_s
            )
            reply.raise_for_status()
            content = reply.json()["choices"][0]["message"]["content"]
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:200]
            raise JudgeError(f"OpenAI API returned {exc.response.status_code}: {detail}") from exc
        except (httpx.HTTPError, ValueError, KeyError, IndexError) as exc:
            raise JudgeError(f"OpenAI API request failed: {exc!r}") from exc
        finally:
            if self._client is None:
                await client.aclose()
        return str(content or "")
