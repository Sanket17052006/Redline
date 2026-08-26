"""Interactive chat session with agentic tool calling and persistence."""

import uuid

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt

from ..llm import build_client
from ..llm.tools import TOOLS, execute_tool
from .history import SessionManager

console = Console()


class ChatSession:
    """Interactive chat session for PR analysis."""

    def __init__(
        self,
        api_key: str,
        token: str | None = None,
        model: str | None = None,
        session_id: str | None = None,
        workspace_id: str | None = None,
        provider: str = "anthropic",
    ):
        self.llm = build_client(provider, api_key, model=model, workspace_id=workspace_id)
        self.token = token
        self.sessions = SessionManager()
        self.provider = provider
        self.session_id = session_id or f"sess-{uuid.uuid4().hex[:8]}"
        self._resumed = False

        if session_id:
            meta = self.sessions.load_meta(session_id)
            if meta is not None:
                history = meta.get("messages", [])
                saved_provider = meta.get("provider")
                if saved_provider and saved_provider != provider:
                    console.print(
                        f"[dim]Session was created with provider "
                        f"'{saved_provider}'; resuming with it.[/dim]"
                    )
                    self.provider = saved_provider
                    self.llm = build_client(
                        saved_provider, api_key, model=model, workspace_id=workspace_id
                    )
                self.llm.load_history(history)
                self._resumed = True
            else:
                console.print(
                    f"[yellow]No saved session '{session_id}' found. "
                    "Starting a new session.[/yellow]"
                )
        else:
            self.sessions.save(
                self.session_id, self.llm.messages, provider=self.provider
            )

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------
    def run(self) -> None:
        """Run the interactive chat loop."""
        self._print_welcome()

        while True:
            try:
                user_input = Prompt.ask("\n[bold blue]You[/bold blue]")

                if user_input.lower() in ["exit", "quit", "q"]:
                    self.sessions.save(self.session_id, self.llm.messages, provider=self.provider)
                    console.print("[dim]Goodbye! Session saved. To resume later: "
                                  f"`pr-context chat --session {self.session_id}`[/dim]")
                    break

                if user_input.lower() == "help":
                    self._print_help()
                    continue

                if user_input.lower() == "clear":
                    self.llm.reset()
                    self.sessions.save(self.session_id, self.llm.messages, provider=self.provider)
                    console.print("[dim]Session cleared[/dim]")
                    continue

                with console.status("[bold green]Thinking...[/bold green]"):
                    response = self._process_message(user_input)

                self.sessions.save(self.session_id, self.llm.messages, provider=self.provider)

                console.print()
                console.print(
                    Panel(
                        Markdown(response),
                        title="[bold green]PR Context Agent[/bold green]",
                        border_style="green",
                    )
                )

            except KeyboardInterrupt:
                console.print("\n[dim]Interrupted. Type 'exit' to quit.[/dim]")
            except Exception as e:
                self.sessions.save(self.session_id, self.llm.messages, provider=self.provider)
                console.print(f"[red]Error: {e}[/red]")

    # ------------------------------------------------------------------
    # Agentic tool loop
    # ------------------------------------------------------------------
    def _process_message(self, user_input: str) -> str:
        """Send a message and run the tool-use loop until the model answers."""
        self.llm.add_user_message(user_input)
        response = self.llm.create_message(TOOLS)
        self.llm.append_assistant(response)

        for _ in range(self.llm.max_turns):
            tool_calls = self.llm.extract_tool_calls(response)
            if not tool_calls:
                return self.llm.extract_text(response) or (
                    "I don't have an answer yet. Please rephrase your question."
                )

            for tool_call in tool_calls:
                tool_name = tool_call["name"]
                tool_input = tool_call["input"]
                console.print(f"[dim]  Calling tool: {tool_name}...[/dim]")
                result = execute_tool(tool_name, tool_input, self.token)
                if result.startswith('{"error"'):
                    console.print(f"[red]  Tool {tool_name} failed: {result[:200]}[/red]")
                self.llm.add_tool_result(tool_call["id"], result)

            response = self.llm.create_message(TOOLS)
            self.llm.append_assistant(response)

        return self.llm.extract_text(response) or (
            "I made several tool calls without reaching a final answer. "
            "Please try a more specific question."
        )

    # ------------------------------------------------------------------
    # UI helpers
    # ------------------------------------------------------------------
    def _print_welcome(self) -> None:
        """Print the welcome banner."""
        resume_note = f"[bold magenta]Resuming session: {self.session_id}[/bold magenta]"
        if self._resumed:
            mode = resume_note
        else:
            mode = f"[dim]Session: {self.session_id}[/dim]"
        console.print()
        console.print(
            Panel(
                "[bold]PR Context Agent[/bold]\n\n"
                "Interactive PR analysis assistant.\n"
                "Ask me anything about GitHub pull requests!\n\n"
                f"{mode}\n\n"
                "[dim]Commands:[/dim]\n"
                "  • 'help' - Show available commands\n"
                "  • 'clear' - Clear session history\n"
                "  • 'exit' - Quit (session saved)\n\n"
                "[dim]Example:[/dim]\n"
                "  Analyze this PR: https://github.com/owner/repo/pull/123",
                title="Welcome",
                border_style="blue",
            )
        )

    def _print_help(self) -> None:
        """Print help and available commands."""
        console.print(
            Panel(
                "[bold]Available Commands:[/bold]\n\n"
                "• [cyan]help[/cyan] - Show this help\n"
                "• [cyan]clear[/cyan] - Clear session\n"
                "• [cyan]exit[/cyan] - Quit (session stays saved)\n\n"
                "[dim]Resuming:[/dim]\n"
                "• [cyan]pr-context chat --list-sessions[/cyan] - List saved sessions\n"
                "• [cyan]pr-context chat --session {id}[/cyan] - Resume one\n\n"
                "[dim]Natural language examples:[/dim]\n"
                "• 'Analyze this PR: https://github.com/owner/repo/pull/123'\n"
                "• 'What's the code quality score?'\n"
                "• 'What's the blast radius?'\n"
                "• 'Show me the historical patterns'\n"
                "• 'Generate a markdown report'\n"
                "• 'Is this PR safe to merge?'",
                title="Help",
                border_style="cyan",
            )
        )