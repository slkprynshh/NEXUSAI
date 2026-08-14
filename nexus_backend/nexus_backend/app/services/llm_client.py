"""
LLM client abstraction.

Blueprint Part 1.4 protects this rule explicitly: "Don't hard-code the
architecture around one model provider... now your primary margin lever."
So every agent in services/agents.py talks to this interface, never to a
provider SDK directly.

MockLLMClient is the default and makes the entire backend runnable offline,
deterministically, with zero API keys — which matters for local dev, CI, and
the golden-set eval harness (blueprint Part 8.4), where you want reproducible
output, not live-model variance. AnthropicLLMClient is a thin real
implementation, wired in automatically if ANTHROPIC_API_KEY is set.
"""

import hashlib
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass

from ..config import settings


@dataclass
class LLMResponse:
    text: str
    tokens_in: int
    tokens_out: int
    model_name: str


class LLMClient(ABC):
    @abstractmethod
    async def complete(self, *, system: str, prompt: str, model_name: str, max_tokens: int = 1024) -> LLMResponse: ...


class MockLLMClient(LLMClient):
    """
    Deterministic, offline, zero-cost. Token counts are estimated from text
    length (roughly 4 chars/token, the standard rule of thumb) so the
    metering pipeline downstream still exercises real cost-calculation code
    paths even though no real inference happened.
    """

    async def complete(self, *, system: str, prompt: str, model_name: str, max_tokens: int = 1024) -> LLMResponse:
        # Deterministic "generation": a stable hash of the prompt keeps
        # output reproducible across runs, which is what you want for a
        # golden-set regression gate (blueprint 8.4) — same input, same
        # output, every time, until the mock logic itself changes.
        digest = hashlib.sha256((system + prompt).encode()).hexdigest()[:8]
        text = f"[mock:{model_name}:{digest}] " + _mock_body_for(prompt)
        return LLMResponse(
            text=text,
            tokens_in=max(1, len(system + prompt) // 4),
            tokens_out=max(1, len(text) // 4),
            model_name=model_name,
        )


def _mock_body_for(prompt: str) -> str:
    """Very small heuristic generator so mock output isn't literally
    meaningless — real LLM swap-in changes nothing downstream since the
    contract (LLMResponse.text) is identical."""
    if "plan" in prompt.lower():
        return json.dumps({
            "subtasks": [
                "Identify key entities relevant to the objective",
                "Gather sourced information for each entity",
                "Cross-check claims against multiple sources",
                "Compose a structured report",
            ]
        })
    if "verify" in prompt.lower() or "claim" in prompt.lower():
        return "Claim assessed against retrieved corpus."
    return "Investigation summary generated from retrieved sources."


class AnthropicLLMClient(LLMClient):
    """Thin real client. Only imported/instantiated if an API key is
    configured — see get_llm_client() below."""

    def __init__(self, api_key: str):
        import anthropic  # local import: keep this an optional dependency path

        self._client = anthropic.AsyncAnthropic(api_key=api_key)

    async def complete(self, *, system: str, prompt: str, model_name: str, max_tokens: int = 1024) -> LLMResponse:
        resp = await self._client.messages.create(
            model=model_name,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
        text = "".join(block.text for block in resp.content if hasattr(block, "text"))
        return LLMResponse(
            text=text,
            tokens_in=resp.usage.input_tokens,
            tokens_out=resp.usage.output_tokens,
            model_name=model_name,
        )


_client_singleton: LLMClient | None = None


def get_llm_client() -> LLMClient:
    global _client_singleton
    if _client_singleton is not None:
        return _client_singleton
    if settings.anthropic_api_key:
        _client_singleton = AnthropicLLMClient(settings.anthropic_api_key)
    else:
        _client_singleton = MockLLMClient()
    return _client_singleton
