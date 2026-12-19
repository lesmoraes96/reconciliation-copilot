"""Anthropic Messages API client. Needs `pip install anthropic` and ANTHROPIC_API_KEY."""
from __future__ import annotations

import os


class AnthropicClient:
    def __init__(self, model: str | None = None, api_key: str | None = None):
        try:
            import anthropic
        except ImportError as e:  # pragma: no cover
            raise SystemExit("pip install anthropic to use the LLM triager") from e
        self.client = anthropic.Anthropic(api_key=api_key or os.environ.get("ANTHROPIC_API_KEY"))
        self.model = model or os.environ.get("COPILOT_MODEL", "claude-sonnet-5-5")

    def complete(self, system: str, messages: list[dict], tools: list[dict]) -> list[dict]:
        resp = self.client.messages.create(model=self.model, max_tokens=1024, temperature=0,
                                           system=system, tools=tools, messages=messages)
        blocks: list[dict] = []
        for b in resp.content:
            if b.type == "text":
                blocks.append({"type": "text", "text": b.text})
            elif b.type == "tool_use":
                blocks.append({"type": "tool_use", "id": b.id, "name": b.name, "input": dict(b.input)})
        return blocks
