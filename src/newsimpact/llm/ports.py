"""What the llm module needs (implemented in adapters/)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Protocol

from newsimpact.llm.models import LlmReply, LlmRequest, LlmResult, ToolRequest, ToolSpec


class LlmProvider(Protocol):
    """One model behind one API (local or hosted)."""

    name: str  # e.g. "anthropic:claude-opus-5-5", "ollama:qwen2.5:7b"

    def complete(self, request: LlmRequest) -> LlmReply: ...


class ToolUsingProvider(LlmProvider, Protocol):
    """A provider that can also run a tool-calling loop. Returns the final text and one
    LlmReply per model step (token usage). Calls `on_step` with each step as soon as it is
    paid for, so the gateway records it even if a later step fails."""

    def run_tools(
        self, request: ToolRequest, tools: Sequence[ToolSpec], on_step: Callable[[LlmReply], None]
    ) -> tuple[str, Sequence[LlmReply], Sequence[str]]: ...


class ResponseCache(Protocol):
    """Identical request -> stored answer: never pay twice for the same text."""

    def get(self, key: str) -> LlmResult | None: ...
    def put(self, key: str, result: LlmResult) -> None: ...


class SpendLedger(Protocol):
    def spent(self, month: str) -> float: ...
    def record(self, month: str, purpose: str, model: str, cost_usd: float) -> None: ...
