"""Anthropic Claude client for PR analysis chat, with agentic tool-calling support.

This wrapper manages the conversation history and exposes primitives for the
agentic tool-use loop implemented in :mod:`pr_context.session.chat`.
"""

from collections.abc import Iterable
from typing import Any, cast

import anthropic
from anthropic.types import Message, ToolParam

from .base import BaseClient
from .prompts import SYSTEM_PROMPT

DEFAULT_MODEL = "claude-sonnet-4-6"
MAX_TOOL_TURNS = 8
MAX_TOKENS = 4096


class LLMClient(BaseClient):
    """Anthropic-backed implementation of :class:`~pr_context.llm.base.BaseClient`."""

    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_MODEL,
        max_turns: int = MAX_TOOL_TURNS,
        workspace_id: str | None = None,
    ):
        headers: dict[str, str] | None = None
        if workspace_id:
            headers = {"anthropic-workspace-id": workspace_id}
        self.client = anthropic.Anthropic(api_key=api_key, default_headers=headers)
        self.model = model
        self.max_turns = max_turns
        self.messages: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # Conversation history
    # ------------------------------------------------------------------
    def add_user_message(self, text: str) -> None:
        """Append a plain user message to the conversation."""
        self.messages.append({"role": "user", "content": text})

    def add_tool_result(self, tool_use_id: str, result: str) -> None:
        """Append the result of a tool call (as a user message)."""
        self.messages.append(
            cast(
                dict[str, Any],
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": tool_use_id,
                            "content": result,
                        }
                    ],
                },
            )
        )

    def append_assistant(self, response: Message) -> None:
        """Append the assistant's response to the conversation as JSON-safe blocks."""
        blocks = [self._block_to_dict(block) for block in response.content]
        self.messages.append(
            cast(dict[str, Any], {"role": "assistant", "content": blocks})
        )

    @staticmethod
    def _block_to_dict(block: Any) -> dict[str, Any]:
        """Convert an SDK content block to a plain JSON-serializable dict."""
        result: dict[str, Any] = {"type": block.type}
        if block.type == "text":
            result["text"] = block.text
        elif block.type == "tool_use":
            result["id"] = block.id
            result["name"] = block.name
            result["input"] = cast(dict[str, Any], block.input)
        return result

    # ------------------------------------------------------------------
    # API calls
    # ------------------------------------------------------------------
    def create_message(self, tools: list[dict[str, Any]] | None = None) -> Message:
        """Send the current conversation to the API and return the raw message."""
        kwargs: dict[str, Any] = {
            "model": self.model,
            "max_tokens": MAX_TOKENS,
            "system": SYSTEM_PROMPT,
            "messages": self.messages,
        }
        if tools:
            kwargs["tools"] = cast(Iterable[ToolParam], tools)
        return self.client.messages.create(**kwargs)

    # ------------------------------------------------------------------
    # Response helpers
    # ------------------------------------------------------------------
    def extract_text(self, response: Message) -> str:
        """Concatenate the text blocks of a response."""
        parts = [block.text for block in response.content if block.type == "text"]
        return "\n".join(parts)

    def extract_tool_calls(self, response: Message) -> list[dict[str, Any]]:
        """Return the tool-use blocks of a response as plain dicts.

        Works with both raw SDK blocks and previously stored dict blocks.
        """
        calls: list[dict[str, Any]] = []
        for block in response.content:
            if isinstance(block, dict):
                if block.get("type") == "tool_use":
                    calls.append(
                        {
                            "id": block.get("id", ""),
                            "name": block.get("name", ""),
                            "input": block.get("input", {}),
                        }
                    )
                continue
            if block.type == "tool_use":
                calls.append(
                    {
                        "id": block.id,
                        "name": block.name,
                        "input": cast(dict[str, Any], block.input),
                    }
                )
        return calls