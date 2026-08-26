"""LLM integration for PR Context Agent."""

from .base import BaseClient
from .client import DEFAULT_MODEL as ANTHROPIC_DEFAULT_MODEL
from .client import LLMClient
from .groq_client import DEFAULT_MODEL as GROQ_DEFAULT_MODEL
from .groq_client import GroqClient
from .tools import TOOLS, execute_tool

DEFAULT_MODEL = ANTHROPIC_DEFAULT_MODEL

_PROVIDERS = {
    "anthropic": LLMClient,
    "groq": GroqClient,
}


def build_client(
    provider: str = "anthropic",
    api_key: str = "",
    model: str | None = None,
    max_turns: int = 8,
    workspace_id: str | None = None,
) -> BaseClient:
    """Instantiate the LLM client for the requested provider.

    When ``model`` is ``None`` each provider falls back to its own default:
    Anthropic → :data:`ANTHROPIC_DEFAULT_MODEL`, Groq → :data:`GROQ_DEFAULT_MODEL`.
    """
    provider = (provider or "anthropic").lower()
    if provider not in _PROVIDERS:
        raise ValueError(
            f"Unknown provider {provider!r}. Choose from: {', '.join(sorted(_PROVIDERS))}"
        )

    if provider == "anthropic":
        return LLMClient(
            api_key,
            model=model or ANTHROPIC_DEFAULT_MODEL,
            max_turns=max_turns,
            workspace_id=workspace_id,
        )
    return GroqClient(api_key, model=model or GROQ_DEFAULT_MODEL, max_turns=max_turns)


__all__ = [
    "ANTHROPIC_DEFAULT_MODEL",
    "GROQ_DEFAULT_MODEL",
    "DEFAULT_MODEL",
    "BaseClient",
    "LLMClient",
    "GroqClient",
    "build_client",
    "TOOLS",
    "execute_tool",
]