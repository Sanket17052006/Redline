"""Groq-backed LLM client using the OpenAI-compatible Chat Completions API.

Groq serves fast open models (GPT-OSS, Qwen, Llama, …) with a generous free
tier.  Its API mirrors OpenAI's ``/chat/completions`` shape, so this client is
also the blueprint for other OpenAI-compatible providers (OpenRouter, GitHub
Models, Together, …).
"""

import json
from typing import Any

from groq import Groq

from .base import BaseClient
from .prompts import SYSTEM_PROMPT
from .tools import to_openai_tools

DEFAULT_MODEL = "openai/gpt-oss-120b"
MAX_TOOL_TURNS = 8
MAX_TOKENS = 4096


class GroqClient(BaseClient):
    """OpenAI-compatible (Groq) implementation of :class:`~pr_context.llm.base.BaseClient`.

    Because it speaks the OpenAI ``/chat/completions`` wire format, the same
    client can target any OpenAI-compatible endpoint — including a model
    self-hosted on an NVIDIA DGX Spark (TrueForge) via NIM or vLLM. Point
    ``base_url`` at the local server and the agent's tool loop runs entirely
    on-device.
    """

    def __init__(
        self,
        api_key: str = "",
        model: str = DEFAULT_MODEL,
        max_turns: int = MAX_TOOL_TURNS,
        base_url: str | None = None,
    ):
        kwargs: dict[str, Any] = {"api_key": api_key or "local"}
        if base_url:
            kwargs["base_url"] = base_url.rstrip("/")
        self.client = Groq(**kwargs)
        self.model = model
        self.max_turns = max_turns
        self.messages: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # Conversation history (OpenAI-compatible schema)
    # ------------------------------------------------------------------
    def add_user_message(self, text: str) -> None:
        """Append a plain user message to the conversation."""
        self.messages.append({"role": "user", "content": text})

    def add_tool_result(self, tool_use_id: str, result: str) -> None:
        """Append the result of a tool call (as a ``role="tool"`` message)."""
        self.messages.append(
            {"role": "tool", "tool_call_id": tool_use_id, "content": result}
        )

    def append_assistant(self, response: Any) -> None:
        """Append the assistant's reply as JSON-safe blocks."""
        message = response.choices[0].message
        block: dict[str, Any] = {"role": "assistant"}
        if message.content:
            block["content"] = message.content
        tool_calls = getattr(message, "tool_calls", None)
        if tool_calls:
            block["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in tool_calls
            ]
        self.messages.append(block)

    # ------------------------------------------------------------------
    # API calls
    # ------------------------------------------------------------------
    def create_message(self, tools: list[dict[str, Any]] | None = None) -> Any:
        """Send the current conversation to the API and return the raw response."""
        kwargs: dict[str, Any] = {
            "model": self.model,
            "max_tokens": MAX_TOKENS,
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}, *self.messages],
        }
        groq_tools = to_openai_tools(tools) if tools else None
        if groq_tools:
            kwargs["tools"] = groq_tools
        return self.client.chat.completions.create(**kwargs)

    # ------------------------------------------------------------------
    # Response helpers
    # ------------------------------------------------------------------
    def extract_text(self, response: Any) -> str:
        """Return the assistant's text content, or an empty string."""
        content = response.choices[0].message.content
        return content or ""

    def extract_tool_calls(self, response: Any) -> list[dict[str, Any]]:
        """Return the tool calls in a response as ``[{id, name, input}]``."""
        message = response.choices[0].message
        calls: list[dict[str, Any]] = []
        for tc in getattr(message, "tool_calls", None) or []:
            try:
                arguments = json.loads(tc.function.arguments)
            except (json.JSONDecodeError, TypeError):
                arguments = {}
            calls.append({"id": tc.id, "name": tc.function.name, "input": arguments})
        return calls