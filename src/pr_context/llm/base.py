"""Provider-agnostic LLM client interface for the agentic chat loop.

Both :class:`~pr_context.llm.client.LLMClient` (Anthropic) and
:class:`~pr_context.llm.groq_client.GroqClient` (Groq / OpenAI-compatible)
implement this interface.  The chat loop in
:mod:`pr_context.session.chat` only depends on this surface, so switching LLM
providers never touches the session or tool-routing logic.
"""

from abc import ABC, abstractmethod
from typing import Any


class BaseClient(ABC):
    """Minimal surface the agentic tool loop needs from an LLM provider.

    Providers differ in their message schemas and response objects; the base
    class normalizes both so conversation history can be persisted and the
    tool-calling loop can run unchanged against any backend.
    """

    model: str
    max_turns: int
    messages: list[dict[str, Any]]

    @abstractmethod
    def add_user_message(self, text: str) -> None:
        """Append a plain user message to the conversation."""

    @abstractmethod
    def add_tool_result(self, tool_use_id: str, result: str) -> None:
        """Append the result of a tool call to the conversation."""

    @abstractmethod
    def append_assistant(self, response: Any) -> None:
        """Append the assistant's reply (as JSON-safe blocks) to the history."""

    @abstractmethod
    def create_message(self, tools: list[dict[str, Any]] | None = None) -> Any:
        """Send the conversation to the API and return the raw response."""

    @abstractmethod
    def extract_text(self, response: Any) -> str:
        """Return the assistant's text content from a raw response."""

    @abstractmethod
    def extract_tool_calls(self, response: Any) -> list[dict[str, Any]]:
        """Return the tool calls in a raw response as ``[{id, name, input}]``."""

    # ------------------------------------------------------------------
    # Shared behaviors
    # ------------------------------------------------------------------
    def has_tool_calls(self, response: Any) -> bool:
        """Return True if the response requests any tool calls."""
        return bool(self.extract_tool_calls(response))

    def load_history(self, messages: list[dict[str, Any]]) -> None:
        """Replace the conversation with a previously saved one."""
        self.messages.clear()
        self.messages.extend(list(messages))

    def reset(self) -> None:
        """Clear the conversation history."""
        self.messages.clear()

    def send(self, user_message: str, tools: list[dict[str, Any]] | None = None) -> Any:
        """Send a user message, persist the assistant reply, and return it."""
        self.add_user_message(user_message)
        response = self.create_message(tools)
        self.append_assistant(response)
        return response

    def chat(self, user_message: str, tools: list[dict[str, Any]] | None = None) -> str:
        """Single-exchange convenience method returning the assistant's text."""
        return self.extract_text(self.send(user_message, tools))